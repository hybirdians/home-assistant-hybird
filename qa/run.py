"""Set the integration up in a real Home Assistant, as a customer would, and use it.

Usage:
    python -m qa.run [VERSION] [--keep]

VERSION is a Home Assistant image tag, `stable` by default, or `oldest` for the oldest
one that hacs.json promises to support. --keep leaves it running until you press Enter.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

from .fake_api import BREAKERS, FakeHybird
from .home_assistant import (
    API_HOST,
    ROOT,
    CheckFailedError,
    HomeAssistant,
    write_certificate,
)

OUTPUT = ROOT / "qa/output"
FLOW = "/api/config/config_entries/flow"
TRIP_AUTOMATION = {
    "alias": "Breaker tripped",
    "use_blueprint": {
        "path": "hybird/breaker_tripped.yaml",
        "input": {"breakers": ["event.washing_machine_events"]},
    },
}


def _expect(actual: Any, expected: Any, what: str) -> None:
    if actual != expected:
        raise CheckFailedError(f"{what}: expected {expected!r}, got {actual!r}")


class Walkthrough:
    """The steps of one run, in order."""

    def __init__(self, ha: HomeAssistant, hybird: FakeHybird, port: int) -> None:
        """Initialize with both sides running."""
        self.ha = ha
        self.hybird = hybird
        self._host = f"{API_HOST}:{port}"
        self._entry_id = ""

    async def _state(self, entity_id: str) -> str | None:
        return (await self.ha.states()).get(entity_id, {}).get("state")

    async def _becomes(self, entity_id: str, expected: str) -> None:
        async def check() -> bool:
            return await self._state(entity_id) == expected

        await self.ha.poll("sensor.oven_power")
        await self.ha.until(f"{entity_id} is {expected}", check)

    async def set_up(self) -> None:
        """Go through the setup dialog, with a wrong token first."""
        flow = await self.ha.call("POST", FLOW, {"handler": "hybird"})
        step = f"{FLOW}/{flow['flow_id']}"
        login = {"host": self._host, "api_token": "wrong"}
        answer = await self.ha.call("POST", step, login)
        _expect(answer["errors"], {"base": "invalid_auth"}, "a wrong token")
        login["api_token"] = self.hybird.token
        answer = await self.ha.call("POST", step, login)
        _expect(answer["step_id"], "panels", "the step after the token")
        answer = await self.ha.call("POST", step, {"panels": ["50"]})
        _expect(answer["type"], "create_entry", "the end of the setup")
        self._entry_id = answer["result"]["entry_id"]

        async def loaded() -> bool:
            return await self._state("sensor.oven_power") == "900"

        await self.ha.until("the entities exist", loaded)

    async def entities(self) -> None:
        """Check what the customer sees right after the setup."""
        states = await self.ha.states()
        for entity_id, expected in {
            "sensor.car_charger_load": "65.8",
            "sensor.main_panel_highest_breaker_load": "65.8",
            "sensor.kitchen_standby_power": "48.0",
            "sensor.main_panel_standby_power": "168.0",
            "sensor.main_panel_total_breaker_power": "11560.0",
            "sensor.main_panel_health": "healthy",
            "sensor.kitchen_and_oven_power": "1280.0",
            "sensor.grid_meter_power": "11560",
            "binary_sensor.oven_state": "on",
            "binary_sensor.main_rcd_state": "on",
            "binary_sensor.oven_alarm": "off",
            "binary_sensor.main_panel_alarm": "off",
            "binary_sensor.main_panel_connectivity": "on",
        }.items():
            _expect(states.get(entity_id, {}).get("state"), expected, entity_id)
        devices = await self.ha.ask("config/device_registry/list")
        oven = next(device for device in devices if device["name"] == "Oven")
        _expect(oven["model_id"], "HB-1P-16", "the oven's model")

    async def dashboards(self) -> None:
        """Check the Hybird dashboard and what was added to the Energy dashboard."""
        config = await self.ha.ask("lovelace/config", url_path="hybird")
        states = await self.ha.states()
        shown = set(re.findall(r'"entity": "([^"]+)"', json.dumps(config)))
        _expect(shown - states.keys(), set(), "dashboard entities that do not exist")
        _expect("sensor.oven_energy" in shown, True, "the oven on the Hybird dashboard")
        energy = await self.ha.ask("energy/get_prefs")
        # The breakers, their panel's total, the meter and the virtual meter.
        _expect(len(energy["device_consumption"]), len(BREAKERS) + 3, "Energy devices")

    async def trip(self) -> None:
        """Trip a breaker and let the blueprint's automation tell about it."""
        await self.ha.call("POST", "/api/config/automation/config/qa", TRIP_AUTOMATION)

        async def automated() -> bool:
            return await self._state("automation.breaker_tripped") == "on"

        async def notified() -> bool:
            notes = await self.ha.ask("persistent_notification/get")
            expected = "Washing machine: tripped on overcurrent."
            return expected in [note["message"] for note in notes]

        await self.ha.until("the automation is loaded", automated)
        self.hybird.trip(104, "overcurrent")
        await self._becomes("binary_sensor.washing_machine_state", "off")
        await self._becomes("sensor.grid_meter_power", "11110")
        await self.ha.until("the automation notifies", notified)

    async def alarm(self) -> None:
        """Let an alarm fire and stop."""
        self.hybird.power[101] = 10500
        self.hybird.alarm_on = 101
        await self._becomes("binary_sensor.heat_pump_alarm", "on")
        panel = (await self.ha.states())["binary_sensor.main_panel_alarm"]
        _expect(
            panel["attributes"]["alarms"][0]["device"],
            "Heat pump",
            "the alarm's device",
        )
        highest = (await self.ha.states())["sensor.main_panel_highest_breaker_load"]
        _expect(highest["attributes"]["breaker"], "Heat pump", "the highest load")
        self.hybird.alarm_on = None
        await self._becomes("binary_sensor.heat_pump_alarm", "off")

    async def diagnostics(self) -> None:
        """Check that the file a customer attaches to an issue names nothing."""
        path = f"/api/diagnostics/config_entry/{self._entry_id}"
        text = json.dumps((await self.ha.call("GET", path))["data"]).lower()
        for secret in (
            self.hybird.token,
            self._host,
            "oven",
            "main panel",
            "main_panel",
        ):
            _expect(secret in text, False, f"{secret!r} in the diagnostics")

    async def outage(self) -> None:
        """Take the API away and bring it back."""
        self.hybird.down = True
        await self._becomes("sensor.oven_power", "unavailable")
        self.hybird.down = False
        await self._becomes("sensor.oven_power", "900")

    async def new_token(self) -> None:
        """Revoke the token and sign in again with a new one."""
        self.hybird.token = "qa-token-2"  # noqa: S105

        async def pending() -> list[str]:
            flows = await self.ha.ask("config_entries/flow/progress")
            return [f["flow_id"] for f in flows if f["context"]["source"] == "reauth"]

        await self.ha.poll("sensor.oven_power")
        await self.ha.until("Home Assistant asks for a new token", pending)
        step = f"{FLOW}/{(await pending())[0]}"
        answer = await self.ha.call("POST", step, {"api_token": self.hybird.token})
        _expect(answer.get("reason"), "reauth_successful", "signing in again")

        async def back() -> bool:
            return await self._state("sensor.oven_power") == "900"

        await self.ha.until("the entities are back", back)

    async def remove(self) -> None:
        """Remove the integration without leaving anything behind."""
        path = f"/api/config/config_entries/entry/{self._entry_id}"
        await self.ha.call("DELETE", path)
        left = [
            entity["entity_id"]
            for entity in await self.ha.ask("config/entity_registry/list")
            if entity["platform"] == "hybird"
        ]
        _expect(left, [], "entities after the removal")
        panels = await self.ha.ask("get_panels")
        _expect("hybird" in panels, False, "the dashboard after the removal")

    def log(self) -> None:
        """Check that nothing went wrong unseen."""
        _expect(self.hybird.refused, [], "requests outside the contract")
        trouble = [
            line
            for line in self.ha.log().splitlines()
            if re.search(r"\b(WARNING|ERROR|CRITICAL)\b", line)
            and "hybird" in line
            # Said about every custom integration, and what the outage and the revoked
            # token are supposed to cause.
            and not re.search(
                r"custom integration hybird which has not been tested"
                r"|Error fetching Hybird Energy Realtime data: .*\(503\)"
                r"|Authentication failed while fetching Hybird Energy Realtime data",
                line,
            )
        ]
        _expect(trouble, [], "the log")


async def run(version: str, keep: bool) -> None:
    """Run every step against one version."""
    hybird = FakeHybird()
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        runner, port = await hybird.start(*write_certificate(folder))
        try:
            async with HomeAssistant(version, folder) as ha:
                info = await ha.call("GET", "/api/config")
                print(f"Home Assistant {info['version']}")
                walk = Walkthrough(ha, hybird, port)
                try:
                    for step in (
                        walk.set_up,
                        walk.entities,
                        walk.dashboards,
                        walk.diagnostics,
                        walk.trip,
                        walk.alarm,
                        walk.outage,
                        walk.new_token,
                    ):
                        await step()
                        print(f"  ok  {step.__name__}")
                    if keep:
                        print(f"{ha.url}  user qa, password qa-password")
                        await asyncio.to_thread(input, "Press Enter to remove it ")
                        await ha.connect()
                    await walk.remove()
                    print("  ok  remove")
                    walk.log()
                    print("  ok  log")
                finally:
                    OUTPUT.mkdir(exist_ok=True)
                    (OUTPUT / f"{version}.log").write_text(ha.log())
        finally:
            await runner.cleanup()


def main() -> int:
    """Run, and report a failure in one line."""
    parser = argparse.ArgumentParser()
    parser.add_argument("version", nargs="?", default="stable")
    parser.add_argument("--keep", action="store_true")
    options = parser.parse_args()
    version = options.version
    if version == "oldest":
        version = json.loads((ROOT / "hacs.json").read_text())["homeassistant"]
    try:
        asyncio.run(run(version, options.keep))
    except CheckFailedError as err:
        print(f"  FAILED  {err}")
        print(f"Home Assistant's log: {OUTPUT / version}.log")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
