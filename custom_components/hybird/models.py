"""Domain models for the Hybird Energy integration.

These plain dataclasses are the flattened shapes the coordinators and entities
consume. Generated API-client models are converted into them in `mapping.py`.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Site:
    """A physical installation site."""

    id: int
    name: str


@dataclass
class Panel:
    """A physical electrical panel, operated by at most one controller."""

    id: int
    name: str
    site_id: int | None
    controller_id: int | None
    health_status: str | None = None
    health_score: int | None = None
    account_id: int | None = None

    def title(self, sites: dict[int, Site]) -> str:
        """Return the panel name, prefixed by its site unless already included."""
        site = sites.get(self.site_id) if self.site_id is not None else None
        if site is None or site.name.casefold() in self.name.casefold():
            return self.name
        return f"{site.name} › {self.name}"


@dataclass
class VirtualMeter:
    """A breaker set flagged as a virtual meter, summing its member breakers."""

    id: int
    name: str
    breaker_ids: tuple[int, ...]


@dataclass
class Controller:
    """A breaker panel controller."""

    id: int
    name: str
    uuid: str | None = None
    last_seen_at: datetime | None = None


@dataclass
class DeviceModel:
    """A product in Hybird's catalog."""

    id: int
    name: str
    rated_current_a: int | None = None


@dataclass
class BreakerMeasurement:
    """Real-time measurement data for a breaker."""

    state: str | None = None
    temperature_c: float | None = None
    leakage_ma: float | None = None
    total_active_power_w: float | None = None
    positive_active_consumption_kwh: float | None = None
    phase_a_voltage_v: float | None = None
    phase_a_current_a: float | None = None
    phase_b_voltage_v: float | None = None
    phase_b_current_a: float | None = None
    phase_c_voltage_v: float | None = None
    phase_c_current_a: float | None = None
    load_percent: float | None = None


@dataclass
class Breaker:
    """A circuit breaker."""

    id: int
    name: str
    controller_id: int | None
    measurement: BreakerMeasurement | None = None
    model: DeviceModel | None = None


@dataclass
class MeterMeasurement:
    """Real-time measurement data for a meter."""

    sys_active_power_w: float | None = None
    sys_power_factor: int | None = None
    frequency_hz: float | None = None
    positive_active_consumption_kwh: float | None = None


@dataclass
class Meter:
    """An energy meter."""

    id: int
    name: str
    controller_id: int | None
    measurement: MeterMeasurement | None = None
    model: DeviceModel | None = None


@dataclass
class RcdMeasurement:
    """Real-time measurement data for an RCD."""

    state: str | None = None


@dataclass
class Rcd:
    """A residual current device."""

    id: int
    name: str
    controller_id: int | None
    measurement: RcdMeasurement | None = None
    model: DeviceModel | None = None


@dataclass
class HybirdEvent:
    """An event from the Hybird system."""

    id: int
    event_type: str
    created_at: datetime
    subject_type: str | None = None
    subject_id: int | None = None
    panel_id: int | None = None
    message: str | None = None
    reason: str | None = None


@dataclass
class FiringAlarm:
    """One device or controller that a Hybird alarm is firing for right now."""

    name: str
    subject_type: str
    subject_id: int
    triggered_at: datetime


@dataclass
class BreakerConsumption15m:
    """15-minute consumption aggregate for a breaker."""

    measured_15m: datetime
    consumption_kwh: float
    avg_total_active_power_w: float | None = None
    max_leakage_ma: float | None = None
    flip_on_count: int = 0
    flip_off_count: int = 0
    standby_power_w: float | None = None


@dataclass
class MeterConsumption15m:
    """15-minute consumption aggregate for a meter."""

    measured_15m: datetime
    consumption_kwh: float
    max_phase_a_current_a: float | None = None


@dataclass
class HybirdRealtimeData:
    """Container for all realtime data from the Hybird API."""

    sites: dict[int, Site]
    panels: dict[int, Panel]
    controllers: dict[int, Controller]
    breakers: dict[int, Breaker]
    meters: dict[int, Meter]
    rcds: dict[int, Rcd]
    virtual_meters: dict[int, VirtualMeter]
    new_events: list[HybirdEvent]
    alarms: list[FiringAlarm] | None
    """None until the alarms have been read once."""


@dataclass
class HybirdConsumptionData:
    """Container for consumption aggregate data."""

    breaker_consumption: dict[int, BreakerConsumption15m]
    meter_consumption: dict[int, MeterConsumption15m]
    panels: dict[int, Panel]
    panel_events: dict[int, list[HybirdEvent]]
    panel_standby_w: dict[int, float | None]
    """Standby power by controller id."""


def sum_breakers(
    breakers: dict[int, Breaker], breaker_ids: Iterable[int], attr: str
) -> float | None:
    """Sum a measurement across breakers, or None unless every breaker reports it.

    A partial sum would make a total_increasing counter drop and then jump back,
    which Home Assistant would record as a reset followed by a consumption spike.
    """
    total = 0.0
    found = False
    for breaker_id in breaker_ids:
        breaker = breakers.get(breaker_id)
        measurement = breaker.measurement if breaker is not None else None
        value = getattr(measurement, attr) if measurement is not None else None
        if value is None:
            return None
        total += value
        found = True
    return round(total, 3) if found else None
