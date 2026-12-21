#!/usr/bin/env python3
"""
Repository secret scanner for Ujuzi.Space.

The scanner checks tracked source/config/documentation files and exits with a
non-zero status when probable credentials are found. It intentionally avoids
generated/vendor trees so pre-commit stays fast enough to be useful.
"""

from __future__ import annotations

import math
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCANNED_EXTENSIONS = {
    ".bat",
    ".cfg",
    ".conf",
    ".dockerignore",
    ".env",
    ".example",
    ".ini",
    ".json",
    ".md",
    ".ps1",
    ".py",
    ".sh",
    ".toml",
    ".txt",
    ".yaml",
    ".yml",
}

SCANNED_FILENAMES = {
    ".env",
    ".env.docker",
    ".env.local",
    ".env.production",
    ".env.vps.example",
    ".pre-commit-config.yaml",
    "Dockerfile",
    "Procfile",
}

EXCLUDED_PARTS = {
    ".agent",
    ".agents",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    "__pycache__",
    "legacy_tests_archive",
    "media",
    "node_modules",
    "staticfiles",
    "venv",
    ".venv",
}

PLACEHOLDER_MARKERS = (
    "change_me",
    "changeme",
    "dummy",
    "example",
    "placeholder",
    "replace-with",
    "replace_with",
    "not-for-production",
    "test-secret",
    "test-passkey",
    "use-",
    "your-",
    "your_",
)

SAFE_VALUE_MARKERS = (
    "${",
    "$(",
    "<",
    ">",
    "[",
    "]",
    "...",
    "form.",
    "forms.",
    "getenv",
    "os.environ",
    "os.getenv",
    "request.",
    "secrets.",
    "self.",
)

SAFE_URL_MARKERS = (
    "${",
    "...",
    "db_name",
    "dbname",
    "example",
    "host",
    "password",
    "pass@",
    "sqlite:///",
    "user:pass@",
    "user:password@",
    "user:",
)

SENSITIVE_KEY_RE = re.compile(
    r"(?ix)"
    r"\b("
    r"secret_key|django_secret_key|database_url|gemini_api_key|groq_api_key|"
    r"api_key|access_token|auth_token|consumer_secret|client_secret|"
    r"mpesa_passkey|mpesa_consumer_secret|email_host_password|"
    r"postgres_password|password|passkey|private_key"
    r")\b"
    r"\s*(?:=|:(?!-))\s*"
    r"(?P<quote>['\"]?)"
    r"(?P<value>[^\n#'\"]+)"
    r"(?P=quote)"
)

PROVIDER_PATTERNS = [
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{25,}\b")),
    ("Private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("PostgreSQL URL", re.compile(r"postgres(?:ql)?://[^:\s]+:[^@\s]+@[^/\s]+/[^\s'\"]+")),
    ("Django insecure key", re.compile(r"django-insecure-[0-9A-Za-z%:_+\-=!@#$^&*()]{20,}")),
    ("Long hex secret", re.compile(r"\b[a-fA-F0-9]{48,}\b")),
]


@dataclass(frozen=True)
class Finding:
    path: Path
    line_number: int
    reason: str
    snippet: str


def is_env_file_name(name: str) -> bool:
    return name == ".env" or name.startswith(".env.")


def is_excluded_path(path: Path) -> bool:
    return any(part in EXCLUDED_PARTS for part in path.parts)


def is_scanned_path(path: Path) -> bool:
    name = path.name
    suffix = path.suffix.lower()
    return (
        is_env_file_name(name)
        or name in SCANNED_FILENAMES
        or name in SCANNED_EXTENSIONS
        or suffix in SCANNED_EXTENSIONS
    )


def is_placeholder(value: str) -> bool:
    normalized = value.strip().strip("'\"").lower()
    if not normalized:
        return True
    if normalized.startswith("$"):
        return True
    if any(marker in normalized for marker in SAFE_VALUE_MARKERS):
        return True
    if "(" in normalized and normalized.endswith(")"):
        return True
    if normalized in {"***", "sqlite:///db.sqlite3"}:
        return True
    if "user:password@" in normalized:
        return True
    if any(marker in normalized for marker in PLACEHOLDER_MARKERS):
        return True
    if normalized in {"true", "false", "none", "null", "sandbox", "production"}:
        return True
    return normalized.startswith("${") and normalized.endswith("}")


def is_safe_example_url(value: str) -> bool:
    normalized = value.lower()
    return any(marker in normalized for marker in SAFE_URL_MARKERS)


def entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = {char: value.count(char) for char in set(value)}
    length = len(value)
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def candidate_files() -> list[Path]:
    try:
        result = subprocess.run(
            ["git", "ls-files"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        paths = [ROOT / line.strip() for line in result.stdout.splitlines() if line.strip()]
    except Exception:
        paths = [path for path in ROOT.rglob("*") if path.is_file()]

    selected = []
    for path in paths:
        rel = path.relative_to(ROOT)
        if is_excluded_path(rel):
            continue
        if is_scanned_path(rel):
            selected.append(path)
    return selected


def redact(value: str) -> str:
    value = value.strip().strip("|").strip()
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


def scan_text(path: Path, text: str) -> list[Finding]:
    findings: list[Finding] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if "allow-secret" in line:
            continue
        if not line.strip() or line.lstrip().startswith("#"):
            continue

        key_match = None if "==" in line or "!=" in line else SENSITIVE_KEY_RE.search(line)
        if key_match:
            value = key_match.group("value").strip()
            if not is_placeholder(value) and not is_safe_example_url(value):
                high_entropy = len(value) >= 20 and entropy(value) >= 3.0
                url_with_password = "://" in value and "@" in value and ":" in value.split("@", 1)[0]
                if high_entropy or url_with_password or key_match.group(1).lower() in {"database_url", "secret_key"}:
                    findings.append(
                        Finding(
                            path=path,
                            line_number=line_number,
                            reason=f"Sensitive assignment to {key_match.group(1)}",
                            snippet=redact(value),
                        )
                    )

        for reason, pattern in PROVIDER_PATTERNS:
            for provider_match in pattern.finditer(line):
                value = provider_match.group(0)
                if reason == "PostgreSQL URL" and is_safe_example_url(value):
                    continue
                if reason == "Long hex secret":
                    context = line.lower()
                    if not any(word in context for word in ("key", "passkey", "password", "secret", "token")):
                        continue
                if not is_placeholder(value):
                    findings.append(
                        Finding(
                            path=path,
                            line_number=line_number,
                            reason=reason,
                            snippet=redact(value),
                        )
                    )
    return findings


def main() -> int:
    findings: list[Finding] = []
    for path in candidate_files():
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
        except Exception:
            continue
        findings.extend(scan_text(path, text))

    if findings:
        print("Potential secrets found:")
        for finding in findings:
            rel = finding.path.relative_to(ROOT)
            print(f"{rel}:{finding.line_number}: {finding.reason}: {finding.snippet}")
        print(
            "\nAction: replace committed values with placeholders, rotate any real "
            "credentials, and purge leaked values from git history if they were pushed."
        )
        return 1

    print("No probable secrets found in tracked source/config files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
