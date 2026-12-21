"""Repository hygiene checks for generated files and root-level clutter."""
from __future__ import annotations

import fnmatch
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ROOT_ALLOWLIST = {
    ".dockerignore",
    ".editorconfig",
    ".env.docker.example",
    ".env.example",
    ".env.production.example",
    ".env.vps.example",
    ".gcloudignore",
    ".gitattributes",
    ".gitignore",
    ".pre-commit-config.yaml",
    ".secrets.baseline",
    "compose.vps.yml",
    "conftest.py",
    "docker-compose.yml",
    "Dockerfile",
    "gunicorn.conf.py",
    "LICENSE",
    "manage.py",
    "nixpacks.toml",
    "package-lock.json",
    "package.json",
    "Procfile",
    "project.toml",
    "pyproject.toml",
    "pytest.ini",
    "railway.json",
    "README.md",
    "requirements-dev.txt",
    "requirements-loadtest.txt",
    "requirements.lock",
    "requirements.txt",
    "start.sh",
    "tailwind.config.js",
}

BANNED_TRACKED_PATTERNS = [
    ".env",
    ".env.*",
    "!.env.example",
    "!.env.*.example",
    "env.yaml",
    "db.sqlite3",
    "db.sqlite3-journal",
    "celerybeat-schedule*",
    "data_export.json",
    "content_export.json",
    "media/*",
    "staticfiles/*",
    "*.sqlite3",
]

MAX_TRACKED_BYTES = 25 * 1024 * 1024
LARGE_FILE_ALLOWLIST = {
    ".secrets.baseline",
}


def git_lines(*args: str) -> list[str]:
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=True,
        text=True,
        capture_output=True,
    )
    return [line.strip().replace("\\", "/") for line in result.stdout.splitlines() if line.strip()]


def is_allowed_by_negative_pattern(path: str, patterns: list[str]) -> bool:
    return any(
        pattern.startswith("!") and fnmatch.fnmatch(path, pattern[1:])
        for pattern in patterns
    )


def is_banned(path: str) -> bool:
    if is_allowed_by_negative_pattern(path, BANNED_TRACKED_PATTERNS):
        return False
    return any(
        not pattern.startswith("!") and fnmatch.fnmatch(path, pattern)
        for pattern in BANNED_TRACKED_PATTERNS
    )


def is_root_clutter(path: str) -> bool:
    return "/" not in path and path not in ROOT_ALLOWLIST


def main() -> int:
    tracked = git_lines("ls-files")
    tracked_ignored = set(git_lines("ls-files", "-ci", "--exclude-standard"))

    failures: list[str] = []

    for path in tracked:
        if is_banned(path):
            failures.append(f"tracked local/generated artifact: {path}")
        if is_root_clutter(path):
            failures.append(f"tracked root-level clutter should move under docs/, scripts/, or tools/: {path}")
        if path in tracked_ignored:
            failures.append(f"tracked file is ignored by .gitignore: {path}")

        full_path = ROOT / path
        if full_path.is_file() and path not in LARGE_FILE_ALLOWLIST:
            size = full_path.stat().st_size
            if size > MAX_TRACKED_BYTES:
                failures.append(f"tracked file exceeds {MAX_TRACKED_BYTES // (1024 * 1024)}MB: {path}")

    if failures:
        print("Repository hygiene check failed:")
        for failure in sorted(set(failures)):
            print(f"  - {failure}")
        print("\nFix: remove generated/local files from git tracking, move one-off files out of the root,")
        print("or add a narrowly documented exception to ROOT_ALLOWLIST.")
        return 1

    print("Repository hygiene check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
