"""Validate a commit message follows Conventional Commits format.

Used by pre-commit as a commit-msg hook. Reads the commit message file
path from sys.argv[1].

Format: type(scope): description
Types:  feat, fix, refactor, docs, style, test, chore, perf, ci, build, revert

Examples:
    feat: add booking notification emails
    fix(payments): handle M-Pesa timeout gracefully
    refactor(core): extract escrow service to payments app
"""
from __future__ import annotations

import re
import sys

PATTERN = re.compile(
    r"^(feat|fix|refactor|docs|style|test|chore|perf|ci|build|revert)"
    r"(\(.+\))?: .{3,}"
)

# Allow merge, fixup, and squash commits to pass through
PASSTHROUGH = re.compile(r"^(Merge |fixup! |squash! )")


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: validate_commit_msg.py <commit-msg-file>")
        return 1

    with open(sys.argv[1], encoding="utf-8-sig") as f:
        first_line = f.readline().strip()

    if not first_line:
        print("[ERROR] Empty commit message.")
        return 1

    if PASSTHROUGH.match(first_line):
        return 0

    if not PATTERN.match(first_line):
        print()
        print("[ERROR] Commit message does not follow Conventional Commits format.")
        print()
        print("  Expected: type(scope): description")
        print()
        print("  Types: feat, fix, refactor, docs, style, test, chore, perf, ci, build, revert")
        print()
        print("  Examples:")
        print("    feat: add booking notification emails")
        print("    fix(payments): handle M-Pesa timeout gracefully")
        print("    refactor(core): extract escrow service")
        print("    docs: update deployment guide")
        print()
        print(f"  Your message was: {first_line.encode('ascii', 'replace').decode()}")
        print()
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
