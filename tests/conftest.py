"""Fixtures for Hybird Energy tests."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.hybird._generated.models.account_item import AccountItem
from custom_components.hybird._generated.models.alarm_condition_match_list import (
    AlarmConditionMatchList,
)
from custom_components.hybird._generated.models.alarm_list import AlarmList
from custom_components.hybird._generated.models.breaker_list import BreakerList
from custom_components.hybird._generated.models.breaker_set_list import BreakerSetList
from custom_components.hybird._generated.models.consumption_15m import Consumption15M
from custom_components.hybird._generated.models.controller_list import ControllerList
from custom_components.hybird._generated.models.device_model_list import DeviceModelList
from custom_components.hybird._generated.models.event_list import EventList
from custom_components.hybird._generated.models.meter_consumption_15m import (
    MeterConsumption15M,
)
from custom_components.hybird._generated.models.meter_list import MeterList
from custom_components.hybird._generated.models.panel_list import PanelList
from custom_components.hybird._generated.models.rcd_list import RcdList
from custom_components.hybird._generated.models.site_list import SiteList
from custom_components.hybird.api import HybirdApiClient
from custom_components.hybird.const import DOMAIN

FIXTURES_DIR = Path(__file__).parent / "fixtures"

MOCK_HOST = "api.hybird.energy"
MOCK_TOKEN = "test-token-123"


def load_fixture(name: str) -> dict | list:
    """Load a JSON fixture file."""
    return json.loads((FIXTURES_DIR / name).read_text())


@pytest.fixture
def mock_setup_entry() -> AsyncMock:
    """Override async_setup_entry."""
    with patch(
        "custom_components.hybird.async_setup_entry",
        return_value=True,
    ) as mock:
        yield mock


@pytest.fixture
def mock_api_client() -> AsyncMock:
    """Create a mock HybirdApiClient answering with the fixtures, as typed models."""
    client = AsyncMock(spec=HybirdApiClient)
    for method, model, name in (
        ("account", AccountItem, "account"),
        ("device_models", DeviceModelList, "device_models"),
        ("alarms", AlarmList, "alarms"),
        ("alarm_matches", AlarmConditionMatchList, "alarm_matches"),
        ("sites", SiteList, "sites"),
        ("panels", PanelList, "panels"),
        ("breaker_sets", BreakerSetList, "breaker_sets"),
        ("controllers", ControllerList, "controllers"),
        ("breakers", BreakerList, "breakers"),
        ("meters", MeterList, "meters"),
        ("rcds", RcdList, "rcds"),
        ("events", EventList, "events"),
        ("panel_events", EventList, "events"),
    ):
        response = model.from_dict(load_fixture(f"{name}.json"))
        getattr(client, f"async_get_{method}").return_value = response
    client.async_get_controller_consumption.return_value = [
        Consumption15M.from_dict(row)
        for row in load_fixture("controller_consumption.json")
    ]
    client.async_get_meter_consumption.return_value = [
        MeterConsumption15M.from_dict(row)
        for row in load_fixture("meter_consumption.json")
    ]
    return client


@pytest.fixture
def mock_hybird_api(mock_api_client: AsyncMock):
    """Patch HybirdApiClient construction to return the mock."""
    with patch(
        "custom_components.hybird.HybirdApiClient",
        return_value=mock_api_client,
    ):
        yield mock_api_client


def panel_subentry(panel_id: int, title: str) -> ConfigSubentryData:
    """Build subentry data for a panel."""
    return ConfigSubentryData(
        data={"panel_id": panel_id},
        subentry_type="panel",
        title=title,
        unique_id=str(panel_id),
    )


def mock_entry(
    *subentries: ConfigSubentryData, host: str = MOCK_HOST
) -> MockConfigEntry:
    """Build an entry for a host with these panels selected, or just the Workshop."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=host,
        data={"host": host, "api_token": MOCK_TOKEN},
        unique_id=host,
        minor_version=2,
        subentries_data=list(subentries) or [panel_subentry(50, "Workshop")],
    )


async def set_up(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    """Set an entry up, adding it to Home Assistant first unless a test did."""
    if hass.config_entries.async_get_entry(entry.entry_id) is None:
        entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
async def setup_integration(
    hass: HomeAssistant,
    mock_hybird_api: AsyncMock,
) -> MockConfigEntry:
    """Set up the Hybird integration with both deployed panels added."""
    return await set_up(
        hass,
        mock_entry(
            panel_subentry(50, "Greenfield Workshop › Workshop"),
            panel_subentry(60, "Greenfield Workshop - Office"),
        ),
    )
