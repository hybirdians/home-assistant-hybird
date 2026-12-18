"""Tests for load, standby, alarms, trip reasons and diagnostics."""

from __future__ import annotations

from datetime import timedelta
import json
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import (
    EVENT_STATE_CHANGED,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util, slugify
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_capture_events

from custom_components.hybird._generated.models.alarm_list import AlarmList
from custom_components.hybird._generated.models.consumption_15m import Consumption15M
from custom_components.hybird._generated.models.event_list import EventList
from custom_components.hybird._generated.models.panel_list import PanelList
from custom_components.hybird.api import HybirdConnectionError
from custom_components.hybird.diagnostics import async_get_config_entry_diagnostics

from .conftest import (
    MOCK_HOST,
    MOCK_TOKEN,
    load_fixture,
    mock_entry,
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_load_and_the_panels_highest_load(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """Each breaker shows its load, and the panel names the most loaded one."""
    assert hass.states.get("sensor.workshop_lights_load").state == "3.1"
    assert hass.states.get("sensor.cnc_machine_load").state == "58.4"

    highest = hass.states.get("sensor.workshop_highest_breaker_load")
    assert highest.state == "58.4"
    assert highest.attributes["breaker"] == "CNC Machine"


async def test_device_shows_its_model(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """The device page names the product, not only that it is a breaker."""
    device = dr.async_get(hass).async_get_device_by_identifier(
        ("hybird", "breaker_102"), setup_integration.entry_id
    )

    assert (device.model, device.model_id) == ("Breaker", "HB-1P-16")


async def test_device_models_are_read_once(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """The catalog is not read again while every device's model is known."""
    await setup_integration.runtime_data.realtime.async_refresh()

    assert mock_hybird_api.async_get_device_models.call_count == 1


async def test_load_is_unknown_until_the_catalog_was_read(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """A failing catalog costs the load, not the rest, and is tried again."""
    catalog = mock_hybird_api.async_get_device_models
    catalog.side_effect = HybirdConnectionError("down")
    entry = mock_entry()
    await set_up(hass, entry)
    assert hass.states.get("sensor.cnc_machine_load").state == STATE_UNKNOWN
    assert hass.states.get("sensor.cnc_machine_power").state == "2150"

    catalog.side_effect = None
    await entry.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.cnc_machine_load").state == "58.4"


async def test_alarm_follows_hybird(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """The breaker an alarm is firing for shows it, and so does its panel."""
    since = "2026-03-19T10:15:00+00:00"
    breaker = hass.states.get("binary_sensor.cnc_machine_alarm")
    assert breaker.state == STATE_ON
    assert breaker.attributes["alarms"] == [
        {"alarm": "Workshop overload", "since": since}
    ]
    panel = hass.states.get("binary_sensor.workshop_alarm")
    assert panel.state == STATE_ON
    assert panel.attributes["alarms"] == [
        {"alarm": "Workshop overload", "device": "CNC Machine", "since": since}
    ]
    assert hass.states.get("binary_sensor.workshop_lights_alarm").state == STATE_OFF
    mock_hybird_api.async_get_alarm_matches.assert_called_once_with(700)

    raw = load_fixture("alarms.json")
    raw["data"][0]["meta"]["triggered"] = False
    mock_hybird_api.async_get_alarms.return_value = AlarmList.from_dict(raw)
    await setup_integration.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get("binary_sensor.cnc_machine_alarm").state == STATE_OFF
    assert hass.states.get("binary_sensor.workshop_alarm").state == STATE_OFF


async def test_alarm_is_kept_when_it_cannot_be_read(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """A failed read neither clears a firing alarm nor fails the poll."""
    mock_hybird_api.async_get_alarms.side_effect = HybirdConnectionError("down")
    await setup_integration.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    assert setup_integration.runtime_data.realtime.last_update_success
    assert hass.states.get("binary_sensor.cnc_machine_alarm").state == STATE_ON


async def test_alarm_is_unknown_before_it_was_read(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """Not having read the alarms is not the same as none firing."""
    mock_hybird_api.async_get_alarms.side_effect = HybirdConnectionError("down")
    await set_up(hass, mock_entry())

    assert hass.states.get("binary_sensor.cnc_machine_alarm").state == STATE_UNKNOWN


async def test_no_alarm_sensors_on_another_accounts_panel(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """The API only lists the own account's alarms, so a shared panel shows none."""
    raw = load_fixture("panels.json")
    raw["data"][0]["relationships"]["account"]["data"]["id"] = "2"
    mock_hybird_api.async_get_panels.return_value = PanelList.from_dict(raw)
    await set_up(hass, mock_entry())

    assert hass.states.get("sensor.cnc_machine_power") is not None
    assert hass.states.get("binary_sensor.cnc_machine_alarm") is None
    assert hass.states.get("binary_sensor.workshop_alarm") is None


async def test_standby_power(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_hybird_api: AsyncMock,
) -> None:
    """Breakers and their panel show what they draw at their quietest."""
    freezer.move_to("2026-03-19T12:05:00Z")
    template = load_fixture("controller_consumption.json")[0]
    start = dt_util.utcnow().replace(minute=0)
    rows = [
        template
        | {
            "measured_15m": (start - timedelta(minutes=15 * i)).isoformat(),
            "breaker_id": breaker_id,
            "avg_total_active_power_w": power + (i != 40) * 100,
        }
        for i in range(1, 91)
        for breaker_id, power in ((101, 12.0), (102, 30.0))
    ]
    mock_hybird_api.async_get_controller_consumption.side_effect = lambda _, day: [
        Consumption15M.from_dict(row)
        for row in rows
        if row["measured_15m"].startswith(day.isoformat())
    ]
    await set_up(hass, mock_entry())

    assert hass.states.get("sensor.workshop_lights_standby_power").state == "12.0"
    assert hass.states.get("sensor.cnc_machine_standby_power").state == "30.0"
    assert hass.states.get("sensor.workshop_standby_power").state == "42.0"


def _cnc_events(*events: tuple[str, str, str]) -> EventList:
    """Return the fixture's events with more about the CNC Machine's breaker."""
    raw = load_fixture("events.json")
    for event_id, event_type, reason in events:
        event = load_fixture("events.json")["data"][1]
        event["id"] = event_id
        event["attributes"] |= {"event_type": event_type, "reason": reason}
        raw["data"].insert(0, event)
    return EventList.from_dict(raw)


async def test_every_event_reaches_the_event_entity(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """A trip and a switch-on in one poll are both seen, with why, in order."""
    changes = async_capture_events(hass, EVENT_STATE_CHANGED)
    mock_hybird_api.async_get_events.return_value = _cnc_events(
        ("6001", "breaker_flipped_off", "overcurrent"),
        ("6002", "breaker_flipped_on", "manual_closing"),
    )
    await setup_integration.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    seen = [
        change.data["new_state"].attributes
        for change in changes
        if change.data["entity_id"] == "event.cnc_machine_events"
    ]
    assert [(event["event_type"], event["reason"]) for event in seen] == [
        ("breaker_flipped_off", "overcurrent"),
        ("breaker_flipped_on", "manual_closing"),
    ]


async def test_failed_poll_repeats_no_event(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """After an outage the entity still shows the event from before it."""
    realtime = setup_integration.runtime_data.realtime
    mock_hybird_api.async_get_events.return_value = _cnc_events(
        ("6001", "breaker_flipped_off", "overcurrent")
    )
    await realtime.async_refresh()
    await hass.async_block_till_done()
    before = hass.states.get("event.cnc_machine_events").state

    mock_hybird_api.async_get_breakers.side_effect = HybirdConnectionError("down")
    await realtime.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("event.cnc_machine_events").state == STATE_UNAVAILABLE

    mock_hybird_api.async_get_breakers.side_effect = None
    await realtime.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("event.cnc_machine_events").state == before


async def test_unknown_health_status_is_not_an_error(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """A status Hybird adds later shows as unknown."""
    raw = load_fixture("panels.json")
    health = raw["data"][0]["relationships"]["current_health_report"]
    health["meta"]["status"] = "splendid"
    mock_hybird_api.async_get_panels.return_value = PanelList.from_dict(raw)
    await set_up(hass, mock_entry())

    assert hass.states.get("sensor.workshop_health").state == STATE_UNKNOWN


@pytest.mark.usefixtures("recorder_mock")
async def test_diagnostics_name_nobody(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """Diagnostics hold readings but nothing that identifies the installation."""
    assert await async_setup_component(hass, "energy", {})
    await setup_integration.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()
    assert setup_integration.data["energy_added"]

    diagnostics = await async_get_config_entry_diagnostics(hass, setup_integration)
    text = json.dumps(diagnostics, default=str).lower()

    assert diagnostics["entry"] == {"version": 1, "minor_version": 2, "panels": 2}
    assert diagnostics["realtime"]["breakers"][102]["measurement"]["state"] == "on"
    for secret in (
        MOCK_TOKEN,
        MOCK_HOST,
        "Workshop",
        "Greenfield",
        "CNC Machine",
        "Office HVAC",
        "Main Distribution Meter",
        "Main RCD",
        "Outside",
        "a1b2c3d",
    ):
        assert secret.lower() not in text
        assert slugify(secret) not in text
