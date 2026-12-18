"""Tests for the Hybird Energy binary sensor platform."""

from __future__ import annotations

from copy import deepcopy
from unittest.mock import AsyncMock

from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
import pytest

from custom_components.hybird._generated.models.rcd_list import RcdList

from .conftest import load_fixture

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_breaker_state_on(
    hass: HomeAssistant,
    setup_integration,
) -> None:
    """Test breaker binary sensor shows ON when state is 'on'."""
    state = hass.states.get("binary_sensor.workshop_lights_state")
    assert state is not None
    assert state.state == "on"
    assert "device_class" not in state.attributes


async def test_rcd_state_on(
    hass: HomeAssistant,
    setup_integration,
) -> None:
    """Test RCD binary sensor shows ON when state is 'on'."""
    state = hass.states.get("binary_sensor.main_rcd_state")
    assert state is not None
    assert state.state == "on"
    assert "device_class" not in state.attributes


async def test_new_rcd_binary_sensor_added_on_refresh(
    hass: HomeAssistant,
    setup_integration,
    mock_hybird_api: AsyncMock,
) -> None:
    """New RCDs get a state when discovered later; an unfamiliar state is unknown."""
    raw = load_fixture("rcds.json")
    rcd = deepcopy(raw["data"][0])
    rcd["id"] = "501"
    rcd["attributes"] = {**rcd["attributes"], "name": "RCD 2", "modbus_id": 11}
    raw["data"].append(rcd)
    measurement = deepcopy(raw["included"][0])
    measurement["id"] = "501:1"
    measurement["attributes"] = {
        **measurement["attributes"],
        "device_id": 501,
        "state": "off",
    }
    raw["included"][0]["attributes"]["state"] = "tripping"
    raw["included"].append(measurement)
    mock_hybird_api.async_get_rcds.return_value = RcdList.from_dict(raw)

    realtime = setup_integration.runtime_data.realtime
    await realtime.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get("binary_sensor.rcd_2_state")
    assert state is not None
    assert state.state == "off"
    assert hass.states.get("binary_sensor.main_rcd_state").state == STATE_UNKNOWN
