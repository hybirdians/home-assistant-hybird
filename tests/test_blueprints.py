"""The blueprints run against the entities this integration makes."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.components.blueprint import models
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml_dict
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.hybird._generated.models.alarm_list import AlarmList
from custom_components.hybird._generated.models.breaker_list import BreakerList
from custom_components.hybird._generated.models.event_list import EventList
from custom_components.hybird.api import HybirdConnectionError

from .conftest import load_fixture

BLUEPRINTS = Path(__file__).parent.parent / "blueprints/automation/hybird"
REPOSITORY = "https://github.com/hybirdians/home-assistant-hybird/blob/main"

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.fixture
def notifications(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> list[ServiceCall]:
    """Collect what the blueprints' default actions send."""
    return async_mock_service(hass, "persistent_notification", "create")


async def _automate(hass: HomeAssistant, name: str, **inputs: Any) -> None:
    """Set up an automation from a blueprint with its defaults."""

    def load(self: models.DomainBlueprints, path: str) -> models.Blueprint:
        return models.Blueprint(
            load_yaml_dict(BLUEPRINTS / path),
            path=path,
            expected_domain="automation",
            schema=AUTOMATION_BLUEPRINT_SCHEMA,
        )

    config = {"use_blueprint": {"path": f"{name}.yaml", "input": inputs}}
    with patch.object(models.DomainBlueprints, "_load_blueprint", load):
        assert await async_setup_component(hass, "automation", {"automation": config})
    await hass.async_block_till_done()
    assert hass.states.async_entity_ids("automation")
    assert hass.states.async_all("automation")[0].state == "on"


def _messages(calls: list[ServiceCall]) -> list[str]:
    return [call.data["message"] for call in calls]


async def _settle() -> None:
    """Let Home Assistant work, without waiting for an automation that waits itself."""
    for _ in range(50):
        await asyncio.sleep(0)


async def _poll(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await entry.runtime_data.realtime.async_refresh()
    await _settle()


async def _wait(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, minutes: float
) -> None:
    freezer.tick(timedelta(minutes=minutes))
    async_fire_time_changed(hass)
    await _settle()


def _measure(api: AsyncMock, **values: float) -> None:
    """Change what the CNC Machine's breaker measures."""
    raw = load_fixture("breakers.json")
    raw["included"][1]["attributes"].update(values)
    api.async_get_breakers.return_value = BreakerList.from_dict(raw)


@pytest.mark.parametrize(
    "path", sorted(BLUEPRINTS.glob("*.yaml")), ids=lambda p: p.stem
)
def test_source_url_is_where_the_blueprint_lives(path: Path) -> None:
    """Home Assistant re-imports a blueprint from this address."""
    relative = path.relative_to(BLUEPRINTS.parents[2])
    assert load_yaml_dict(path)["blueprint"]["source_url"] == f"{REPOSITORY}/{relative}"


async def test_breaker_tripped(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
    notifications: list[ServiceCall],
) -> None:
    """A trip notifies with its reason; someone switching off remotely does not."""
    await _automate(hass, "breaker_tripped", breakers=["event.cnc_machine_events"])
    raw = load_fixture("events.json")
    for event_id, reason in (
        ("6001", "remote_command_opening"),
        ("6002", "overcurrent"),
    ):
        event = load_fixture("events.json")["data"][1]
        event["id"] = event_id
        event["attributes"]["reason"] = reason
        raw["data"].append(event)
        mock_hybird_api.async_get_events.return_value = EventList.from_dict(raw)
        await _poll(hass, setup_integration)

    assert _messages(notifications) == ["CNC Machine: tripped on overcurrent."]


async def test_breaker_tripped_during_an_outage(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
    notifications: list[ServiceCall],
) -> None:
    """A trip read in the first poll after an outage notifies like any other."""
    await _automate(hass, "breaker_tripped", breakers=["event.cnc_machine_events"])
    mock_hybird_api.async_get_breakers.side_effect = HybirdConnectionError("down")
    await _poll(hass, setup_integration)
    assert hass.states.get("event.cnc_machine_events").state == STATE_UNAVAILABLE

    mock_hybird_api.async_get_breakers.side_effect = None
    raw = load_fixture("events.json")
    for event_id, event_type, reason in (
        ("6001", "breaker_flipped_off", "overcurrent"),
        ("6002", "breaker_flipped_on", "manual_closing"),
    ):
        event = load_fixture("events.json")["data"][1]
        event["id"] = event_id
        event["attributes"] |= {"event_type": event_type, "reason": reason}
        raw["data"].insert(0, event)
    mock_hybird_api.async_get_events.return_value = EventList.from_dict(raw)
    await _poll(hass, setup_integration)

    assert _messages(notifications) == ["CNC Machine: tripped on overcurrent."]
    state = hass.states.get("event.cnc_machine_events")
    assert state.attributes["event_type"] == "breaker_flipped_on"


async def test_breaker_overload(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
    notifications: list[ServiceCall],
) -> None:
    """A lasting high load acts once, and once more after lasting room.

    The second time it names the breaker that is the most loaded by then.
    """
    restored = async_mock_service(hass, "test", "restore")
    await _automate(
        hass,
        "breaker_overload",
        load="sensor.workshop_highest_breaker_load",
        low_actions=[
            {
                "action": "test.restore",
                "data": {"breaker": "{{ breaker }}", "load": "{{ load }}"},
            }
        ],
    )

    async def draw(amperes: float, minutes: float) -> None:
        _measure(mock_hybird_api, phase_a_current_a=amperes)
        await _poll(hass, setup_integration)
        await _wait(hass, freezer, minutes)

    await draw(11.2, 1)
    await draw(8.0, 10.5)
    assert not restored

    await draw(15.2, 1)
    assert not notifications
    await _wait(hass, freezer, 1.5)
    assert _messages(notifications) == ["CNC Machine is at 95 % of its rated current."]

    await draw(3.0, 5)
    await draw(11.2, 1)
    await draw(0.4, 9.5)
    assert not restored
    await _wait(hass, freezer, 1)
    assert [call.data for call in restored] == [
        {"breaker": "Workshop Lights", "load": 3}
    ]
    assert len(notifications) == 1


async def test_breaker_overload_counts_room_from_the_end_of_its_actions(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
) -> None:
    """A load that fell while the first actions ran still makes room once they end."""
    restored = async_mock_service(hass, "test", "restore")
    await _automate(
        hass,
        "breaker_overload",
        load="sensor.workshop_highest_breaker_load",
        high_actions=[{"delay": {"minutes": 5}}],
        low_actions=[{"action": "test.restore"}],
    )

    async def draw(amperes: float, minutes: float) -> None:
        _measure(mock_hybird_api, phase_a_current_a=amperes)
        await _poll(hass, setup_integration)
        await _wait(hass, freezer, minutes)

    await draw(15.2, 2.5)
    await draw(3.0, 5.5)
    await _wait(hass, freezer, 9.5)
    assert not restored
    await _wait(hass, freezer, 1)
    assert len(restored) == 1


async def test_appliance_finished(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
    notifications: list[ServiceCall],
) -> None:
    """It notifies after the appliance ran and stopped, not while it pauses."""
    _measure(mock_hybird_api, total_active_power_w=2)
    await _poll(hass, setup_integration)
    await _automate(hass, "appliance_finished", power="sensor.cnc_machine_power")

    async def draw(watts: int, minutes: float) -> None:
        _measure(mock_hybird_api, total_active_power_w=watts)
        await _poll(hass, setup_integration)
        await _wait(hass, freezer, minutes)

    await draw(2000, 2.5)
    await draw(2, 3)
    await draw(2000, 2.5)
    assert not notifications
    await draw(2, 5.5)
    assert _messages(notifications) == ["CNC Machine has finished."]


async def test_alarm(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    mock_hybird_api: AsyncMock,
    notifications: list[ServiceCall],
) -> None:
    """An alarm notifies with its name when it starts and can act when it ends."""
    ended = async_mock_service(hass, "test", "ended")
    await _automate(
        hass,
        "alarm",
        alarms=["binary_sensor.workshop_alarm"],
        end_actions=[{"action": "test.ended", "data": {"alarms": "{{ alarms }}"}}],
    )

    raw = load_fixture("alarms.json")
    for triggered in (False, True):
        raw["data"][0]["meta"]["triggered"] = triggered
        mock_hybird_api.async_get_alarms.return_value = AlarmList.from_dict(raw)
        await _poll(hass, setup_integration)

    assert [call.data["alarms"] for call in ended] == ["Workshop overload"]
    assert _messages(notifications) == ["Workshop: Workshop overload"]
