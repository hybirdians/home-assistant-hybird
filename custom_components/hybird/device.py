"""Device info helpers for Hybird Energy."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo

from .const import DOMAIN, MANUFACTURER
from .models import Breaker, Controller, Meter, Panel, Rcd, VirtualMeter


def panel_device_info(
    controller: Controller, panel: Panel | None, host: str
) -> DeviceInfo:
    """Build Home Assistant device info for a controller, named after its panel."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"controller_{controller.id}")},
        name=panel.name if panel else controller.name,
        manufacturer=MANUFACTURER,
        model="Panel" if panel else "Controller",
        serial_number=controller.uuid,
        configuration_url=f"https://{host}/panels/{panel.id}"
        if panel
        else f"https://{host}",
    )


def breaker_device_info(breaker: Breaker) -> DeviceInfo:
    """Build Home Assistant device info for a breaker."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"breaker_{breaker.id}")},
        name=breaker.name,
        manufacturer=MANUFACTURER,
        model="Breaker",
        model_id=breaker.model.name if breaker.model else None,
    )


def meter_device_info(meter: Meter) -> DeviceInfo:
    """Build Home Assistant device info for a meter."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"meter_{meter.id}")},
        name=meter.name,
        manufacturer=MANUFACTURER,
        model="Meter",
        model_id=meter.model.name if meter.model else None,
    )


def rcd_device_info(rcd: Rcd) -> DeviceInfo:
    """Build Home Assistant device info for an RCD."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"rcd_{rcd.id}")},
        name=rcd.name,
        manufacturer=MANUFACTURER,
        model="RCD",
        model_id=rcd.model.name if rcd.model else None,
    )


def virtual_meter_device_info(virtual_meter: VirtualMeter) -> DeviceInfo:
    """Build Home Assistant device info for a virtual meter breaker set."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"breaker_set_{virtual_meter.id}")},
        name=virtual_meter.name,
        manufacturer=MANUFACTURER,
        model="Virtual meter",
    )
