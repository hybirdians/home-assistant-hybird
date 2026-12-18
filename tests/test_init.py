"""Tests for panel subentries and device topology."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_USER
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_capture_events

from custom_components.hybird._generated.models.controller_list import ControllerList
from custom_components.hybird._generated.models.event_list import EventList
from custom_components.hybird._generated.models.meter_list import MeterList
from custom_components.hybird._generated.models.panel_list import PanelList
from custom_components.hybird._generated.models.site_list import SiteList
from custom_components.hybird.api import HybirdAuthError
from custom_components.hybird.const import DOMAIN

from .conftest import (
    MOCK_HOST,
    load_fixture,
    mock_entry,
    panel_subentry,
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def _subentry_ids_by_panel(entry: MockConfigEntry) -> dict[int, str]:
    return {s.data["panel_id"]: s.subentry_id for s in entry.subentries.values()}


def _find_device(
    hass: HomeAssistant, entry: MockConfigEntry, identifier: str
) -> dr.DeviceEntry | None:
    return dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, identifier), entry.entry_id
    )


def _device(
    hass: HomeAssistant, entry: MockConfigEntry, identifier: str
) -> dr.DeviceEntry:
    device = _find_device(hass, entry, identifier)
    assert device is not None
    return device


async def test_devices_grouped_by_panel_subentry(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """Each controller and its devices live in the subentry of their panel."""
    subentries = _subentry_ids_by_panel(setup_integration)
    entity_registry = er.async_get(hass)

    controller = _device(hass, setup_integration, "controller_10")
    assert controller.name == "Workshop"
    assert controller.model == "Panel"
    assert controller.configuration_url == f"https://{MOCK_HOST}/panels/50"
    assert controller.serial_number == "a1b2c3d4"
    assert controller.config_subentry_id == subentries[50]

    for identifier in ("breaker_101", "breaker_102", "meter_301", "rcd_401"):
        device = _device(hass, setup_integration, identifier)
        assert device.config_subentry_id == subentries[50]
        assert device.via_device_id == controller.id

    assert (
        _device(hass, setup_integration, "breaker_201").config_subentry_id
        == subentries[60]
    )
    assert (
        _device(hass, setup_integration, "controller_20").name
        == "Greenfield Workshop - Office"
    )

    power = entity_registry.async_get("sensor.workshop_lights_power")
    assert power.config_subentry_id == subentries[50]
    connectivity = entity_registry.async_get("binary_sensor.workshop_connectivity")
    assert connectivity.config_subentry_id == subentries[50]


async def test_unselected_panel_is_not_set_up(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """Devices on a panel without a subentry are skipped entirely."""
    entry = mock_entry()
    await set_up(hass, entry)

    assert _find_device(hass, entry, "controller_20") is None
    assert _find_device(hass, entry, "breaker_201") is None
    assert hass.states.get("sensor.office_hvac_power") is None
    assert hass.states.get("sensor.workshop_lights_power") is not None
    consumption_ids = {
        c.args[0] for c in mock_hybird_api.async_get_controller_consumption.mock_calls
    }
    assert consumption_ids == {10}


async def test_panel_connectivity(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_hybird_api: AsyncMock,
) -> None:
    """A panel is connected while its controller reported recently."""
    freezer.move_to("2026-03-19T10:32:00Z")
    entry = mock_entry()
    await set_up(hass, entry)

    assert hass.states.get("binary_sensor.workshop_connectivity").state == "on"

    freezer.move_to("2026-03-19T10:40:00Z")
    await entry.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get("binary_sensor.workshop_connectivity").state == "off"


async def test_controller_heartbeat_changes_no_state(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_hybird_api: AsyncMock,
) -> None:
    """A controller reporting again, still within the threshold, changes no state."""
    freezer.move_to("2026-03-19T10:32:00Z")
    entry = mock_entry()
    await set_up(hass, entry)
    events = async_capture_events(hass, EVENT_STATE_CHANGED)

    raw = load_fixture("controllers.json")
    for controller in raw["data"]:
        attributes = controller["attributes"]
        last_seen = datetime.fromisoformat(attributes["last_seen_at"])
        attributes["last_seen_at"] = (last_seen + timedelta(seconds=60)).isoformat()
    mock_hybird_api.async_get_controllers.return_value = ControllerList.from_dict(raw)
    freezer.tick(30)
    await entry.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert [event.data["entity_id"] for event in events] == []


async def test_add_panel_subentry_flow(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """A panel left out at setup can be added later, which sets it up."""
    entry = mock_entry()
    await set_up(hass, entry)

    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "panel"), context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    options = result["data_schema"].schema["panel_id"].config["options"]
    assert options == [{"value": "60", "label": "Greenfield Workshop - Office"}]

    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"panel_id": "60"}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert (
        _device(hass, entry, "breaker_201").config_subentry_id
        == (_subentry_ids_by_panel(entry)[60])
    )

    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "panel"), context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "all_panels_configured"


def _event(event_id: str, account_panel: int | None = 50) -> dict:
    event = deepcopy(load_fixture("events.json")["data"][0])
    event["id"] = event_id
    event["attributes"] = {
        "event_type": "breaker_flipped_off",
        "created_at": "2026-03-19T11:00:00Z",
        "panel_id": account_panel,
    }
    event["relationships"]["subject"]["data"] = {"type": "device", "id": "101"}
    return event


def _events(*events: dict, more: bool = False) -> EventList:
    raw = load_fixture("events.json")
    raw["data"] = list(events)
    raw["links"] = {"next": "/api/v1/events.json?page[number]=2" if more else None}
    return EventList.from_dict(raw)


async def test_empty_first_event_poll_is_the_baseline(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """On a quiet account the first real event after setup is relayed."""
    mock_hybird_api.async_get_events.return_value = _events()
    entry = mock_entry()
    await set_up(hass, entry)
    fired = []
    hass.bus.async_listen("hybird_event", fired.append)

    mock_hybird_api.async_get_events.return_value = _events(_event("9001"))
    await entry.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert [e.data["event_type"] for e in fired] == ["breaker_flipped_off"]


async def test_new_events_on_a_later_page_are_relayed(
    hass: HomeAssistant, setup_integration: MockConfigEntry, mock_hybird_api: AsyncMock
) -> None:
    """Events on a later page are relayed, up to the first one seen before."""
    pages = {
        1: _events(_event("9003"), _event("9002"), more=True),
        2: _events(_event("9001"), _event("5001"), more=True),
    }
    mock_hybird_api.async_get_events.side_effect = lambda account_id=None, page=1: (
        pages[page]
    )
    fired = async_capture_events(hass, "hybird_event")

    await setup_integration.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert len(fired) == 3


@pytest.mark.parametrize("request_name", ["async_get_breakers", "async_get_events"])
async def test_refused_token_asks_for_a_new_one(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
    request_name: str,
) -> None:
    """An expired token is handled the same way in every request."""
    getattr(mock_hybird_api, request_name).side_effect = HybirdAuthError("expired")

    await setup_integration.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


def _requested_feeds(api: AsyncMock) -> set[int | None]:
    return {call.kwargs["account_id"] for call in api.async_get_events.mock_calls}


async def test_own_events_are_read_once(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """The own account's events come from the unfiltered feed alone, each once."""
    feeds: dict[int | None, EventList] = {None: _events(), 1: _events()}
    mock_hybird_api.async_get_events.side_effect = lambda account_id=None, page=1: (
        feeds[account_id]
    )
    entry = mock_entry()
    await set_up(hass, entry)
    fired = async_capture_events(hass, "hybird_event")

    feeds[None] = _events(_event("9001"))
    await entry.runtime_data.realtime.async_refresh()
    feeds[1] = feeds[None]
    await entry.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert len(fired) == 1
    assert _requested_feeds(mock_hybird_api) == {None}


async def test_delegated_account_events_are_polled(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """Events of a selected panel on a delegated account come from its own feed."""
    raw_panels = load_fixture("panels.json")
    raw_panels["data"][0]["relationships"]["account"]["data"]["id"] = "99"
    mock_hybird_api.async_get_panels.return_value = PanelList.from_dict(raw_panels)
    feeds: dict[int | None, EventList] = {None: _events(), 99: _events()}
    mock_hybird_api.async_get_events.side_effect = lambda account_id=None, page=1: (
        feeds[account_id]
    )
    entry = mock_entry(panel_subentry(50, "Workshop"), panel_subentry(60, "Office"))
    await set_up(hass, entry)

    feeds[99] = _events(_event("9002"))
    await entry.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get("event.workshop_lights_events")
    assert state.attributes["event_type"] == "breaker_flipped_off"
    assert _requested_feeds(mock_hybird_api) == {None, 99}


async def test_controller_leaving_selected_panels_is_removed(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """A controller moved to an unselected panel loses its devices after a reload."""
    entry = mock_entry()
    await set_up(hass, entry)
    assert _find_device(hass, entry, "breaker_101") is not None

    raw_panels = load_fixture("panels.json")
    raw_panels["data"][0]["relationships"]["controller"] = {"data": None}
    raw_panels["data"][1]["relationships"]["controller"]["data"]["id"] = "10"
    mock_hybird_api.async_get_panels.return_value = PanelList.from_dict(raw_panels)
    await entry.runtime_data.consumption.async_refresh()
    await entry.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert _find_device(hass, entry, "breaker_101") is None


async def test_device_leaving_selected_panels_is_removed(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """A meter found after setup and moved to an unselected panel leaves."""
    raw = load_fixture("meters.json")
    mock_hybird_api.async_get_meters.return_value = MeterList.from_dict(
        raw | {"data": []}
    )
    entry = mock_entry()
    await set_up(hass, entry)
    assert _find_device(hass, entry, "meter_301") is None

    mock_hybird_api.async_get_meters.return_value = MeterList.from_dict(raw)
    await entry.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()
    assert _find_device(hass, entry, "meter_301") is not None

    raw["data"][0]["relationships"]["controller"]["data"]["id"] = "20"
    mock_hybird_api.async_get_meters.return_value = MeterList.from_dict(raw)
    await entry.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert _find_device(hass, entry, "meter_301") is None
    assert hass.states.get("sensor.main_distribution_meter_power") is None


async def test_panel_titles_follow_site_renames(
    hass: HomeAssistant, setup_integration: MockConfigEntry, mock_hybird_api: AsyncMock
) -> None:
    """A renamed site is reflected in its panels' section titles."""
    raw_sites = load_fixture("sites.json")
    raw_sites["data"][0]["attributes"]["name"] = "Brownfield"
    mock_hybird_api.async_get_sites.return_value = SiteList.from_dict(raw_sites)

    await setup_integration.runtime_data.consumption.async_refresh()
    await setup_integration.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert sorted(s.title for s in setup_integration.subentries.values()) == [
        "Brownfield › Greenfield Workshop - Office",
        "Brownfield › Workshop",
    ]
