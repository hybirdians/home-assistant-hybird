"""Tests for mapping generated API models to domain objects."""

from __future__ import annotations

from datetime import datetime

from custom_components.hybird import mapping
from custom_components.hybird._generated.models.breaker_list import BreakerList
from custom_components.hybird._generated.models.consumption_15m import Consumption15M
from custom_components.hybird._generated.models.controller_list import ControllerList
from custom_components.hybird._generated.models.device_model_list import DeviceModelList
from custom_components.hybird._generated.models.event_list import EventList
from custom_components.hybird._generated.models.meter_consumption_15m import (
    MeterConsumption15M,
)
from custom_components.hybird._generated.models.meter_list import MeterList
from custom_components.hybird._generated.models.panel_list import PanelList
from custom_components.hybird._generated.models.rcd_list import RcdList
from custom_components.hybird._generated.models.site_list import SiteList

from .conftest import load_fixture


def test_breakers_join_measurement_and_controller_id() -> None:
    """Included measurements are joined and controller_id is an int."""
    breakers = mapping.breakers(
        BreakerList.from_dict(load_fixture("breakers.json")), {}
    )

    assert set(breakers) == {101, 102, 201}
    breaker = breakers[101]
    assert breaker.name == "Workshop Lights"
    assert breaker.controller_id == 10
    assert isinstance(breaker.controller_id, int)
    assert breaker.measurement is not None
    assert breaker.measurement.state == "on"
    assert breaker.measurement.total_active_power_w == 364


def test_breaker_measurement_unset_fields_become_none() -> None:
    """Absent phase B/C fields map to None, not the UNSET sentinel."""
    raw = load_fixture("breakers.json")
    for measurement in raw["included"]:
        for field in ("phase_b_current_a", "phase_c_voltage_v"):
            del measurement["attributes"][field]

    measurement = mapping.breakers(BreakerList.from_dict(raw), {})[101].measurement

    assert measurement.phase_a_current_a == 0.63
    assert measurement.phase_b_current_a is None
    assert measurement.phase_c_voltage_v is None


def test_breaker_load_is_the_highest_phase_of_the_rated_current() -> None:
    """Load compares the most loaded phase with the model's rated current."""
    catalog = mapping.device_models(
        DeviceModelList.from_dict(load_fixture("device_models.json"))
    )
    raw = load_fixture("breakers.json")
    raw["included"][0]["attributes"]["phase_b_current_a"] = -18.0
    raw["data"][2]["relationships"]["device_model"]["data"]["id"] = "999"

    breakers = mapping.breakers(BreakerList.from_dict(raw), catalog)

    assert breakers[101].measurement.load_percent == 90.0
    assert breakers[102].measurement.load_percent == 58.4
    assert breakers[201].measurement.load_percent is None
    assert breakers[201].model is None


def test_breakers_without_included_have_no_measurement() -> None:
    """Breakers map cleanly when no measurements are included."""
    raw = load_fixture("breakers.json")
    raw.pop("included", None)

    breakers = mapping.breakers(BreakerList.from_dict(raw), {})

    assert all(b.measurement is None for b in breakers.values())


def test_meters_and_rcds_map_measurements() -> None:
    """Meter and RCD measurements are joined from included resources."""
    meters = mapping.meters(MeterList.from_dict(load_fixture("meters.json")), {})
    rcds = mapping.rcds(RcdList.from_dict(load_fixture("rcds.json")), {})

    meter = meters[301]
    assert meter.measurement is not None
    assert meter.measurement.sys_active_power_w == 5011.6
    assert meter.measurement.frequency_hz == 50.01
    assert rcds[401].measurement is not None
    assert rcds[401].measurement.state == "on"


def test_controllers_map_identity_fields() -> None:
    """Controllers expose int id and when they were last seen."""
    controllers = mapping.controllers(
        ControllerList.from_dict(load_fixture("controllers.json"))
    )

    controller = controllers[10]
    assert controller.id == 10
    assert controller.name == "Controller a1b2c3d"
    assert isinstance(controller.last_seen_at, datetime)


def test_panels_map_site_controller_and_title() -> None:
    """Panels link site and controller; titles add the site unless already named."""
    sites = mapping.sites(SiteList.from_dict(load_fixture("sites.json")))
    panels = mapping.panels(PanelList.from_dict(load_fixture("panels.json")))

    assert panels[50].name == "Workshop"
    assert (panels[50].site_id, panels[50].controller_id) == (5, 10)
    assert panels[70].controller_id is None
    assert panels[50].title(sites) == "Greenfield Workshop › Workshop"
    assert panels[60].title(sites) == "Greenfield Workshop - Office"


def test_events_extract_subject() -> None:
    """Events expose an int id and the subject type/id from relationships."""
    events = mapping.events(EventList.from_dict(load_fixture("events.json")))

    assert events
    first = events[0]
    assert isinstance(first.id, int)
    assert first.event_type == "breaker_flipped_on"
    assert first.subject_type == "breaker"
    assert first.subject_id == 101


def test_events_carry_trip_reason_and_alarm_text() -> None:
    """Flips say why, alarms say what; either is None when Hybird gives none."""
    events = {
        event.id: (event.reason, event.message)
        for event in mapping.events(EventList.from_dict(load_fixture("events.json")))
    }

    assert events[5001] == (None, None)
    assert events[5002] == ("overcurrent", None)
    assert events[5003] == (None, "breaker 101 current above 16A")


def test_breaker_consumption_keeps_latest_interval() -> None:
    """Reduction keeps the newest 15m interval per breaker."""
    rows = [
        Consumption15M.from_dict(r) for r in load_fixture("controller_consumption.json")
    ]
    expected_latest = max(r.measured_15m for r in rows if r.breaker_id == 101)

    consumption = mapping.breaker_consumption_15m(rows)

    assert consumption[101].measured_15m == expected_latest
    assert consumption[101].consumption_kwh == 0.92


def test_meter_consumption_keeps_latest_interval() -> None:
    """Reduction keeps the newest 15m interval per meter."""
    rows = [
        MeterConsumption15M.from_dict(r) for r in load_fixture("meter_consumption.json")
    ]
    expected_latest = max(r.measured_15m for r in rows if r.meter_id == 301)

    consumption = mapping.meter_consumption_15m(rows)

    assert consumption[301].measured_15m == expected_latest
    assert consumption[301].consumption_kwh == 12.53
