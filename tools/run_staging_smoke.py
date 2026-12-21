#!/usr/bin/env python
"""
Run staging/prod smoke checks with real environment credentials loaded.

The default profile is safe to run in a staging shell: it validates production
settings, secret completeness, route/template integrity, and optional deployed
HTTP endpoints. Use --include-external to exercise SMTP, GCS, and M-Pesa
readiness checks against the configured credentials.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
PYTHON = Path(sys.executable)


@dataclass
class StepResult:
    name: str
    ok: bool
    detail: str = ""


def run_command(name: str, command: list[str], env: dict[str, str]) -> StepResult:
    print(f"\n==> {name}")
    print(" ".join(command))
    completed = subprocess.run(command, cwd=ROOT, env=env, check=False)
    return StepResult(name=name, ok=completed.returncode == 0, detail=f"exit={completed.returncode}")


def probe_url(base_url: str, path: str, *, timeout: int) -> StepResult:
    url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"
    print(f"\n==> HTTP smoke {path}")
    print(url)
    try:
        request = Request(url, headers={"User-Agent": "UjuziSpace-Staging-Smoke/1.0"})
        with urlopen(request, timeout=timeout) as response:
            status = response.getcode()
            ok = 200 <= status < 400
            return StepResult(name=f"HTTP {path}", ok=ok, detail=f"status={status}")
    except URLError as exc:
        return StepResult(name=f"HTTP {path}", ok=False, detail=str(exc))


def build_env() -> dict[str, str]:
    env = os.environ.copy()
    env.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
    env.setdefault("DEBUG", "False")
    env.setdefault("RUN_PRODUCTION_CHECKS", "1")
    return env


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Ujuzi.Space staging smoke checks.")
    parser.add_argument("--base-url", help="Deployed staging/prod base URL to probe, for example https://staging.example.com.")
    parser.add_argument(
        "--include-external",
        action="store_true",
        help="Run credential-backed SMTP, GCS, and M-Pesa readiness probes.",
    )
    parser.add_argument(
        "--skip-deploy-check",
        action="store_true",
        help="Skip manage.py check --deploy. Use only when another pipeline step already ran it.",
    )
    parser.add_argument(
        "--skip-release-audit",
        action="store_true",
        help="Skip release_audit route/template smoke.",
    )
    parser.add_argument("--http-timeout", type=int, default=15, help="HTTP probe timeout in seconds.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    env = build_env()
    results: list[StepResult] = []

    if not args.skip_deploy_check:
        results.append(
            run_command(
                "Django deploy check",
                [str(PYTHON), "manage.py", "check", "--deploy", "--fail-level", "ERROR"],
                env,
            ),
        )

    results.append(run_command("Secret parity check", [str(PYTHON), "tools/verify_production_secrets.py"], env))
    results.append(run_command("Media backup readiness", [str(PYTHON), "tools/verify_media_backup_readiness.py"], env))

    if not args.skip_release_audit:
        results.append(
            run_command(
                "Release route/template audit",
                [
                    str(PYTHON),
                    "manage.py",
                    "release_audit",
                    "--snapshot-path",
                    "scratch/staging_smoke_url_snapshot.json",
                ],
                env,
            ),
        )

    if args.include_external:
        results.extend(
            [
                run_command("SMTP delivery readiness", [str(PYTHON), "tools/test_email_delivery.py"], env),
                run_command("GCS media readiness", [str(PYTHON), "tools/test_gcs_readiness.py"], env),
                run_command("M-Pesa callback readiness", [str(PYTHON), "tools/test_mpesa_validation.py"], env),
            ],
        )

    if args.base_url:
        for path in ("/health/", "/ready/", "/api/v1/openapi.json", "/", "/services/", "/creators/"):
            results.append(probe_url(args.base_url, path, timeout=args.http_timeout))

    failed = [result for result in results if not result.ok]
    print("\n==> Staging smoke summary")
    for result in results:
        status = "PASS" if result.ok else "FAIL"
        print(f"{status:4} {result.name} {result.detail}".rstrip())

    if failed:
        print(f"\nStaging smoke failed with {len(failed)} failing step(s).")
        return 1

    print("\nStaging smoke passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
