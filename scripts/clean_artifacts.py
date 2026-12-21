"""Clean up transient artifacts from the working tree.

Removes __pycache__ directories, celerybeat schedule files, and other
generated artifacts that should never be committed but accumulate locally.

Usage:
    python scripts/clean_artifacts.py
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Directories to exclude from scanning (e.g. virtual environments)
EXCLUDE_DIRS = {"venv", ".venv", "env", ".git", "node_modules", ".ruff_cache"}

# Files in the project root to remove
ROOT_ARTIFACTS = [
    "celerybeat-schedule",
    "celerybeat-schedule-shm",
    "celerybeat-schedule-wal",
    "celerybeat.pid",
    "data_export.json",
    "content_export.json",
    "env.yaml",
]


def clean_pycache(root: Path) -> int:
    """Remove all __pycache__ directories outside excluded dirs."""
    count = 0
    for pycache in root.rglob("__pycache__"):
        # Skip if any parent directory is in the exclude list
        if any(part in EXCLUDE_DIRS for part in pycache.parts):
            continue
        shutil.rmtree(pycache, ignore_errors=True)
        count += 1
    return count


def clean_root_artifacts(root: Path) -> list[str]:
    """Remove known transient artifacts from the project root."""
    removed = []
    for name in ROOT_ARTIFACTS:
        path = root / name
        if path.exists():
            path.unlink()
            removed.append(name)
    return removed


def main() -> int:
    print("[clean] Cleaning transient artifacts...\n")

    # 1. __pycache__
    pycache_count = clean_pycache(ROOT)
    print(f"  [OK] Removed {pycache_count} __pycache__ directories")

    # 2. Root artifacts
    removed = clean_root_artifacts(ROOT)
    if removed:
        for name in removed:
            print(f"  [OK] Removed {name}")
    else:
        print("  [OK] No root artifacts to clean")

    # 3. Report SQLite DB size if present
    db_path = ROOT / "db.sqlite3"
    if db_path.exists():
        size_mb = db_path.stat().st_size / (1024 * 1024)
        if size_mb > 100:
            print(f"\n  [WARN] db.sqlite3 is {size_mb:.0f} MB -- consider resetting with a smaller fixture set")
        else:
            print(f"\n  [INFO] db.sqlite3 is {size_mb:.1f} MB")

    print("\n[done] Cleanup complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
