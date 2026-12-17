"""Test Plum ecoMAX LLM platform."""

from collections.abc import Generator
from typing import Any, Final
from unittest.mock import Mock, patch

from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
from homeassistant.components.llm import LLMTools
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, llm
from homeassistant.setup import async_setup_component
from pyplumio.const import DeviceState
from pyplumio.devices import PhysicalDevice
from pyplumio.devices.ecomax import EcoMAX
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.plum_ecomax import DOMAIN, PlumEcomaxData
from custom_components.plum_ecomax.llm import GetBoilerSummaryTool, async_get_tools

ASSISTANT: Final = "conversation"
TOOL_NAME: Final = "plum_ecomax__get_boiler_summary"

CONNECTED_SENSOR_DATA: Final[dict[str, Any]] = {
    "connected": True,
    "state": DeviceState.WORKING,
    "pending_alerts": 2,
    "heating_temp": 62.36,
    "heating_target": 65.04,
    "exhaust_temp": 145.67,
    "outside_temp": -3.46,
    "water_heater_temp": 48.14,
    "water_heater_target": 50.0,
    "fuel_level": 74.6,
    "fuel_consumption": 1.236,
    "boiler_power": 14.567,
    "boiler_load": 59.4,
    "fan_power": 38.46,
}

CONNECTED_SUMMARY: Final[dict[str, Any]] = {
    "name": "Boiler 1",
    "connected": True,
    "state": "heating",
    "active_alerts": 2,
    "current_temperature_c": 62.4,
    "target_temperature_c": 65.0,
    "flue_gas_temperature_c": 145.7,
    "outside_temperature_c": -3.5,
    "water_heater_temperature_c": 48.1,
    "water_heater_target_temperature_c": 50.0,
    "fuel_level_pct": 75,
    "fuel_consumption_kg_h": 1.24,
    "boiler_power_kw": 14.57,
    "boiler_load_pct": 59,
    "fan_power_pct": 38.5,
}


@pytest.fixture(autouse=True)
def bypass_connection_setup() -> Generator[None]:
    """Bypass connection setup."""
    with patch("custom_components.plum_ecomax.connection.EcomaxConnection.async_setup"):
        yield


@pytest.fixture(autouse=True)
def bypass_async_migrate_entry() -> Generator[None]:
    """Bypass async migrate entry."""
    with patch("custom_components.plum_ecomax.async_migrate_entry", return_value=True):
        yield


@pytest.fixture(autouse=True)
async def setup_homeassistant(hass: HomeAssistant) -> None:
    """Set up the homeassistant component for entity exposure."""
    assert await async_setup_component(hass, "homeassistant", {})


@pytest.fixture(name="llm_context")
def fixture_llm_context() -> llm.LLMContext:
    """Return LLM context for the conversation assistant."""
    return llm.LLMContext(
        platform="test",
        context=None,
        language="en",
        assistant=ASSISTANT,
        device_id=None,
    )


@pytest.fixture(name="tool_input")
def fixture_tool_input() -> llm.ToolInput:
    """Return tool input for the boiler summary tool."""
    return llm.ToolInput(tool_name=TOOL_NAME, tool_args={})


def _mock_device(data: dict[str, Any]) -> PhysicalDevice:
    """Create a mock physical device backed by a plain dict."""
    device = Mock(spec=PhysicalDevice)
    device.get_nowait = Mock(
        side_effect=lambda name, default=None: data.get(name, default)
    )
    return device


def _setup_mock_entry(
    hass: HomeAssistant,
    entry_id: str,
    title: str,
    device_data: dict[str, Any],
    *,
    disabled: bool = False,
) -> tuple[MockConfigEntry, str]:
    """Set up a loaded entry with a mock device and a single exposed entity."""
    entry = MockConfigEntry(domain=DOMAIN, title=title, data={}, entry_id=entry_id)
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)

    connection = Mock()
    connection.device = _mock_device(device_data)
    entry.runtime_data = PlumEcomaxData(connection)

    entity = er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry_id}-sensor",
        config_entry=entry,
        disabled_by=er.RegistryEntryDisabler.USER if disabled else None,
    )
    async_expose_entity(hass, ASSISTANT, entity.entity_id, True)
    return entry, entity.entity_id


def test_async_get_tools_non_assist_api(
    hass: HomeAssistant, llm_context: llm.LLMContext
) -> None:
    """Test no tools are returned for a non-Assist API ID."""
    _setup_mock_entry(hass, "boiler-1", "Boiler 1", {"connected": False})

    assert async_get_tools(hass, llm_context, llm.LLM_API_HOME_ASSISTANT) is None


def test_async_get_tools_no_entries(
    hass: HomeAssistant, llm_context: llm.LLMContext
) -> None:
    """Test no tools are returned when no config entries are loaded."""
    assert async_get_tools(hass, llm_context, llm.LLM_API_ASSIST) is None


def test_async_get_tools_not_exposed(
    hass: HomeAssistant, llm_context: llm.LLMContext
) -> None:
    """Test no tools are returned when no entities are exposed."""
    _, entity_id = _setup_mock_entry(hass, "boiler-1", "Boiler 1", {"connected": False})
    async_expose_entity(hass, ASSISTANT, entity_id, False)

    assert async_get_tools(hass, llm_context, llm.LLM_API_ASSIST) is None


def test_async_get_tools_disabled_exposed_entity(
    hass: HomeAssistant, llm_context: llm.LLMContext
) -> None:
    """Test no tools are returned when the only exposed entity is disabled."""
    _setup_mock_entry(hass, "boiler-1", "Boiler 1", {"connected": False}, disabled=True)

    assert async_get_tools(hass, llm_context, llm.LLM_API_ASSIST) is None


@pytest.mark.usefixtures("ecomax_860p3_o", "mixers", "connection")
async def test_async_get_tools(
    hass: HomeAssistant,
    setup_config_entry,
    config_entry: MockConfigEntry,
    ecomax_p: EcoMAX,
    llm_context: llm.LLMContext,
    tool_input: llm.ToolInput,
) -> None:
    """Test tools are returned with full integration wiring."""
    await setup_config_entry()
    await ecomax_p.load(
        {
            "connected": True,
            "state": DeviceState.WORKING,
            "pending_alerts": 3,
            "heating_temp": 62.36,
        }
    )
    # Expose a real entity created by setup_config_entry() instead of a
    # synthetic one, keeping the end-to-end wiring faithful.
    async_expose_entity(hass, ASSISTANT, "sensor.ecomax_heating_temperature", True)

    result = async_get_tools(hass, llm_context, llm.LLM_API_ASSIST)
    assert isinstance(result, LLMTools)
    assert len(result.tools) == 1

    tool = result.tools[0]
    assert isinstance(tool, GetBoilerSummaryTool)
    assert tool.name == TOOL_NAME
    assert tool.integration == DOMAIN
    assert tool.annotations == llm.ToolAnnotations(
        read_only=True,
        destructive=False,
        idempotent=True,
        open_world=False,
    )
    assert result.prompt
    assert TOOL_NAME in result.prompt

    # Verify the tool works end to end with the real integration wiring.
    # The ecomax_p fixture preloads zero defaults for some sensor keys,
    # so they appear in the summary as zero-valued entries.
    tool_result = await tool.async_call(hass, tool_input, llm_context)
    assert tool_result.error is False
    assert tool_result.data == {
        "name": config_entry.title,
        "connected": True,
        "state": "heating",
        "active_alerts": 3,
        "current_temperature_c": 62.4,
        "target_temperature_c": 0,
        "flue_gas_temperature_c": 0.0,
        "outside_temperature_c": 0.0,
        "fuel_level_pct": 0,
        "fuel_consumption_kg_h": 0.0,
        "boiler_power_kw": 0.0,
        "boiler_load_pct": 0,
        "fan_power_pct": 0.0,
    }


async def test_tool_call_no_exposed_entries(
    hass: HomeAssistant, llm_context: llm.LLMContext, tool_input: llm.ToolInput
) -> None:
    """Test tool call errors when no controllers are exposed."""
    tool = GetBoilerSummaryTool()

    result = await tool.async_call(hass, tool_input, llm_context)
    assert result.error is True
    assert "error" in result.data


async def test_tool_call_disconnected(
    hass: HomeAssistant, llm_context: llm.LLMContext, tool_input: llm.ToolInput
) -> None:
    """Test tool call for a disconnected boiler."""
    _setup_mock_entry(hass, "boiler-1", "Boiler 1", {"connected": False})
    tool = GetBoilerSummaryTool()

    result = await tool.async_call(hass, tool_input, llm_context)
    assert result.error is False
    assert result.data == {"name": "Boiler 1", "connected": False}


async def test_tool_call_connected_full_sensors(
    hass: HomeAssistant, llm_context: llm.LLMContext, tool_input: llm.ToolInput
) -> None:
    """Test tool call for a connected boiler with all sensors and rounding."""
    _setup_mock_entry(hass, "boiler-1", "Boiler 1", dict(CONNECTED_SENSOR_DATA))
    tool = GetBoilerSummaryTool()

    result = await tool.async_call(hass, tool_input, llm_context)
    assert result.error is False
    assert result.data == CONNECTED_SUMMARY
    assert isinstance(result.data["fuel_level_pct"], int)
    assert isinstance(result.data["boiler_load_pct"], int)


async def test_tool_call_connected_missing_sensors(
    hass: HomeAssistant, llm_context: llm.LLMContext, tool_input: llm.ToolInput
) -> None:
    """Test tool call for a connected boiler with missing optional sensors."""
    _setup_mock_entry(
        hass,
        "boiler-1",
        "Boiler 1",
        {"connected": True, "state": 99, "heating_temp": 55.12},
    )
    tool = GetBoilerSummaryTool()

    result = await tool.async_call(hass, tool_input, llm_context)
    assert result.error is False
    assert result.data == {
        "name": "Boiler 1",
        "connected": True,
        "state": "unknown",
        "active_alerts": 0,
        "current_temperature_c": 55.1,
    }


async def test_tool_call_multiple_boilers(
    hass: HomeAssistant, llm_context: llm.LLMContext, tool_input: llm.ToolInput
) -> None:
    """Test tool call for multiple exposed boilers."""
    _setup_mock_entry(
        hass,
        "boiler-1",
        "Boiler 1",
        {"connected": True, "state": DeviceState.WORKING},
    )
    _setup_mock_entry(hass, "boiler-2", "Boiler 2", {"connected": False})
    tool = GetBoilerSummaryTool()

    result = await tool.async_call(hass, tool_input, llm_context)
    assert result.error is False
    assert result.data == {
        "boilers": [
            {
                "name": "Boiler 1",
                "connected": True,
                "state": "heating",
                "active_alerts": 0,
            },
            {"name": "Boiler 2", "connected": False},
        ]
    }


async def test_tool_call_partially_exposed_boilers(
    hass: HomeAssistant, llm_context: llm.LLMContext, tool_input: llm.ToolInput
) -> None:
    """Test tool call excludes unexposed boilers and stays flat."""
    _setup_mock_entry(
        hass,
        "boiler-1",
        "Boiler 1",
        {"connected": True, "state": DeviceState.WORKING},
    )
    _, entity_id = _setup_mock_entry(hass, "boiler-2", "Boiler 2", {"connected": False})
    async_expose_entity(hass, ASSISTANT, entity_id, False)
    tool = GetBoilerSummaryTool()

    result = await tool.async_call(hass, tool_input, llm_context)
    assert result.error is False
    assert result.data == {
        "name": "Boiler 1",
        "connected": True,
        "state": "heating",
        "active_alerts": 0,
    }
