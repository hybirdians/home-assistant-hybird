"""Tests for the Hybird Energy sensor platform."""

from __future__ import annotations

from copy import deepcopy
from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
import pytest

from custom_components.hybird._generated.models.breaker_list import BreakerList
from custom_components.hybird._generated.models.breaker_set_list import BreakerSetList
from custom_components.hybird.const import DOMAIN

from .conftest import load_fixture

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_readings(hass: HomeAssistant, setup_integration) -> None:
    """Each reading shows with its unit, device class and state class."""
    expected = {
        "workshop_lights_power": ("364", "W", "power", "measurement"),
        "workshop_lights_energy": ("1234.567", "kWh", "energy", "total_increasing"),
        "workshop_lights_voltage": ("231.4", "V", "voltage", "measurement"),
        "workshop_lights_temperature": ("34", "°C", "temperature", "measurement"),
        "workshop_lights_leakage_current": ("3", "mA", None, "measurement"),
        "workshop_lights_interval_energy": ("0.92", "kWh", "energy", "total"),
        "workshop_lights_flip_count": ("3", None, None, "measurement"),
        "workshop_lights_max_leakage": ("4", "mA", None, "measurement"),
        "main_distribution_meter_power": ("5011.6", "W", "power", "measurement"),
        "main_distribution_meter_energy": (
            "12514.57",
            "kWh",
            "energy",
            "total_increasing",
        ),
        "main_distribution_meter_frequency": (
            "50.01",
            "Hz",
            "frequency",
            "measurement",
        ),
        "main_distribution_meter_interval_energy": ("12.53", "kWh", "energy", "total"),
        "main_distribution_meter_max_current": ("8.15", "A", "current", "measurement"),
    }
    readings = {}
    for name in expected:
        state = hass.states.get(f"sensor.{name}")
        readings[name] = (
            state.state,
            state.attributes.get("unit_of_measurement"),
            state.attributes.get("device_class"),
            state.attributes.get("state_class"),
        )
    assert readings == expected


async def test_current_shows_every_phase(
    hass: HomeAssistant, setup_integration
) -> None:
    """The current is phase A's, with each phase's current as an attribute."""
    state = hass.states.get("sensor.workshop_lights_current")
    assert state.state == "0.63"
    assert state.attributes["unit_of_measurement"] == "A"
    assert state.attributes["device_class"] == "current"
    assert [state.attributes[f"phase_{phase}"] for phase in "abc"] == [
        0.63,
        0.52,
        0.43,
    ]


async def test_power_factor_is_a_fraction(
    hass: HomeAssistant, setup_integration
) -> None:
    """Hybird's per mille power factor shows as a fraction."""
    state = hass.states.get("sensor.main_distribution_meter_power_factor")
    assert state.state == "0.982"


async def test_interval_energy_resets_each_interval(
    hass: HomeAssistant, setup_integration
) -> None:
    """Interval energy restarts at the start of the latest 15 minutes."""
    for name in ("workshop_lights", "main_distribution_meter"):
        state = hass.states.get(f"sensor.{name}_interval_energy")
        assert state.attributes["last_reset"] == "2026-03-19T10:15:00+00:00"


async def test_new_breaker_sensors_added_on_refresh(
    hass: HomeAssistant,
    setup_integration,
    mock_hybird_api: AsyncMock,
) -> None:
    """Test new breaker entities are added when discovered later."""
    raw = load_fixture("breakers.json")
    garage = deepcopy(raw["data"][0])
    garage["id"] = "501"
    garage["attributes"] = {**garage["attributes"], "name": "Garage", "modbus_id": 3}
    raw["data"].append(garage)
    garage_measurement = deepcopy(raw["included"][0])
    garage_measurement["id"] = "501:1"
    garage_measurement["attributes"] = {
        **garage_measurement["attributes"],
        "device_id": 501,
        "total_active_power_w": 900,
    }
    raw["included"].append(garage_measurement)
    mock_hybird_api.async_get_breakers.return_value = BreakerList.from_dict(raw)

    runtime = setup_integration.runtime_data
    await runtime.realtime.async_refresh()
    await hass.async_block_till_done()

    assert setup_integration.runtime_data is runtime
    state = hass.states.get("sensor.garage_power")
    assert state is not None
    assert state.state == "900"

    registry = dr.async_get(hass)
    garage_device = registry.async_get_device_by_identifier(
        (DOMAIN, "breaker_501"), setup_integration.entry_id
    )
    controller_device = registry.async_get_device_by_identifier(
        (DOMAIN, "controller_10"), setup_integration.entry_id
    )
    assert garage_device is not None
    assert controller_device is not None
    assert garage_device.via_device_id == controller_device.id


async def test_breaker_unavailable_when_no_measurement(
    hass: HomeAssistant,
    setup_integration,
    mock_hybird_api: AsyncMock,
) -> None:
    """Test breaker sensors become unavailable when measurement is None."""
    raw = load_fixture("breakers.json")
    raw["included"] = []
    mock_hybird_api.async_get_breakers.return_value = BreakerList.from_dict(raw)

    realtime = setup_integration.runtime_data.realtime
    await realtime.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get("sensor.workshop_lights_power")
    assert state is not None
    assert state.state == "unavailable"


async def test_breaker_unavailable_when_removed_from_api(
    hass: HomeAssistant,
    setup_integration,
    mock_hybird_api: AsyncMock,
) -> None:
    """Test breaker sensors become unavailable when device disappears from API."""
    raw = load_fixture("breakers.json")
    raw["data"] = []
    raw["included"] = []
    mock_hybird_api.async_get_breakers.return_value = BreakerList.from_dict(raw)

    realtime = setup_integration.runtime_data.realtime
    await realtime.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get("sensor.workshop_lights_power")
    assert state is not None
    assert state.state == "unavailable"


async def test_device_name_updates_on_refresh(
    hass: HomeAssistant,
    setup_integration,
    mock_hybird_api: AsyncMock,
) -> None:
    """Breakers and virtual meters renamed in Hybird are renamed as devices."""
    raw = load_fixture("breakers.json")
    raw["data"][0]["attributes"]["name"] = "Living Room"
    mock_hybird_api.async_get_breakers.return_value = BreakerList.from_dict(raw)
    raw_sets = load_fixture("breaker_sets.json")
    raw_sets["data"][0]["attributes"]["name"] = "Garden"
    mock_hybird_api.async_get_breaker_sets.return_value = BreakerSetList.from_dict(
        raw_sets
    )

    await setup_integration.runtime_data.consumption.async_refresh()
    await setup_integration.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    registry = dr.async_get(hass)
    device = registry.async_get_device_by_identifier(
        (DOMAIN, "breaker_101"), setup_integration.entry_id
    )
    controller = registry.async_get_device_by_identifier(
        (DOMAIN, "controller_10"), setup_integration.entry_id
    )
    virtual_meter = registry.async_get_device_by_identifier(
        (DOMAIN, "breaker_set_900"), setup_integration.entry_id
    )
    assert device is not None
    assert controller is not None
    assert device.name == "Living Room"
    assert device.via_device_id == controller.id
    assert virtual_meter is not None
    assert virtual_meter.name == "Garden"
