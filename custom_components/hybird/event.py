"""Event platform for Hybird Energy."""

from __future__ import annotations

from collections import defaultdict

from homeassistant.components.event import EventEntity
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import HybirdConfigEntry
from .coordinator import HybirdRealtimeCoordinator
from .device import breaker_device_info, panel_device_info, rcd_device_info
from .models import HybirdEvent

DEVICE_EVENT_TYPES = [
    "breaker_flipped_on",
    "breaker_flipped_off",
    "threshold_violation",
    "threshold_compliance",
]

PANEL_EVENT_TYPES = [
    "controller_online",
    "controller_offline",
    "alarm_triggered",
    "alarm_cleared",
]


class HybirdEventEntity(CoordinatorEntity[HybirdRealtimeCoordinator], EventEntity):
    """Relays Hybird events about one device or panel as Home Assistant events."""

    _attr_has_entity_name = True
    _attr_translation_key = "events"

    def __init__(
        self,
        coordinator: HybirdRealtimeCoordinator,
        subject: str,
        device_info: DeviceInfo,
        event_types: list[str],
    ) -> None:
        """Initialize the event entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{subject}_events"
        self._attr_device_info = device_info
        self._attr_event_types = event_types

    def _matches(self, event: HybirdEvent) -> bool:
        raise NotImplementedError

    @callback
    def _trigger_new_events(self) -> None:
        """Make each new event about this subject a state change of its own."""
        for event in self.coordinator.data.new_events:
            if event.event_type in self.event_types and self._matches(event):
                self._trigger_event(
                    event.event_type,
                    {
                        "created_at": event.created_at.isoformat(),
                        "message": event.message,
                        "reason": event.reason,
                    },
                )
                self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Relay events from the poll that discovered this entity."""
        await super().async_added_to_hass()
        self._trigger_new_events()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Show availability, then relay the poll's new events.

        After an outage each event is then a change from the one before it, not
        from unavailable. A failed poll still holds the last ones.
        """
        super()._handle_coordinator_update()
        if self.coordinator.last_update_success:
            self._trigger_new_events()


class HybirdDeviceEventEntity(HybirdEventEntity):
    """Events about one breaker or RCD."""

    def __init__(
        self,
        coordinator: HybirdRealtimeCoordinator,
        kind: str,
        device_id: int,
        device_info: DeviceInfo,
    ) -> None:
        """Initialize the device event entity."""
        super().__init__(
            coordinator, f"{kind}_{device_id}", device_info, DEVICE_EVENT_TYPES
        )
        self._kind = kind
        self._device_id = device_id

    def _matches(self, event: HybirdEvent) -> bool:
        return (
            event.subject_type in ("device", self._kind)
            and event.subject_id == self._device_id
        )


class HybirdPanelEventEntity(HybirdEventEntity):
    """Controller connectivity and alarm events for one panel."""

    def __init__(
        self,
        coordinator: HybirdRealtimeCoordinator,
        controller_id: int,
        panel_id: int | None,
        device_info: DeviceInfo,
    ) -> None:
        """Initialize the panel event entity."""
        super().__init__(
            coordinator, f"controller_{controller_id}", device_info, PANEL_EVENT_TYPES
        )
        self._controller_id = controller_id
        self._panel_id = panel_id

    def _matches(self, event: HybirdEvent) -> bool:
        if event.subject_type == "controller":
            return event.subject_id == self._controller_id
        return self._panel_id is not None and event.panel_id == self._panel_id


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HybirdConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Hybird Energy event entities from a config entry."""
    realtime = entry.runtime_data.realtime
    known: set[str] = set()

    def _async_discover_entities() -> None:
        """Add event entities for new devices seen by the coordinator."""
        data = realtime.data
        new_entities: defaultdict[str | None, list[EventEntity]] = defaultdict(list)

        for controller in data.controllers.values():
            key = f"controller_{controller.id}"
            if key in known or not realtime.is_tracked(controller.id):
                continue
            known.add(key)
            panel = realtime.panel_for_controller(controller.id)
            new_entities[realtime.subentry_id(controller.id)].append(
                HybirdPanelEventEntity(
                    realtime,
                    controller.id,
                    panel.id if panel is not None else None,
                    panel_device_info(controller, panel, entry.data[CONF_HOST]),
                )
            )

        for kind, devices, device_info_fn in (
            ("breaker", data.breakers, breaker_device_info),
            ("rcd", data.rcds, rcd_device_info),
        ):
            for device in devices.values():
                key = f"{kind}_{device.id}"
                if key in known or not realtime.is_tracked(device.controller_id):
                    continue
                known.add(key)
                new_entities[realtime.subentry_id(device.controller_id)].append(
                    HybirdDeviceEventEntity(
                        realtime, kind, device.id, device_info_fn(device)
                    )
                )

        for subentry_id, entities in new_entities.items():
            async_add_entities(entities, config_subentry_id=subentry_id)

    _async_discover_entities()
    entry.async_on_unload(realtime.async_add_listener(_async_discover_entities))
