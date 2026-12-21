#!/usr/bin/env python
"""
Verify that production media backup/restore evidence is present.

This does not copy media itself. It makes the release gate explicit: production
media must have a private storage bucket, a recorded backup/snapshot location,
and a dated restore drill before the release can be called ready.
"""

from __future__ import annotations

import argparse
import os
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_EVIDENCE = {
    "GS_BUCKET_NAME": "Private production media bucket.",
    "MEDIA_BACKUP_URI": "Backup or object-versioning snapshot URI for private media.",
    "MEDIA_BACKUP_SNAPSHOT_AT": "ISO-8601 timestamp for the media backup/snapshot used for this release.",
    "MEDIA_RESTORE_DRILL_AT": "ISO-8601 timestamp for the latest successful media restore drill.",
}


def _looks_like_placeholder(value: str) -> bool:
    lowered = value.strip().lower()
    return not lowered or "replace-with" in lowered or lowered in {"todo", "tbd", "none", "null"}


def _parse_timestamp(value: str) -> bool:
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def verify() -> tuple[bool, list[str]]:
    failures = []
    for name, description in REQUIRED_EVIDENCE.items():
        value = os.getenv(name, "")
        if _looks_like_placeholder(value):
            failures.append(f"{name} missing or placeholder: {description}")
        elif name.endswith("_AT") and not _parse_timestamp(value):
            failures.append(f"{name} must be ISO-8601, got {value!r}.")

    if os.getenv("GS_PUBLIC_MEDIA", "False").lower() in {"1", "true", "yes", "on"}:
        failures.append("GS_PUBLIC_MEDIA must remain False for private-document media backups.")

    return not failures, failures


def write_report(path: Path, *, passed: bool, failures: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Media Backup Readiness Report",
        "",
        f"- Generated: {datetime.now(UTC).isoformat(timespec='seconds')}",
        f"- Result: {'PASS' if passed else 'FAIL'}",
        "",
        "## Evidence Fields",
        "",
    ]
    for name, description in REQUIRED_EVIDENCE.items():
        value = os.getenv(name, "")
        redacted = value if not value or name.endswith("_AT") else f"{value[:8]}..."
        lines.append(f"- `{name}`: `{redacted}` - {description}")

    if failures:
        lines.extend(["", "## Failures", ""])
        lines.extend(f"- {failure}" for failure in failures)

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Media backup readiness report written: {path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Verify media backup readiness evidence.")
    parser.add_argument(
        "--report-path",
        default="scratch/media_backup_readiness_report.md",
        help="Markdown report path. Defaults to ignored scratch/ output.",
    )
    return parser.parse_args()


def main() -> int:
    load_dotenv(ROOT / ".env.production")
    load_dotenv(ROOT / ".env")

    args = parse_args()
    passed, failures = verify()
    write_report(ROOT / args.report_path, passed=passed, failures=failures)

    if failures:
        print("\nMedia backup readiness failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print("\nMedia backup readiness passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
