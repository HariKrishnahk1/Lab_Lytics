#!/usr/bin/env python3
"""Pre-commit guard preventing commits of files in uploads/ or PDF/image files
outside tests/fixtures/synthetic/.
"""
from pathlib import Path
import sys

BLOCKED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}
ALLOWED_PREFIX = Path("tests/fixtures/synthetic")


def is_blocked(file_path: str) -> str | None:
    normalized = Path(file_path.replace("\\", "/"))
    parts = [p.lower() for p in normalized.parts]

    if "uploads" in parts:
        return f"Blocked file inside uploads/ directory: {file_path}"

    if normalized.suffix.lower() in BLOCKED_EXTENSIONS:
        try:
            normalized.relative_to(ALLOWED_PREFIX)
        except ValueError:
            return (
                f"Blocked media/PDF file outside {ALLOWED_PREFIX.as_posix()}/: {file_path}"
            )
    return None


def main(argv: list[str]) -> int:
    violations = [msg for path in argv[1:] if (msg := is_blocked(path))]
    if violations:
        print("ERROR: Real upload / non-synthetic report guard triggered:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        print(
            "Only synthetic fixture files under tests/fixtures/synthetic/ may be committed.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
