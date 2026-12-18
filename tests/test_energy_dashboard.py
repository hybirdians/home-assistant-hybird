"""Tests for keeping the Energy dashboard in sync."""

from __future__ import annotations

from unittest.mock import AsyncMock

from homeassistant.components.energy.data import async_get_manager
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest

from .conftest import mock_entry, set_up

pytestmark = pytest.mark.usefixtures("recorder_mock", "enable_custom_integrations")


async def test_energy_dashboard_is_populated(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """Breakers nest under their panel total; meters and virtual meters stand alone."""
    assert await async_setup_component(hass, "energy", {})
    await set_up(hass, mock_entry())

    manager = await async_get_manager(hass)
    total = "sensor.workshop_total_breaker_energy"
    assert manager.data["device_consumption"] == [
        {
            "stat_consumption": total,
            "stat_rate": "sensor.workshop_total_breaker_power",
        },
        {
            "stat_consumption": "sensor.workshop_lights_energy",
            "stat_rate": "sensor.workshop_lights_power",
            "included_in_stat": total,
        },
        {
            "stat_consumption": "sensor.cnc_machine_energy",
            "stat_rate": "sensor.cnc_machine_power",
            "included_in_stat": total,
        },
        {
            "stat_consumption": "sensor.main_distribution_meter_energy",
            "stat_rate": "sensor.main_distribution_meter_power",
        },
        {
            "stat_consumption": "sensor.outside_energy",
            "stat_rate": "sensor.outside_power",
        },
    ]


@pytest.mark.parametrize(
    "added_by_user",
    [[], [{"stat_consumption": "sensor.outside_energy"}]],
    ids=["added by Hybird", "added by the user first"],
)
async def test_energy_dashboard_keeps_user_changes(
    hass: HomeAssistant, mock_hybird_api: AsyncMock, added_by_user: list[dict]
) -> None:
    """The user's own entries stay, and a Hybird sensor they removed stays removed."""
    assert await async_setup_component(hass, "energy", {})
    manager = await async_get_manager(hass)
    await manager.async_update(
        {
            "device_consumption": [
                {"stat_consumption": "sensor.fridge_energy"},
                *added_by_user,
            ]
        }
    )
    entry = await set_up(hass, mock_entry())

    remaining = [
        item
        for item in manager.data["device_consumption"]
        if item["stat_consumption"] != "sensor.outside_energy"
    ]
    await manager.async_update({"device_consumption": remaining})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    stats = [item["stat_consumption"] for item in manager.data["device_consumption"]]
    assert stats[0] == "sensor.fridge_energy"
    assert "sensor.outside_energy" not in stats
    assert "sensor.workshop_lights_energy" in stats


async def test_energy_dashboard_syncs_once_energy_loads(
    hass: HomeAssistant, mock_hybird_api: AsyncMock
) -> None:
    """Entries are added when Energy loads after the integration."""
    entry = mock_entry()
    await set_up(hass, entry)
    assert await async_setup_component(hass, "energy", {})

    await entry.runtime_data.realtime.async_refresh()
    await hass.async_block_till_done()

    manager = await async_get_manager(hass)
    stats = [item["stat_consumption"] for item in manager.data["device_consumption"]]
    assert "sensor.workshop_total_breaker_energy" in stats
