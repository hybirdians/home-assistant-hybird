"""Tests for the generated Hybird dashboard."""

from __future__ import annotations

from unittest.mock import AsyncMock

from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.core import HomeAssistant
from homeassistant.helpers.template import Template
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.hybird._generated.models.breaker_list import BreakerList
from custom_components.hybird._generated.models.breaker_set_list import BreakerSetList

from .conftest import (
    load_fixture,
    mock_entry,
    panel_subentry,
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.fixture
async def lovelace(hass: HomeAssistant) -> None:
    """Set up Lovelace before the integration."""
    assert await async_setup_component(hass, "lovelace", {})


def _cards(view: dict) -> list[dict]:
    return [card for section in view["sections"] for card in section["cards"]]


@pytest.mark.usefixtures("lovelace")
async def test_dashboard_is_generated_per_panel(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    setup_integration: MockConfigEntry,
) -> None:
    """Each selected panel gets a view with its meters below its breakers."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "lovelace/config", "url_path": "hybird"})
    config = (await client.receive_json())["result"]

    assert [(view["title"], view["path"]) for view in config["views"]] == [
        ("Greenfield Workshop › Workshop", "panel-50"),
        ("Greenfield Workshop - Office", "panel-60"),
    ]
    workshop = config["views"][0]
    assert [s["cards"][0]["heading"] for s in workshop["sections"]] == [
        "Greenfield Workshop › Workshop",
        "Breaker load",
        "Breaker consumption",
        "Meter consumption",
        "Power now",
        "Events",
    ]
    cards = _cards(workshop)
    daily = next(c for c in cards if c.get("title") == "Breakers, daily")
    assert daily["entities"] == [
        {"entity": "sensor.cnc_machine_energy", "name": "CNC Machine"},
        {"entity": "sensor.workshop_lights_energy", "name": "Workshop Lights"},
    ]
    assert {
        "type": "tile",
        "entity": "sensor.workshop_total_breaker_power",
        "name": "Total breaker power",
        "grid_options": {"columns": 6},
    } in cards
    meters = next(c for c in cards if c.get("title") == "Meters, daily")
    assert [item["entity"] for item in meters["entities"]] == [
        "sensor.main_distribution_meter_energy",
        "sensor.outside_energy",
    ]

    await client.send_json_auto_id(
        {"type": "lovelace/config/save", "url_path": "hybird", "config": {}}
    )
    assert not (await client.receive_json())["success"]


@pytest.mark.usefixtures("lovelace")
async def test_virtual_meter_across_panels_gets_meters_view(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """A virtual meter spanning two panels is shown on a separate Meters view."""
    raw = load_fixture("breaker_sets.json")
    raw["data"][0]["relationships"]["breakers"]["data"].append(
        {"id": "201", "type": "breaker"}
    )
    mock_hybird_api.async_get_breaker_sets.return_value = BreakerSetList.from_dict(raw)
    await set_up(
        hass,
        mock_entry(
            panel_subentry(50, "Workshop"),
            panel_subentry(60, "Greenfield Workshop - Office"),
        ),
    )

    config = await hass.data[LOVELACE_DATA].dashboards["hybird"].async_load(False)
    assert [view["title"] for view in config["views"]][-1] == "Meters"
    meters = next(
        c for c in _cards(config["views"][-1]) if c.get("title") == "Meters, daily"
    )
    assert meters["entities"] == [
        {"entity": "sensor.outside_energy", "name": "Outside"}
    ]


@pytest.mark.usefixtures("lovelace")
async def test_dashboard_follows_topology_and_unload(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """The dashboard regenerates when breakers change and goes away on unload."""
    updates = []
    hass.bus.async_listen("lovelace_updated", updates.append)
    raw = load_fixture("breakers.json")
    raw["data"] = [b for b in raw["data"] if b["id"] != "102"]
    mock_hybird_api.async_get_breakers.return_value = BreakerList.from_dict(raw)

    await setup_integration.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert [e.data["url_path"] for e in updates] == ["hybird"]
    dashboard = hass.data[LOVELACE_DATA].dashboards["hybird"]
    daily = next(
        c
        for c in _cards((await dashboard.async_load(False))["views"][0])
        if c.get("title") == "Breakers, daily"
    )
    assert [item["entity"] for item in daily["entities"]] == [
        "sensor.workshop_lights_energy"
    ]

    await hass.config_entries.async_unload(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert "hybird" not in hass.data[LOVELACE_DATA].dashboards


@pytest.mark.usefixtures("lovelace")
async def test_recent_events_are_listed(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """Each panel's recent Hybird events are shown, including ones from before setup."""
    state = hass.states.get("sensor.workshop_recent_events")
    assert state.state == "2026-03-19T10:25:00+00:00"
    assert state.attributes["events"][:2] == [
        {
            "time": "2026-03-19T10:25:00.112233+00:00",
            "event": "Breaker flipped on",
            "device": "Workshop Lights",
            "message": None,
            "reason": None,
        },
        {
            "time": "2026-03-19T10:20:00.223344+00:00",
            "event": "Breaker flipped off",
            "device": "CNC Machine",
            "message": None,
            "reason": "Tripped on overcurrent",
        },
    ]

    dashboard = hass.data[LOVELACE_DATA].dashboards["hybird"]
    view = (await dashboard.async_load(False))["views"][0]
    markdown = next(c for c in _cards(view) if c["type"] == "markdown")
    rendered = Template(markdown["content"], hass).async_render()
    assert "Breaker flipped on · Workshop Lights" in rendered


@pytest.mark.usefixtures("lovelace")
async def test_dashboard_is_shared_between_entries(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """Every loaded entry's panels are shown, and the last unload removes it."""
    entries = []
    for host in ("a.hybird.energy", "b.hybird.energy"):
        entries.append(await set_up(hass, mock_entry(host=host)))

    dashboard = hass.data[LOVELACE_DATA].dashboards["hybird"]
    config = await dashboard.async_load(False)
    assert [view["path"] for view in config["views"]] == ["panel-50", "panel-50-2"]

    await hass.config_entries.async_unload(entries[0].entry_id)
    await hass.async_block_till_done()
    config = await hass.data[LOVELACE_DATA].dashboards["hybird"].async_load(False)
    assert [view["path"] for view in config["views"]] == ["panel-50"]

    await hass.config_entries.async_unload(entries[1].entry_id)
    await hass.async_block_till_done()
    assert "hybird" not in hass.data[LOVELACE_DATA].dashboards
