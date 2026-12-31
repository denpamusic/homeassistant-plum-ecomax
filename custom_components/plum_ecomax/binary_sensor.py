"""Platform for binary sensor integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
import logging
from typing import Any, override

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from pyplumio.const import ProductType
from pyplumio.devices.ecomax import ATTR_MIXERS, ATTR_THERMOSTATS

from . import PlumEcomaxConfigEntry
from .connection import EcomaxConnection
from .const import DeviceType
from .entity import (
    EcomaxEntity,
    EcomaxEntityDescription,
    MixerEntity,
    RegdataEntity,
    ThermostatEntity,
    async_get_by_modules,
    async_get_by_product_type,
    async_get_custom_entities,
    async_register_entities,
    async_register_sub_device_entities,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class EcomaxBinarySensorEntityDescription(
    EcomaxEntityDescription, BinarySensorEntityDescription
):
    """Describes an ecoMAX binary sensor."""

    value_fn: Callable[[Any], Any]


BINARY_SENSOR_TYPES: tuple[EcomaxBinarySensorEntityDescription, ...] = (
    EcomaxBinarySensorEntityDescription(
        key="heating_pump",
        device_class=BinarySensorDeviceClass.RUNNING,
        translation_key="heating_pump",
        value_fn=lambda x: x,
    ),
    EcomaxBinarySensorEntityDescription(
        key="water_heater_pump",
        device_class=BinarySensorDeviceClass.RUNNING,
        translation_key="water_heater_pump",
        value_fn=lambda x: x,
    ),
    EcomaxBinarySensorEntityDescription(
        key="circulation_pump",
        device_class=BinarySensorDeviceClass.RUNNING,
        translation_key="circulation_pump",
        value_fn=lambda x: x,
    ),
    EcomaxBinarySensorEntityDescription(
        key="pending_alerts",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        translation_key="alert",
        value_fn=lambda x: x > 0,
    ),
    EcomaxBinarySensorEntityDescription(
        key="connected",
        always_available=True,
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        translation_key="connection_status",
        value_fn=lambda x: x,
    ),
    EcomaxBinarySensorEntityDescription(
        key="fan",
        device_class=BinarySensorDeviceClass.RUNNING,
        product_types={ProductType.ECOMAX_P},
        translation_key="fan",
        value_fn=lambda x: x,
    ),
    EcomaxBinarySensorEntityDescription(
        key="fan2_exhaust",
        device_class=BinarySensorDeviceClass.RUNNING,
        product_types={ProductType.ECOMAX_P},
        translation_key="exhaust_fan",
        value_fn=lambda x: x,
    ),
    EcomaxBinarySensorEntityDescription(
        key="feeder",
        device_class=BinarySensorDeviceClass.RUNNING,
        product_types={ProductType.ECOMAX_P},
        translation_key="feeder",
        value_fn=lambda x: x,
        entity_registry_enabled_default=False,
    ),
    EcomaxBinarySensorEntityDescription(
        key="lighter",
        device_class=BinarySensorDeviceClass.RUNNING,
        product_types={ProductType.ECOMAX_P},
        translation_key="lighter",
        value_fn=lambda x: x,
    ),
    EcomaxBinarySensorEntityDescription(
        key="solar_pump",
        device_class=BinarySensorDeviceClass.RUNNING,
        product_types={ProductType.ECOMAX_I},
        translation_key="solar_pump",
        value_fn=lambda x: x,
    ),
    EcomaxBinarySensorEntityDescription(
        key="fireplace_pump",
        device_class=BinarySensorDeviceClass.RUNNING,
        product_types={ProductType.ECOMAX_I},
        translation_key="fireplace_pump",
        value_fn=lambda x: x,
    ),
)


class EcomaxBinarySensor(EcomaxEntity, BinarySensorEntity):
    """Represents an ecoMAX binary sensor."""

    entity_description: EcomaxBinarySensorEntityDescription

    @override
    async def async_update(self, value: Any) -> None:
        """Update entity state."""
        self._attr_is_on = self.entity_description.value_fn(value)
        self.async_write_ha_state()


@callback
def async_setup_ecomax_binary_sensors(
    connection: EcomaxConnection,
) -> list[EcomaxBinarySensor]:
    """Set up the ecoMAX binary sensors."""
    return [
        EcomaxBinarySensor(connection, description)
        for description in async_get_by_modules(
            connection.device.modules,
            async_get_by_product_type(connection.product_type, BINARY_SENSOR_TYPES),
        )
    ]


@callback
def async_setup_custom_ecomax_binary_sensors(
    connection: EcomaxConnection, config_entry: PlumEcomaxConfigEntry
) -> list[EcomaxBinarySensor]:
    """Set up the custom ecoMAX binary sensors."""
    description_partial = partial(
        EcomaxBinarySensorEntityDescription, value_fn=lambda x: x
    )
    return [
        EcomaxBinarySensor(connection, description)
        for description in async_get_custom_entities(
            platform=Platform.BINARY_SENSOR,
            source_device=DeviceType.ECOMAX,
            config_entry=config_entry,
            description_factory=description_partial,
        )
    ]


@dataclass(frozen=True, kw_only=True)
class MixerBinarySensorEntityDescription(EcomaxBinarySensorEntityDescription):
    """Describes a mixer binary sensor."""


MIXER_BINARY_SENSOR_TYPES: tuple[MixerBinarySensorEntityDescription, ...] = (
    MixerBinarySensorEntityDescription(
        key="pump",
        device_class=BinarySensorDeviceClass.RUNNING,
        product_types={ProductType.ECOMAX_P},
        translation_key="mixer_pump",
        value_fn=lambda x: x,
    ),
    MixerBinarySensorEntityDescription(
        key="pump",
        device_class=BinarySensorDeviceClass.RUNNING,
        product_types={ProductType.ECOMAX_I},
        translation_key="circuit_pump",
        value_fn=lambda x: x,
    ),
)


class MixerBinarySensor(MixerEntity, EcomaxBinarySensor):
    """Represents a mixer binary sensor."""

    entity_description: MixerBinarySensorEntityDescription

    def __init__(
        self,
        connection: EcomaxConnection,
        description: MixerBinarySensorEntityDescription,
        index: int,
    ):
        """Initialize a new mixer binary sensor."""
        self.index = index
        super().__init__(connection, description)


@callback
def async_setup_mixer_binary_sensors(
    connection: EcomaxConnection,
) -> list[MixerBinarySensor]:
    """Set up the mixer binary sensors."""
    return [
        MixerBinarySensor(connection, description, index)
        for index in connection.device.mixers
        for description in async_get_by_modules(
            connection.device.modules,
            async_get_by_product_type(
                connection.product_type, MIXER_BINARY_SENSOR_TYPES
            ),
        )
    ]


@callback
def async_setup_custom_mixer_binary_sensors(
    connection: EcomaxConnection, config_entry: PlumEcomaxConfigEntry
) -> list[MixerBinarySensor]:
    """Set up the custom mixer binary sensors."""
    description_partial = partial(
        MixerBinarySensorEntityDescription, value_fn=lambda x: x
    )
    return [
        MixerBinarySensor(connection, description, index)
        for description, index in async_get_custom_entities(
            platform=Platform.BINARY_SENSOR,
            source_device=DeviceType.MIXER,
            config_entry=config_entry,
            description_factory=description_partial,
        )
    ]


@dataclass(frozen=True, kw_only=True)
class RegdataBinarySensorEntityDescription(EcomaxBinarySensorEntityDescription):
    """Describes a regulator data binary sensor."""


class RegdataBinarySensor(RegdataEntity, EcomaxBinarySensor):
    """Represents a regulator data binary sensor."""

    @override
    async def async_update(self, regdata: dict[int, Any]) -> None:
        """Update entity state."""
        self._attr_is_on = self.entity_description.value_fn(
            regdata.get(self._regdata_key, None)
        )
        self.async_write_ha_state()


@callback
def async_setup_custom_regdata_binary_sensors(
    connection: EcomaxConnection, config_entry: PlumEcomaxConfigEntry
) -> list[RegdataBinarySensor]:
    """Set up the custom regulator data binary sensors."""
    description_partial = partial(
        RegdataBinarySensorEntityDescription, value_fn=lambda x: x
    )
    return [
        RegdataBinarySensor(connection, description)
        for description in async_get_custom_entities(
            platform=Platform.BINARY_SENSOR,
            source_device="regdata",
            config_entry=config_entry,
            description_factory=description_partial,
        )
    ]


@dataclass(frozen=True, kw_only=True)
class ThermostatBinarySensorEntityDescription(EcomaxBinarySensorEntityDescription):
    """Describes a thermostat binary sensor."""


class ThermostatBinarySensor(ThermostatEntity, EcomaxBinarySensor):
    """Represents a thermostat binary sensor."""

    entity_description: ThermostatBinarySensorEntityDescription

    def __init__(
        self,
        connection: EcomaxConnection,
        description: ThermostatBinarySensorEntityDescription,
        index: int,
    ):
        """Initialize a new thermostat binary sensor."""
        self.index = index
        super().__init__(connection, description)


@callback
def async_setup_custom_thermostat_binary_sensors(
    connection: EcomaxConnection, config_entry: PlumEcomaxConfigEntry
) -> list[ThermostatBinarySensor]:
    """Set up the custom thermostat binary sensors."""
    description_partial = partial(
        ThermostatBinarySensorEntityDescription, value_fn=lambda x: x
    )
    return [
        ThermostatBinarySensor(connection, description, index)
        for description, index in async_get_custom_entities(
            platform=Platform.BINARY_SENSOR,
            source_device=DeviceType.THERMOSTAT,
            config_entry=config_entry,
            description_factory=description_partial,
        )
    ]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PlumEcomaxConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> bool:
    """Set up the binary sensor platform."""
    _LOGGER.debug("Starting setup of binary sensor platform...")

    connection = entry.runtime_data.connection
    entities = async_setup_ecomax_binary_sensors(connection)

    # Add custom ecoMAX and regulator data binary sensors immediately.
    immediate_entities: list[EcomaxBinarySensor] = (
        async_setup_custom_ecomax_binary_sensors(connection, entry)
    )
    immediate_entities += async_setup_custom_regdata_binary_sensors(connection, entry)

    async_register_entities(
        hass,
        entry,
        entities,
        async_add_entities,
        immediate_entities=immediate_entities,
    )

    # Add mixer/circuit binary sensors.
    if connection.has_mixers:
        async_register_sub_device_entities(
            hass,
            entry,
            connection,
            ATTR_MIXERS,
            async_add_entities,
            entities_fn=partial(async_setup_mixer_binary_sensors, connection),
            custom_entities_fn=partial(
                async_setup_custom_mixer_binary_sensors, connection, entry
            ),
        )

    # Add thermostat binary sensors.
    if connection.has_thermostats:
        async_register_sub_device_entities(
            hass,
            entry,
            connection,
            ATTR_THERMOSTATS,
            async_add_entities,
            custom_entities_fn=partial(
                async_setup_custom_thermostat_binary_sensors, connection, entry
            ),
        )

    return True
