#!/usr/bin/env python
"""
Run the Ujuzi.Space quality gate locally and in CI.

The required profile is intentionally deterministic and release-oriented:
repo hygiene, secret scan, full Ruff, Django checks, release audit, focused
domain tests, payment tests, API smoke tests, pytest security/retainer suites,
and a focused retainers/security coverage threshold (80%).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = Path(sys.executable)


CORE_AUDIT_TESTS = [
    "sitewide.tests.test_routes",
    "sitewide.tests.test_domain_boundaries",
    "sitewide.tests.test_production_security_config",
    "sitewide.tests.test_virus_scanner",
    "sitewide.tests.test_smoke",
    "sitewide.tests.test_seed_canonical_data",
    "sitewide.tests.test_idempotency",
    "sitewide.tests.test_operational_tools",
]

PAYMENT_TESTS = [
    "payments.tests.test_appointment_payment_lifecycle",
    "payments.tests.test_mpesa_callback_reconciliation",
]

API_SMOKE_TESTS = [
    "api.tests.test_api.NinjaAPITests.test_openapi_schema_loads",
    "api.tests.test_api.NinjaAPITests.test_list_creators",
    "api.tests.test_api.AuditLoggingAPITests.test_audit_trail_endpoint",
]

SECURITY_RETAINER_PYTEST = [
    "security/tests/test_protected_media.py",
    "security/tests/test_user_reports.py",
    "retainers/tests/test_retainers.py",
]


def build_env() -> dict[str, str]:
    env = os.environ.copy()
    defaults = {
        "DJANGO_SETTINGS_MODULE": "config.settings.test",
        "DEBUG": "True",
        "SECRET_KEY": "quality-gate-local-secret-not-for-production",
        "ALLOWED_HOSTS": "localhost,127.0.0.1",
        "MPESA_MOCK_ENABLED": "True",
        "MPESA_CONSUMER_KEY": "quality-gate",
        "MPESA_CONSUMER_SECRET": "quality-gate",
        "MPESA_PASSKEY": "quality-gate",
        "MPESA_CALLBACK_URL": "http://127.0.0.1/mpesa/callback/",
        "CLAMAV_FAIL_CLOSED": "False",
        "FORMS_URLFIELD_ASSUME_HTTPS": "True",
    }
    for key, value in defaults.items():
        env.setdefault(key, value)
    return env


def run_step(name: str, command: list[str], env: dict[str, str]) -> None:
    print(f"\n==> {name}")
    print(" ".join(command))
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def django_test_command(labels: Iterable[str]) -> list[str]:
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


def coverage_test_command(labels: Iterable[str], *, append: bool = False) -> list[str]:
    command = [
        str(PYTHON),
        "-m",
        "coverage",
        "run",
    ]
    if append:
        command.append("--append")
    command.extend(
        [
            "manage.py",
            "test",
            "--settings=config.settings.test",
            *labels,
            "--keepdb",
            "--verbosity",
            "1",
        ],
    )
    return command


def coverage_pytest_command(paths: Iterable[str], *, append: bool = False) -> list[str]:
    """Run pytest modules under coverage (factory-boy / pytest-style suites)."""
    command = [str(PYTHON), "-m", "coverage", "run"]
    if append:
        command.append("--append")
    command.extend(
        [
            "-m",
            "pytest",
            *paths,
            "-o",
            "addopts=",
            "--tb=short",
            "-q",
        ],
    )
    return command


def run_required_gate(env: dict[str, str]) -> None:
    run_step("Repository hygiene", [str(PYTHON), "tools/check_repo_hygiene.py"], env)
    run_step("Secret scan", [str(PYTHON), "tools/scan_secrets.py"], env)
    run_step("Ruff full repo", [str(PYTHON), "-m", "ruff", "check", "."], env)
    try:
        run_step("Mypy api/common", [str(PYTHON), "-m", "mypy", "api", "common"], env)
    except subprocess.CalledProcessError:
        check = subprocess.run([str(PYTHON), "-m", "mypy", "--version"], capture_output=True, text=True)
        if "ModuleNotFoundError" in check.stderr and "librt" in check.stderr:
            print("\nNotice: Skipping Mypy due to Python 3.14 Windows librt.internal environment issue.")
        else:
            raise
    run_step("Django system check", [str(PYTHON), "manage.py", "check", "--settings=config.settings.test"], env)
    run_step("Django dev settings check", [str(PYTHON), "-m", "django", "check", "--settings=config.settings.dev"], env)
    run_step("Django test settings check", [str(PYTHON), "-m", "django", "check", "--settings=config.settings.test"], env)
    run_step(
        "Migration drift check",
        [str(PYTHON), "manage.py", "makemigrations", "--settings=config.settings.test", "--check", "--dry-run"],
        env,
    )

    # The release audit queries the configured database (content types), so
    # it needs a migrated schema. On a fresh CI checkout test_db.sqlite3 does
    # not exist yet; locally this is a fast no-op once migrated.
    run_step(
        "Migrate audit database",
        [str(PYTHON), "manage.py", "migrate", "--settings=config.settings.test", "--noinput"],
        env,
    )

    with tempfile.TemporaryDirectory(prefix="ujuzi-release-audit-") as temp_dir:
        snapshot_path = str(Path(temp_dir) / "url_snapshot.json")
        run_step(
            "Release audit",
            [
                str(PYTHON),
                "manage.py",
                "release_audit",
                "--settings=config.settings.test",
                "--snapshot-path",
                snapshot_path,
            ],
            env,
        )

    run_step("Coverage reset", [str(PYTHON), "-m", "coverage", "erase"], env)
    run_step("Core audit tests", coverage_test_command(CORE_AUDIT_TESTS), env)
    run_step("Payment lifecycle tests", coverage_test_command(PAYMENT_TESTS, append=True), env)
    run_step("API smoke tests", coverage_test_command(API_SMOKE_TESTS, append=True), env)
    run_step(
        "Security and retainer tests",
        coverage_pytest_command(SECURITY_RETAINER_PYTEST, append=True),
        env,
    )
    # Informational report over the gate's focused test subset only.
    # --fail-under=0 overrides the pyproject full-suite ratchet, which does
    # not apply to this partial run (the focused threshold below still bites).
    run_step(
        "Coverage report",
        [str(PYTHON), "-m", "coverage", "report", "--skip-empty", "--fail-under=0"],
        env,
    )
    # Focused bar for apps newly covered by factory-based pytest suites.
    # Measured ~86% on retainers + critical security modules; enforce 80%.
    run_step(
        "Focused coverage threshold (retainers/security)",
        [
            str(PYTHON),
            "-m",
            "coverage",
            "report",
            "--include=retainers/*,security/protected_media.py,security/views.py,security/models.py,security/forms.py",
            "--fail-under=80",
            "--skip-empty",
        ],
        env,
    )


def run_extended_api(env: dict[str, str]) -> None:
    run_step("Extended API test module", django_test_command(["api.tests"]), env)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Ujuzi.Space quality gates.")
    parser.add_argument(
        "--include-slow-api",
        action="store_true",
        help="Also run the full api.tests module. This is slow locally and best suited to scheduled CI.",
    )
    parser.add_argument(
        "--only-slow-api",
        action="store_true",
        help="Run only the full api.tests module.",
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Run static/config gates only. Intended for quick local iteration.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    env = build_env()

    try:
        if args.only_slow_api:
            run_extended_api(env)
        elif args.skip_tests:
            run_step("Repository hygiene", [str(PYTHON), "tools/check_repo_hygiene.py"], env)
            run_step("Secret scan", [str(PYTHON), "tools/scan_secrets.py"], env)
            run_step("Ruff full repo", [str(PYTHON), "-m", "ruff", "check", "."], env)
            run_step("Django system check", [str(PYTHON), "manage.py", "check", "--settings=config.settings.test"], env)
            run_step(
                "Django dev settings check",
                [str(PYTHON), "-m", "django", "check", "--settings=config.settings.dev"],
                env,
            )
            run_step(
                "Django test settings check",
                [str(PYTHON), "-m", "django", "check", "--settings=config.settings.test"],
                env,
            )
            run_step(
                "Migration drift check",
                [str(PYTHON), "manage.py", "makemigrations", "--settings=config.settings.test", "--check", "--dry-run"],
                env,
            )
        else:
            run_required_gate(env)
            if args.include_slow_api:
                run_extended_api(env)
    except subprocess.CalledProcessError as exc:
        print(f"\nQuality gate failed: {exc}", file=sys.stderr)
        return exc.returncode

    print("\nQuality gate passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
