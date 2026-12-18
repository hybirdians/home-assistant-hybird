"""Keep the Energy dashboard's individual devices in sync with Hybird.

Each panel's total breaker energy is added at the top level with its breakers nested
under it, since the total is their sum. Meters and virtual meters are added at the top
level on their own: Hybird does not say which loads a meter measures. Entries are only
ever added; an entry the user removes is remembered and not added again.
"""

from __future__ import annotations

from homeassistant.components.energy.data import DeviceConsumption, async_get_manager
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .coordinator import HybirdRealtimeCoordinator

CONF_ENERGY_ADDED = "energy_added"


def _consumption(
    energy: str, power: str | None, included_in: str | None = None
) -> DeviceConsumption:
    consumption = DeviceConsumption(stat_consumption=energy)
    if power is not None:
        consumption["stat_rate"] = power
    if included_in is not None:
        consumption["included_in_stat"] = included_in
    return consumption


def desired_device_consumption(
    hass: HomeAssistant, realtime: HybirdRealtimeCoordinator
) -> list[DeviceConsumption]:
    """Return the Energy dashboard entries for Hybird's current energy sensors."""
    registry = er.async_get(hass)
    entry_id = realtime.config_entry.entry_id
    data = realtime.data

    def entity_id(unique_suffix: str) -> str | None:
        return registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry_id}_{unique_suffix}"
        )

    desired: list[DeviceConsumption] = []
    for controller_id in data.controllers:
        if not realtime.is_tracked(controller_id):
            continue
        total = entity_id(f"controller_{controller_id}_total_energy")
        if total is None:
            continue
        desired.append(
            _consumption(total, entity_id(f"controller_{controller_id}_total_power"))
        )
        desired.extend(
            _consumption(energy, entity_id(f"breaker_{breaker.id}_power"), total)
            for breaker in data.breakers.values()
            if breaker.controller_id == controller_id
            and (energy := entity_id(f"breaker_{breaker.id}_energy")) is not None
        )
    for prefix, ids in (
        (
            "meter",
            [
                m.id
                for m in data.meters.values()
                if realtime.is_tracked(m.controller_id)
            ],
        ),
        ("breaker_set", [vm.id for vm in realtime.tracked_virtual_meters()]),
    ):
        desired.extend(
            _consumption(energy, entity_id(f"{prefix}_{item_id}_power"))
            for item_id in ids
            if (energy := entity_id(f"{prefix}_{item_id}_energy")) is not None
        )
    return desired


async def async_sync_energy_dashboard(
    hass: HomeAssistant,
    realtime: HybirdRealtimeCoordinator,
    desired: list[DeviceConsumption],
) -> None:
    """Add Hybird's energy sensors to the Energy dashboard if they are missing."""
    if "energy" not in hass.config.components:
        return
    entry = realtime.config_entry
    manager = await async_get_manager(hass)
    existing = (manager.data or manager.default_preferences())["device_consumption"]
    present = {item["stat_consumption"] for item in existing}
    added_before = set(entry.data.get(CONF_ENERGY_ADDED, []))

    already_present = {
        item["stat_consumption"]
        for item in desired
        if item["stat_consumption"] in present
    }
    new = [
        item
        for item in desired
        if item["stat_consumption"] not in present | added_before
    ]
    remembered = (
        added_before | already_present | {item["stat_consumption"] for item in new}
    )
    if sorted(remembered) != entry.data.get(CONF_ENERGY_ADDED):
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_ENERGY_ADDED: sorted(remembered)}
        )
    if not new:
        return
    available = present | {item["stat_consumption"] for item in new}
    for item in new:
        if item.get("included_in_stat") not in available:
            item.pop("included_in_stat", None)

    await manager.async_update({"device_consumption": [*existing, *new]})
