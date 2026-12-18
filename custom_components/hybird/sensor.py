"""Sensor platform for Hybird Energy."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    CONF_HOST,
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import HybirdConfigEntry
from .const import PANEL_HEALTH_STATUSES, REASON_TEXTS
from .coordinator import HybirdConsumptionCoordinator, HybirdRealtimeCoordinator
from .device import (
    breaker_device_info,
    meter_device_info,
    panel_device_info,
    virtual_meter_device_info,
)
from .models import (
    BreakerConsumption15m,
    BreakerMeasurement,
    Controller,
    HybirdEvent,
    HybirdRealtimeData,
    MeterConsumption15m,
    MeterMeasurement,
    sum_breakers,
)


def _phase_attrs(measurement: Any, field_suffix: str) -> dict[str, Any]:
    """Build extra state attributes with per-phase values."""
    attrs: dict[str, Any] = {}
    for phase in ("a", "b", "c"):
        val = getattr(measurement, f"phase_{phase}_{field_suffix}", None)
        if val is not None:
            attrs[f"phase_{phase}"] = val
    return attrs or {}


# --- Entity description ---


@dataclass(frozen=True, kw_only=True)
class HybirdSensorEntityDescription(SensorEntityDescription):
    """Describe a Hybird sensor."""

    value_fn: Callable[[Any], float | None]
    extra_attrs_fn: Callable[[Any], dict[str, Any]] | None = None


ENERGY = HybirdSensorEntityDescription(
    key="energy",
    translation_key="energy",
    device_class=SensorDeviceClass.ENERGY,
    native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    state_class=SensorStateClass.TOTAL_INCREASING,
    suggested_display_precision=2,
    value_fn=lambda m: m.positive_active_consumption_kwh,
)
INTERVAL_ENERGY = HybirdSensorEntityDescription(
    key="interval_energy",
    translation_key="interval_energy",
    device_class=SensorDeviceClass.ENERGY,
    native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    state_class=SensorStateClass.TOTAL,
    suggested_display_precision=3,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda c: c.consumption_kwh,
)

# --- Breaker realtime sensors ---

BREAKER_SENSOR_DESCRIPTIONS: tuple[HybirdSensorEntityDescription, ...] = (
    HybirdSensorEntityDescription(
        key="power",
        translation_key="power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda m: m.total_active_power_w,
    ),
    ENERGY,
    HybirdSensorEntityDescription(
        key="current",
        translation_key="current",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda m: m.phase_a_current_a,
        extra_attrs_fn=lambda m: _phase_attrs(m, "current_a"),
    ),
    HybirdSensorEntityDescription(
        key="voltage",
        translation_key="voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda m: m.phase_a_voltage_v,
        extra_attrs_fn=lambda m: _phase_attrs(m, "voltage_v"),
    ),
    HybirdSensorEntityDescription(
        key="temperature",
        translation_key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda m: m.temperature_c,
    ),
    HybirdSensorEntityDescription(
        key="leakage",
        translation_key="leakage",
        native_unit_of_measurement="mA",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda m: m.leakage_ma,
    ),
    HybirdSensorEntityDescription(
        key="load",
        translation_key="load",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda m: m.load_percent,
    ),
)

# --- Meter realtime sensors ---

METER_SENSOR_DESCRIPTIONS: tuple[HybirdSensorEntityDescription, ...] = (
    HybirdSensorEntityDescription(
        key="power",
        translation_key="power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda m: m.sys_active_power_w,
    ),
    ENERGY,
    HybirdSensorEntityDescription(
        key="frequency",
        translation_key="frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda m: m.frequency_hz,
    ),
    HybirdSensorEntityDescription(
        key="power_factor",
        translation_key="power_factor",
        device_class=SensorDeviceClass.POWER_FACTOR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=lambda m: (
            m.sys_power_factor / 1000 if m.sys_power_factor is not None else None
        ),
    ),
)

# --- Breaker consumption diagnostic sensors ---

BREAKER_CONSUMPTION_DESCRIPTIONS: tuple[HybirdSensorEntityDescription, ...] = (
    INTERVAL_ENERGY,
    HybirdSensorEntityDescription(
        key="interval_avg_power",
        translation_key="interval_avg_power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda c: c.avg_total_active_power_w,
    ),
    HybirdSensorEntityDescription(
        key="flip_count",
        translation_key="flip_count",
        entity_category=EntityCategory.DIAGNOSTIC,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda c: c.flip_on_count + c.flip_off_count,
    ),
    HybirdSensorEntityDescription(
        key="max_leakage",
        translation_key="max_leakage",
        native_unit_of_measurement="mA",
        entity_category=EntityCategory.DIAGNOSTIC,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda c: c.max_leakage_ma,
    ),
    HybirdSensorEntityDescription(
        key="standby_power",
        translation_key="standby_power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda c: c.standby_power_w,
    ),
)

# --- Meter consumption diagnostic sensors ---

METER_CONSUMPTION_DESCRIPTIONS: tuple[HybirdSensorEntityDescription, ...] = (
    INTERVAL_ENERGY,
    HybirdSensorEntityDescription(
        key="max_current",
        translation_key="max_current",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        entity_category=EntityCategory.DIAGNOSTIC,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda c: c.max_phase_a_current_a,
    ),
)


# --- Entity classes ---


class HybirdMeasurementSensor(
    CoordinatorEntity[HybirdRealtimeCoordinator], SensorEntity
):
    """A realtime measurement of a breaker or meter."""

    _attr_has_entity_name = True
    entity_description: HybirdSensorEntityDescription

    def __init__(
        self,
        coordinator: HybirdRealtimeCoordinator,
        description: HybirdSensorEntityDescription,
        kind: str,
        device_id: int,
        device_info: DeviceInfo,
    ) -> None:
        """Initialize the measurement sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._kind = kind
        self._device_id = device_id
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{kind}_{device_id}_{description.key}"
        )
        self._attr_device_info = device_info

    @property
    def _measurement(self) -> BreakerMeasurement | MeterMeasurement | None:
        device = getattr(self.coordinator.data, f"{self._kind}s").get(self._device_id)
        return device.measurement if device is not None else None

    @property
    def available(self) -> bool:
        """Return True if the device has a measurement."""
        return super().available and self._measurement is not None

    @property
    def native_value(self) -> float | None:
        """Return the current sensor value."""
        m = self._measurement
        return self.entity_description.value_fn(m) if m is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return per-phase extra attributes."""
        attrs_fn = self.entity_description.extra_attrs_fn
        m = self._measurement
        return attrs_fn(m) if attrs_fn is not None and m is not None else None


class HybirdIntervalSensor(
    CoordinatorEntity[HybirdConsumptionCoordinator], SensorEntity
):
    """A 15-minute aggregate of a breaker or meter."""

    _attr_has_entity_name = True
    entity_description: HybirdSensorEntityDescription

    def __init__(
        self,
        coordinator: HybirdConsumptionCoordinator,
        description: HybirdSensorEntityDescription,
        kind: str,
        device_id: int,
        device_info: DeviceInfo,
    ) -> None:
        """Initialize the interval sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._kind = kind
        self._device_id = device_id
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{kind}_{device_id}_{description.key}"
        )
        self._attr_device_info = device_info

    @property
    def _consumption(self) -> BreakerConsumption15m | MeterConsumption15m | None:
        return getattr(self.coordinator.data, f"{self._kind}_consumption").get(
            self._device_id
        )

    @property
    def available(self) -> bool:
        """Return True if consumption data is available."""
        return super().available and self._consumption is not None

    @property
    def native_value(self) -> float | int | None:
        """Return the current sensor value."""
        c = self._consumption
        return self.entity_description.value_fn(c) if c is not None else None

    @property
    def last_reset(self) -> datetime | None:
        """Return the start of the current aggregate interval."""
        c = self._consumption
        if self.entity_description is not INTERVAL_ENERGY or c is None:
            return None
        return c.measured_15m


@dataclass(frozen=True, kw_only=True)
class HybirdTotalSensorEntityDescription(SensorEntityDescription):
    """Describe a sensor summing one breaker measurement across a group."""

    measurement_attr: str


TOTAL_POWER: dict[str, Any] = {
    "device_class": SensorDeviceClass.POWER,
    "native_unit_of_measurement": UnitOfPower.WATT,
    "state_class": SensorStateClass.MEASUREMENT,
    "suggested_display_precision": 0,
    "measurement_attr": "total_active_power_w",
}
TOTAL_ENERGY: dict[str, Any] = {
    "device_class": SensorDeviceClass.ENERGY,
    "native_unit_of_measurement": UnitOfEnergy.KILO_WATT_HOUR,
    "state_class": SensorStateClass.TOTAL_INCREASING,
    "suggested_display_precision": 2,
    "measurement_attr": "positive_active_consumption_kwh",
}

PANEL_TOTAL_DESCRIPTIONS: tuple[HybirdTotalSensorEntityDescription, ...] = (
    HybirdTotalSensorEntityDescription(
        key="total_power", translation_key="total_power", **TOTAL_POWER
    ),
    HybirdTotalSensorEntityDescription(
        key="total_energy", translation_key="total_energy", **TOTAL_ENERGY
    ),
)

VIRTUAL_METER_DESCRIPTIONS: tuple[HybirdTotalSensorEntityDescription, ...] = (
    HybirdTotalSensorEntityDescription(
        key="power", translation_key="power", **TOTAL_POWER
    ),
    HybirdTotalSensorEntityDescription(
        key="energy", translation_key="energy", **TOTAL_ENERGY
    ),
)


class HybirdBreakerTotalSensor(
    CoordinatorEntity[HybirdRealtimeCoordinator], SensorEntity
):
    """A breaker measurement summed across a group of breakers."""

    _attr_has_entity_name = True
    entity_description: HybirdTotalSensorEntityDescription

    def __init__(
        self,
        coordinator: HybirdRealtimeCoordinator,
        description: HybirdTotalSensorEntityDescription,
        subject: str,
        device_info: DeviceInfo,
        breaker_ids_fn: Callable[[HybirdRealtimeData], Iterable[int]],
    ) -> None:
        """Initialize the total sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._breaker_ids_fn = breaker_ids_fn
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{subject}_{description.key}"
        )
        self._attr_device_info = device_info

    @property
    def native_value(self) -> float | None:
        """Return the sum, or None unless every breaker in the group reports."""
        data = self.coordinator.data
        return sum_breakers(
            data.breakers,
            self._breaker_ids_fn(data),
            self.entity_description.measurement_attr,
        )


def _controller_breaker_ids(
    controller_id: int,
) -> Callable[[HybirdRealtimeData], list[int]]:
    return lambda data: [
        b.id for b in data.breakers.values() if b.controller_id == controller_id
    ]


def _virtual_meter_breaker_ids(
    virtual_meter_id: int,
) -> Callable[[HybirdRealtimeData], tuple[int, ...]]:
    def breaker_ids(data: HybirdRealtimeData) -> tuple[int, ...]:
        virtual_meter = data.virtual_meters.get(virtual_meter_id)
        return virtual_meter.breaker_ids if virtual_meter is not None else ()

    return breaker_ids


class HybirdPanelHighestLoadSensor(
    CoordinatorEntity[HybirdRealtimeCoordinator], SensorEntity
):
    """The load of the panel's most loaded breaker, which it names."""

    _attr_has_entity_name = True
    _attr_translation_key = "highest_load"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(
        self,
        coordinator: HybirdRealtimeCoordinator,
        controller: Controller,
        device_info: DeviceInfo,
    ) -> None:
        """Initialize the highest load sensor."""
        super().__init__(coordinator)
        self._controller_id = controller.id
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_controller_{controller.id}_"
            "highest_load"
        )
        self._attr_device_info = device_info

    @property
    def _highest(self) -> tuple[float, str] | None:
        return max(
            (
                (breaker.measurement.load_percent, breaker.name)
                for breaker in self.coordinator.data.breakers.values()
                if breaker.controller_id == self._controller_id
                and breaker.measurement is not None
                and breaker.measurement.load_percent is not None
            ),
            default=None,
        )

    @property
    def native_value(self) -> float | None:
        """Return the highest load."""
        highest = self._highest
        return highest[0] if highest else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return which breaker it is."""
        highest = self._highest
        return {"breaker": highest[1] if highest else None}


class HybirdPanelStandbySensor(
    CoordinatorEntity[HybirdConsumptionCoordinator], SensorEntity
):
    """What the panel's breakers draw together when they draw the least."""

    _attr_has_entity_name = True
    _attr_translation_key = "standby_power"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(
        self,
        coordinator: HybirdConsumptionCoordinator,
        controller: Controller,
        device_info: DeviceInfo,
    ) -> None:
        """Initialize the standby power sensor."""
        super().__init__(coordinator)
        self._controller_id = controller.id
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_controller_{controller.id}_"
            "standby_power"
        )
        self._attr_device_info = device_info

    @property
    def native_value(self) -> float | None:
        """Return the standby power."""
        return self.coordinator.data.panel_standby_w.get(self._controller_id)


class HybirdPanelHealthSensor(
    CoordinatorEntity[HybirdConsumptionCoordinator], SensorEntity
):
    """The status or score of a panel's latest daily health report."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: HybirdConsumptionCoordinator,
        description: SensorEntityDescription,
        panel_id: int,
        controller: Controller,
        device_info: DeviceInfo,
    ) -> None:
        """Initialize the panel health sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._panel_id = panel_id
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_controller_{controller.id}_"
            f"{description.key}"
        )
        self._attr_device_info = device_info

    @property
    def native_value(self) -> str | int | None:
        """Return the latest health status or score."""
        panel = self.coordinator.data.panels.get(self._panel_id)
        if panel is None:
            return None
        if self.entity_description.key == "health":
            known = panel.health_status in PANEL_HEALTH_STATUSES
            return panel.health_status if known else None
        return panel.health_score


class HybirdPanelRecentEventsSensor(
    CoordinatorEntity[HybirdConsumptionCoordinator], SensorEntity
):
    """The panel's most recent Hybird events, newest first, as an attribute."""

    _attr_has_entity_name = True
    _attr_translation_key = "recent_events"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _unrecorded_attributes = frozenset({"events"})

    def __init__(
        self,
        coordinator: HybirdConsumptionCoordinator,
        panel_id: int,
        controller: Controller,
        device_info: DeviceInfo,
    ) -> None:
        """Initialize the recent events sensor."""
        super().__init__(coordinator)
        self._panel_id = panel_id
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_controller_{controller.id}_"
            "recent_events"
        )
        self._attr_device_info = device_info

    @property
    def _events(self) -> list[HybirdEvent]:
        return self.coordinator.data.panel_events.get(self._panel_id, [])

    @property
    def native_value(self) -> datetime | None:
        """Return when the most recent event happened."""
        events = self._events
        return events[0].created_at if events else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the recent events with readable names."""
        realtime = self.coordinator.realtime.data
        names: dict[int, str] = {}
        for devices in (realtime.breakers, realtime.meters, realtime.rcds):
            names.update({device.id: device.name for device in devices.values()})
        return {
            "events": [
                {
                    "time": event.created_at.isoformat(),
                    "event": event.event_type.replace("_", " ").capitalize(),
                    "device": names.get(event.subject_id)
                    if event.subject_type in ("device", "breaker", "meter", "rcd")
                    else None,
                    "message": event.message,
                    "reason": REASON_TEXTS.get(event.reason, event.reason),
                }
                for event in self._events
            ]
        }


PANEL_HEALTH_DESCRIPTIONS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="health",
        translation_key="health",
        device_class=SensorDeviceClass.ENUM,
        options=PANEL_HEALTH_STATUSES,
    ),
    SensorEntityDescription(
        key="health_score",
        translation_key="health_score",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


# --- Platform setup ---


def _panel_entities(
    entry: HybirdConfigEntry, controller: Controller
) -> list[SensorEntity]:
    """Build the sensors that live on a panel (controller) device."""
    realtime = entry.runtime_data.realtime
    panel = realtime.panel_for_controller(controller.id)
    device_info = panel_device_info(controller, panel, entry.data[CONF_HOST])
    entities: list[SensorEntity] = []
    entities.extend(
        HybirdBreakerTotalSensor(
            realtime,
            desc,
            f"controller_{controller.id}",
            device_info,
            _controller_breaker_ids(controller.id),
        )
        for desc in PANEL_TOTAL_DESCRIPTIONS
    )
    consumption = entry.runtime_data.consumption
    entities.append(HybirdPanelHighestLoadSensor(realtime, controller, device_info))
    entities.append(HybirdPanelStandbySensor(consumption, controller, device_info))
    if panel is not None:
        entities.extend(
            HybirdPanelHealthSensor(
                consumption, desc, panel.id, controller, device_info
            )
            for desc in PANEL_HEALTH_DESCRIPTIONS
        )
        entities.append(
            HybirdPanelRecentEventsSensor(
                consumption, panel.id, controller, device_info
            )
        )
    return entities


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HybirdConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Hybird Energy sensors from a config entry."""
    realtime = entry.runtime_data.realtime
    consumption = entry.runtime_data.consumption
    known: set[str] = set()

    def _async_discover_entities() -> None:
        """Discover and add entities for new devices seen by the coordinator."""
        data = realtime.data
        new_entities: defaultdict[str | None, list[SensorEntity]] = defaultdict(list)

        for controller in data.controllers.values():
            key = f"controller_{controller.id}"
            if key in known or not realtime.is_tracked(controller.id):
                continue
            known.add(key)
            new_entities[realtime.subentry_id(controller.id)].extend(
                _panel_entities(entry, controller)
            )

        for kind, devices, device_info_fn, descriptions, interval_descriptions in (
            (
                "breaker",
                data.breakers,
                breaker_device_info,
                BREAKER_SENSOR_DESCRIPTIONS,
                BREAKER_CONSUMPTION_DESCRIPTIONS,
            ),
            (
                "meter",
                data.meters,
                meter_device_info,
                METER_SENSOR_DESCRIPTIONS,
                METER_CONSUMPTION_DESCRIPTIONS,
            ),
        ):
            for device in devices.values():
                key = f"{kind}_{device.id}"
                if key in known or not realtime.is_tracked(device.controller_id):
                    continue
                known.add(key)
                device_info = device_info_fn(device)
                group = new_entities[realtime.subentry_id(device.controller_id)]
                group.extend(
                    HybirdMeasurementSensor(
                        realtime, desc, kind, device.id, device_info
                    )
                    for desc in descriptions
                )
                group.extend(
                    HybirdIntervalSensor(
                        consumption, desc, kind, device.id, device_info
                    )
                    for desc in interval_descriptions
                )

        for subentry_id, entities in new_entities.items():
            async_add_entities(entities, config_subentry_id=subentry_id)

    _async_discover_entities()
    entry.async_on_unload(realtime.async_add_listener(_async_discover_entities))
    _async_setup_virtual_meters(entry, async_add_entities)


def _async_setup_virtual_meters(
    entry: HybirdConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add sensors for virtual meters, including ones created later in Hybird."""
    realtime = entry.runtime_data.realtime
    known_virtual_meter_ids: set[int] = set()

    def _async_discover_virtual_meters() -> None:
        """Add sensors for virtual meters not seen before."""
        new = [
            vm
            for vm in realtime.tracked_virtual_meters()
            if vm.id not in known_virtual_meter_ids
        ]
        known_virtual_meter_ids.update(vm.id for vm in new)
        async_add_entities(
            HybirdBreakerTotalSensor(
                realtime,
                desc,
                f"breaker_set_{virtual_meter.id}",
                virtual_meter_device_info(virtual_meter),
                _virtual_meter_breaker_ids(virtual_meter.id),
            )
            for virtual_meter in new
            for desc in VIRTUAL_METER_DESCRIPTIONS
        )

    _async_discover_virtual_meters()
    entry.async_on_unload(realtime.async_add_listener(_async_discover_virtual_meters))
