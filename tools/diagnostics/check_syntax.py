import ast
import sys
from pathlib import Path

EXCLUDED_DIRS = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "env",
    "legacy_tests_archive",
    "media",
    "scratch",
    "staticfiles",
    "venv",
}


def find_project_root() -> Path:
    current = Path(__file__).resolve()
    for parent in [current.parent, *current.parents]:
        if (parent / "manage.py").is_file():
            return parent
    raise RuntimeError("Could not find project root containing manage.py")


BASE_DIR = find_project_root()

def check_file_for_errors(filepath):
    """Check a Python file for syntax and import errors."""
    errors = []

    try:
        with open(filepath, encoding='utf-8') as f:
            content = f.read()

        # Try to parse the file
        try:
            ast.parse(content)
        except SyntaxError as e:
            errors.append(f"Syntax Error at line {e.lineno}: {e.msg}")

    except Exception as e:
        errors.append(f"File read error: {str(e)}")

    return errors

def should_skip(filepath: Path) -> bool:
    relative_parts = filepath.relative_to(BASE_DIR).parts
    return any(part in EXCLUDED_DIRS for part in relative_parts) or "migrations" in relative_parts


def scan_directory(directory, pattern='*.py'):
    """Scan directory for Python files with errors."""
    print(f"Scanning {directory} for Python errors...")
    print("=" * 60)

    files_checked = 0
    files_with_errors = 0
    all_errors = {}

    for filepath in Path(directory).rglob(pattern):
        if should_skip(filepath):
            continue

        files_checked += 1
        errors = check_file_for_errors(filepath)

        if errors:
            files_with_errors += 1
            relative_path = filepath.relative_to(BASE_DIR)
            all_errors[str(relative_path)] = errors

    print(f"\nFiles checked: {files_checked}")
    print(f"Files with errors: {files_with_errors}")

    if all_errors:
        print("\n" + "=" * 60)
        print("ERRORS FOUND")
        print("=" * 60)
        for filepath, errors in all_errors.items():
            print(f"\n[ERROR] {filepath}")
            for error in errors:
                print(f"  - {error}")
    else:
        print("\n[SUCCESS] No syntax errors found!")

    return all_errors

print("PYTHON SYNTAX CHECK")
print("=" * 60)
print()

errors = scan_directory(BASE_DIR)

if not errors:
    print("\n[OK] All Python files are syntactically correct!")
    sys.exit(0)

sys.exit(1)
