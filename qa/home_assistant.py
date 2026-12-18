"""A throwaway Home Assistant in Docker, driven over its own API."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
import shutil
import subprocess
from typing import Any, Self

import aiohttp

ROOT = Path(__file__).resolve().parent.parent
IMAGE = "ghcr.io/home-assistant/home-assistant"
API_HOST = "host.docker.internal"
CLIENT_ID = "http://localhost/"
CONFIGURATION = """\
frontend:
config:
history:
energy:
diagnostics:
automation: !include automations.yaml
homeassistant:
  time_zone: Europe/Copenhagen
"""


class CheckFailedError(Exception):
    """Home Assistant did not do what it should."""


def _run(*args: str) -> str:
    return subprocess.run(  # noqa: S603
        args, check=True, capture_output=True, text=True
    ).stdout.strip()


def write_certificate(folder: Path) -> tuple[Path, Path]:
    """Make a certificate for the fake API that Home Assistant is told to trust."""
    certificate, key = folder / "api.pem", folder / "api.key"
    _run(
        *("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2"),
        *("-subj", f"/CN={API_HOST}", "-addext", f"subjectAltName=DNS:{API_HOST}"),
        *("-addext", "keyUsage=critical,digitalSignature,keyCertSign"),
        *("-keyout", str(key), "-out", str(certificate)),
    )
    return certificate, key


class HomeAssistant:
    """One container with this repository's integration and blueprints installed."""

    def __init__(self, version: str, folder: Path) -> None:
        """Initialize with the image tag and an empty folder."""
        self.version = version
        self._config = folder / "config"
        self._folder = folder
        self._container = ""
        self._socket_id = 0

    async def __aenter__(self) -> Self:
        """Start, and create the first user."""
        integration = self._config / "custom_components/hybird"
        shutil.copytree(
            ROOT / "custom_components/hybird",
            integration,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        shutil.copytree(
            ROOT / "blueprints/automation/hybird",
            self._config / "blueprints/automation/hybird",
        )
        (self._config / "configuration.yaml").write_text(CONFIGURATION)
        (self._config / "automations.yaml").write_text("[]\n")
        shutil.copy(self._folder / "api.pem", self._config)
        self._container = _run(
            *("docker", "create", "--publish", "127.0.0.1::8123"),
            *("--add-host", f"{API_HOST}:host-gateway"),
            *("--env", "REQUESTS_CA_BUNDLE=/config/api.pem"),
            f"{IMAGE}:{self.version}",
        )
        # Copied, not mounted: what Home Assistant writes there belongs to root.
        _run("docker", "cp", f"{self._config}/.", f"{self._container}:/config")
        _run("docker", "start", self._container)
        self._session = aiohttp.ClientSession()
        try:
            address = _run("docker", "port", self._container, "8123/tcp")
            self.url = f"http://{address.splitlines()[0]}"
            await self._onboard()
            await self.connect()
        except BaseException:
            await self.__aexit__()
            raise
        return self

    async def __aexit__(self, *_: object) -> None:
        """Remove the container."""
        await self._session.close()
        _run("docker", "rm", "--force", "--volumes", self._container)

    async def connect(self) -> None:
        """Open the WebSocket, which Home Assistant closes after a minute of silence."""
        self._socket = await self._session.ws_connect(f"{self.url}/api/websocket")
        await self._socket.receive_json()
        await self._socket.send_json({"type": "auth", "access_token": self.token})
        await self._socket.receive_json()

    async def _onboard(self) -> None:
        await self.until("Home Assistant answers", self._answers, seconds=180)
        user = {"name": "QA", "username": "qa", "password": "qa-password"}
        created = await self.call(
            "POST",
            "/api/onboarding/users",
            user | {"client_id": CLIENT_ID, "language": "en"},
        )
        async with self._session.post(
            f"{self.url}/auth/token",
            data={
                "client_id": CLIENT_ID,
                "grant_type": "authorization_code",
                "code": created["auth_code"],
            },
        ) as response:
            self.token = (await response.json())["access_token"]
        self._session.headers["Authorization"] = f"Bearer {self.token}"
        for step in ("core_config", "analytics"):
            await self.call("POST", f"/api/onboarding/{step}", {})
        await self.call(
            "POST",
            "/api/onboarding/integration",
            {"client_id": CLIENT_ID, "redirect_uri": CLIENT_ID},
        )
        # It answers before it has started, and until then no automation listens.
        await self.until("Home Assistant has started", self._has_started)

    async def _has_started(self) -> bool:
        return (await self.call("GET", "/api/config"))["state"] == "RUNNING"

    async def _answers(self) -> bool:
        try:
            async with self._session.get(f"{self.url}/api/onboarding") as response:
                return response.status == 200
        except aiohttp.ClientError:
            return False

    async def call(self, method: str, path: str, body: Any = None) -> Any:
        """Call the REST API."""
        async with self._session.request(
            method, f"{self.url}{path}", json=body
        ) as response:
            if response.status >= 400:
                raise CheckFailedError(f"{method} {path}: {await response.text()}")
            return await response.json()

    async def ask(self, kind: str, **fields: Any) -> Any:
        """Send a WebSocket command."""
        self._socket_id += 1
        await self._socket.send_json({"id": self._socket_id, "type": kind, **fields})
        while (answer := await self._socket.receive_json())["id"] != self._socket_id:
            pass
        if not answer["success"]:
            raise CheckFailedError(f"{kind}: {answer['error']}")
        return answer["result"]

    async def states(self) -> dict[str, dict[str, Any]]:
        """Return every state by entity id."""
        return {
            state["entity_id"]: state for state in await self.call("GET", "/api/states")
        }

    async def poll(self, entity_id: str) -> None:
        """Have the integration read the API now instead of at its next interval."""
        await self.call(
            "POST",
            "/api/services/homeassistant/update_entity",
            {"entity_id": entity_id},
        )

    async def until(
        self, what: str, check: Callable[[], Any], seconds: float = 45
    ) -> None:
        """Wait for something to become true."""
        async with asyncio.timeout(seconds + 15):
            for _ in range(int(seconds)):
                if await check():
                    return
                await asyncio.sleep(1)
        raise CheckFailedError(f"Waited in vain: {what}")

    def log(self) -> str:
        """Return Home Assistant's log."""
        result = subprocess.run(  # noqa: S603
            ["docker", "logs", self._container],  # noqa: S607
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout + result.stderr
