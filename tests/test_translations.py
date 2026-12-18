"""Every language offers the same texts."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

import pytest

from custom_components.hybird.const import REASON_TEXTS

TRANSLATIONS = Path(__file__).parent.parent / "custom_components/hybird/translations"
ENGLISH = "en.json"
PLACEHOLDER = re.compile(r"{\w+}")


def _texts(name: str) -> dict[str, list[str]]:
    """Return the placeholders of each text by its path."""

    def walk(node: Any, path: str) -> dict[str, list[str]]:
        if isinstance(node, str):
            return {path: sorted(PLACEHOLDER.findall(node))}
        return {
            key: value
            for name, child in node.items()
            for key, value in walk(child, f"{path}.{name}").items()
        }

    return walk(json.loads((TRANSLATIONS / name).read_text()), "")


@pytest.mark.parametrize(
    "name", sorted({p.name for p in TRANSLATIONS.iterdir()} - {ENGLISH})
)
def test_same_texts_and_placeholders_as_english(name: str) -> None:
    """A missing text or placeholder would show up as a raw key or an error."""
    assert _texts(name) == _texts(ENGLISH)


def test_reasons_read_the_same_in_the_dashboard() -> None:
    """The dashboard's texts are made by the integration, not by translations."""
    english = json.loads((TRANSLATIONS / ENGLISH).read_text())
    attributes = english["entity"]["event"]["events"]["state_attributes"]

    assert attributes["reason"]["state"] == REASON_TEXTS
