"""Tests for breaker totals, virtual meters, panel health and event entities."""

from __future__ import annotations

from copy import deepcopy
from unittest.mock import AsyncMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.hybird._generated.models.breaker_list import BreakerList
from custom_components.hybird._generated.models.breaker_set_list import BreakerSetList
from custom_components.hybird._generated.models.event_list import EventList
from custom_components.hybird._generated.models.panel_list import PanelList
from custom_components.hybird.api import HybirdApiError
from custom_components.hybird.const import DOMAIN

from .conftest import (
    load_fixture,
    mock_entry,
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_panel_totals_sum_breakers_only(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """Panel totals add up the panel's breakers and leave its meter out."""
    power = hass.states.get("sensor.workshop_total_breaker_power")
    energy = hass.states.get("sensor.workshop_total_breaker_energy")

    assert float(power.state) == pytest.approx(364 + 2150)
    assert float(energy.state) == pytest.approx(1234.567 + 8765.432)
    assert energy.attributes["state_class"] == "total_increasing"
    assert energy.attributes["unit_of_measurement"] == "kWh"


async def test_total_is_unknown_while_a_breaker_is_not_reporting(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """A partial sum is never reported, so the energy counter cannot dip."""
    raw = load_fixture("breakers.json")
    raw["included"] = [
        item for item in raw["included"] if item["attributes"]["device_id"] != 102
    ]
    mock_hybird_api.async_get_breakers.return_value = BreakerList.from_dict(raw)

    await setup_integration.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get("sensor.workshop_total_breaker_energy").state == "unknown"


async def test_total_is_of_the_breakers_hybird_lists(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """A breaker that leaves the list leaves the total, until it is listed again."""
    raw = load_fixture("breakers.json")
    for listed, expected in (
        ([b for b in raw["data"] if b["id"] != "102"], 1234.567),
        (raw["data"], 1234.567 + 8765.432),
    ):
        mock_hybird_api.async_get_breakers.return_value = BreakerList.from_dict(
            raw | {"data": listed}
        )
        await setup_integration.runtime_data.realtime.async_refresh()
        await hass.async_block_till_done()

        energy = hass.states.get("sensor.workshop_total_breaker_energy")
        assert float(energy.state) == pytest.approx(expected)


async def test_virtual_meter_sums_member_breakers(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """Breaker sets flagged as virtual meters become their own power and energy."""
    assert float(hass.states.get("sensor.outside_power").state) == pytest.approx(
        364 + 2150
    )
    assert float(hass.states.get("sensor.outside_energy").state) == pytest.approx(
        1234.567 + 8765.432
    )
    assert hass.states.get("sensor.sockets_power") is None


async def test_panel_health(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """The panel's latest health report is exposed as status and score."""
    assert hass.states.get("sensor.workshop_health").state == "healthy"
    assert hass.states.get("sensor.workshop_health_score").state == "1000"


async def test_event_entities(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """New Hybird events trigger the event entity of their breaker or panel."""
    raw = load_fixture("events.json")
    template = raw["data"][0]
    for event_id, event_type, subject, extra in (
        ("6001", "breaker_flipped_off", {"type": "device", "id": "101"}, {}),
        ("6002", "alarm_triggered", {"type": "alarm", "id": "22"}, {"panel_id": 50}),
    ):
        event = deepcopy(template)
        event["id"] = event_id
        event["attributes"] = {
            "event_type": event_type,
            "created_at": "2026-03-19T11:00:00Z",
            "panel_id": None,
            "message": f"{event_type} message",
            **extra,
        }
        event["relationships"]["subject"]["data"] = subject
        raw["data"].append(event)
    mock_hybird_api.async_get_events.return_value = EventList.from_dict(raw)

    await setup_integration.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    breaker = hass.states.get("event.workshop_lights_events")
    assert breaker.attributes["event_type"] == "breaker_flipped_off"
    assert breaker.attributes["message"] == "breaker_flipped_off message"
    panel = hass.states.get("event.workshop_events")
    assert panel.attributes["event_type"] == "alarm_triggered"
    assert hass.states.get("event.cnc_machine_events").state == "unknown"


async def test_breaker_set_failure_does_not_block_setup(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """Without breaker sets setup goes on, and keeps the virtual meters it knows."""
    mock_hybird_api.async_get_breaker_sets.side_effect = HybirdApiError("boom")
    entry = mock_entry()
    entry.add_to_hass(hass)
    known = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "breaker_set_900")},
        name="Outside",
    )
    await set_up(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.workshop_lights_power") is not None
    assert hass.states.get("sensor.outside_energy") is None
    assert dr.async_get(hass).async_get(known.id) is not None
    assert mock_hybird_api.async_get_breaker_sets.call_count == 1


async def test_topology_refresh_failure_keeps_consumption(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """A failed panel refresh keeps panel health and consumption sensors available."""
    mock_hybird_api.async_get_panels.side_effect = HybirdApiError("boom")

    await setup_integration.runtime_data.consumption.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get("sensor.workshop_health").state == "healthy"
    assert (
        hass.states.get("sensor.workshop_lights_interval_energy").state != "unavailable"
    )


async def test_panel_totals_exist_before_breakers_report(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """Totals are created with the panel, even before any breaker is listed."""
    raw = load_fixture("breakers.json")
    raw["data"], raw["included"] = [], []
    mock_hybird_api.async_get_breakers.return_value = BreakerList.from_dict(raw)
    entry = mock_entry()
    await set_up(hass, entry)

    assert hass.states.get("sensor.workshop_total_breaker_energy").state == "unknown"


async def test_event_in_discovery_poll_reaches_new_entity(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """A breaker's first event arriving with the breaker itself is not lost."""
    raw_breakers = load_fixture("breakers.json")
    without = deepcopy(raw_breakers)
    without["data"] = [b for b in without["data"] if b["id"] != "101"]
    mock_hybird_api.async_get_breakers.return_value = BreakerList.from_dict(without)
    entry = mock_entry()
    await set_up(hass, entry)
    assert hass.states.get("event.workshop_lights_events") is None

    raw_events = load_fixture("events.json")
    event = deepcopy(raw_events["data"][0])
    event["id"] = "7001"
    event["attributes"] = {
        "event_type": "breaker_flipped_off",
        "created_at": "2026-03-19T11:00:00Z",
        "panel_id": 50,
    }
    event["relationships"]["subject"]["data"] = {"type": "device", "id": "101"}
    raw_events["data"].append(event)
    mock_hybird_api.async_get_events.return_value = EventList.from_dict(raw_events)
    mock_hybird_api.async_get_breakers.return_value = BreakerList.from_dict(
        raw_breakers
    )

    await entry.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get("event.workshop_lights_events")
    assert state.attributes["event_type"] == "breaker_flipped_off"


async def test_virtual_meter_on_unselected_panel_is_left_out(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """A virtual meter with a breaker on an unselected panel gets no entities."""
    raw = load_fixture("breaker_sets.json")
    raw["data"][0]["relationships"]["breakers"]["data"].append(
        {"id": "201", "type": "breaker"}
    )
    mock_hybird_api.async_get_breaker_sets.return_value = BreakerSetList.from_dict(raw)
    entry = mock_entry()
    entry.add_to_hass(hass)
    stale = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "breaker_set_900")},
        name="Outside",
    )

    await set_up(hass, entry)

    assert hass.states.get("sensor.outside_energy") is None
    assert dr.async_get(hass).async_get(stale.id) is None


async def test_breaker_set_failure_still_refreshes_panel_health(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """Fresh panel health is kept when only the breaker set refresh fails."""
    raw = load_fixture("panels.json")
    raw["data"][0]["relationships"]["current_health_report"]["meta"]["status"] = "poor"
    mock_hybird_api.async_get_panels.return_value = PanelList.from_dict(raw)
    mock_hybird_api.async_get_breaker_sets.side_effect = HybirdApiError("boom")

    await setup_integration.runtime_data.consumption.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get("sensor.workshop_health").state == "poor"
    assert hass.states.get("sensor.outside_energy") is not None


async def test_event_failure_keeps_recent_events(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """A failed events fetch keeps the panel's last recent events."""
    before = hass.states.get("sensor.workshop_recent_events").state
    mock_hybird_api.async_get_panel_events.side_effect = HybirdApiError("boom")

    await setup_integration.runtime_data.consumption.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get("sensor.workshop_recent_events").state == before != "unknown"
