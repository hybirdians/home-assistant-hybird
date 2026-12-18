"""Map generated API-client models to the integration's domain objects.

The generated client returns JSON:API wire models (nested attributes, string
ids, `UNSET` sentinels for absent fields). This module flattens them into the
plain domain dataclasses the coordinators and entities consume, joining the
`included` measurements to their devices and reducing consumption series to the
latest 15-minute interval per device.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ._generated.models.alarm_condition_match_list import AlarmConditionMatchList
from ._generated.models.alarm_list import AlarmList
from ._generated.models.breaker_list import BreakerList
from ._generated.models.breaker_measurement_attributes import (
    BreakerMeasurementAttributes,
)
from ._generated.models.breaker_set_list import BreakerSetList
from ._generated.models.consumption_15m import Consumption15M
from ._generated.models.controller_list import ControllerList
from ._generated.models.device_model_list import DeviceModelList
from ._generated.models.event_list import EventList
from ._generated.models.meter_consumption_15m import MeterConsumption15M
from ._generated.models.meter_list import MeterList
from ._generated.models.meter_measurement_attributes import MeterMeasurementAttributes
from ._generated.models.panel_list import PanelList
from ._generated.models.rcd_list import RcdList
from ._generated.models.site_list import SiteList
from ._generated.types import Unset
from .models import (
    Breaker,
    BreakerConsumption15m,
    BreakerMeasurement,
    Controller,
    DeviceModel,
    FiringAlarm,
    HybirdEvent,
    Meter,
    MeterConsumption15m,
    MeterMeasurement,
    Panel,
    Rcd,
    RcdMeasurement,
    Site,
    VirtualMeter,
)


def _opt(value: Any) -> Any:
    """Normalize a generated `UNSET` sentinel to `None`."""
    return None if isinstance(value, Unset) else value


def _related_id(relationship: Any) -> int | None:
    """Extract the integer id from a to-one JSON:API relationship."""
    data = _opt(relationship.data)
    if data is None or _opt(data.id) is None:
        return None
    try:
        return int(data.id)
    except TypeError, ValueError:
        return None


def sites(model: SiteList) -> dict[int, Site]:
    """Map a sites list response."""
    return {
        int(item.id): Site(id=int(item.id), name=item.attributes.name.strip())
        for item in model.data
    }


def panels(model: PanelList) -> dict[int, Panel]:
    """Map a panels list response."""
    result: dict[int, Panel] = {}
    for item in model.data:
        health = _opt(item.relationships.current_health_report.meta)
        panel = Panel(
            id=int(item.id),
            name=item.attributes.name.strip(),
            site_id=_related_id(item.relationships.site),
            controller_id=_related_id(item.relationships.controller),
            health_status=health.status if health is not None else None,
            health_score=health.score if health is not None else None,
            account_id=_related_id(item.relationships.account),
        )
        result[panel.id] = panel
    return result


def virtual_meters(breaker_sets: BreakerSetList) -> dict[int, VirtualMeter]:
    """Map breaker sets flagged as virtual meters, with their member breaker ids."""
    result: dict[int, VirtualMeter] = {}
    for item in breaker_sets.data:
        if not item.attributes.virtual_meter:
            continue
        result[int(item.id)] = VirtualMeter(
            id=int(item.id),
            name=item.attributes.name.strip(),
            breaker_ids=tuple(int(b.id) for b in item.relationships.breakers.data),
        )
    return result


def controllers(model: ControllerList) -> dict[int, Controller]:
    """Map a controllers list response."""
    result: dict[int, Controller] = {}
    for item in model.data:
        controller = Controller(
            id=int(item.id),
            name=item.attributes.name.strip(),
            uuid=_opt(item.attributes.uuid),
            last_seen_at=_opt(item.attributes.last_seen_at),
        )
        result[controller.id] = controller
    return result


def device_models(model: DeviceModelList) -> dict[int, DeviceModel]:
    """Map the device model catalog."""
    return {
        int(item.id): DeviceModel(
            id=int(item.id),
            name=item.attributes.name.strip(),
            rated_current_a=_opt(item.attributes.current_rating),
        )
        for item in model.data
    }


def device_model_ids(*lists: BreakerList | MeterList | RcdList) -> set[int]:
    """Return the device models that the listed devices refer to."""
    return {
        model_id
        for devices in lists
        for item in devices.data
        if (model_id := _related_id(item.relationships.device_model)) is not None
    }


def _breaker_measurement(
    a: BreakerMeasurementAttributes, rated_current_a: int | None
) -> BreakerMeasurement:
    currents = (
        a.phase_a_current_a,
        _opt(a.phase_b_current_a),
        _opt(a.phase_c_current_a),
    )
    highest = max(abs(current) for current in currents if current is not None)
    return BreakerMeasurement(
        state=a.state,
        temperature_c=a.temperature_c,
        leakage_ma=a.leakage_ma,
        total_active_power_w=a.total_active_power_w,
        positive_active_consumption_kwh=a.positive_active_consumption_kwh,
        phase_a_voltage_v=a.phase_a_voltage_v,
        phase_a_current_a=currents[0],
        phase_b_voltage_v=_opt(a.phase_b_voltage_v),
        phase_b_current_a=currents[1],
        phase_c_voltage_v=_opt(a.phase_c_voltage_v),
        phase_c_current_a=currents[2],
        load_percent=round(100 * highest / rated_current_a, 1)
        if rated_current_a
        else None,
    )


def _measurement_index(included: Any) -> dict[int, Any]:
    """Index included measurement attributes by device id."""
    if isinstance(included, Unset):
        return {}
    return {m.attributes.device_id: m.attributes for m in included}


def breakers(
    model: BreakerList, catalog: Mapping[int, DeviceModel | None]
) -> dict[int, Breaker]:
    """Map a breakers list response, joining included measurements and models."""
    index = _measurement_index(model.included)
    result: dict[int, Breaker] = {}
    for item in model.data:
        breaker_id = int(item.id)
        attrs = index.get(breaker_id)
        device_model = catalog.get(_related_id(item.relationships.device_model))
        result[breaker_id] = Breaker(
            id=breaker_id,
            name=item.attributes.name.strip(),
            controller_id=_related_id(item.relationships.controller),
            measurement=_breaker_measurement(
                attrs, device_model.rated_current_a if device_model else None
            )
            if attrs is not None
            else None,
            model=device_model,
        )
    return result


def _meter_measurement(a: MeterMeasurementAttributes) -> MeterMeasurement:
    return MeterMeasurement(
        sys_active_power_w=a.sys_active_power_w,
        sys_power_factor=a.sys_power_factor,
        frequency_hz=a.frequency_hz,
        positive_active_consumption_kwh=a.positive_active_consumption_kwh,
    )


def meters(
    model: MeterList, catalog: Mapping[int, DeviceModel | None]
) -> dict[int, Meter]:
    """Map a meters list response, joining included measurements and models."""
    index = _measurement_index(model.included)
    result: dict[int, Meter] = {}
    for item in model.data:
        meter_id = int(item.id)
        attrs = index.get(meter_id)
        result[meter_id] = Meter(
            id=meter_id,
            name=item.attributes.name.strip(),
            controller_id=_related_id(item.relationships.controller),
            measurement=_meter_measurement(attrs) if attrs is not None else None,
            model=catalog.get(_related_id(item.relationships.device_model)),
        )
    return result


def rcds(model: RcdList, catalog: Mapping[int, DeviceModel | None]) -> dict[int, Rcd]:
    """Map an RCDs list response, joining included measurements and models."""
    index = _measurement_index(model.included)
    result: dict[int, Rcd] = {}
    for item in model.data:
        rcd_id = int(item.id)
        attrs = index.get(rcd_id)
        result[rcd_id] = Rcd(
            id=rcd_id,
            name=item.attributes.name.strip(),
            controller_id=_related_id(item.relationships.controller),
            measurement=RcdMeasurement(state=attrs.state)
            if attrs is not None
            else None,
            model=catalog.get(_related_id(item.relationships.device_model)),
        )
    return result


def events(model: EventList) -> list[HybirdEvent]:
    """Map an events list response."""
    result: list[HybirdEvent] = []
    for item in model.data:
        attrs = item.attributes
        subject = _opt(item.relationships.subject)
        subject_data = _opt(subject.data) if subject is not None else None
        result.append(
            HybirdEvent(
                id=int(item.id),
                event_type=attrs.event_type,
                created_at=attrs.created_at,
                subject_type=subject_data.type_ if subject_data is not None else None,
                subject_id=int(subject_data.id) if subject_data is not None else None,
                panel_id=_opt(attrs.panel_id),
                message=_opt(attrs.message)
                or "; ".join(_opt(attrs.messages) or [])
                or None,
                reason=_opt(attrs.reason),
            )
        )
    return result


def triggered_alarms(model: AlarmList) -> dict[int, str]:
    """Return the names of the alarms that are firing, by alarm id."""
    return {
        int(item.id): item.attributes.name.strip()
        for item in model.data
        if item.meta.triggered
    }


def firing_alarms(name: str, matches: AlarmConditionMatchList) -> list[FiringAlarm]:
    """Map the devices and controllers that one alarm is firing for."""
    return [
        FiringAlarm(
            name=name,
            subject_type=item.attributes.subject_type.lower(),
            subject_id=item.attributes.subject_id,
            triggered_at=item.attributes.triggered_at,
        )
        for item in matches.data
    ]


def breaker_consumption_15m(
    rows: list[Consumption15M],
) -> dict[int, BreakerConsumption15m]:
    """Reduce breaker consumption rows to the latest interval per breaker."""
    latest: dict[int, Consumption15M] = {}
    for row in rows:
        current = latest.get(row.breaker_id)
        if current is None or row.measured_15m > current.measured_15m:
            latest[row.breaker_id] = row
    return {
        breaker_id: BreakerConsumption15m(
            measured_15m=row.measured_15m,
            consumption_kwh=row.consumption_kwh,
            avg_total_active_power_w=row.avg_total_active_power_w,
            max_leakage_ma=row.max_leakage_ma,
            flip_on_count=row.flip_on_count,
            flip_off_count=row.flip_off_count,
        )
        for breaker_id, row in latest.items()
    }


def meter_consumption_15m(
    rows: list[MeterConsumption15M],
) -> dict[int, MeterConsumption15m]:
    """Reduce meter consumption rows to the latest interval per meter."""
    latest: dict[int, MeterConsumption15M] = {}
    for row in rows:
        current = latest.get(row.meter_id)
        if current is None or row.measured_15m > current.measured_15m:
            latest[row.meter_id] = row
    return {
        meter_id: MeterConsumption15m(
            measured_15m=row.measured_15m,
            consumption_kwh=row.consumption_kwh,
            max_phase_a_current_a=row.max_phase_a_current_a,
        )
        for meter_id, row in latest.items()
    }
