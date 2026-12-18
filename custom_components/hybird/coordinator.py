"""DataUpdateCoordinators for Hybird Energy."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import mapping
from .api import HybirdApiClient, HybirdApiError, HybirdAuthError, has_next_page
from .const import (
    CONF_PANEL_ID,
    CONSUMPTION_POLL_SECONDS,
    DOMAIN,
    MAX_EVENT_PAGES,
    REALTIME_POLL_SECONDS,
    SUBENTRY_TYPE_PANEL,
)
from .models import (
    BreakerConsumption15m,
    DeviceModel,
    FiringAlarm,
    HybirdConsumptionData,
    HybirdEvent,
    HybirdRealtimeData,
    Panel,
    Site,
    VirtualMeter,
)
from .standby import StandbyTracker

if TYPE_CHECKING:
    from ._generated.models.breaker_list import BreakerList
    from ._generated.models.meter_list import MeterList
    from ._generated.models.rcd_list import RcdList

_LOGGER = logging.getLogger(__name__)


class HybirdRealtimeCoordinator(DataUpdateCoordinator[HybirdRealtimeData]):
    """Coordinator for real-time breaker/meter/RCD measurements."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        client: HybirdApiClient,
    ) -> None:
        """Initialize the realtime coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name="Hybird Energy Realtime",
            config_entry=config_entry,
            update_interval=timedelta(seconds=REALTIME_POLL_SECONDS),
        )
        self.client = client
        self._last_event_ids: dict[int | None, int] = {}
        self._device_models: dict[int, DeviceModel | None] = {}

    async def _async_setup(self) -> None:
        """Load sites, panels and virtual meters (refreshed every 15 minutes)."""
        try:
            raw_account, raw_sites, raw_panels = await asyncio.gather(
                self.client.async_get_account(),
                self.client.async_get_sites(),
                self.client.async_get_panels(),
            )
        except HybirdAuthError as err:
            raise ConfigEntryAuthFailed from err
        except HybirdApiError as err:
            raise UpdateFailed(
                f"Error fetching topology from Hybird API: {err}"
            ) from err

        virtual_meters: dict[int, VirtualMeter] | None = None
        try:
            virtual_meters = mapping.virtual_meters(
                await self.client.async_get_breaker_sets()
            )
        except HybirdAuthError as err:
            raise ConfigEntryAuthFailed from err
        except HybirdApiError as err:
            _LOGGER.warning("Failed to fetch breaker sets, skipping: %s", err)

        self._account_id = int(raw_account.data.id)
        self._sites = mapping.sites(raw_sites)
        self.virtual_meters_read = virtual_meters is not None
        self.update_topology(mapping.panels(raw_panels), virtual_meters or {})

    def update_topology(
        self,
        panels: dict[int, Panel] | None,
        virtual_meters: dict[int, VirtualMeter] | None,
        sites: dict[int, Site] | None = None,
    ) -> None:
        """Replace the panels, virtual meters and sites used from the next poll on.

        None keeps the current value.
        """
        if sites is not None:
            self._sites = sites
        if panels is not None:
            self._panels = panels
            self._panel_by_controller = {
                panel.controller_id: panel
                for panel in panels.values()
                if panel.controller_id is not None
            }
        if virtual_meters is not None:
            self._virtual_meters = virtual_meters

    def tracking_signature(
        self,
    ) -> tuple[tuple[tuple[int, str | None], ...], frozenset[int]]:
        """Return what is tracked: controllers with their subentry, and virtual meters.

        Entities are only added as things appear, so a change here needs a reload
        to remove what is no longer tracked.
        """
        data = self.data
        controllers = tuple(
            sorted(
                (controller_id, self.subentry_id(controller_id))
                for controller_id in data.controllers
                if self.is_tracked(controller_id)
            )
        )
        return controllers, frozenset(vm.id for vm in self.tracked_virtual_meters())

    def device_controllers(self) -> dict[str, int | None]:
        """Return the controller of each controller, breaker, meter and RCD.

        The keys are the identifiers of their devices.
        """
        data = self.data
        controller_of: dict[str, int | None] = {
            f"controller_{controller_id}": controller_id
            for controller_id in data.controllers
        }
        for kind, devices in (
            ("breaker", data.breakers),
            ("meter", data.meters),
            ("rcd", data.rcds),
        ):
            controller_of.update(
                (f"{kind}_{device.id}", device.controller_id)
                for device in devices.values()
            )
        return controller_of

    def panel_for_controller(self, controller_id: int | None) -> Panel | None:
        """Return the panel operated by a controller, if any."""
        return self._panel_by_controller.get(controller_id)

    def has_alarms(self, controller_id: int | None) -> bool:
        """Return whether the alarms read cover the devices on a controller.

        The API lists the alarms of the token's own account only, not those of other
        accounts that share a panel with it.
        """
        panel = self.panel_for_controller(controller_id)
        return panel is not None and panel.account_id == self._account_id

    def _panel_subentry_ids(self) -> dict[int, str]:
        return {
            subentry.data[CONF_PANEL_ID]: subentry.subentry_id
            for subentry in self.config_entry.get_subentries_of_type(
                SUBENTRY_TYPE_PANEL
            )
        }

    def is_tracked(self, controller_id: int | None) -> bool:
        """Return whether devices on a controller should be set up.

        Controllers on a panel are tracked only when that panel has a subentry;
        controllers without a panel are always tracked.
        """
        panel = self.panel_for_controller(controller_id)
        return panel is None or panel.id in self._panel_subentry_ids()

    def tracked_virtual_meters(self) -> list[VirtualMeter]:
        """Return virtual meters with no breakers on untracked controllers.

        A member breaker missing from the latest poll does not disqualify the
        virtual meter, but at least one member must be known.
        """
        data = self.data
        tracked = []
        for virtual_meter in data.virtual_meters.values():
            members = [
                breaker
                for breaker_id in virtual_meter.breaker_ids
                if (breaker := data.breakers.get(breaker_id)) is not None
            ]
            if members and all(self.is_tracked(b.controller_id) for b in members):
                tracked.append(virtual_meter)
        return tracked

    def subentry_id(self, controller_id: int | None) -> str | None:
        """Return the subentry that devices on a controller belong to."""
        panel = self.panel_for_controller(controller_id)
        if panel is None:
            return None
        return self._panel_subentry_ids().get(panel.id)

    async def _async_update_data(self) -> HybirdRealtimeData:
        """Fetch controllers and latest device measurements."""
        try:
            (
                raw_controllers,
                raw_breakers,
                raw_meters,
                raw_rcds,
            ) = await asyncio.gather(
                self.client.async_get_controllers(),
                self.client.async_get_breakers(),
                self.client.async_get_meters(),
                self.client.async_get_rcds(),
            )
        except HybirdAuthError as err:
            raise ConfigEntryAuthFailed from err
        except HybirdApiError as err:
            raise UpdateFailed(f"Error communicating with Hybird API: {err}") from err

        await self._async_load_device_models(raw_breakers, raw_meters, raw_rcds)
        new_events, alarms = await asyncio.gather(
            self._async_fetch_and_fire_events(), self._async_fetch_alarms()
        )

        return HybirdRealtimeData(
            sites=self._sites,
            panels=self._panels,
            controllers=mapping.controllers(raw_controllers),
            breakers=mapping.breakers(raw_breakers, self._device_models),
            meters=mapping.meters(raw_meters, self._device_models),
            rcds=mapping.rcds(raw_rcds, self._device_models),
            virtual_meters=self._virtual_meters,
            new_events=new_events,
            alarms=alarms,
        )

    async def _async_load_device_models(
        self, *devices: BreakerList | MeterList | RcdList
    ) -> None:
        """Read the model catalog when a device has a model not seen before."""
        wanted = mapping.device_model_ids(*devices)
        if wanted <= self._device_models.keys():
            return
        try:
            catalog = mapping.device_models(await self.client.async_get_device_models())
        except HybirdAuthError as err:
            raise ConfigEntryAuthFailed from err
        except HybirdApiError as err:
            _LOGGER.debug("Failed to fetch device models: %s", err)
            return
        self._device_models = {**dict.fromkeys(wanted), **catalog}

    async def _async_fetch_alarms(self) -> list[FiringAlarm] | None:
        """Fetch what the account's alarms are firing for, keeping the last on failure."""
        try:
            triggered = mapping.triggered_alarms(await self.client.async_get_alarms())
            matches = await asyncio.gather(
                *(
                    self.client.async_get_alarm_matches(alarm_id)
                    for alarm_id in triggered
                )
            )
        except HybirdAuthError as err:
            raise ConfigEntryAuthFailed from err
        except HybirdApiError as err:
            _LOGGER.debug("Failed to fetch alarms: %s", err)
            return self.data.alarms if self.data is not None else None
        return [
            alarm
            for name, found in zip(triggered.values(), matches, strict=True)
            for alarm in mapping.firing_alarms(name, found)
        ]

    def _event_feeds(self) -> set[int | None]:
        """Return the accounts whose event feeds cover the tracked panels.

        None is the unfiltered feed: the own account's events, including those of
        controllers without a panel. A filter on the own ID gives the same list, so
        only other accounts with a tracked panel get a filtered feed.
        """
        feeds: set[int | None] = {None}
        for panel in self._panels.values():
            if (
                panel.account_id != self._account_id
                and panel.controller_id is not None
                and self.is_tracked(panel.controller_id)
            ):
                feeds.add(panel.account_id)
        return feeds

    async def _async_fetch_new_events(
        self, account_id: int | None
    ) -> list[HybirdEvent]:
        """Page through one feed, newest first, until reaching the last seen event.

        The first successful poll only records a baseline, even when it is empty,
        so the next event is the first one relayed.
        """
        last = self._last_event_ids.get(account_id)
        new: list[HybirdEvent] = []
        for page in range(1, MAX_EVENT_PAGES + 1):
            raw = await self.client.async_get_events(account_id=account_id, page=page)
            events = mapping.events(raw)
            if last is None:
                self._last_event_ids[account_id] = max(
                    (e.id for e in events), default=0
                )
                return []
            newer = [e for e in events if e.id > last]
            new += newer
            if len(newer) < len(events) or not has_next_page(raw):
                break
        if new:
            self._last_event_ids[account_id] = max(e.id for e in new)
        return new

    async def _async_fetch_and_fire_events(self) -> list[HybirdEvent]:
        """Fetch events since the last poll and fire them on the HA event bus."""
        feeds = sorted(self._event_feeds(), key=lambda a: -1 if a is None else a)
        results = await asyncio.gather(
            *(self._async_fetch_new_events(account_id) for account_id in feeds),
            return_exceptions=True,
        )
        by_id: dict[int, HybirdEvent] = {}
        for account_id, result in zip(feeds, results, strict=True):
            if isinstance(result, HybirdAuthError):
                raise ConfigEntryAuthFailed from result
            if isinstance(result, BaseException):
                _LOGGER.debug("Failed to fetch events for %s: %s", account_id, result)
                continue
            by_id.update((event.id, event) for event in result)
        new_events = [by_id[event_id] for event_id in sorted(by_id)]

        for event in new_events:
            self.hass.bus.async_fire(
                f"{DOMAIN}_event",
                {
                    "event_type": event.event_type,
                    "created_at": event.created_at.isoformat(),
                    "subject_type": event.subject_type,
                    "subject_id": event.subject_id,
                    "message": event.message,
                    "reason": event.reason,
                },
            )

        return new_events


class HybirdConsumptionCoordinator(DataUpdateCoordinator[HybirdConsumptionData]):
    """Coordinator for 15-minute consumption aggregates."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        client: HybirdApiClient,
        realtime: HybirdRealtimeCoordinator,
    ) -> None:
        """Initialize the consumption coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name="Hybird Energy Consumption",
            config_entry=config_entry,
            update_interval=timedelta(seconds=CONSUMPTION_POLL_SECONDS),
        )
        self.client = client
        self.realtime = realtime
        self._standby: dict[int, StandbyTracker] = {}

    async def _async_update_data(self) -> HybirdConsumptionData:
        """Fetch latest consumption aggregates."""
        try:
            return await self._fetch_consumption()
        except HybirdAuthError as err:
            raise ConfigEntryAuthFailed from err
        except HybirdApiError as err:
            raise UpdateFailed(
                f"Error fetching consumption from Hybird API: {err}"
            ) from err

    async def _async_refresh_topology(self) -> dict[int, Panel]:
        """Refresh panels and virtual meters, each keeping its last value on failure."""
        raw_panels, raw_breaker_sets, raw_sites = await asyncio.gather(
            self.client.async_get_panels(),
            self.client.async_get_breaker_sets(),
            self.client.async_get_sites(),
            return_exceptions=True,
        )
        for result in (raw_panels, raw_breaker_sets, raw_sites):
            if isinstance(result, HybirdAuthError):
                raise result
            if isinstance(result, BaseException):
                _LOGGER.debug("Failed to refresh topology: %s", result)
        panels = (
            None
            if isinstance(raw_panels, BaseException)
            else mapping.panels(raw_panels)
        )
        virtual_meters = (
            None
            if isinstance(raw_breaker_sets, BaseException)
            else mapping.virtual_meters(raw_breaker_sets)
        )
        sites = (
            None if isinstance(raw_sites, BaseException) else mapping.sites(raw_sites)
        )
        self.realtime.update_topology(panels, virtual_meters, sites)
        return panels if panels is not None else self.data.panels

    async def _async_fetch_panel_events(
        self, panels: dict[int, Panel]
    ) -> dict[int, list[HybirdEvent]]:
        """Fetch recent events for panels whose controller is tracked."""
        panel_ids = [
            panel.id
            for panel in panels.values()
            if panel.controller_id is not None
            and self.realtime.is_tracked(panel.controller_id)
        ]
        results = await asyncio.gather(
            *(self.client.async_get_panel_events(panel_id) for panel_id in panel_ids),
            return_exceptions=True,
        )
        previous = self.data.panel_events if self.data is not None else {}
        events: dict[int, list[HybirdEvent]] = {}
        for panel_id, result in zip(panel_ids, results, strict=True):
            if isinstance(result, HybirdAuthError):
                raise result
            if isinstance(result, BaseException):
                _LOGGER.debug(
                    "Failed to fetch events for panel %s: %s", panel_id, result
                )
                if panel_id in previous:
                    events[panel_id] = previous[panel_id]
                continue
            events[panel_id] = mapping.events(result)
        return events

    async def _fetch_consumption(self) -> HybirdConsumptionData:
        """Fetch panel health and consumption for all controllers and meters."""
        all_breaker_consumption: dict = {}
        all_meter_consumption: dict = {}

        realtime_data = self.realtime.data
        # The first refresh comes right after the realtime setup read the topology.
        panels = (
            await self._async_refresh_topology()
            if self.data is not None
            else realtime_data.panels
        )

        controller_ids = [
            controller_id
            for controller_id in realtime_data.controllers
            if self.realtime.is_tracked(controller_id)
        ]
        controller_results = await asyncio.gather(
            *(
                self._async_fetch_controller_consumption(controller_id)
                for controller_id in controller_ids
            ),
            return_exceptions=True,
        )
        panel_standby: dict[int, float | None] = {}
        now = dt_util.utcnow()
        for controller_id, result in zip(
            controller_ids, controller_results, strict=True
        ):
            if isinstance(result, HybirdAuthError):
                raise result
            if isinstance(result, BaseException):
                _LOGGER.debug(
                    "Failed to fetch consumption for controller %s: %s",
                    controller_id,
                    result,
                )
                continue
            all_breaker_consumption.update(result)
            panel_standby[controller_id] = self._standby[controller_id].total(now)

        meter_ids = [
            meter.id
            for meter in realtime_data.meters.values()
            if self.realtime.is_tracked(meter.controller_id)
        ]
        meter_results = await asyncio.gather(
            *(
                self.client.async_get_meter_consumption(meter_id)
                for meter_id in meter_ids
            ),
            return_exceptions=True,
        )
        for meter_id, result in zip(meter_ids, meter_results, strict=True):
            if isinstance(result, HybirdAuthError):
                raise result
            if isinstance(result, BaseException):
                _LOGGER.debug(
                    "Failed to fetch consumption for meter %s: %s", meter_id, result
                )
                continue
            parsed = mapping.meter_consumption_15m(result)
            all_meter_consumption.update(parsed)

        return HybirdConsumptionData(
            breaker_consumption=all_breaker_consumption,
            meter_consumption=all_meter_consumption,
            panels=panels,
            panel_events=await self._async_fetch_panel_events(panels),
            panel_standby_w=panel_standby,
        )

    async def _async_fetch_controller_consumption(
        self, controller_id: int
    ) -> dict[int, BreakerConsumption15m]:
        """Fetch the latest interval and the standby power of a controller's breakers."""
        tracker = self._standby.setdefault(controller_id, StandbyTracker())
        now = dt_util.utcnow()
        days = await asyncio.gather(
            *(
                self.client.async_get_controller_consumption(controller_id, day)
                for day in tracker.days_to_read(now)
            )
        )
        rows = [row for day in days for row in day]
        tracker.add(
            (
                (row.measured_15m, row.breaker_id, row.avg_total_active_power_w)
                for row in rows
            ),
            now,
        )
        consumption = mapping.breaker_consumption_15m(rows)
        for breaker_id, power in tracker.breakers(now).items():
            if breaker_id in consumption:
                consumption[breaker_id].standby_power_w = power
        return consumption
