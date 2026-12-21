#!/usr/bin/env python3
"""
Scan reachable git history for probable secrets without printing raw values.

This is intentionally separate from ``scan_secrets.py`` because history scans are
slower and are best run during credential-response work, release hardening, or
before publishing a repository that may have had local/mock data committed.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from scan_secrets import ROOT, Finding, is_excluded_path, is_scanned_path, scan_text

CHUNK_SIZE = 25
HISTORY_GREP_RE = (
    r"AIza[0-9A-Za-z_-]{25,}|"
    r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----|"
    r"postgres(ql)?://|"
    r"django-insecure-|"
    r"[A-Za-z0-9_]*(SECRET|Secret|secret|TOKEN|Token|token|KEY|Key|key|PASSKEY|Passkey|passkey|PASSWORD|Password|password)"
    r"[A-Za-z0-9_]*\s*(=|:)"
)


@dataclass(frozen=True)
class HistoryFinding:
    commit_sha: str
    finding: Finding


def git(args: list[str], *, input_text: str | None = None) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        input=input_text,
        check=True,
        capture_output=True,
        text=True,
        errors="replace",
    )
    return result.stdout


def commit_chunks() -> list[list[str]]:
    commits = [line.strip() for line in git(["rev-list", "--all"]).splitlines() if line.strip()]
    return [commits[index : index + CHUNK_SIZE] for index in range(0, len(commits), CHUNK_SIZE)]


def scan_history() -> list[HistoryFinding]:
    history_findings: list[HistoryFinding] = []
    seen: set[tuple[str, str, int, str]] = set()

    for chunk in commit_chunks():
        result = subprocess.run(
            ["git", "grep", "-I", "-n", "-E", HISTORY_GREP_RE, *chunk],
            cwd=ROOT,
            capture_output=True,
            text=True,
            errors="replace",
        )
        if result.returncode not in {0, 1}:
            raise subprocess.CalledProcessError(result.returncode, result.args, stderr=result.stderr)

        for raw_line in result.stdout.splitlines():
            commit_sha, separator, rest = raw_line.partition(":")
            if not separator:
                continue
            try:
                path_text, line_number_text, text = rest.split(":", 2)
            except ValueError:
                continue
            if not line_number_text.isdigit():
                continue

            line_number = int(line_number_text)
            path = Path(path_text)
            if is_excluded_path(path) or not is_scanned_path(path):
                continue

            findings = scan_text(Path(path_text), text)
            for finding in findings:
                normalized_finding = Finding(
                    path=finding.path,
                    line_number=line_number,
                    reason=finding.reason,
                    snippet=finding.snippet,
                )
                identity = (
                    str(normalized_finding.path),
                    normalized_finding.line_number,
                    normalized_finding.reason,
                    normalized_finding.snippet,
                )
                if identity in seen:
                    continue
                seen.add(identity)
                history_findings.append(HistoryFinding(commit_sha, normalized_finding))

    return history_findings


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scan reachable git history for probable secrets.")
    return parser.parse_args()


def main() -> int:
    parse_args()
    findings = scan_history()

    if findings:
        print("Potential secrets found in reachable git history:")
        for history_finding in findings:
            finding = history_finding.finding
            commit = history_finding.commit_sha[:12]
            print(
                f"{finding.path}:{finding.line_number}: {finding.reason}: {finding.snippet} "
                f"(commit={commit})"
            )
        print(
            "\nAction: rotate any real credentials, then decide whether a coordinated git history "
            "rewrite is required for pushed/shared repositories."
        )
        return 1

    print("No probable secrets found in reachable git history.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
