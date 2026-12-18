"""Tests for the Hybird Energy config flow."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import httpx
import pytest
import respx

from custom_components.hybird.const import DOMAIN

from .conftest import load_fixture, mock_entry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

PRINCIPAL_URL = r"https://[^/]+/api/v1/principal\.json"
SITES_URL = r"https://[^/]+/api/v1/sites\.json"
PANELS_URL = r"https://[^/]+/api/v1/panels\.json"
NO_PANELS = {"data": [], "links": {"first": "", "prev": None, "next": None}}


def _mock_principal(status: int = 200, panels: dict | None = None) -> None:
    """Stub credential validation and the topology read after it."""
    respx.get(url__regex=PRINCIPAL_URL).mock(
        return_value=httpx.Response(status, json={})
    )
    respx.get(url__regex=SITES_URL).mock(
        return_value=httpx.Response(200, json=load_fixture("sites.json"))
    )
    respx.get(url__regex=PANELS_URL).mock(
        return_value=httpx.Response(200, json=panels or NO_PANELS)
    )


@respx.mock
async def test_user_flow_selects_panels(
    hass: HomeAssistant,
    mock_setup_entry: AsyncMock,
) -> None:
    """Deployed panels are offered, preselected, and become subentries."""
    _mock_principal(200, panels=load_fixture("panels.json"))

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "api.hybird.energy", "api_token": "test-token-123"},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "panels"
    selector = result["data_schema"].schema["panels"].config
    assert [(o["value"], o["label"]) for o in selector["options"]] == [
        ("60", "Greenfield Workshop - Office"),
        ("50", "Greenfield Workshop › Workshop"),
    ]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"panels": []}
    )
    assert result["errors"] == {"base": "no_panels_selected"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"panels": ["50"]}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.minor_version == 2
    assert [
        (s.subentry_type, s.title, s.unique_id, dict(s.data))
        for s in entry.subentries.values()
    ] == [("panel", "Greenfield Workshop › Workshop", "50", {"panel_id": 50})]


@respx.mock
async def test_user_flow_invalid_auth(hass: HomeAssistant) -> None:
    """Test config flow with invalid auth shows error."""
    _mock_principal(401)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "api.hybird.energy", "api_token": "bad-token"},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


@respx.mock
async def test_user_flow_cannot_connect(hass: HomeAssistant) -> None:
    """An address that cannot be reached, or not even read, is said to be so."""
    respx.get(url__regex=PRINCIPAL_URL).mock(side_effect=httpx.ConnectError("timeout"))

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    for host in ("bad-host.example.com", "bad-host.example.com:port"):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": host, "api_token": "test-token"}
        )

        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "cannot_connect"}


@respx.mock
async def test_user_flow_creates_entry_for_normalized_host(
    hass: HomeAssistant,
    mock_setup_entry: AsyncMock,
) -> None:
    """The user step asks for host and token, and stores the host normalized."""
    _mock_principal(200)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "HTTPS://API.HYBIRD.ENERGY/", "api_token": "test-token-123"},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "api.hybird.energy"
    assert result["data"] == {
        "host": "api.hybird.energy",
        "api_token": "test-token-123",
    }
    entries = hass.config_entries.async_entries(DOMAIN)
    assert [entry.unique_id for entry in entries] == ["api.hybird.energy"]


@respx.mock
async def test_user_flow_duplicate_host_variant(
    hass: HomeAssistant,
    mock_setup_entry: AsyncMock,
) -> None:
    """Test duplicate detection also works for normalized host variants."""
    _mock_principal(200)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "https://API.HYBIRD.ENERGY/", "api_token": "test-token-123"},
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "api.hybird.energy", "api_token": "another-token"},
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@respx.mock
async def test_reauth_flow_updates_token(hass: HomeAssistant) -> None:
    """Test reauth flow updates the stored API token."""
    entry = mock_entry()
    entry.add_to_hass(hass)
    _mock_principal(200)

    with patch("custom_components.hybird.async_setup_entry", return_value=True):
        result = await entry.start_reauth_flow(hass)
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "reauth_confirm"

        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"api_token": "new-token"},
        )

    assert result2["type"] is FlowResultType.ABORT
    assert result2["reason"] == "reauth_successful"
    assert (
        hass.config_entries.async_get_entry(entry.entry_id).data["api_token"]
        == "new-token"
    )


@respx.mock
async def test_reconfigure_replaces_token(hass: HomeAssistant) -> None:
    """The token can be replaced while the old one still works."""
    entry = mock_entry()
    entry.add_to_hass(hass)
    _mock_principal(200)

    reloaded_with = []
    with patch.object(
        hass.config_entries,
        "async_schedule_reload",
        lambda _: reloaded_with.append(entry.data["api_token"]),
    ):
        result = await entry.start_reconfigure_flow(hass)
        assert result["step_id"] == "reconfigure"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"api_token": "new-token"}
        )

    assert result["reason"] == "reconfigure_successful"
    assert dict(entry.data) == {"host": "api.hybird.energy", "api_token": "new-token"}
    assert reloaded_with == ["new-token"]


@respx.mock
async def test_user_flow_reads_every_panel_page(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    """Panels on later pages are offered too."""
    raw = load_fixture("panels.json")
    first = {
        **raw,
        "data": raw["data"][:1],
        "links": {
            "first": "",
            "prev": None,
            "next": "/api/v1/panels.json?page[number]=2",
        },
    }
    second = {
        **raw,
        "data": raw["data"][1:],
        "links": {"first": "", "prev": None, "next": None},
    }
    _mock_principal(200)
    respx.get(url__regex=PANELS_URL).mock(
        side_effect=lambda request: httpx.Response(
            200, json=first if request.url.params.get("page[number]") == "1" else second
        )
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "api.hybird.energy", "api_token": "test-token-123"},
    )

    options = result["data_schema"].schema["panels"].config["options"]
    assert {o["value"] for o in options} == {"50", "60"}
