"""A read-only Hybird dashboard generated from the integration's panels.

The dashboard is registered like a YAML dashboard, so it cannot be edited in the UI.
Its config is generated from the current panels, breakers, meters and virtual meters,
and open browsers are told to reload whenever that config changes.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components import frontend
from homeassistant.components.lovelace.const import LOVELACE_DATA, MODE_YAML
from homeassistant.components.lovelace.dashboard import LovelaceConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.json import json_bytes, json_fragment
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN
from .coordinator import HybirdRealtimeCoordinator
from .models import HybirdRealtimeData

type EntityLookup = Callable[[str, str], str | None]

URL_PATH = "hybird"
TITLE = "Hybird"
ICON = "mdi:home-lightning-bolt"
DAYS_TO_SHOW = 30
COLUMNS = 2
FULL_WIDTH = COLUMNS
TILE = {"columns": 6}
HALF = {"columns": 12}
LOAD_BAR = {
    "type": "bar-gauge",
    "min": 0,
    "max": 100,
    "segments": [
        {"from": 0, "color": "#43a047"},
        {"from": 80, "color": "#ffa600"},
        {"from": 100, "color": "#db4437"},
    ],
}


DATA_DASHBOARD: HassKey[HybirdDashboard] = HassKey(f"{DOMAIN}_dashboard")


class HybirdDashboard(LovelaceConfig):
    """Lovelace config generated from the panels of every loaded Hybird entry."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the dashboard."""
        super().__init__(hass, URL_PATH, {"mode": MODE_YAML, "title": TITLE})
        self.sources: list[HybirdRealtimeCoordinator] = []
        self._config: dict[str, Any] = {"title": TITLE, "views": []}

    @property
    def mode(self) -> str:
        """Return the mode, which makes the dashboard read-only in the UI."""
        return MODE_YAML

    async def async_get_info(self) -> dict[str, Any]:
        """Return the config info."""
        return {"mode": self.mode, "views": len(self._config["views"])}

    async def async_load(self, force: bool) -> dict[str, Any]:
        """Return the generated config."""
        return self._config

    async def async_json(self, force: bool) -> json_fragment:
        """Return the generated config as JSON."""
        return json_fragment(json_bytes(self._config))

    @callback
    def async_regenerate(self) -> None:
        """Regenerate the config and tell browsers to reload if it changed."""
        config = generate_dashboard(self.hass, self.sources)
        if config != self._config:
            self._config = config
            self._config_updated()


@callback
def async_add_to_dashboard(
    hass: HomeAssistant, realtime: HybirdRealtimeCoordinator
) -> Callable[[], None] | None:
    """Show an entry's panels on the shared dashboard and return its remover.

    The dashboard is registered with the first entry and removed with the last.
    """
    if LOVELACE_DATA not in hass.data:
        return None
    if (dashboard := hass.data.get(DATA_DASHBOARD)) is None:
        if URL_PATH in hass.data[LOVELACE_DATA].dashboards:
            return None
        dashboard = hass.data[DATA_DASHBOARD] = HybirdDashboard(hass)
        hass.data[LOVELACE_DATA].dashboards[URL_PATH] = dashboard
        frontend.async_register_built_in_panel(
            hass,
            "lovelace",
            frontend_url_path=URL_PATH,
            sidebar_title=TITLE,
            sidebar_icon=ICON,
            config={"mode": MODE_YAML},
            require_admin=False,
        )
    dashboard.sources.append(realtime)
    dashboard.async_regenerate()
    remove_listener = realtime.async_add_listener(dashboard.async_regenerate)

    @callback
    def remove() -> None:
        remove_listener()
        dashboard.sources.remove(realtime)
        if dashboard.sources:
            dashboard.async_regenerate()
            return
        hass.data.pop(DATA_DASHBOARD, None)
        if LOVELACE_DATA in hass.data:
            hass.data[LOVELACE_DATA].dashboards.pop(URL_PATH, None)
        frontend.async_remove_panel(hass, URL_PATH, warn_if_unknown=False)

    return remove


def generate_dashboard(
    hass: HomeAssistant, sources: list[HybirdRealtimeCoordinator]
) -> dict[str, Any]:
    """Build one view per tracked panel, with its meters below its breakers.

    Meters and virtual meters that do not belong to a single tracked panel are
    collected on a separate Meters view.
    """
    registry = er.async_get(hass)
    views: list[dict[str, Any]] = []
    other_meters: list[dict[str, Any]] = []
    paths: set[str] = set()
    for realtime in sources:
        entry_id = realtime.config_entry.entry_id

        def entity_id(
            domain: str, unique_suffix: str, entry_id: str = entry_id
        ) -> str | None:
            return registry.async_get_entity_id(
                domain, DOMAIN, f"{entry_id}_{unique_suffix}"
            )

        meters_by_controller: dict[int | None, list[tuple[str, str]]] = {}
        for controller_id, name, key in _meters(realtime):
            meters_by_controller.setdefault(controller_id, []).append((name, key))

        data = realtime.data
        for controller in data.controllers.values():
            panel = realtime.panel_for_controller(controller.id)
            if panel is None or not realtime.is_tracked(controller.id):
                continue
            path = _unique_path(f"panel-{panel.id}", paths)
            views.append(
                _panel_view(
                    panel.title(data.sites),
                    path,
                    controller.id,
                    data,
                    meters_by_controller.get(controller.id, []),
                    entity_id,
                )
            )
        unplaced = meters_by_controller.get(None, [])
        sections = _meter_sections(unplaced, entity_id)
        if sections:
            other_meters += [*sections, _power_now(_meter_power(unplaced, entity_id))]
    if other_meters:
        views.append(
            {
                "title": "Meters",
                "path": _unique_path("meters", paths),
                "type": "sections",
                "max_columns": COLUMNS,
                "sections": other_meters,
            }
        )
    return {"title": TITLE, "views": views}


def _unique_path(path: str, taken: set[str]) -> str:
    candidate, number = path, 2
    while candidate in taken:
        candidate, number = f"{path}-{number}", number + 1
    taken.add(candidate)
    return candidate


def _meters(
    realtime: HybirdRealtimeCoordinator,
) -> list[tuple[int | None, str, str]]:
    """Return tracked meters and virtual meters with the panel controller they belong to.

    A virtual meter belongs to a controller when all of its breakers do. Meters and
    virtual meters without a single tracked panel controller get None.
    """
    data = realtime.data

    def on_panel(controller_id: int | None) -> int | None:
        if (
            controller_id is None
            or realtime.panel_for_controller(controller_id) is None
        ):
            return None
        return controller_id

    result = [
        (on_panel(meter.controller_id), meter.name, f"meter_{meter.id}")
        for meter in sorted(data.meters.values(), key=lambda m: m.name.casefold())
        if realtime.is_tracked(meter.controller_id)
    ]
    for virtual_meter in sorted(
        realtime.tracked_virtual_meters(), key=lambda v: v.name.casefold()
    ):
        controllers = {
            breaker.controller_id
            for breaker_id in virtual_meter.breaker_ids
            if (breaker := data.breakers.get(breaker_id)) is not None
        }
        result.append(
            (
                on_panel(controllers.pop()) if len(controllers) == 1 else None,
                virtual_meter.name,
                f"breaker_set_{virtual_meter.id}",
            )
        )
    return result


def _named(*pairs: tuple[str | None, str]) -> list[dict[str, str]]:
    """Pair entity ids with short display names, skipping missing entities."""
    return [{"entity": item, "name": name} for item, name in pairs if item is not None]


def _daily_and_hourly(title: str, energy: list[dict[str, str]]) -> list[dict[str, Any]]:
    return [
        {
            "type": "statistics-graph",
            "title": f"{title}, {name}",
            "entities": energy,
            "chart_type": "bar",
            "stat_types": ["change"],
            "period": period,
            "days_to_show": days,
            "grid_options": HALF,
        }
        for name, period, days in (
            ("daily", "day", DAYS_TO_SHOW),
            ("hourly", "hour", 2),
        )
    ]


def _meter_power(
    meters: list[tuple[str, str]], entity_id: EntityLookup
) -> list[dict[str, str]]:
    return _named(
        *((entity_id("sensor", f"{key}_power"), name) for name, key in meters)
    )


def _meter_sections(
    meters: list[tuple[str, str]], entity_id: EntityLookup
) -> list[dict[str, Any]]:
    """Build a section with meter consumption charts."""
    energy = _named(
        *((entity_id("sensor", f"{key}_energy"), name) for name, key in meters)
    )
    if not energy:
        return []
    return [
        {
            "type": "grid",
            "column_span": FULL_WIDTH,
            "cards": [
                {"type": "heading", "heading": "Meter consumption"},
                *_daily_and_hourly("Meters", energy),
            ],
        }
    ]


def _power_now(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "type": "grid",
        "cards": [
            {"type": "heading", "heading": "Power now"},
            {"type": "entities", "entities": rows},
        ],
    }


def _events_markdown(entity: str) -> str:
    """Render a panel's recent events sensor as a list, newest first."""
    return (
        f"{{% for e in state_attr('{entity}', 'events') or [] %}}\n"
        "**{{ as_timestamp(e.time) | timestamp_custom('%-d %b %H:%M') }}**"
        " · {{ e.event }}{% if e.device %} · {{ e.device }}{% endif %}"
        "{% if e.message %}<br>{{ e.message }}{% endif %}"
        "{% if e.reason %}<br>{{ e.reason }}{% endif %}\n\n"
        "{% else %}No recent events.{% endfor %}"
    )


def _panel_view(
    name: str,
    path: str,
    controller_id: int,
    data: HybirdRealtimeData,
    meters: list[tuple[str, str]],
    entity_id: EntityLookup,
) -> dict[str, Any]:
    breakers = sorted(
        (b for b in data.breakers.values() if b.controller_id == controller_id),
        key=lambda b: b.name.casefold(),
    )
    subject = f"controller_{controller_id}"
    status = _named(
        (entity_id("sensor", f"{subject}_total_power"), "Total breaker power"),
        (entity_id("sensor", f"{subject}_total_energy"), "Total breaker energy"),
        (entity_id("sensor", f"{subject}_highest_load"), "Highest load"),
        (entity_id("sensor", f"{subject}_standby_power"), "Standby power"),
        (entity_id("binary_sensor", f"{subject}_alarm"), "Alarm"),
        (entity_id("binary_sensor", f"{subject}_connectivity"), "Connectivity"),
        (entity_id("sensor", f"{subject}_health"), "Health"),
    )
    breaker_load = _named(
        *((entity_id("sensor", f"breaker_{b.id}_load"), b.name) for b in breakers)
    )
    breaker_energy = _named(
        *((entity_id("sensor", f"breaker_{b.id}_energy"), b.name) for b in breakers)
    )
    breaker_power = _named(
        *((entity_id("sensor", f"breaker_{b.id}_power"), b.name) for b in breakers)
    )
    recent_events = entity_id("sensor", f"{subject}_recent_events")
    sections: list[dict[str, Any]] = [
        {
            "type": "grid",
            "column_span": FULL_WIDTH,
            "cards": [
                {"type": "heading", "heading": name},
                *({"type": "tile", **item, "grid_options": TILE} for item in status),
            ],
        }
    ]
    if breaker_load:
        sections.append(
            {
                "type": "grid",
                "column_span": FULL_WIDTH,
                "cards": [
                    {"type": "heading", "heading": "Breaker load"},
                    *(
                        {
                            "type": "tile",
                            **item,
                            "features": [LOAD_BAR],
                            "grid_options": TILE,
                        }
                        for item in breaker_load
                    ),
                ],
            }
        )
    if breaker_energy:
        sections.append(
            {
                "type": "grid",
                "column_span": FULL_WIDTH,
                "cards": [
                    {"type": "heading", "heading": "Breaker consumption"},
                    *_daily_and_hourly("Breakers", breaker_energy),
                ],
            }
        )
    sections.extend(_meter_sections(meters, entity_id))
    meter_power = _meter_power(meters, entity_id)
    if meter_power:
        breaker_power = [
            *breaker_power,
            {"type": "section", "label": "Meters"},
            *meter_power,
        ]
    if breaker_power:
        sections.append(_power_now(breaker_power))
    if recent_events is not None:
        sections.append(
            {
                "type": "grid",
                "cards": [
                    {"type": "heading", "heading": "Events"},
                    {"type": "markdown", "content": _events_markdown(recent_events)},
                ],
            }
        )
    return {
        "title": name,
        "path": path,
        "type": "sections",
        "max_columns": COLUMNS,
        "sections": sections,
    }
