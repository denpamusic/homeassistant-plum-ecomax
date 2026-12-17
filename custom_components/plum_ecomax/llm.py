"""Platform for llm integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import override

from homeassistant.components.homeassistant import async_should_expose
from homeassistant.components.llm import LLMTools
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, llm
from homeassistant.util.json import JsonObjectType
from pyplumio import PhysicalDevice

from . import PlumEcomaxConfigEntry
from .const import DOMAIN
from .sensor import EM_TO_HA_STATE, STATE_UNKNOWN


@dataclass(frozen=True, slots=True)
class SensorField:
    """Sensor description mapping source to target with coerce."""

    source_key: str
    target_key: str
    precision: int | None = None


SENSOR_FIELDS: tuple[SensorField, ...] = (
    SensorField("heating_temp", "current_temperature_c", precision=1),
    SensorField("heating_target", "target_temperature_c", precision=1),
    SensorField("exhaust_temp", "flue_gas_temperature_c", precision=1),
    SensorField("outside_temp", "outside_temperature_c", precision=1),
    SensorField("water_heater_temp", "water_heater_temperature_c", precision=1),
    SensorField(
        "water_heater_target", "water_heater_target_temperature_c", precision=1
    ),
    SensorField("fuel_level", "fuel_level_pct"),
    SensorField("fuel_consumption", "fuel_consumption_kg_h", precision=2),
    SensorField("boiler_power", "boiler_power_kw", precision=2),
    SensorField("boiler_load", "boiler_load_pct"),
    SensorField("fan_power", "fan_power_pct", precision=1),
)


@callback
def _collect_optional_sensors(device: PhysicalDevice) -> dict[str, float | int]:
    """Read and normalize every present key."""
    sensors: dict[str, float | int] = {}
    for field in SENSOR_FIELDS:
        if (value := device.get_nowait(field.source_key)) is not None:
            sensors[field.target_key] = round(value, field.precision)

    return sensors


@callback
def _async_get_exposed_entries(
    hass: HomeAssistant, llm_context: llm.LLMContext
) -> list[PlumEcomaxConfigEntry]:
    """Return loaded config entries with at least one exposed entity."""
    entity_registry = er.async_get(hass)
    return [
        entry
        for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        if any(
            not entity.disabled
            and async_should_expose(hass, llm_context.assistant, entity.entity_id)
            for entity in er.async_entries_for_config_entry(
                entity_registry, entry.entry_id
            )
        )
    ]


class GetBoilerSummaryTool(llm.Tool):
    """Return a consolidated status snapshot for connected ecoMAX boilers."""

    name = "plum_ecomax__get_boiler_summary"
    title = "Get the ecoMAX boiler summary"
    description = (
        "Return current operating state, active alerts, temperatures, "
        "and fuel status for all configured Plum ecoMAX boilers."
    )
    integration = DOMAIN
    annotations = llm.ToolAnnotations(
        read_only=True,
        destructive=False,
        idempotent=True,
        open_world=False,
    )

    @override
    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> llm.ToolResult:
        """Return the ecoMAX status."""
        if not (entries := _async_get_exposed_entries(hass, llm_context)):
            return llm.ToolResult(
                data={
                    "error": (
                        "No ecoMAX controllers have entities exposed to the assistant"
                    )
                },
                error=True,
            )

        summaries: list[JsonObjectType] = []
        for entry in entries:
            device = entry.runtime_data.connection.device
            if not device.get_nowait("connected", False):
                summaries.append({"name": entry.title, "connected": False})
                continue

            summary: JsonObjectType = {
                "name": entry.title,
                "connected": True,
                "state": EM_TO_HA_STATE.get(device.get_nowait("state"), STATE_UNKNOWN),
                "active_alerts": device.get_nowait("pending_alerts", 0),
                **_collect_optional_sensors(device),
            }
            summaries.append(summary)

        payload: JsonObjectType = (
            summaries[0] if len(summaries) == 1 else {"boilers": [*summaries]}
        )
        return llm.ToolResult(data=payload)


@callback
def async_get_tools(
    hass: HomeAssistant,
    llm_context: llm.LLMContext,
    api_id: str,
) -> LLMTools | None:
    """Return LLM tools for the integration's intents when its domain is exposed."""
    if api_id != llm.LLM_API_ASSIST:
        return None

    if not _async_get_exposed_entries(hass, llm_context):
        return None

    return LLMTools(
        tools=[GetBoilerSummaryTool()],
        prompt=(
            "Use plum_ecomax__get_boiler_summary for questions about boiler status, "
            "heating or hot water temperatures, fuel level, or active alerts."
        ),
    )
