"""The Hybird Energy integration."""

from __future__ import annotations

from dataclasses import dataclass, replace

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .api import HybirdApiClient
from .const import CONF_PANEL_ID, DOMAIN, PLATFORMS, SUBENTRY_TYPE_PANEL
from .coordinator import HybirdConsumptionCoordinator, HybirdRealtimeCoordinator
from .dashboard import async_add_to_dashboard
from .device import (
    breaker_device_info,
    meter_device_info,
    panel_device_info,
    rcd_device_info,
    virtual_meter_device_info,
)
from .energy_dashboard import async_sync_energy_dashboard, desired_device_consumption


@dataclass
class HybirdRuntimeData:
    """Runtime data for the Hybird Energy integration."""

    realtime: HybirdRealtimeCoordinator
    consumption: HybirdConsumptionCoordinator
    subentry_ids: frozenset[str]


type HybirdConfigEntry = ConfigEntry[HybirdRuntimeData]


async def async_setup_entry(hass: HomeAssistant, entry: HybirdConfigEntry) -> bool:
    """Set up Hybird Energy from a config entry."""
    client = HybirdApiClient(hass, entry.data["host"], entry.data["api_token"])

    realtime = HybirdRealtimeCoordinator(hass, entry, client)
    await realtime.async_config_entry_first_refresh()

    _async_remove_untracked_devices(hass, entry, realtime)

    consumption = HybirdConsumptionCoordinator(hass, entry, client, realtime)
    await consumption.async_config_entry_first_refresh()

    entry.runtime_data = HybirdRuntimeData(
        realtime=realtime,
        consumption=consumption,
        subentry_ids=frozenset(entry.subentries),
    )

    _update_devices(hass, entry, realtime)
    entry.async_on_unload(
        realtime.async_add_listener(lambda: _update_devices(hass, entry, realtime))
    )
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    synced: list = []

    @callback
    def _async_sync_energy_dashboard() -> None:
        if "energy" not in hass.config.components:
            return
        desired = desired_device_consumption(hass, realtime)
        if desired == synced:
            return
        synced[:] = desired
        entry.async_create_background_task(
            hass,
            async_sync_energy_dashboard(hass, realtime, desired),
            "hybird_energy_dashboard_sync",
        )

    _async_sync_energy_dashboard()
    entry.async_on_unload(realtime.async_add_listener(_async_sync_energy_dashboard))

    if (remove_from_dashboard := async_add_to_dashboard(hass, realtime)) is not None:
        entry.async_on_unload(remove_from_dashboard)

    tracked = realtime.tracking_signature()
    placed = {
        identifier: controller_id
        for identifier, controller_id in realtime.device_controllers().items()
        if realtime.is_tracked(controller_id)
    }

    @callback
    def _async_follow_topology() -> None:
        _async_update_panel_titles(hass, entry, realtime)
        now = realtime.device_controllers()
        moved = any(
            now.get(identifier, controller_id) != controller_id
            for identifier, controller_id in placed.items()
        )
        if moved or realtime.tracking_signature() != tracked:
            hass.config_entries.async_schedule_reload(entry.entry_id)
        for identifier, controller_id in now.items():
            if realtime.is_tracked(controller_id):
                placed.setdefault(identifier, controller_id)

    entry.async_on_unload(realtime.async_add_listener(_async_follow_topology))
    return True


@callback
def _async_remove_untracked_devices(
    hass: HomeAssistant,
    entry: HybirdConfigEntry,
    realtime: HybirdRealtimeCoordinator,
) -> None:
    """Remove devices on controllers or virtual meters that are no longer tracked."""
    controller_of = realtime.device_controllers()
    tracked_virtual_meters = {
        f"breaker_set_{vm.id}" for vm in realtime.tracked_virtual_meters()
    }
    device_registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        identifier = next(
            (value for domain, value in device.identifiers if domain == DOMAIN), None
        )
        if identifier is None:
            continue
        if identifier.startswith("breaker_set_"):
            untracked = (
                realtime.virtual_meters_read
                and identifier not in tracked_virtual_meters
            )
        else:
            untracked = identifier in controller_of and not realtime.is_tracked(
                controller_of[identifier]
            )
        if untracked:
            device_registry.async_remove_device(device.id)


@callback
def _async_update_panel_titles(
    hass: HomeAssistant,
    entry: HybirdConfigEntry,
    realtime: HybirdRealtimeCoordinator,
) -> None:
    """Keep panel section titles in step with renamed sites and panels."""
    data = realtime.data
    for subentry in entry.get_subentries_of_type(SUBENTRY_TYPE_PANEL):
        panel = data.panels.get(subentry.data[CONF_PANEL_ID])
        if panel is not None and (title := panel.title(data.sites)) != subentry.title:
            hass.config_entries.async_update_subentry(entry, subentry, title=title)


def _update_devices(
    hass: HomeAssistant,
    entry: HybirdConfigEntry,
    realtime: HybirdRealtimeCoordinator,
) -> None:
    """Create or update all device registry entries from coordinator data."""
    data = realtime.data
    registry = dr.async_get(hass)
    controller_device_ids: dict[int, str] = {}
    for controller in data.controllers.values():
        if not realtime.is_tracked(controller.id):
            continue
        controller_device = registry.async_get_or_create_from_info(
            config_entry_id=entry.entry_id,
            config_subentry_id=realtime.subentry_id(controller.id),
            device_info=panel_device_info(
                controller,
                realtime.panel_for_controller(controller.id),
                entry.data[CONF_HOST],
            ),
        )
        controller_device_ids[controller.id] = controller_device.id
    for device_info, devices in (
        (breaker_device_info, data.breakers),
        (meter_device_info, data.meters),
        (rcd_device_info, data.rcds),
    ):
        for device in devices.values():
            if not realtime.is_tracked(device.controller_id):
                continue
            registry.async_get_or_create_from_info(
                config_entry_id=entry.entry_id,
                config_subentry_id=realtime.subentry_id(device.controller_id),
                device_info=replace(
                    device_info(device),
                    via_device_id=controller_device_ids.get(device.controller_id),
                ),
            )
    for virtual_meter in realtime.tracked_virtual_meters():
        registry.async_get_or_create_from_info(
            config_entry_id=entry.entry_id,
            device_info=virtual_meter_device_info(virtual_meter),
        )


async def _async_update_listener(hass: HomeAssistant, entry: HybirdConfigEntry) -> None:
    """Reload when panel subentries are added or removed."""
    if frozenset(entry.subentries) != entry.runtime_data.subentry_ids:
        await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: HybirdConfigEntry) -> bool:
    """Unload a Hybird Energy config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
