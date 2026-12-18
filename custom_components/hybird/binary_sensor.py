"""Binary sensor platform for Hybird Energy."""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import CONF_HOST, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import HybirdConfigEntry
from .const import CONTROLLER_OFFLINE_AFTER_SECONDS
from .coordinator import HybirdRealtimeCoordinator
from .device import breaker_device_info, panel_device_info, rcd_device_info
from .models import (
    Breaker,
    BreakerMeasurement,
    Controller,
    FiringAlarm,
    Rcd,
    RcdMeasurement,
)


def _state_to_bool(state: str | None) -> bool | None:
    """Convert API state string to boolean."""
    if state == "on":
        return True
    if state == "off":
        return False
    return None


class HybirdPanelConnectivityBinarySensor(
    CoordinatorEntity[HybirdRealtimeCoordinator], BinarySensorEntity
):
    """Binary sensor for whether a panel's controller is reporting."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self, coordinator: HybirdRealtimeCoordinator, controller: Controller
    ) -> None:
        """Initialize the panel connectivity sensor."""
        super().__init__(coordinator)
        self._controller_id = controller.id
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_controller_{controller.id}_connectivity"
        self._attr_device_info = panel_device_info(
            controller,
            coordinator.panel_for_controller(controller.id),
            coordinator.config_entry.data[CONF_HOST],
        )

    @property
    def available(self) -> bool:
        """Return True if the controller is still listed."""
        return (
            super().available
            and self._controller_id in self.coordinator.data.controllers
        )

    @property
    def is_on(self) -> bool:
        """Return True if the controller was seen recently."""
        last_seen = self.coordinator.data.controllers[self._controller_id].last_seen_at
        return last_seen is not None and dt_util.utcnow() - last_seen < timedelta(
            seconds=CONTROLLER_OFFLINE_AFTER_SECONDS
        )


class HybirdStateBinarySensor(
    CoordinatorEntity[HybirdRealtimeCoordinator], BinarySensorEntity
):
    """Whether a breaker or RCD is on."""

    _attr_has_entity_name = True
    _attr_translation_key = "state"

    def __init__(
        self,
        coordinator: HybirdRealtimeCoordinator,
        kind: str,
        device_id: int,
        device_info: DeviceInfo,
    ) -> None:
        """Initialize the state binary sensor."""
        super().__init__(coordinator)
        self._kind = kind
        self._device_id = device_id
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{kind}_{device_id}_state"
        )
        self._attr_device_info = device_info

    @property
    def _measurement(self) -> BreakerMeasurement | RcdMeasurement | None:
        device = getattr(self.coordinator.data, f"{self._kind}s").get(self._device_id)
        return device.measurement if device is not None else None

    @property
    def available(self) -> bool:
        """Return True if the device has a measurement."""
        return super().available and self._measurement is not None

    @property
    def is_on(self) -> bool | None:
        """Return True if the device is on, None for a state without a meaning."""
        m = self._measurement
        return _state_to_bool(m.state) if m is not None else None


class HybirdAlarmBinarySensor(
    CoordinatorEntity[HybirdRealtimeCoordinator], BinarySensorEntity
):
    """Whether an alarm set up in Hybird is firing for one breaker."""

    _attr_has_entity_name = True
    _attr_translation_key = "alarm"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(
        self,
        coordinator: HybirdRealtimeCoordinator,
        subject: str,
        subject_id: int,
        device_info: DeviceInfo,
    ) -> None:
        """Initialize the alarm binary sensor."""
        super().__init__(coordinator)
        self._subject_id = subject_id
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{subject}_{subject_id}_alarm"
        )
        self._attr_device_info = device_info

    def _matches(self, alarm: FiringAlarm) -> bool:
        return alarm.subject_type == "device" and alarm.subject_id == self._subject_id

    @property
    def _firing(self) -> list[FiringAlarm] | None:
        alarms = self.coordinator.data.alarms
        if alarms is None:
            return None
        return [alarm for alarm in alarms if self._matches(alarm)]

    @property
    def is_on(self) -> bool | None:
        """Return True while an alarm is firing, None before alarms were read."""
        firing = self._firing
        return None if firing is None else bool(firing)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the alarms that are firing."""
        return {
            "alarms": [
                {"alarm": alarm.name, "since": alarm.triggered_at.isoformat()}
                for alarm in self._firing or []
            ]
        }


class HybirdPanelAlarmBinarySensor(HybirdAlarmBinarySensor):
    """Whether an alarm set up in Hybird is firing for anything in a panel."""

    def _device_name(self, alarm: FiringAlarm) -> str | None:
        """Return the name of the alarm's subject if it is in this panel."""
        data = self.coordinator.data
        if alarm.subject_type == "controller":
            controller = data.controllers.get(alarm.subject_id)
            in_panel = alarm.subject_id == self._subject_id
            return controller.name if controller and in_panel else None
        for devices in (data.breakers, data.meters, data.rcds):
            device = devices.get(alarm.subject_id)
            if device is not None and device.controller_id == self._subject_id:
                return device.name
        return None

    def _matches(self, alarm: FiringAlarm) -> bool:
        return self._device_name(alarm) is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the alarms that are firing, and for which device."""
        return {
            "alarms": [
                {
                    "alarm": alarm.name,
                    "device": self._device_name(alarm),
                    "since": alarm.triggered_at.isoformat(),
                }
                for alarm in self._firing or []
            ]
        }


def _panel_entities(
    entry: HybirdConfigEntry, controller: Controller
) -> list[BinarySensorEntity]:
    realtime = entry.runtime_data.realtime
    entities: list[BinarySensorEntity] = [
        HybirdPanelConnectivityBinarySensor(realtime, controller)
    ]
    if realtime.has_alarms(controller.id):
        panel = realtime.panel_for_controller(controller.id)
        device_info = panel_device_info(controller, panel, entry.data[CONF_HOST])
        entities.append(
            HybirdPanelAlarmBinarySensor(
                realtime, "controller", controller.id, device_info
            )
        )
    return entities


def _breaker_entities(
    entry: HybirdConfigEntry, breaker: Breaker
) -> list[BinarySensorEntity]:
    realtime = entry.runtime_data.realtime
    device_info = breaker_device_info(breaker)
    entities: list[BinarySensorEntity] = [
        HybirdStateBinarySensor(realtime, "breaker", breaker.id, device_info)
    ]
    if realtime.has_alarms(breaker.controller_id):
        entities.append(
            HybirdAlarmBinarySensor(realtime, "breaker", breaker.id, device_info)
        )
    return entities


def _rcd_entities(entry: HybirdConfigEntry, rcd: Rcd) -> list[BinarySensorEntity]:
    realtime = entry.runtime_data.realtime
    return [HybirdStateBinarySensor(realtime, "rcd", rcd.id, rcd_device_info(rcd))]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HybirdConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Hybird Energy binary sensors from a config entry."""
    realtime = entry.runtime_data.realtime
    known: set[tuple[str, int]] = set()

    def _async_discover_entities() -> None:
        """Discover and add entities for new devices seen by the coordinator."""
        data = realtime.data
        found = (
            *(("panel", c, c.id, _panel_entities) for c in data.controllers.values()),
            *(
                ("breaker", b, b.controller_id, _breaker_entities)
                for b in data.breakers.values()
            ),
            *(("rcd", r, r.controller_id, _rcd_entities) for r in data.rcds.values()),
        )
        new_entities: defaultdict[str | None, list[BinarySensorEntity]] = defaultdict(
            list
        )
        for kind, device, controller_id, build in found:
            key = (kind, device.id)
            if key in known or not realtime.is_tracked(controller_id):
                continue
            known.add(key)
            new_entities[realtime.subentry_id(controller_id)].extend(
                build(entry, device)
            )
        for subentry_id, entities in new_entities.items():
            async_add_entities(entities, config_subentry_id=subentry_id)

    _async_discover_entities()
    entry.async_on_unload(realtime.async_add_listener(_async_discover_entities))
