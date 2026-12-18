"""Diagnostics for a Hybird Energy entry, without names, addresses or credentials."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import HybirdConfigEntry
from .const import SUBENTRY_TYPE_PANEL

TO_REDACT = {"name", "uuid"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: HybirdConfigEntry
) -> dict[str, Any]:
    """Return what Hybird last reported, and whether the polls succeed."""
    runtime = entry.runtime_data
    realtime = asdict(runtime.realtime.data)
    del realtime["new_events"]
    return async_redact_data(
        {
            "entry": {
                "version": entry.version,
                "minor_version": entry.minor_version,
                "panels": len(entry.get_subentries_of_type(SUBENTRY_TYPE_PANEL)),
            },
            "realtime_poll_succeeded": runtime.realtime.last_update_success,
            "consumption_poll_succeeded": runtime.consumption.last_update_success,
            "realtime": realtime,
            "panel_standby_w": runtime.consumption.data.panel_standby_w,
        },
        TO_REDACT,
    )
