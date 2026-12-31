"""Connection handler for Plum ecoMAX."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from contextlib import suppress
from functools import cached_property
import logging
import math
from typing import Any, Final, cast

from aiohttp.resolver import AsyncResolver
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
import pyplumio
from pyplumio.connection import Connection
from pyplumio.const import ATTR_SENSORS, ProductType
from pyplumio.devices import PhysicalDevice
from pyplumio.devices.ecomax import ATTR_MIXERS, ATTR_THERMOSTATS
from pyplumio.structures.sensor_data import (
    ATTR_MIXERS_CONNECTED,
    ATTR_THERMOSTATS_CONNECTED,
    ATTR_WATER_HEATER_TEMP,
)

from .const import (
    CONF_BAUDRATE,
    CONF_CONNECTION_TYPE,
    CONF_DEVICE,
    CONF_HOST,
    CONF_MODEL,
    CONF_PORT,
    CONF_PRODUCT_ID,
    CONF_PRODUCT_TYPE,
    CONF_SOFTWARE,
    CONF_SUB_DEVICES,
    CONF_UID,
    CONNECTION_TYPE_TCP,
    DEFAULT_BAUDRATE,
    DEFAULT_CONNECTION_TYPE,
    DEFAULT_PORT,
    DOMAIN,
    DeviceType,
)

ATTR_WATER_HEATER: Final = "water_heater"

DEFAULT_TIMEOUT: Final = 15

WAIT_FOR_DEVICE_SECONDS: Final = 30
WAIT_FOR_SENSORS_SECONDS: Final = 15
FORCE_CLOSE_AFTER_SECONDS: Final = 10

_LOGGER = logging.getLogger(__name__)


async def async_resolve_host_name(hass: HomeAssistant, host: str) -> str | None:
    """Resolve a host name via async resolver."""
    resolver = AsyncResolver(loop=hass.loop)
    result = await resolver.resolve(host)
    await resolver.close()
    if not result:
        return None

    return result[0][CONF_HOST]


async def async_get_connection_handler(
    connection_type: str, data: Mapping[str, Any]
) -> Connection:
    """Return the connection handler."""
    _LOGGER.debug("Getting connection handler for type: %s...", connection_type)
    if connection_type == CONNECTION_TYPE_TCP:
        host = data[CONF_HOST]
        port = data.get(CONF_PORT, DEFAULT_PORT)
        url = f"socket://{host}:{port}"
    else:
        url = cast(str, data[CONF_DEVICE])

    baudrate = cast(int, data.get(CONF_BAUDRATE, DEFAULT_BAUDRATE))
    return pyplumio.SerialConnection(url=url, baudrate=baudrate)


async def async_get_sub_devices(device: PhysicalDevice) -> list[str]:
    """Return the sub-devices."""
    _LOGGER.debug("Checking connected sub-devices...")

    sub_devices: list[str] = []

    # Wait until sensors are available.
    await device.wait_for(ATTR_SENSORS, timeout=DEFAULT_TIMEOUT)

    if (mixers_connected := device.get_nowait(ATTR_MIXERS_CONNECTED, 0)) > 0:
        _LOGGER.info(
            "Detected %d mixer%s.",
            mixers_connected,
            "s" if mixers_connected > 1 else "",
        )
        sub_devices.append(ATTR_MIXERS)

    if (thermostats_connected := device.get_nowait(ATTR_THERMOSTATS_CONNECTED, 0)) > 0:
        _LOGGER.info(
            "Detected %d thermostat%s.",
            thermostats_connected,
            "s" if thermostats_connected > 1 else "",
        )
        sub_devices.append(ATTR_THERMOSTATS)

    if ATTR_WATER_HEATER_TEMP in device.data and not math.isnan(
        device.data[ATTR_WATER_HEATER_TEMP]
    ):
        _LOGGER.info("Detected indirect water heater.")
        sub_devices.append(ATTR_WATER_HEATER)

    return sub_devices


class EcomaxConnection:
    """Represents an ecoMAX connection."""

    _connection: Connection
    _device: PhysicalDevice | None
    _hass: HomeAssistant
    entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, connection: Connection):
        """Initialize a new ecoMAX connection."""
        self._connection = connection
        self._device = None
        self._hass = hass
        self.entry = entry

    def __getattr__(self, name: str) -> Any:
        """Proxy calls to the underlying connection handler class."""
        if hasattr(self._connection, name):
            return getattr(self._connection, name)

        raise AttributeError

    async def async_setup(self) -> None:
        """Set up ecoMAX connection."""
        await self._connection.connect()
        async with self._connection.device(
            DeviceType.ECOMAX, timeout=WAIT_FOR_DEVICE_SECONDS
        ) as device:
            await device.wait_for(ATTR_SENSORS, timeout=WAIT_FOR_SENSORS_SECONDS)
            self._device = device

    async def async_close(self) -> None:
        """Close ecoMAX connection."""
        with suppress(asyncio.TimeoutError):
            await asyncio.wait_for(
                self._connection.close(), timeout=FORCE_CLOSE_AFTER_SECONDS
            )

    @property
    def device(self) -> PhysicalDevice:
        """Return the device handler."""
        if self._device is None:
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="device_not_ready",
                translation_placeholders={"device": self.model},
            )

        return self._device

    @cached_property
    def has_water_heater(self) -> bool:
        """Return if device has attached water heater."""
        return ATTR_WATER_HEATER in self.entry.data.get(CONF_SUB_DEVICES, [])

    @cached_property
    def has_thermostats(self) -> bool:
        """Return if device has attached thermostats."""
        return ATTR_THERMOSTATS in self.entry.data.get(CONF_SUB_DEVICES, [])

    @cached_property
    def has_mixers(self) -> bool:
        """Return if device has attached mixers."""
        return ATTR_MIXERS in self.entry.data.get(CONF_SUB_DEVICES, [])

    @cached_property
    def model(self) -> str:
        """Return the product model."""
        return cast(str, self.entry.data[CONF_MODEL])

    @cached_property
    def product_type(self) -> ProductType:
        """Return the product type."""
        return cast(ProductType, self.entry.data[CONF_PRODUCT_TYPE])

    @cached_property
    def product_id(self) -> int:
        """Return the product id."""
        return cast(int, self.entry.data[CONF_PRODUCT_ID])

    @cached_property
    def uid(self) -> str:
        """Return the product UID."""
        return cast(str, self.entry.data[CONF_UID])

    @cached_property
    def software(self) -> dict[str, str | None]:
        """Return the product software version."""
        return cast(dict[str, str | None], self.entry.data[CONF_SOFTWARE])

    @cached_property
    def name(self) -> str:
        """Return the connection name."""
        return self.entry.title

    @cached_property
    def configuration_url(self) -> str | None:
        """Return the configuration URL."""
        return (
            f"http://{self.entry.data[CONF_HOST]}"
            if self.entry.data.get(CONF_CONNECTION_TYPE, DEFAULT_CONNECTION_TYPE)
            == CONNECTION_TYPE_TCP
            else None
        )
