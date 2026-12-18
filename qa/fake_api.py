"""A Hybird API for a made-up home, limited to what api/openapi.yaml describes."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
import math
from pathlib import Path
import re
import ssl
from typing import Any

from aiohttp import web
import yaml

CONTRACT = yaml.safe_load(
    (Path(__file__).parent.parent / "api/openapi.yaml").read_text()
)
TOKEN = "qa-token"
CONTROLLER = 10
ALARM = 700

# id: (name, device model, usual power in W, standby power in W)
BREAKERS = {
    101: ("Heat pump", 13, 2100, 35),
    102: ("Car charger", 13, 7300, 4),
    103: ("Oven", 12, 900, 2),
    104: ("Washing machine", 12, 450, 1),
    105: ("Kitchen", 12, 380, 48),
    106: ("Living room", 11, 160, 41),
    107: ("Office", 11, 210, 37),
    108: ("Outdoor lights", 11, 60, 0),
}
# id: (name, rated current in A, phases)
MODELS = {11: ("HB-1P-10", 10, 1), 12: ("HB-1P-16", 16, 1), 13: ("HB-3P-16", 16, 3)}


def _item(item_id: int, **parts: Any) -> dict[str, Any]:
    return {"id": str(item_id), **parts}


def _one(item_id: int | None) -> dict[str, Any]:
    return {"data": None if item_id is None else {"id": str(item_id)}}


class FakeHybird:
    """The home's state, and the server that reports it."""

    def __init__(self) -> None:
        """Initialize with everything switched on and no alarm."""
        self.token = TOKEN
        self.down = False
        self.off: set[int] = set()
        self.power = {key: usual for key, (_, _, usual, _) in BREAKERS.items()}
        self.alarm_on: int | None = None
        self.events: list[dict[str, Any]] = []
        self.refused: list[str] = []
        self._event(901, "breaker_flipped_on", 108, reason="manual_closing")

    def trip(self, breaker_id: int, reason: str) -> None:
        """Switch a breaker off, as its own protection would."""
        self.off.add(breaker_id)
        self.power[breaker_id] = 0
        self._event(
            len(self.events) + 901, "breaker_flipped_off", breaker_id, reason=reason
        )

    def _event(self, event_id: int, kind: str, breaker_id: int, **extra: Any) -> None:
        self.events.insert(
            0,
            _item(
                event_id,
                attributes={
                    "event_type": kind,
                    "created_at": datetime.now(UTC).isoformat(),
                    "panel_id": 50,
                    **extra,
                },
                relationships={
                    "subject": {"data": {"id": str(breaker_id), "type": "breaker"}}
                },
            ),
        )

    def _measurement(self, breaker_id: int) -> dict[str, Any]:
        _, model, _, _ = BREAKERS[breaker_id]
        phases = MODELS[model][2]
        power = self.power[breaker_id]
        values: dict[str, Any] = {
            "device_id": breaker_id,
            "state": "off" if breaker_id in self.off else "on",
            "temperature_c": round(24 + power / 400),
            "leakage_ma": 1,
            "total_active_power_w": power,
            "positive_active_consumption_kwh": round(1000 + breaker_id * 7.3, 3),
        }
        for index, phase in enumerate("abc"):
            used = index < phases
            values[f"phase_{phase}_voltage_v"] = 231.0 if used else None
            values[f"phase_{phase}_current_a"] = (
                round(power / phases / 231, 2) if used else None
            )
        return {"attributes": values}

    def _consumption(self, day: date) -> list[dict[str, Any]]:
        start = datetime(day.year, day.month, day.day, tzinfo=UTC)
        rows = []
        for index in range(96):
            at = start + timedelta(minutes=15 * index)
            if at > datetime.now(UTC):
                break
            busy = max(0.0, math.sin((at.hour - 6) / 24 * 2 * math.pi))
            for breaker_id, (_, _, usual, standby) in BREAKERS.items():
                power = standby + busy * (usual - standby) / 2
                rows.append(
                    {
                        "breaker_id": breaker_id,
                        "measured_15m": at.isoformat(),
                        "consumption_kwh": round(power / 4000, 4),
                        "avg_total_active_power_w": round(power, 1),
                        "max_leakage_ma": 1,
                        "flip_on_count": 0,
                        "flip_off_count": 0,
                    }
                )
        return rows

    def _lists(self) -> dict[str, dict[str, Any]]:
        now = datetime.now(UTC).isoformat()
        health = {"meta": {"status": "healthy", "score": 980}}
        panel_links = {
            "account": _one(1),
            "site": _one(5),
            "controller": _one(CONTROLLER),
            "current_health_report": health,
        }
        device = lambda model: {  # noqa: E731
            "controller": _one(CONTROLLER),
            "device_model": _one(model),
        }
        meter = {
            "device_id": 301,
            "sys_active_power_w": sum(self.power.values()),
            "sys_power_factor": 980,
            "frequency_hz": 50.0,
            "positive_active_consumption_kwh": 25310.4,
        }
        return {
            "/sites.json": {"data": [_item(5, attributes={"name": "Home"})]},
            "/panels.json": {
                "data": [
                    _item(
                        50, attributes={"name": "Main panel"}, relationships=panel_links
                    )
                ]
            },
            "/controllers.json": {
                "data": [
                    _item(
                        CONTROLLER,
                        attributes={
                            "name": "Controller 1",
                            "uuid": "00000000",
                            "last_seen_at": now,
                        },
                    )
                ]
            },
            "/breakers.json": {
                "data": [
                    _item(key, attributes={"name": name}, relationships=device(model))
                    for key, (name, model, _, _) in BREAKERS.items()
                ],
                "included": [self._measurement(key) for key in BREAKERS],
            },
            "/meters.json": {
                "data": [
                    _item(
                        301, attributes={"name": "Grid meter"}, relationships=device(26)
                    )
                ],
                "included": [{"attributes": meter}],
            },
            "/rcds.json": {
                "data": [
                    _item(
                        401, attributes={"name": "Main RCD"}, relationships=device(23)
                    )
                ],
                "included": [{"attributes": {"device_id": 401, "state": "on"}}],
            },
            "/device_models.json": {
                "data": [
                    *(
                        _item(key, attributes={"name": name, "current_rating": rated})
                        for key, (name, rated, _) in MODELS.items()
                    ),
                    _item(23, attributes={"name": "HR-4P-40", "current_rating": 40}),
                    _item(26, attributes={"name": "HM-3P"}),
                ]
            },
            "/breaker_sets.json": {
                "data": [
                    _item(
                        900,
                        attributes={"name": "Kitchen and oven", "virtual_meter": True},
                        relationships={
                            "breakers": {"data": [{"id": "103"}, {"id": "105"}]}
                        },
                    )
                ]
            },
            "/events.json": {"data": self.events},
            "/panels/{id}/events.json": {"data": self.events},
            "/alarms.json": {
                "data": [
                    _item(
                        ALARM,
                        attributes={"name": "High load"},
                        meta={"triggered": self.alarm_on is not None},
                    )
                ]
            },
        }

    def _answer(self, path: str, request: web.Request) -> Any:
        if path == "/principal.json":
            return {}
        if path == "/account.json":
            return {"data": {"id": "1"}}
        if path == "/controllers/{id}/consumption.json":
            return self._consumption(date.fromisoformat(request.query["date"]))
        if path == "/meters/{id}/consumption.json":
            return [
                {
                    "meter_id": 301,
                    "measured_15m": datetime.now(UTC).isoformat(),
                    "consumption_kwh": 2.1,
                    "max_phase_a_current_a": 14.2,
                }
            ]
        if path == "/alarms/{id}/condition_matches.json":
            match = {
                "subject_type": "Device",
                "subject_id": self.alarm_on,
                "triggered_at": datetime.now(UTC).isoformat(),
            }
            return {"data": [{"attributes": match}] if self.alarm_on else []}
        return {"links": {"next": None}, **self._lists()[path]}

    def _refuse(self, request: web.Request, why: str) -> web.Response:
        self.refused.append(f"{request.method} {request.path_qs}: {why}")
        return web.json_response({"error": {"message": why}}, status=400)

    async def handle(self, request: web.Request) -> web.Response:
        """Answer a request, refusing any that the contract does not describe."""
        if self.down:
            return web.json_response({}, status=503)
        if request.headers.get("Authorization") != f"Bearer {self.token}":
            return web.json_response({}, status=401)
        path = request.path.removeprefix("/api/v1")
        path = path if path in CONTRACT["paths"] else re.sub(r"/\d+/", "/{id}/", path)
        operation = CONTRACT["paths"].get(path, {}).get(request.method.lower())
        if operation is None:
            return self._refuse(request, "not in the contract")
        known = {parameter["name"] for parameter in operation["parameters"]}
        if unknown := set(request.query) - known:
            return self._refuse(request, f"unknown parameters {sorted(unknown)}")
        return web.json_response(self._answer(path, request))

    async def start(self, certificate: Path, key: Path) -> tuple[web.AppRunner, int]:
        """Serve on a free port and return it."""
        context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        context.load_cert_chain(certificate, key)
        app = web.Application()
        app.router.add_route("*", "/{path:.*}", self.handle)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", 0, ssl_context=context)  # noqa: S104
        await site.start()
        return runner, runner.addresses[0][1]
