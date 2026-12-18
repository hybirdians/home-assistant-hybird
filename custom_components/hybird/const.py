"""Constants for the Hybird Energy integration."""

from homeassistant.const import Platform

DOMAIN = "hybird"
PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.EVENT, Platform.SENSOR]

MANUFACTURER = "Hybird Energy"
REALTIME_POLL_SECONDS = 30
CONSUMPTION_POLL_SECONDS = 900

SUBENTRY_TYPE_PANEL = "panel"
CONF_PANEL_ID = "panel_id"
CONTROLLER_OFFLINE_AFTER_SECONDS = 300

PANEL_HEALTH_STATUSES = ["healthy", "fair", "poor", "critical", "offline"]
RECENT_EVENTS = 10
MAX_EVENT_PAGES = 10

STANDBY_MIN_INTERVALS = 80
"""Of the 96 in a day. With fewer, a quiet period may be missing."""

REASON_TEXTS = {
    "manual_opening_or_short_circuit": "Opened manually or by a short circuit",
    "overvoltage_or_undervoltage": "Tripped on over- or under-voltage",
    "overcurrent": "Tripped on overcurrent",
    "leakage_current": "Tripped on leakage current",
    "remote_command_opening": "Turned off remotely",
    "remote_command_closing": "Turned on remotely",
    "manual_closing": "Turned on manually",
    "automatic_recloser": "Reclosed automatically",
    "unspecified": "Reason not specified",
    "missing": "No reason reported",
}
"""Why a breaker switched, as in translations/en.json."""
