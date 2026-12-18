"""Tests for the tool that reduces the customer API to what the integration reads."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import re
from typing import Any

import pytest
import yaml

from tools import api_contract

CONTRACT = yaml.safe_load(api_contract.OUTPUT.read_text())


def _walk(node: Any):
    """Yield every mapping in a document."""
    if isinstance(node, dict):
        yield node
        for child in node.values():
            yield from _walk(child)
    elif isinstance(node, list):
        for child in node:
            yield from _walk(child)


@pytest.fixture
def source() -> dict[str, Any]:
    """Return a document that offers everything, with texts that must not survive."""
    document = deepcopy(CONTRACT)
    document["info"] = {"title": "T", "version": "9.9.9", "description": "SECRET"}
    document["servers"] = [{"url": "https://SECRET.example"}]
    for node in list(_walk(document["components"]["schemas"])):
        if isinstance(node.get("type"), str) and "$ref" not in node:
            node["description"] = node["example"] = node["x-go-type"] = "SECRET"
    document["components"]["schemas"]["Site"]["properties"]["SECRET"] = {
        "type": "string"
    }
    document["paths"]["/SECRET.json"] = {
        "get": {"operationId": "secret", "x-special": True, "responses": {}}
    }
    return document


def test_only_the_listed_parts_survive(source: dict[str, Any]) -> None:
    """Whatever is added around the fields that are read leaves no trace."""
    contract = api_contract.Projector(source).contract()

    assert contract == CONTRACT
    assert "SECRET" not in yaml.safe_dump(contract)


def test_composed_schemas_are_projected(source: dict[str, Any]) -> None:
    """Fields split over a reference and `allOf` keep which of them are required."""
    schemas = source["components"]["schemas"]
    attributes = schemas["BreakerMeasurement"]["properties"]["attributes"]
    moved = list(attributes["properties"])[::2]
    schemas["Readings"] = {
        "type": "object",
        "properties": {name: attributes["properties"].pop(name) for name in moved},
        "required": [name for name in attributes["required"] if name in moved],
    }
    attributes["required"] = [
        name for name in attributes["required"] if name not in moved
    ]
    schemas["BreakerMeasurement"]["properties"]["attributes"] = {
        "allOf": [{"$ref": "#/components/schemas/Readings"}, attributes]
    }

    assert api_contract.Projector(source).contract() == CONTRACT


def test_marked_operation_is_refused(source: dict[str, Any]) -> None:
    """An operation that is marked as special cannot enter the client."""
    source["paths"]["/alarms.json"]["get"]["x-special"] = True

    with pytest.raises(api_contract.ContractError, match=re.escape("/alarms.json")):
        api_contract.Projector(source).contract()


def test_removed_field_is_reported(source: dict[str, Any]) -> None:
    """A field the integration reads cannot disappear unnoticed."""
    attributes = source["components"]["schemas"]["Breaker"]["properties"]["attributes"]
    del attributes["properties"]["name"]

    with pytest.raises(api_contract.ContractError, match="name"):
        api_contract.Projector(source).contract()


def test_removed_operation_is_reported(source: dict[str, Any]) -> None:
    """A path the integration calls cannot disappear unnoticed."""
    del source["paths"]["/sites.json"]

    with pytest.raises(api_contract.ContractError, match=re.escape("/sites.json")):
        api_contract.Projector(source).contract()


def test_contract_fields_are_all_read() -> None:
    """The client asks for nothing it does not use."""
    package = Path(api_contract.OUTPUT).parent.parent / "custom_components/hybird"
    code = "\n".join(path.read_text() for path in package.glob("*.py"))
    fields = {
        name
        for node in _walk(CONTRACT["components"]["schemas"])
        for name in node.get("properties", {})
    }

    unread = {
        name
        for name in fields - {"links", "next"}
        if not re.search(rf"\.{name}_?\b", code)
    }
    assert unread == set()
