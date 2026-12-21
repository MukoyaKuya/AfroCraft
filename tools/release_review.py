#!/usr/bin/env python
"""Print a read-only, review-oriented inventory of the current Git worktree."""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode:
        message = result.stderr.strip() or "Git command failed."
        raise RuntimeError(message)
    return result.stdout


def parse_status(raw: str) -> list[tuple[str, str]]:
    """Return (status, path) entries from NUL-delimited --no-renames output."""
    entries = []
    for line in raw.split("\0"):
        if len(line) < 4:
            continue
        entries.append((line[:2], line[3:]))
    return entries


def component(path: str) -> str:
    parts = Path(path.replace("\\", "/")).parts
    return parts[0] if len(parts) > 1 else "(root files)"


def render_report(entries: list[tuple[str, str]], branch: str) -> str:
    lines = [
        "# Worktree release review",
        "",
        f"- Branch: `{branch}`",
        f"- Changed paths: **{len(entries)}**",
        "- Scope: current index, working tree, and non-ignored untracked files",
        "- This report is read-only; it does not stage, discard, or modify files.",
        "",
    ]
    if not entries:
        lines.extend(["The worktree is clean.", ""])
        return "\n".join(lines)

    counts = Counter()
    areas: dict[str, list[str]] = defaultdict(list)
    migrations = []
    deploy_config = []
    deleted_migrations = []
    for status, path in entries:
        if status == "??":
            kind = "untracked"
        elif "D" in status:
            kind = "deleted"
        elif "A" in status:
            kind = "added"
        elif "R" in status or "C" in status:
            kind = "renamed/copied"
        else:
            kind = "modified"
        counts[kind] += 1
        areas[component(path)].append(f"`{status}` `{path}`")

        normalized = path.replace("\\", "/")
        if "/migrations/" in normalized:
            migrations.append((status, path))
            if "D" in status:
                deleted_migrations.append(path)
        if (
            normalized.startswith(".github/workflows/")
            or normalized in {"Dockerfile", "docker-compose.yml", "compose.vps.yml", "requirements.txt", "requirements.lock"}
            or normalized.startswith("config/settings/")
        ):
            deploy_config.append(path)

    lines.append("## Change summary")
    lines.append("")
    lines.append(", ".join(f"{kind}: {count}" for kind, count in sorted(counts.items())))
    lines.extend(["", "## By application or top-level area", ""])
    for area in sorted(areas):
        lines.append(f"### `{area}` ({len(areas[area])})")
        lines.extend([f"- {entry}" for entry in sorted(areas[area])])
        lines.append("")

    lines.extend(["## Migration review", ""])
    if migrations:
        lines.extend(f"- `{status}` `{path}`" for status, path in sorted(migrations, key=lambda item: item[1]))
    else:
        lines.append("No migration files are changed.")
    if deleted_migrations:
        lines.extend([
            "",
            "**Release gate:** deleted migration files require an explicit production-database history and rollback review.",
        ])
    lines.extend(["", "## Deployment-sensitive files", ""])
    if deploy_config:
        lines.extend(f"- `{path}`" for path in sorted(set(deploy_config)))
    else:
        lines.append("No deployment-sensitive files are changed.")
    lines.extend([
        "",
        "## Before release",
        "",
        "1. Review the listed changes by domain and split unrelated work into separately reviewable commits or PRs.",
        "2. Inspect migrations against the deployed schema; do not remove migration history as routine cleanup.",
        "3. Review staged and unstaged whitespace with `git diff --check` and `git diff --cached --check`; run the quality gate and deployment preflight for the target environment.",
        "4. Confirm secrets and local data are absent from the staged changes with the repository secret scan.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Optional report destination; stdout is the default.")
    args = parser.parse_args()
    try:
        branch = git("branch", "--show-current").strip() or "(detached HEAD)"
        raw_status = git("status", "--porcelain=v1", "--untracked-files=all", "--no-renames", "-z")
        report = render_report(parse_status(raw_status), branch)
    except RuntimeError as exc:
        print(f"Release review unavailable: {exc}", file=sys.stderr)
        return 2

    if args.output:
        destination = args.output.resolve()
        destination.write_text(report, encoding="utf-8")
        print(f"Release review written to {destination}")
    else:
        print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
