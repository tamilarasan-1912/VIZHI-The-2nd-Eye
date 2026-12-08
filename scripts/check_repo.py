#!/usr/bin/env python3
"""Repository invariants checked in CI (stdlib only).

1. Required files/directories exist.
2. No dependency manifests reference denylisted (AGPL / copyleft) packages.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED = [
    "AGENTS.md",
    "PROGRESS.md",
    "docs/ARCHITECTURE.md",
    "docs/ENVIRONMENT_LIMITATIONS.md",
    "mobile/pubspec.yaml",
    "mobile/lib/main.dart",
    "backend/pyproject.toml",
    "backend/app/__init__.py",
    "ai_training",
    "infra",
]

# Packages that would impose AGPL/GPL obligations on the closed-source app.
DENYLIST = {
    "ultralytics",
    "yolov5",
    "yolov8",
    "pymupdf",
    "fitz",
    "ghostscript",
    "itext",
}

MANIFESTS = ["mobile/pubspec.yaml", "backend/pyproject.toml", "ai_training/pyproject.toml"]


def main() -> int:
    errors: list[str] = []
    for rel in REQUIRED:
        if not (ROOT / rel).exists():
            errors.append(f"missing required path: {rel}")

    for rel in MANIFESTS:
        path = ROOT / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8").lower()
        for pkg in DENYLIST:
            if re.search(rf"(^|[\s\"'\[]){re.escape(pkg)}([\s\"'<>=~:^\]]|$)", text, re.M):
                errors.append(f"{rel}: denylisted dependency '{pkg}'")

    for err in errors:
        print(f"ERROR: {err}")
    if errors:
        return 1
    print(f"check_repo: OK ({len(REQUIRED)} required paths, {len(MANIFESTS)} manifests scanned)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
