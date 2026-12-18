"""Tests for the check that a release is ready."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.release_notes import ROOT, release_notes


def test_the_current_version_is_ready() -> None:
    """The versions in this repository agree, and the changelog covers them."""
    manifest = json.loads((ROOT / "custom_components/hybird/manifest.json").read_text())

    assert release_notes(ROOT, manifest["version"])


@pytest.mark.parametrize("stale", ["manifest", "project", "changelog"])
def test_a_forgotten_file_stops_the_release(tmp_path: Path, stale: str) -> None:
    """Each place that names the version is checked."""
    version = dict.fromkeys(("manifest", "project", "changelog"), "1.2.0")
    version[stale] = "1.1.0"
    integration = tmp_path / "custom_components/hybird"
    integration.mkdir(parents=True)
    (integration / "manifest.json").write_text(
        json.dumps({"version": version["manifest"]})
    )
    (tmp_path / "pyproject.toml").write_text(
        f'[project]\nversion = "{version["project"]}"\n'
    )
    (tmp_path / "CHANGELOG.md").write_text(
        f"# Changelog\n\n## {version['changelog']}\n\n- Something\n"
    )

    with pytest.raises(ValueError, match=r"1\.2\.0"):
        release_notes(tmp_path, "1.2.0")
