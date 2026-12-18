"""Print a version's notes from CHANGELOG.md, if every file agrees on the version.

Usage:
    python tools/release_notes.py VERSION
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import tomllib

ROOT = Path(__file__).resolve().parent.parent


def release_notes(root: Path, version: str) -> str:
    """Return the notes, or raise ValueError for a version that is not ready."""
    manifest = json.loads((root / "custom_components/hybird/manifest.json").read_text())
    project = tomllib.loads((root / "pyproject.toml").read_text())["project"]
    for name, found in (
        ("manifest.json", manifest["version"]),
        ("pyproject.toml", project["version"]),
    ):
        if found != version:
            raise ValueError(f"{name} says {found}, not {version}")
    changelog = (root / "CHANGELOG.md").read_text()
    section = re.search(
        rf"^## {re.escape(version)}\b.*?\n(.+?)(?=^## |\Z)", changelog, re.M | re.S
    )
    if section is None:
        raise ValueError(f"CHANGELOG.md has no notes for {version}")
    return section[1].strip()


if __name__ == "__main__":
    try:
        print(release_notes(ROOT, sys.argv[1]))
    except ValueError as err:
        sys.exit(str(err))
