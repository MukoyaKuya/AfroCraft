#!/usr/bin/env python
"""
Run a local PostgreSQL backup/restore drill for Ujuzi.Space.

This intentionally targets disposable rehearsal databases. It uses the same
PostgreSQL primitives as deploy/backup.sh and deploy/restore.sh: pg_dump custom
format plus pg_restore into a fresh database.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = Path(sys.executable)

DEFAULT_DOMAIN_SMOKE = [
    "payments.tests.test_mpesa_callback_reconciliation",
    "bookings.tests.test_routing_and_availability",
    "documents.tests.test_document_access",
    "jobs.tests.test_jobs_lifecycle",
    "services.tests.ServicesTestCase.test_services_index_view",
    "community.tests.test_community_notifications",
    "profiles.tests.test_media_filters",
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


def run_step(name: str, command: list[str], env: dict[str, str] | None = None) -> StepResult:
    print(f"\n==> {name}")
    print(" ".join(command))
    started = time.monotonic()
    completed = subprocess.run(command, cwd=ROOT, env=env, check=False)
    duration = time.monotonic() - started
    return StepResult(name, command, completed.returncode, duration)


def docker_db_command(shell_command: str) -> list[str]:
    return ["docker", "compose", "exec", "db", "sh", "-c", shell_command]


def build_django_env(db_dsn: str, redis_url: str) -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": db_dsn,
            "DJANGO_SETTINGS_MODULE": "config.settings.test",
            "REDIS_URL": redis_url,
            "DEBUG": "True",
            "SECRET_KEY": "backup-restore-drill-local-secret-not-for-production",
            "ALLOWED_HOSTS": "localhost,127.0.0.1",
            "MPESA_MOCK_ENABLED": "True",
            "MPESA_CONSUMER_KEY": "restore-drill",
            "MPESA_CONSUMER_SECRET": "restore-drill",
            "MPESA_PASSKEY": "restore-drill",
            "MPESA_CALLBACK_SECRET": "restore-drill-callback",
            "MPESA_CALLBACK_URL": "http://127.0.0.1/mpesa/callback/",
            "FORMS_URLFIELD_ASSUME_HTTPS": "True",
        }
    )
    return env


def redacted_db_dsn(db_dsn: str) -> str:
    if "@" not in db_dsn:
        return db_dsn
    prefix, suffix = db_dsn.split("@", 1)
    scheme = prefix.split(":", 1)[0]
    return f"{scheme}://***:***@{suffix}"


def write_report(
    report_path: Path,
    results: list[StepResult],
    source_db: str,
    restore_db: str,
    dump_path: str,
    db_dsn: str,
) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    passed = all(result.passed for result in results)
    lines = [
        "# Backup / Restore Drill Report",
        "",
        f"- Generated: {datetime.now(UTC).isoformat(timespec='seconds')}",
        f"- Result: {'PASS' if passed else 'FAIL'}",
        f"- Source database: `{source_db}`",
        f"- Restored database: `{restore_db}`",
        f"- Dump path inside db container: `{dump_path}`",
        f"- Django verification DSN: `{redacted_db_dsn(db_dsn)}`",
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
            "## Release Interpretation",
            "",
            "- This proves the selected PostgreSQL source can be dumped and restored into a disposable database.",
            "- This does not prove off-site backup availability unless the dump is copied to and restored from off-site storage.",
            "- This does not prove production data compatibility unless the source database is a sanitized production clone.",
            "- Raw environment files must remain excluded unless backups are encrypted and access-controlled.",
            "",
        ]
    )
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nBackup/restore drill report written: {report_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a PostgreSQL backup/restore drill.")
    parser.add_argument("--source-db", required=True, help="Source database name to pg_dump.")
    parser.add_argument("--restore-db", required=True, help="Disposable restore target database name.")
    parser.add_argument(
        "--confirm-disposable-restore-db",
        action="store_true",
        help="Required confirmation that --restore-db can be dropped and recreated.",
    )
    parser.add_argument("--postgres-user", default="ujuzi", help="PostgreSQL user inside the db container.")
    parser.add_argument(
        "--dump-path",
        default="/tmp/ujuzi_backup_restore_drill.dump",
        help="Path inside the db container for the temporary custom-format dump.",
    )
    parser.add_argument(
        "--django-db-dsn",
        required=True,
        help="Django DATABASE_URL/DSN pointing at the restored database from the host.",
    )
    parser.add_argument("--redis-url", default="redis://127.0.0.1:56379/0")
    parser.add_argument(
        "--report-path",
        default="scratch/backup_restore_drill_report.md",
        help="Markdown report path. Defaults to ignored scratch/ output.",
    )
    parser.add_argument(
        "--skip-domain-smoke",
        action="store_true",
        help="Skip focused domain smoke after restored DB release audit.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.confirm_disposable_restore_db:
        raise SystemExit("--confirm-disposable-restore-db is required because the restore database is dropped.")
    if args.source_db == args.restore_db:
        raise SystemExit("--source-db and --restore-db must be different.")
    if not args.restore_db.startswith(("ujuzi_restore", "ujuzi_drill", "ujuzi_rehearsal")):
        raise SystemExit("Refusing restore target without ujuzi_restore/ujuzi_drill/ujuzi_rehearsal prefix.")

    report_path = ROOT / args.report_path
    results: list[StepResult] = []

    steps = [
        (
            "Postgres readiness",
            ["docker", "compose", "exec", "db", "pg_isready", "-U", args.postgres_user],
            None,
        ),
        (
            "Dump source database",
            docker_db_command(
                f"pg_dump -U {args.postgres_user} -d {args.source_db} "
                f"--format=custom --compress=9 --no-owner --file={args.dump_path}"
            ),
            None,
        ),
        (
            "Restore into disposable database",
            docker_db_command(
                f"dropdb -U {args.postgres_user} --if-exists {args.restore_db} && "
                f"createdb -U {args.postgres_user} {args.restore_db} && "
                f"pg_restore -U {args.postgres_user} -d {args.restore_db} --no-owner {args.dump_path}"
            ),
            None,
        ),
        (
            "Restored DB release audit",
            [
                str(PYTHON),
                "tools/run_production_like_rehearsal.py",
                "--confirm-rehearsal-db",
                "--skip-domain-tests",
                "--report-path",
                "scratch/backup_restore_rehearsal_report.md",
            ],
            build_django_env(args.django_db_dsn, args.redis_url),
        ),
    ]
    if not args.skip_domain_smoke:
        steps.append(
            (
                "Restored DB focused domain smoke",
                [
                    str(PYTHON),
                    "manage.py",
                    "test",
                    "--settings=config.settings.test",
                    *DEFAULT_DOMAIN_SMOKE,
                    "--keepdb",
                    "--verbosity",
                    "1",
                ],
                build_django_env(args.django_db_dsn, args.redis_url),
            )
        )

    for name, command, env in steps:
        result = run_step(name, command, env)
        results.append(result)
        if not result.passed:
            write_report(report_path, results, args.source_db, args.restore_db, args.dump_path, args.django_db_dsn)
            return result.returncode

    write_report(report_path, results, args.source_db, args.restore_db, args.dump_path, args.django_db_dsn)
    print("\nBackup/restore drill passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
