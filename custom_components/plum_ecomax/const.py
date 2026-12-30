"""Constants for the Plum ecoMAX integration."""

from enum import StrEnum, unique
from typing import Final

DOMAIN = "plum_ecomax"
MANUFACTURER: Final = "Plum Sp. z o.o."

# Generic attributes.
ATTR_CODE: Final = "code"
ATTR_ENTITIES: Final = "entities"
ATTR_FROM: Final = "from"
ATTR_MIXERS: Final = "mixers"
ATTR_MODE: Final = "mode"
ATTR_MODULES: Final = "modules"
ATTR_PASSWORD: Final = "password"
ATTR_PRODUCT: Final = "product"
ATTR_REGDATA: Final = "regdata"
ATTR_THERMOSTATS: Final = "thermostats"
ATTR_TO: Final = "to"
ATTR_VALUE: Final = "value"
ATTR_WATER_HEATER: Final = "water_heater"
ATTR_WEEKDAYS: Final = "weekdays"

# Baudrates.
BAUDRATES: Final[tuple[int, ...]] = (
    9600,
    14400,
    19200,
    38400,
    57600,
    115200,
)

# Configuration flow.
CONF_BAUDRATE: Final = "baudrate"
CONF_CAPABILITIES: Final = "capabilities"
CONF_CONNECTION_TYPE: Final = "connection_type"
CONF_DEVICE: Final = "device"
CONF_HOST: Final = "host"
CONF_KEY: Final = "key"
CONF_MODEL: Final = "model"
CONF_PORT: Final = "port"
CONF_PRODUCT_ID: Final = "product_id"
CONF_PRODUCT_TYPE: Final = "product_type"
CONF_SOFTWARE: Final = "software"
CONF_SOURCE_DEVICE: Final = "source_device"
CONF_STEP: Final = "step"
CONF_SUB_DEVICES: Final = "sub_devices"
CONF_UID: Final = "uid"
CONF_UPDATE_INTERVAL: Final = "update_interval"

# Connection types.
CONNECTION_TYPE_SERIAL: Final = "Serial"
CONNECTION_TYPE_TCP: Final = "TCP"

# Defaults.
DEFAULT_BAUDRATE: Final = BAUDRATES[-1]
DEFAULT_CONNECTION_TYPE: Final = CONNECTION_TYPE_TCP
DEFAULT_PORT: Final = 8899
DEFAULT_TOLERANCE: Final = 0.1

# Events.
EVENT_PLUM_ECOMAX_ALERT: Final = "plum_ecomax_alert"


# Enums.
@unique
class Weekday(StrEnum):
    """Contains weekdays."""

    MONDAY = "monday"
    TUESDAY = "tuesday"
    WEDNESDAY = "wednesday"
    THURSDAY = "thursday"
    FRIDAY = "friday"
    SATURDAY = "saturday"
    SUNDAY = "sunday"


@unique
class Preset(StrEnum):
    """Contains a schedule presets."""

    DAY = "day"
    NIGHT = "night"


@unique
class ScheduleType(StrEnum):
    """Contains a list of schedules."""

    HEATING = "heating"
    WATER_HEATER = "water_heater"
    CIRCULATION_PUMP = "circulation_pump"
    BOILER_WORK = "boiler_work"


@unique
class DeviceType(StrEnum):
    """Known devices, represented by PyPlumIO's Device class."""

    ECOMAX = "ecomax"
    MIXER = "mixer"
    THERMOSTAT = "thermostat"


LOGICAL_DEVICES: Final = (DeviceType.MIXER, DeviceType.THERMOSTAT)


@unique
class ModuleType(StrEnum):
    """Known ecoMAX modules."""

    A = "module_a"
    B = "module_b"
    C = "module_c"
    ECOLAMBDA = "ecolambda"
    ECOSTER = "ecoster"
    PANEL = "panel"
