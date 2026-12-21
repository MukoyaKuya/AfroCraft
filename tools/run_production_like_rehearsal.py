#!/usr/bin/env python
"""
Run the production-like database rehearsal gate.

The runner is deliberately stricter than the regular quality gate: it expects
the operator to confirm the configured database is a cloned/sanitized
production-like database before it claims production-like evidence.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = Path(sys.executable)

DOMAIN_TEST_CHUNKS = [
    ("profiles", ["profiles.tests"]),
    ("payments", ["payments.tests"]),
    ("bookings", ["bookings.tests"]),
    ("community", ["community.tests"]),
    ("services", ["services.tests"]),
    ("documents", ["documents.tests"]),
    ("jobs", ["jobs.tests"]),
]


@dataclass(frozen=True)
class StepResult:
    name: str
    command: list[str]
    returncode: int
    duration_seconds: float

    @property
    def passed(self) -> bool:
        return self.returncode == 0


def build_env() -> dict[str, str]:
    env = os.environ.copy()
    defaults = {
        "DJANGO_SETTINGS_MODULE": "config.settings.test",
        "DEBUG": "True",
        "SECRET_KEY": "production-like-rehearsal-local-secret-not-for-production",
        "ALLOWED_HOSTS": "localhost,127.0.0.1",
        "CACHE_BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "CACHE_LOCATION": "ujuzi-rehearsal-cache",
        "MPESA_MOCK_ENABLED": "True",
        "MPESA_CONSUMER_KEY": "rehearsal",
        "MPESA_CONSUMER_SECRET": "rehearsal",
        "MPESA_PASSKEY": "rehearsal",
        "MPESA_CALLBACK_SECRET": "rehearsal-callback",
        "MPESA_CALLBACK_URL": "http://127.0.0.1/mpesa/callback/",
        "FORMS_URLFIELD_ASSUME_HTTPS": "True",
    }
    for key, value in defaults.items():
        env.setdefault(key, value)
    return env


def database_url_for_display(env: dict[str, str]) -> str:
    db_target = env.get("DATABASE_URL", "").strip()
    if not db_target:
        return "sqlite:///db.sqlite3 (implicit local default)"
    if "@" not in db_target:
        return db_target
    prefix, suffix = db_target.split("@", 1)
    scheme = prefix.split(":", 1)[0]
    return f"{scheme}://***:***@{suffix}"


def assert_database_target(args: argparse.Namespace, env: dict[str, str]) -> str:
    db_target = env.get("DATABASE_URL", "").strip()
    if args.confirm_cloned_db:
        if not db_target:
            raise SystemExit("--confirm-cloned-db requires DATABASE_URL to point at the cloned rehearsal database.")
        return "production-like cloned database confirmed by operator"

    if args.confirm_rehearsal_db:
        if not db_target:
            raise SystemExit("--confirm-rehearsal-db requires DATABASE_URL to point at the rehearsal database.")
        return "fresh/non-cloned rehearsal database confirmed by operator; not production-clone evidence"

    if args.allow_local_sqlite:
        local_db_path = ROOT / "scratch" / "production_like_rehearsal.sqlite3"
        local_db_path.parent.mkdir(parents=True, exist_ok=True)
        local_db_path.unlink(missing_ok=True)
        env["DATABASE_URL"] = f"sqlite:///{local_db_path}"
        return "local SQLite developer rehearsal; not production-like evidence"

    raise SystemExit(
        "Refusing to run without database confirmation. Use --confirm-cloned-db when DATABASE_URL points at a "
        "sanitized production clone, or --allow-local-sqlite for local developer rehearsal only."
    )


def run_step(name: str, command: list[str], env: dict[str, str], *, keep_going: bool) -> StepResult:
    print(f"\n==> {name}")
    print(" ".join(command))
    started = time.monotonic()
    completed = subprocess.run(command, cwd=ROOT, env=env, check=False)
    duration = time.monotonic() - started
    result = StepResult(name, command, completed.returncode, duration)
    if completed.returncode and not keep_going:
        return result
    return result


def django_test_command(labels: list[str]) -> list[str]:
    return [
        str(PYTHON),
        "manage.py",
        "test",
        "--settings=config.settings.test",
        *labels,
        "--keepdb",
        "--verbosity",
        "1",
    ]


def write_report(
    report_path: Path,
    results: list[StepResult],
    database_target: str,
    database_display: str,
    snapshot_path: Path,
) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    passed = all(result.passed for result in results)
    lines = [
        "# Production-Like DB Rehearsal Report",
        "",
        f"- Generated: {datetime.now(UTC).isoformat(timespec='seconds')}",
        f"- Result: {'PASS' if passed else 'FAIL'}",
        f"- Database target: {database_target}",
        f"- Database URL: `{database_display}`",
        f"- URL snapshot: `{snapshot_path}`",
        "",
        "## Step Results",
        "",
        "| Step | Result | Duration | Command |",
        "|------|--------|----------|---------|",
    ]
    for result in results:
        status = "PASS" if result.passed else f"FAIL {result.returncode}"
        command = " ".join(result.command).replace("|", "\\|")
        lines.append(f"| {result.name} | {status} | {result.duration_seconds:.1f}s | `{command}` |")

    lines.extend(
        [
            "",
            "## Release Checklist",
            "",
            "- [ ] Confirm this was run against a sanitized production clone, not production.",
            "- [ ] Confirm pre-rehearsal database backup or clone source is restorable.",
            "- [ ] Review `migrate --plan` output before production deployment.",
            "- [ ] Confirm `migrate --noinput` passed on the clone.",
            "- [ ] Confirm moved-model contenttypes passed through `release_audit`.",
            "- [ ] Review generated URL snapshot for unexpected route removals or namespace changes.",
            "- [ ] Confirm moved templates smoke-rendered successfully.",
            "- [ ] Confirm domain chunks passed: profiles, payments, bookings, community, services, documents, jobs.",
            "- [ ] Record application image/commit SHA that produced this report.",
            "- [ ] Record rollback owner and approval before production release.",
            "",
            "## Rollback Notes",
            "",
            "- Preferred rollback is full environment rollback to the previous application image plus pre-release DB/media snapshots.",
            "- If failure occurs before migrations, stop rollout and redeploy the previous image.",
            "- If failure occurs after migrations, first verify whether the previous image can run against the migrated schema.",
            "- If schema incompatibility exists, enter maintenance mode and restore the pre-release database dump and media snapshot.",
            "- Do not rely on reverse migrations unless they were rehearsed against the same production-like clone.",
            "",
        ]
    )
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nRehearsal report written: {report_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the production-like DB rehearsal gate.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument(
        "--confirm-cloned-db",
        action="store_true",
        help="Confirm DATABASE_URL points at a sanitized production-like clone, not production.",
    )
    target.add_argument(
        "--confirm-rehearsal-db",
        action="store_true",
        help="Confirm DATABASE_URL points at a disposable non-production rehearsal database.",
    )
    target.add_argument(
        "--allow-local-sqlite",
        action="store_true",
        help="Allow local SQLite developer rehearsal. This is not production-like release evidence.",
    )
    parser.add_argument(
        "--report-path",
        default="scratch/production_like_db_rehearsal_report.md",
        help="Markdown report path. Defaults to ignored scratch/ output.",
    )
    parser.add_argument(
        "--keep-going",
        action="store_true",
        help="Run all steps even if one step fails, then return non-zero at the end.",
    )
    parser.add_argument(
        "--skip-domain-tests",
        action="store_true",
        help="Run migration/release-audit checks only.",
    )
    parser.add_argument(
        "--only-domain-tests",
        action="store_true",
        help="Run selected domain chunks only.",
    )
    parser.add_argument(
        "--domain",
        action="append",
        choices=[name for name, _labels in DOMAIN_TEST_CHUNKS],
        help="Limit domain tests to a specific chunk. Can be passed multiple times.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.only_domain_tests and args.skip_domain_tests:
        raise SystemExit("--only-domain-tests cannot be combined with --skip-domain-tests.")
    if args.domain and args.skip_domain_tests:
        raise SystemExit("--domain cannot be combined with --skip-domain-tests.")

    env = build_env()
    database_target = assert_database_target(args, env)
    database_display = database_url_for_display(env)
    report_path = ROOT / args.report_path
    results: list[StepResult] = []

    print(f"Database target: {database_target}")
    print(f"Database URL: {database_display}")

    with tempfile.TemporaryDirectory(prefix="ujuzi-production-like-rehearsal-") as temp_dir:
        snapshot_path = Path(temp_dir) / "url_snapshot.json"
        steps = [
            ("Django system check", [str(PYTHON), "manage.py", "check", "--settings=config.settings.test"]),
            ("Migration plan", [str(PYTHON), "manage.py", "migrate", "--settings=config.settings.test", "--plan"]),
            ("Apply migrations", [str(PYTHON), "manage.py", "migrate", "--settings=config.settings.test", "--noinput"]),
            (
                "Migration drift check",
                [str(PYTHON), "manage.py", "makemigrations", "--settings=config.settings.test", "--check", "--dry-run"],
            ),
            (
                "Release audit",
                [
                    str(PYTHON),
                    "manage.py",
                    "release_audit",
                    "--settings=config.settings.test",
                    "--snapshot-path",
                    str(snapshot_path),
                ],
            ),
        ]
        if args.only_domain_tests:
            steps = []
        if not args.skip_domain_tests:
            domain_chunks = [
                (name, labels)
                for name, labels in DOMAIN_TEST_CHUNKS
                if not args.domain or name in args.domain
            ]
            steps.extend(
                (f"Domain tests: {name}", django_test_command(labels))
                for name, labels in domain_chunks
            )

        for name, command in steps:
            result = run_step(name, command, env, keep_going=args.keep_going)
            results.append(result)
            if not result.passed and not args.keep_going:
                write_report(report_path, results, database_target, database_display, snapshot_path)
                return result.returncode

        write_report(report_path, results, database_target, database_display, snapshot_path)

    if not all(result.passed for result in results):
        return 1
    print("\nDB rehearsal runner passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
