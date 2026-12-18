"""Tests for the Hybird Energy coordinators."""

from __future__ import annotations

from copy import deepcopy
from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
import pytest

from custom_components.hybird._generated.models.event_list import EventList

from .conftest import load_fixture

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_events_fired_on_second_poll(
    hass: HomeAssistant,
    setup_integration,
    mock_hybird_api: AsyncMock,
) -> None:
    """Test that events are fired on the HA bus after the first poll baseline."""
    entry = setup_integration
    realtime = entry.runtime_data.realtime

    fired_events = []
    hass.bus.async_listen("hybird_event", lambda e: fired_events.append(e))

    raw = load_fixture("events.json")
    new_event = deepcopy(raw["data"][0])
    new_event["id"] = "6001"
    new_event["attributes"] = {
        **new_event["attributes"],
        "event_type": "alarm_triggered",
        "created_at": "2026-03-19T11:00:00Z",
    }
    new_event["relationships"] = deepcopy(new_event["relationships"])
    new_event["relationships"]["subject"]["data"] = {"type": "breaker", "id": "101"}
    raw["data"].append(new_event)
    mock_hybird_api.async_get_events.return_value = EventList.from_dict(raw)

    await realtime.async_refresh()
    await hass.async_block_till_done()

    assert len(fired_events) == 1
    assert fired_events[0].data["event_type"] == "alarm_triggered"
    assert fired_events[0].data["subject_type"] == "breaker"
    assert fired_events[0].data["subject_id"] == 101
    assert fired_events[0].data["created_at"] == "2026-03-19T11:00:00+00:00"
