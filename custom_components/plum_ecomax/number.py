"""Platform for number integration."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
import logging
from typing import Any, cast, override

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import Platform, UnitOfRatio, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from pyplumio.const import ProductType
from pyplumio.devices.ecomax import ATTR_MIXERS, ATTR_THERMOSTATS
from pyplumio.parameters import Parameter

from . import PlumEcomaxConfigEntry
from .connection import EcomaxConnection
from .const import DeviceType
from .entity import (
    EcomaxEntity,
    EcomaxEntityDescription,
    MixerEntity,
    SubdeviceEntityDescription,
    ThermostatEntity,
    async_get_by_index,
    async_get_by_modules,
    async_get_by_product_type,
    async_get_custom_entities,
    async_register_entities,
    async_register_sub_device_entities,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class EcomaxNumberEntityDescription(EcomaxEntityDescription, NumberEntityDescription):
    """Describes an ecoMAX number."""


NUMBER_TYPES: tuple[EcomaxNumberEntityDescription, ...] = (
    EcomaxNumberEntityDescription(
        key="heating_target_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_P},
        translation_key="target_heating_temp",
    ),
    EcomaxNumberEntityDescription(
        key="min_heating_target_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_P},
        translation_key="min_heating_temp",
    ),
    EcomaxNumberEntityDescription(
        key="max_heating_target_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_P},
        translation_key="max_heating_temp",
    ),
    EcomaxNumberEntityDescription(
        key="grate_heating_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_P},
        translation_key="grate_mode_temp",
    ),
    EcomaxNumberEntityDescription(
        key="min_fuzzy_logic_power",
        native_step=1,
        native_unit_of_measurement=UnitOfRatio.PERCENTAGE,
        product_types={ProductType.ECOMAX_P},
        translation_key="fuzzy_logic_min_power",
    ),
    EcomaxNumberEntityDescription(
        key="max_fuzzy_logic_power",
        native_step=1,
        native_unit_of_measurement=UnitOfRatio.PERCENTAGE,
        product_types={ProductType.ECOMAX_P},
        translation_key="fuzzy_logic_max_power",
    ),
    EcomaxNumberEntityDescription(
        key="fuel_calorific_value",
        mode=NumberMode.BOX,
        native_step=0.1,
        product_types={ProductType.ECOMAX_P},
        translation_key="fuel_calorific_value",
    ),
)


class EcomaxNumber(EcomaxEntity, NumberEntity):
    """Represents an ecoMAX number."""

    entity_description: EcomaxNumberEntityDescription

    @override
    async def async_set_native_value(self, value: float) -> None:
        """Update current value."""
        self.device.set_nowait(self.entity_description.key, value)
        self._attr_native_value = value
        self.async_write_ha_state()

    @override
    async def async_update(self, value: Parameter) -> None:
        """Update entity state."""
        self._attr_native_value = cast(float, value.value)
        self._attr_native_min_value = cast(float, value.min_value)
        self._attr_native_max_value = cast(float, value.max_value)
        self.async_write_ha_state()


@callback
def async_setup_ecomax_numbers(connection: EcomaxConnection) -> list[EcomaxNumber]:
    """Set up the ecoMAX numbers."""
    return [
        EcomaxNumber(connection, description)
        for description in async_get_by_modules(
            connection.device.modules,
            async_get_by_product_type(connection.product_type, NUMBER_TYPES),
        )
    ]


@callback
def async_setup_custom_ecomax_numbers(
    connection: EcomaxConnection, config_entry: PlumEcomaxConfigEntry
) -> list[EcomaxNumber]:
    """Set up the custom ecoMAX sensors."""
    return [
        EcomaxNumber(connection, description)
        for description in async_get_custom_entities(
            platform=Platform.NUMBER,
            source_device=DeviceType.ECOMAX,
            config_entry=config_entry,
            description_factory=EcomaxNumberEntityDescription,
        )
    ]


@dataclass(frozen=True, kw_only=True)
class MixerNumberEntityDescription(
    EcomaxNumberEntityDescription, SubdeviceEntityDescription
):
    """Describes a mixer number."""


MIXER_NUMBER_TYPES: tuple[MixerNumberEntityDescription, ...] = (
    MixerNumberEntityDescription(
        key="mixer_target_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_P},
        translation_key="target_mixer_temp",
    ),
    MixerNumberEntityDescription(
        key="min_target_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_P},
        translation_key="min_mixer_temp",
    ),
    MixerNumberEntityDescription(
        key="max_target_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_P},
        translation_key="max_mixer_temp",
    ),
    MixerNumberEntityDescription(
        key="circuit_target_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_I},
        translation_key="target_circuit_temp",
    ),
    MixerNumberEntityDescription(
        key="min_target_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        indexes={2, 3},
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_I},
        translation_key="min_circuit_temp",
    ),
    MixerNumberEntityDescription(
        key="max_target_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        indexes={2, 3},
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_I},
        translation_key="max_circuit_temp",
    ),
    MixerNumberEntityDescription(
        key="day_target_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        indexes={2, 3},
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_I},
        translation_key="day_target_circuit_temp",
    ),
    MixerNumberEntityDescription(
        key="night_target_temp",
        device_class=NumberDeviceClass.TEMPERATURE,
        indexes={2, 3},
        native_step=1,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        product_types={ProductType.ECOMAX_I},
        translation_key="night_target_circuit_temp",
    ),
)


class MixerNumber(MixerEntity, EcomaxNumber):
    """Represents a mixer number."""

    entity_description: MixerNumberEntityDescription

    def __init__(
        self,
        connection: EcomaxConnection,
        description: MixerNumberEntityDescription,
        index: int,
    ):
        """Initialize a new mixer number."""
        self.index = index
        super().__init__(connection, description)


@callback
def async_setup_mixer_numbers(connection: EcomaxConnection) -> list[MixerNumber]:
    """Set up the mixer numbers."""
    return [
        MixerNumber(connection, description, index)
        for index in cast(dict[int, Any], connection.device.mixers)
        for description in async_get_by_index(
            index,
            async_get_by_modules(
                connection.device.modules,
                async_get_by_product_type(connection.product_type, MIXER_NUMBER_TYPES),
            ),
        )
    ]


@callback
def async_setup_custom_mixer_numbers(
    connection: EcomaxConnection, config_entry: PlumEcomaxConfigEntry
) -> list[MixerNumber]:
    """Set up the custom mixer numbers."""
    return [
        MixerNumber(connection, description, index)
        for description, index in async_get_custom_entities(
            platform=Platform.NUMBER,
            source_device=DeviceType.MIXER,
            config_entry=config_entry,
            description_factory=MixerNumberEntityDescription,
        )
    ]


@dataclass(frozen=True, kw_only=True)
class ThermostatNumberEntityDescription(
    EcomaxNumberEntityDescription, SubdeviceEntityDescription
):
    """Describes a thermostat number."""


class ThermostatNumber(ThermostatEntity, EcomaxNumber):
    """Represents a thermostat number."""

    entity_description: ThermostatNumberEntityDescription

    def __init__(
        self,
        connection: EcomaxConnection,
        description: ThermostatNumberEntityDescription,
        index: int,
    ):
        """Initialize a new thermostat number."""
        self.index = index
        super().__init__(connection, description)


@callback
def async_setup_custom_thermostat_numbers(
    connection: EcomaxConnection, config_entry: PlumEcomaxConfigEntry
) -> list[ThermostatNumber]:
    """Set up the custom thermostat numbers."""
    return [
        ThermostatNumber(connection, description, index)
        for description, index in async_get_custom_entities(
            platform=Platform.NUMBER,
            source_device=DeviceType.THERMOSTAT,
            config_entry=config_entry,
            description_factory=ThermostatNumberEntityDescription,
        )
    ]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PlumEcomaxConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> bool:
    """Set up the number platform."""
    _LOGGER.debug("Starting setup of number platform...")

    connection = entry.runtime_data.connection
    entities = async_setup_ecomax_numbers(connection)

    # Add custom ecoMAX numbers immediately.
    immediate_entities: list[EcomaxNumber] = async_setup_custom_ecomax_numbers(
        connection, entry
    )

    async_register_entities(
        hass,
        entry,
        entities,
        async_add_entities,
        immediate_entities=immediate_entities,
    )

    # Add mixer/circuit numbers.
    if connection.has_mixers:
        async_register_sub_device_entities(
            hass,
            entry,
            connection,
            ATTR_MIXERS,
            async_add_entities,
            entities_fn=partial(async_setup_mixer_numbers, connection),
            custom_entities_fn=partial(
                async_setup_custom_mixer_numbers, connection, entry
            ),
        )

    # Add thermostat numbers.
    if connection.has_thermostats:
        async_register_sub_device_entities(
            hass,
            entry,
            connection,
            ATTR_THERMOSTATS,
            async_add_entities,
            custom_entities_fn=partial(
                async_setup_custom_thermostat_numbers, connection, entry
            ),
        )

    return True
