"""Config flow for Hybird Energy."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import logging
from typing import Any
from urllib.parse import urlsplit

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryData,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_API_TOKEN, CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.httpx_client import get_async_client
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
import httpx
import voluptuous as vol

from . import mapping
from ._generated.models.panel_list import PanelList
from ._generated.models.site_list import SiteList
from .api import HybirdAuthError, HybirdConnectionError
from .const import CONF_PANEL_ID, DOMAIN, SUBENTRY_TYPE_PANEL
from .models import Panel, Site

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_API_TOKEN): str,
    }
)

STEP_REAUTH_DATA_SCHEMA = vol.Schema({vol.Required(CONF_API_TOKEN): str})

_MAX_PAGES = 100


def _list_params(page: int) -> dict[str, int]:
    return {"page[size]": 1000, "page[number]": page}


def _normalize_host(host: str) -> str:
    """Normalize host input for stable API usage and deduplication.

    Raises ValueError for an address that cannot be read, such as one with a bad port.
    """
    candidate = host.strip()
    parsed = urlsplit(candidate if "://" in candidate else f"https://{candidate}")
    normalized_host = parsed.hostname or candidate
    if parsed.port is not None:
        normalized_host = f"{normalized_host}:{parsed.port}"
    return normalized_host.rstrip(".").lower()


async def _async_get_json(
    hass: HomeAssistant,
    host: str,
    api_token: str,
    path: str,
    params: dict[str, Any] | None = None,
) -> Any:
    """GET an API path with Home Assistant's shared httpx client.

    Using the shared client for these one-off flow requests avoids creating
    (and leaking) a per-attempt client.
    """
    client = get_async_client(hass)
    try:
        response = await client.get(
            f"https://{host}/api/v1/{path}",
            headers={"Authorization": f"Bearer {api_token}"},
            params=params,
        )
    except httpx.HTTPError as err:
        raise HybirdConnectionError(str(err)) from err
    if response.status_code == 401:
        raise HybirdAuthError("Invalid authentication")
    if response.status_code != 200:
        raise HybirdConnectionError(f"Unexpected status {response.status_code}")
    return response.json()


async def _async_get_all_pages(
    hass: HomeAssistant, host: str, api_token: str, path: str
) -> dict[str, Any]:
    """GET every page of a list path and combine their data."""
    body = await _async_get_json(hass, host, api_token, path, _list_params(1))
    page = body
    number = 1
    while (page.get("links") or {}).get("next") and number < _MAX_PAGES:
        number += 1
        page = await _async_get_json(hass, host, api_token, path, _list_params(number))
        body["data"].extend(page["data"])
    return body


async def _async_fetch_panel_titles(
    hass: HomeAssistant, host: str, api_token: str
) -> dict[int, str]:
    """Fetch deployed panels, keyed by id, with their display titles."""
    raw_sites, raw_panels = await asyncio.gather(
        _async_get_all_pages(hass, host, api_token, "sites.json"),
        _async_get_all_pages(hass, host, api_token, "panels.json"),
    )
    return _panel_titles(
        mapping.panels(PanelList.from_dict(raw_panels)),
        mapping.sites(SiteList.from_dict(raw_sites)),
    )


def _panel_titles(panels: dict[int, Panel], sites: dict[int, Site]) -> dict[int, str]:
    """Return titles of panels that have a controller, sorted by title."""
    titles = {
        panel.id: panel.title(sites)
        for panel in panels.values()
        if panel.controller_id is not None
    }
    return dict(sorted(titles.items(), key=lambda item: item[1].casefold()))


def _panel_subentry(panel_id: int, title: str) -> ConfigSubentryData:
    return ConfigSubentryData(
        data={CONF_PANEL_ID: panel_id},
        subentry_type=SUBENTRY_TYPE_PANEL,
        title=title,
        unique_id=str(panel_id),
    )


class HybirdConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Hybird Energy."""

    VERSION = 1
    MINOR_VERSION = 2

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._data: dict[str, Any] = {}
        self._panel_titles: dict[int, str] = {}

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return subentries supported by this integration."""
        return {SUBENTRY_TYPE_PANEL: PanelSubentryFlowHandler}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                host = _normalize_host(user_input[CONF_HOST])
                token = user_input[CONF_API_TOKEN]
                await _async_get_json(self.hass, host, token, "principal.json")
                self._panel_titles = await _async_fetch_panel_titles(
                    self.hass, host, token
                )
            except HybirdConnectionError, ValueError:
                errors["base"] = "cannot_connect"
            except HybirdAuthError:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(host)
                self._abort_if_unique_id_configured()
                self._data = {CONF_HOST: host, CONF_API_TOKEN: token}
                if not self._panel_titles:
                    return self.async_create_entry(title=host, data=self._data)
                return await self.async_step_panels()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_panels(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user choose which panels to add."""
        errors: dict[str, str] = {}

        if user_input is not None:
            selected = [int(panel_id) for panel_id in user_input["panels"]]
            if selected:
                return self.async_create_entry(
                    title=self._data[CONF_HOST],
                    data=self._data,
                    subentries=[
                        _panel_subentry(panel_id, self._panel_titles[panel_id])
                        for panel_id in selected
                    ],
                )
            errors["base"] = "no_panels_selected"

        options = [str(panel_id) for panel_id in self._panel_titles]
        return self.async_show_form(
            step_id="panels",
            data_schema=vol.Schema(
                {
                    vol.Required("panels", default=options): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=str(panel_id), label=title)
                                for panel_id, title in self._panel_titles.items()
                            ],
                            multiple=True,
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start re-authentication flow."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new token after Hybird refused the stored one."""
        return await self._async_step_token(
            "reauth_confirm", self._get_reauth_entry(), user_input
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user replace the stored token."""
        return await self._async_step_token(
            "reconfigure", self._get_reconfigure_entry(), user_input
        )

    async def _async_step_token(
        self, step_id: str, entry: ConfigEntry, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        host: str = entry.data[CONF_HOST]

        if user_input is not None:
            try:
                await _async_get_json(
                    self.hass, host, user_input[CONF_API_TOKEN], "principal.json"
                )
            except HybirdConnectionError:
                errors["base"] = "cannot_connect"
            except HybirdAuthError:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                result = self.async_update_and_abort(
                    entry, data_updates={CONF_API_TOKEN: user_input[CONF_API_TOKEN]}
                )
                # Polling stopped when the token was refused, so reload even if the
                # same one works again.
                self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return result

        return self.async_show_form(
            step_id=step_id,
            data_schema=STEP_REAUTH_DATA_SCHEMA,
            errors=errors,
            description_placeholders={CONF_HOST: host},
        )


class PanelSubentryFlowHandler(ConfigSubentryFlow):
    """Handle adding a panel to an existing Hybird Energy entry."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Let the user pick a panel that is not added yet."""
        entry = self._get_entry()
        if entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="entry_not_loaded")

        data = entry.runtime_data.realtime.data
        configured = {
            subentry.data[CONF_PANEL_ID]
            for subentry in entry.get_subentries_of_type(SUBENTRY_TYPE_PANEL)
        }
        available = {
            panel_id: title
            for panel_id, title in _panel_titles(data.panels, data.sites).items()
            if panel_id not in configured
        }

        if user_input is not None:
            panel_id = int(user_input[CONF_PANEL_ID])
            if panel_id not in available:
                return self.async_abort(reason="already_configured")
            subentry = _panel_subentry(panel_id, available[panel_id])
            return self.async_create_entry(
                title=subentry["title"],
                data=subentry["data"],
                unique_id=subentry["unique_id"],
            )

        if not available:
            return self.async_abort(reason="all_panels_configured")

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PANEL_ID): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=str(panel_id), label=title)
                                for panel_id, title in available.items()
                            ],
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
        )
