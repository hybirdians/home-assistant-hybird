"""Tests for the Hybird Energy API client facade."""

from __future__ import annotations

from copy import deepcopy
from datetime import date

from homeassistant.core import HomeAssistant
import httpx
import pytest
import respx

from custom_components.hybird._generated.models.breaker_list import BreakerList
from custom_components.hybird.api import (
    HybirdApiClient,
    HybirdApiError,
    HybirdAuthError,
    HybirdConnectionError,
)

from .conftest import load_fixture

BASE_URL = "https://api.hybird.energy/api/v1"
ERROR_BODY = {"error": {"code": "error", "message": "boom"}}


@pytest.fixture
def client(hass: HomeAssistant) -> HybirdApiClient:
    """Create an API client backed by a Home Assistant httpx client."""
    return HybirdApiClient(hass, "api.hybird.energy", "test-token")


@respx.mock
async def test_get_breakers_sends_bearer_include_and_page_size(
    client: HybirdApiClient,
) -> None:
    """Breakers are requested with Bearer auth, include and JSON:API page size."""
    route = respx.get(f"{BASE_URL}/breakers.json").mock(
        return_value=httpx.Response(200, json=load_fixture("breakers.json"))
    )

    result = await client.async_get_breakers()

    assert isinstance(result, BreakerList)
    request = route.calls.last.request
    assert request.headers["Authorization"] == "Bearer test-token"
    assert request.url.params["include"] == "latest_measurement"
    assert request.url.params["page[size]"] == "1000"


@respx.mock
async def test_auth_error_on_401(client: HybirdApiClient) -> None:
    """A 401 response raises HybirdAuthError."""
    respx.get(f"{BASE_URL}/breakers.json").mock(
        return_value=httpx.Response(401, json=ERROR_BODY)
    )

    with pytest.raises(HybirdAuthError):
        await client.async_get_breakers()


@respx.mock
async def test_api_error_on_500(client: HybirdApiClient) -> None:
    """A non-2xx response raises HybirdApiError."""
    respx.get(f"{BASE_URL}/breakers.json").mock(
        return_value=httpx.Response(500, json=ERROR_BODY)
    )

    with pytest.raises(HybirdApiError):
        await client.async_get_breakers()


@respx.mock
async def test_timeout_raises_connection_error(client: HybirdApiClient) -> None:
    """A request timeout raises HybirdConnectionError."""
    respx.get(f"{BASE_URL}/breakers.json").mock(side_effect=httpx.TimeoutException("t"))

    with pytest.raises(HybirdConnectionError):
        await client.async_get_breakers()


@respx.mock
async def test_transport_error_raises_connection_error(client: HybirdApiClient) -> None:
    """A network error raises HybirdConnectionError."""
    respx.get(f"{BASE_URL}/breakers.json").mock(side_effect=httpx.ConnectError("x"))

    with pytest.raises(HybirdConnectionError):
        await client.async_get_breakers()


@respx.mock
async def test_controller_consumption_returns_list_with_resolution(
    client: HybirdApiClient,
) -> None:
    """Controller consumption is requested at 15m resolution and returns a list."""
    route = respx.get(f"{BASE_URL}/controllers/10/consumption.json").mock(
        return_value=httpx.Response(
            200, json=load_fixture("controller_consumption.json")
        )
    )

    result = await client.async_get_controller_consumption(10, date(2026, 3, 19))

    assert isinstance(result, list)
    params = route.calls.last.request.url.params
    assert (params["resolution"], params["date"]) == ("15m", "2026-03-19")


@respx.mock
async def test_malformed_body_raises_api_error(client: HybirdApiClient) -> None:
    """A 200 response the model cannot deserialize raises HybirdApiError."""
    respx.get(f"{BASE_URL}/breakers.json").mock(
        return_value=httpx.Response(200, json={"unexpected": "shape"})
    )

    with pytest.raises(HybirdApiError):
        await client.async_get_breakers()


@respx.mock
async def test_list_follows_next_links(client: HybirdApiClient) -> None:
    """Every page of a list is fetched and combined, including side-loaded data."""
    raw = load_fixture("breakers.json")
    first, second = deepcopy(raw), deepcopy(raw)
    first["data"], second["data"] = raw["data"][:1], raw["data"][1:]
    first["included"], second["included"] = raw["included"][:1], raw["included"][1:]
    first["links"]["next"] = "/api/v1/breakers.json?page[number]=2"
    second["links"]["next"] = None

    def page(request: httpx.Request) -> httpx.Response:
        number = request.url.params.get("page[number]", "1")
        return httpx.Response(200, json=first if number == "1" else second)

    respx.get(f"{BASE_URL}/breakers.json").mock(side_effect=page)

    result = await client.async_get_breakers()

    assert [b.id for b in result.data] == [b["id"] for b in raw["data"]]
    assert len(result.included) == len(raw["included"])
