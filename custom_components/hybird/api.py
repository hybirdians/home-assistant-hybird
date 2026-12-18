"""API client for the Hybird Energy API.

Thin facade over the generated `_generated` package. It keeps the integration's
method names and exception taxonomy stable while delegating transport to the
generated httpx client and returning generated typed models.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant
from homeassistant.helpers.httpx_client import create_async_httpx_client
import httpx

from ._generated.api.account import get_account
from ._generated.api.alarms import list_alarm_condition_matches, list_alarms
from ._generated.api.breaker_sets import list_breaker_sets
from ._generated.api.breakers import list_breakers
from ._generated.api.controllers import get_controller_consumption, list_controllers
from ._generated.api.device_models import list_device_models
from ._generated.api.events import list_events
from ._generated.api.meters import get_meter_consumption, list_meters
from ._generated.api.panels import list_panel_events, list_panels
from ._generated.api.rcds import list_rcds
from ._generated.api.sites import list_sites
from ._generated.client import Client
from ._generated.models.get_controller_consumption_resolution import (
    GetControllerConsumptionResolution,
)
from ._generated.models.get_meter_consumption_resolution import (
    GetMeterConsumptionResolution,
)
from ._generated.models.list_breakers_include_item import ListBreakersIncludeItem
from ._generated.models.list_device_models_filterdevice_type_item import (
    ListDeviceModelsFilterdeviceTypeItem,
)
from ._generated.models.list_meters_include_item import ListMetersIncludeItem
from ._generated.models.list_rcds_include_item import ListRcdsIncludeItem
from ._generated.types import UNSET, Unset
from .const import RECENT_EVENTS

if TYPE_CHECKING:
    from datetime import date

    from ._generated.models.account_item import AccountItem
    from ._generated.models.alarm_condition_match_list import AlarmConditionMatchList
    from ._generated.models.alarm_list import AlarmList
    from ._generated.models.breaker_list import BreakerList
    from ._generated.models.breaker_set_list import BreakerSetList
    from ._generated.models.consumption_15m import Consumption15M
    from ._generated.models.controller_list import ControllerList
    from ._generated.models.device_model_list import DeviceModelList
    from ._generated.models.event_list import EventList
    from ._generated.models.meter_consumption_15m import MeterConsumption15M
    from ._generated.models.meter_list import MeterList
    from ._generated.models.panel_list import PanelList
    from ._generated.models.rcd_list import RcdList
    from ._generated.models.site_list import SiteList
    from ._generated.types import Response

_PAGE_SIZE = 1000
_EVENTS_PAGE_SIZE = 100
_MAX_PAGES = 100


def has_next_page(model: object) -> bool:
    """Return whether a list response links to a further page."""
    links = getattr(model, "links", UNSET)
    return not isinstance(links, Unset) and bool(getattr(links, "next_", None))


class HybirdApiError(Exception):
    """Base exception for Hybird API errors."""


class HybirdAuthError(HybirdApiError):
    """Authentication failed."""


class HybirdConnectionError(HybirdApiError):
    """Connection to the API failed."""


class HybirdApiClient:
    """Async client for the Hybird Energy customer API."""

    def __init__(self, hass: HomeAssistant, host: str, api_token: str) -> None:
        """Initialize the API client with a Home Assistant managed httpx client."""
        base_url = f"https://{host}/api/v1"
        # HA manages this client's lifecycle and closes it on shutdown; do not
        # close it here (the helper wraps aclose() in a no-op warning).
        httpx_client = create_async_httpx_client(
            hass,
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_token}"},
        )
        self._client = Client(base_url=base_url)
        self._client.set_async_httpx_client(httpx_client)

    async def _send[T](self, request: Awaitable[Response[T]]) -> T:
        """Await a generated endpoint call and translate transport/status errors."""
        try:
            response = await request
        except httpx.TimeoutException as err:
            raise HybirdConnectionError("Timeout connecting to Hybird API") from err
        except httpx.HTTPError as err:
            raise HybirdConnectionError(
                f"Error connecting to Hybird API: {err}"
            ) from err
        except (ValueError, KeyError, TypeError, AttributeError) as err:
            raise HybirdApiError(f"Invalid response from Hybird API: {err}") from err
        if response.status_code == 401:
            raise HybirdAuthError("Invalid authentication")
        if response.status_code != 200:
            raise HybirdApiError(f"API request failed ({response.status_code})")
        return response.parsed

    async def _send_all_pages[T](
        self, request: Callable[[int], Awaitable[Response[T]]]
    ) -> T:
        """Fetch every page of a list endpoint and combine data and included."""
        result = await self._send(request(1))
        page = result
        for number in range(2, _MAX_PAGES + 1):
            if not has_next_page(page):
                break
            page = await self._send(request(number))
            result.data.extend(page.data)
            included = getattr(page, "included", UNSET)
            if isinstance(included, list):
                if isinstance(result.included, list):
                    result.included.extend(included)
                else:
                    result.included = included
        return result

    async def async_get_account(self) -> AccountItem:
        """Fetch the account the API token belongs to."""
        return await self._send(get_account.asyncio_detailed(client=self._client))

    async def async_get_sites(self) -> SiteList:
        """Fetch all sites."""
        return await self._send_all_pages(
            lambda page: list_sites.asyncio_detailed(
                client=self._client, pagesize=_PAGE_SIZE, pagenumber=page
            )
        )

    async def async_get_panels(self) -> PanelList:
        """Fetch all panels."""
        return await self._send_all_pages(
            lambda page: list_panels.asyncio_detailed(
                client=self._client, pagesize=_PAGE_SIZE, pagenumber=page
            )
        )

    async def async_get_panel_events(self, panel_id: int) -> EventList:
        """Fetch the most recent events inside a panel."""
        return await self._send(
            list_panel_events.asyncio_detailed(
                panel_id, client=self._client, pagesize=RECENT_EVENTS
            )
        )

    async def async_get_controllers(self) -> ControllerList:
        """Fetch all controllers."""
        return await self._send_all_pages(
            lambda page: list_controllers.asyncio_detailed(
                client=self._client, pagesize=_PAGE_SIZE, pagenumber=page
            )
        )

    async def async_get_breakers(self) -> BreakerList:
        """Fetch all breakers with their latest measurements."""
        return await self._send_all_pages(
            lambda page: list_breakers.asyncio_detailed(
                client=self._client,
                pagesize=_PAGE_SIZE,
                pagenumber=page,
                include=[ListBreakersIncludeItem.LATEST_MEASUREMENT],
            )
        )

    async def async_get_meters(self) -> MeterList:
        """Fetch all meters with their latest measurements."""
        return await self._send_all_pages(
            lambda page: list_meters.asyncio_detailed(
                client=self._client,
                pagesize=_PAGE_SIZE,
                pagenumber=page,
                include=[ListMetersIncludeItem.LATEST_MEASUREMENT],
            )
        )

    async def async_get_rcds(self) -> RcdList:
        """Fetch all RCDs with their latest measurements."""
        return await self._send_all_pages(
            lambda page: list_rcds.asyncio_detailed(
                client=self._client,
                pagesize=_PAGE_SIZE,
                pagenumber=page,
                include=[ListRcdsIncludeItem.LATEST_MEASUREMENT],
            )
        )

    async def async_get_device_models(self) -> DeviceModelList:
        """Fetch the catalog of the device models that can sit in a panel."""
        return await self._send_all_pages(
            lambda page: list_device_models.asyncio_detailed(
                client=self._client,
                pagesize=_PAGE_SIZE,
                pagenumber=page,
                filterdevice_type=list(ListDeviceModelsFilterdeviceTypeItem),
            )
        )

    async def async_get_alarms(self) -> AlarmList:
        """Fetch the account's alarms, with whether each is firing."""
        return await self._send_all_pages(
            lambda page: list_alarms.asyncio_detailed(
                client=self._client, pagesize=_PAGE_SIZE, pagenumber=page
            )
        )

    async def async_get_alarm_matches(self, alarm_id: int) -> AlarmConditionMatchList:
        """Fetch the devices and controllers an alarm is firing for."""
        return await self._send(
            list_alarm_condition_matches.asyncio_detailed(alarm_id, client=self._client)
        )

    async def async_get_breaker_sets(self) -> BreakerSetList:
        """Fetch all breaker sets."""
        return await self._send_all_pages(
            lambda page: list_breaker_sets.asyncio_detailed(
                client=self._client, pagesize=_PAGE_SIZE, pagenumber=page
            )
        )

    async def async_get_events(self, *, account_id: int | None, page: int) -> EventList:
        """Fetch a page of an account's events, newest first; None is the own one."""
        return await self._send(
            list_events.asyncio_detailed(
                client=self._client,
                pagesize=_EVENTS_PAGE_SIZE,
                pagenumber=page,
                filteraccount_id=UNSET if account_id is None else account_id,
            )
        )

    async def async_get_controller_consumption(
        self, controller_id: int, day: date
    ) -> list[Consumption15M]:
        """Fetch a UTC day of 15-minute consumption data for a controller."""
        return await self._send(
            get_controller_consumption.asyncio_detailed(
                controller_id,
                client=self._client,
                resolution=GetControllerConsumptionResolution.VALUE_0,
                date=day,
            )
        )

    async def async_get_meter_consumption(
        self, meter_id: int
    ) -> list[MeterConsumption15M]:
        """Fetch 15-minute consumption data for a meter."""
        return await self._send(
            get_meter_consumption.asyncio_detailed(
                meter_id,
                client=self._client,
                resolution=GetMeterConsumptionResolution.VALUE_0,
            )
        )
