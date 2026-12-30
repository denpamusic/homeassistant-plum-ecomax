"""Test the climate platform."""

import asyncio
from math import isclose
from unittest.mock import Mock, patch

from freezegun import freeze_time
from homeassistant.components.climate import (
    DEFAULT_MAX_TEMP,
    DEFAULT_MIN_TEMP,
    DOMAIN as CLIMATE,
    PRESET_COMFORT,
    PRESET_ECO,
    ClimateEntityCapabilityAttribute,
    ClimateEntityFeature,
    ClimateEntityStateAttribute,
    ClimateService,
    ClimateServiceArgument,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_ENTITY_ID, ATTR_FRIENDLY_NAME
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from pyplumio.const import ATTR_CONNECTED
from pyplumio.devices.ecomax import EcoMAX
from pyplumio.devices.thermostat import Thermostat
from pyplumio.parameters import ParameterValues
from pyplumio.parameters.thermostat import ThermostatNumber, ThermostatNumberDescription
from pyplumio.structures.thermostat_parameters import ATTR_THERMOSTAT_PARAMETERS
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.plum_ecomax.climate import (
    HA_PRESET_TO_EM_TEMP,
    HA_TO_EM_MODE,
    PRESET_AIRING,
    PRESET_ANTIFREEZE,
    PRESET_AWAY,
    PRESET_HOLIDAYS,
    PRESET_PARTY,
    PRESET_SCHEDULE,
)
from custom_components.plum_ecomax.connection import EcomaxConnection
from custom_components.plum_ecomax.const import ATTR_THERMOSTATS
from tests.conftest import FLOAT_TOLERANCE


@pytest.fixture(autouse=True)
def bypass_connection_setup():
    """Mock async get current platform."""
    with patch("custom_components.plum_ecomax.connection.EcomaxConnection.async_setup"):
        yield


@pytest.fixture(autouse=True)
def bypass_async_migrate_entry():
    """Bypass async migrate entry."""
    with patch("custom_components.plum_ecomax.async_migrate_entry", return_value=True):
        yield


@pytest.fixture(name="frozen_time")
def fixture_frozen_time():
    """Get frozen time."""
    with freeze_time("2012-12-12 12:00:00") as frozen_time:
        yield frozen_time


@pytest.fixture(name="async_set_preset_mode")
async def fixture_async_set_preset_mode():
    """Set the climate preset mode."""

    async def async_set_preset_mode(
        hass: HomeAssistant, entity_id: str, preset_mode: str
    ):
        await hass.services.async_call(
            CLIMATE,
            ClimateService.SET_PRESET_MODE,
            {
                ATTR_ENTITY_ID: entity_id,
                ClimateServiceArgument.PRESET_MODE: preset_mode,
            },
            blocking=True,
        )
        return hass.states.get(entity_id)

    return async_set_preset_mode


@pytest.fixture(name="async_set_temperature")
async def fixture_async_set_temperature():
    """Set the climate temperature."""

    async def async_set_temperature(
        hass: HomeAssistant, entity_id: str, temperature: float
    ):
        await hass.services.async_call(
            CLIMATE,
            ClimateService.SET_TEMPERATURE,
            {
                ATTR_ENTITY_ID: entity_id,
                ClimateServiceArgument.TEMPERATURE: temperature,
            },
            blocking=True,
        )
        return hass.states.get(entity_id)

    return async_set_temperature


@pytest.mark.usefixtures("ecomax_p", "thermostats")
async def test_thermostat(
    hass: HomeAssistant,
    connection: EcomaxConnection,
    config_entry: MockConfigEntry,
    setup_config_entry,
    async_set_preset_mode,
    frozen_time,
    caplog,
) -> None:
    """Test thermostat."""
    await setup_config_entry()
    thermostat_entity_id = "climate.ecomax_thermostat_1_thermostat"
    thermostat_state_key = "state"
    thermostat_contacts_key = "contacts"
    thermostat_current_temperature_key = "current_temp"
    thermostat_target_temperature_key = "target_temp"
    thermostat_night_target_temperature_key = "night_target_temp"
    thermostat_mode_key = "mode"

    # Check entry.
    entity_registry = er.async_get(hass)
    entry = entity_registry.async_get(thermostat_entity_id)
    assert entry
    assert entry.translation_key == "thermostat"
    assert (
        entry.supported_features
        == ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
    )

    # Get initial value.
    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.state == HVACMode.HEAT
    assert state.attributes[ClimateEntityCapabilityAttribute.HVAC_MODES] == [
        HVACMode.HEAT
    ]
    assert state.attributes[ClimateEntityCapabilityAttribute.MIN_TEMP] == 10
    assert state.attributes[ClimateEntityCapabilityAttribute.MAX_TEMP] == 35
    assert isclose(
        state.attributes[ClimateEntityCapabilityAttribute.TARGET_TEMP_STEP],
        0.1,
        rel_tol=FLOAT_TOLERANCE,
    )
    assert state.attributes[ClimateEntityCapabilityAttribute.PRESET_MODES] == [
        PRESET_SCHEDULE,
        PRESET_ECO,
        PRESET_COMFORT,
        PRESET_AWAY,
        PRESET_AIRING,
        PRESET_PARTY,
        PRESET_HOLIDAYS,
        PRESET_ANTIFREEZE,
    ]
    assert state.attributes[ClimateEntityStateAttribute.CURRENT_TEMPERATURE] == 0
    assert state.attributes[ClimateEntityStateAttribute.HVAC_ACTION] == HVACAction.IDLE
    assert state.attributes[ClimateEntityStateAttribute.PRESET_MODE] == PRESET_SCHEDULE
    assert state.attributes[ATTR_FRIENDLY_NAME] == "ecoMAX Thermostat 1 Thermostat"

    # Dispatch new room temperature.
    frozen_time.move_to("12:00:10")
    await connection.device.thermostats[0].dispatch(
        thermostat_current_temperature_key, 18
    )
    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityStateAttribute.CURRENT_TEMPERATURE] == 18

    # Dispatch new thermostat state.
    await connection.device.thermostats[0].dispatch(
        thermostat_state_key, HA_TO_EM_MODE[PRESET_ECO]
    )
    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityStateAttribute.PRESET_MODE] == PRESET_ECO

    # Dispatch unknown thermostat state and check for log message.
    await connection.device.thermostats[0].dispatch(thermostat_state_key, 99)
    assert "Unknown climate preset 99" in caplog.text

    # Dispatch new thermostat contacts state.
    await connection.device.thermostats[0].dispatch(thermostat_contacts_key, True)
    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert (
        state.attributes[ClimateEntityStateAttribute.HVAC_ACTION] == HVACAction.HEATING
    )

    # Dispatch new thermostat target temperature.
    await connection.device.thermostats[0].dispatch(
        thermostat_night_target_temperature_key,
        ThermostatNumber(
            offset=0,
            device=connection.device.thermostats[0],
            values=ParameterValues(value=110, min_value=100, max_value=350),
            description=ThermostatNumberDescription(
                thermostat_night_target_temperature_key, step=10, size=2
            ),
        ),
    )
    await connection.device.thermostats[0].dispatch(
        thermostat_target_temperature_key, 11
    )
    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityStateAttribute.TARGET_TEMPERATURE] == 11

    # Test that thermostat preset mode can be set.
    with patch("pyplumio.devices.Device.set_nowait") as mock_set_nowait:
        state = await async_set_preset_mode(hass, thermostat_entity_id, PRESET_COMFORT)

    assert isinstance(state, State)
    mock_set_nowait.assert_called_once_with(
        thermostat_mode_key, HA_TO_EM_MODE[PRESET_COMFORT]
    )
    assert state.attributes[ClimateEntityStateAttribute.PRESET_MODE] == PRESET_COMFORT

    # Test without thermostat.
    await hass.config_entries.async_remove(config_entry.entry_id)
    with patch(
        "custom_components.plum_ecomax.connection.EcomaxConnection.has_thermostats",
        False,
    ):
        await setup_config_entry()

    entity_registry = er.async_get(hass)
    entry = entity_registry.async_get(thermostat_entity_id)
    assert not entry


@pytest.mark.usefixtures("ecomax_p", "thermostats")
async def test_thermostat_presets(
    hass: HomeAssistant,
    connection: EcomaxConnection,
    setup_config_entry,
    async_set_preset_mode,
    async_set_temperature,
) -> None:
    """Test thermostat presets."""
    await setup_config_entry()
    thermostat_entity_id = "climate.ecomax_thermostat_1_thermostat"
    thermostat_mode_key = "mode"
    thermostat_target_temperature_key = "target_temp"
    thermostat_day_target_temperature_key = "day_target_temp"
    thermostat_night_target_temperature_key = "night_target_temp"

    # Test that correct target temperature is being set depending on the preset.
    for preset, temperature in HA_PRESET_TO_EM_TEMP.items():
        with patch("pyplumio.devices.Device.set_nowait") as mock_set_nowait:
            await async_set_preset_mode(hass, thermostat_entity_id, preset)
            await async_set_temperature(hass, thermostat_entity_id, 19)

        mock_set_nowait.assert_any_call(temperature, 19)

    # Test that target temperature name doesn't change when
    # in airing mode.
    with patch("pyplumio.devices.Device.set_nowait") as mock_set_nowait:
        await async_set_preset_mode(hass, thermostat_entity_id, PRESET_ECO)
        await async_set_preset_mode(hass, thermostat_entity_id, PRESET_AIRING)
        await async_set_temperature(hass, thermostat_entity_id, 19)

    mock_set_nowait.assert_any_call(thermostat_night_target_temperature_key, 19)

    # Test that airing mode is correctly set.
    with patch("pyplumio.devices.Device.set_nowait") as mock_set_nowait:
        await connection.device.thermostats[0].dispatch(
            thermostat_mode_key,
            ThermostatNumber(
                offset=0,
                device=connection.device.thermostats[0],
                values=ParameterValues(value=4, min_value=0, max_value=7),
                description=ThermostatNumberDescription(
                    thermostat_mode_key, step=1, size=2
                ),
            ),
        )

    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityStateAttribute.PRESET_MODE] == PRESET_AIRING

    # Test that exiting airing mode works.
    with patch("pyplumio.devices.Device.set_nowait") as mock_set_nowait:
        await connection.device.thermostats[0].dispatch(
            thermostat_mode_key,
            ThermostatNumber(
                offset=0,
                device=connection.device.thermostats[0],
                values=ParameterValues(value=0, min_value=0, max_value=7),
                description=ThermostatNumberDescription(
                    thermostat_mode_key, step=1, size=2
                ),
            ),
        )

    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityStateAttribute.PRESET_MODE] == PRESET_SCHEDULE

    # Test that target temperature name is correct when
    # in day mode (schedule).
    with patch("pyplumio.devices.Device.set_nowait") as mock_set_nowait:
        await async_set_preset_mode(hass, thermostat_entity_id, PRESET_SCHEDULE)
        await connection.device.thermostats[0].dispatch(
            thermostat_target_temperature_key, 16
        )
        await async_set_temperature(hass, thermostat_entity_id, 17)

    mock_set_nowait.assert_any_call(thermostat_day_target_temperature_key, 17)

    # Test that target temperature name is correct when
    # in night mode (schedule).
    with patch("pyplumio.devices.Device.set_nowait") as mock_set_nowait:
        await async_set_preset_mode(hass, thermostat_entity_id, PRESET_SCHEDULE)
        await connection.device.thermostats[0].dispatch(
            thermostat_target_temperature_key, 10
        )
        await async_set_temperature(hass, thermostat_entity_id, 12)

    mock_set_nowait.assert_any_call(thermostat_night_target_temperature_key, 12)

    # Test that target temperature name doesn't change when
    # changing only target temperature.
    with patch("pyplumio.devices.Device.set_nowait") as mock_set_nowait:
        await async_set_preset_mode(hass, thermostat_entity_id, PRESET_SCHEDULE)
        await connection.device.thermostats[0].dispatch(
            thermostat_target_temperature_key, 21
        )
        await async_set_temperature(hass, thermostat_entity_id, 10)

    mock_set_nowait.assert_any_call(thermostat_night_target_temperature_key, 10)


async def test_thermostat_before_parameters_arrive(
    hass: HomeAssistant,
    ecomax_p: EcoMAX,
    connection: EcomaxConnection,
    setup_config_entry,
    async_set_temperature,
    caplog,
) -> None:
    """Test thermostat does not block when sensors arrive before parameters."""
    thermostat = Thermostat(write_queue=Mock(spec=asyncio.Queue), parent=ecomax_p)
    await thermostat.load(
        {
            "state": 0,
            "current_temp": 20.0,
            "target_temp": 16.0,
            "contacts": False,
        }
    )
    await ecomax_p.load({ATTR_THERMOSTATS: {0: thermostat}})

    with patch(
        "custom_components.plum_ecomax.connection.EcomaxConnection.has_thermostats",
        True,
    ):
        await setup_config_entry()

    thermostat_entity_id = "climate.ecomax_thermostat_1_thermostat"
    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityStateAttribute.PRESET_MODE] == PRESET_SCHEDULE
    assert state.attributes[ClimateEntityStateAttribute.TARGET_TEMPERATURE] == 16.0
    assert (
        state.attributes[ClimateEntityCapabilityAttribute.MIN_TEMP] == DEFAULT_MIN_TEMP
    )
    assert (
        state.attributes[ClimateEntityCapabilityAttribute.MAX_TEMP] == DEFAULT_MAX_TEMP
    )

    # Guard async_set_temperature when target_temperature_name is None.
    with patch("pyplumio.devices.Device.set_nowait") as mock_set_nowait:
        state = await async_set_temperature(hass, thermostat_entity_id, 21.0)

    mock_set_nowait.assert_not_called()
    assert (
        "Cannot set target temperature before thermostat parameters are loaded"
        in caplog.text
    )
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityStateAttribute.TARGET_TEMPERATURE] == 16.0

    # Also verify non-schedule preset before thermostat_parameters arrives.
    await thermostat.dispatch("state", HA_TO_EM_MODE[PRESET_COMFORT])
    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityStateAttribute.PRESET_MODE] == PRESET_COMFORT
    assert (
        state.attributes[ClimateEntityCapabilityAttribute.MIN_TEMP] == DEFAULT_MIN_TEMP
    )
    assert (
        state.attributes[ClimateEntityCapabilityAttribute.MAX_TEMP] == DEFAULT_MAX_TEMP
    )

    # Switch back to schedule and dispatch thermostat_parameters.
    await thermostat.dispatch("state", HA_TO_EM_MODE[PRESET_SCHEDULE])
    await thermostat.dispatch(
        ATTR_THERMOSTAT_PARAMETERS,
        [
            (0, ParameterValues(value=0, min_value=0, max_value=7)),
            (9, ParameterValues(value=160, min_value=120, max_value=280)),
            (10, ParameterValues(value=100, min_value=100, max_value=200)),
        ],
    )

    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityCapabilityAttribute.MIN_TEMP] == 12.0
    assert state.attributes[ClimateEntityCapabilityAttribute.MAX_TEMP] == 28.0

    with patch("pyplumio.devices.Device.set_nowait") as mock_set_nowait:
        state = await async_set_temperature(hass, thermostat_entity_id, 18.5)

    mock_set_nowait.assert_called_once_with("day_target_temp", 18.5)


@pytest.mark.usefixtures("ecomax_p")
async def test_thermostat_setup_without_thermostats_data(
    hass: HomeAssistant, setup_config_entry
) -> None:
    """Test climate setup skips when thermostats key is absent."""
    with patch(
        "custom_components.plum_ecomax.connection.EcomaxConnection.has_thermostats",
        True,
    ):
        await setup_config_entry()

    entity_registry = er.async_get(hass)
    assert entity_registry.async_get("climate.ecomax_thermostat_1_thermostat") is None


@pytest.mark.usefixtures("ecomax_p")
async def test_thermostat_registered_after_setup(
    hass: HomeAssistant,
    ecomax_p: EcoMAX,
    setup_config_entry,
) -> None:
    """Test thermostat registers when thermostats data arrives after setup."""
    with patch(
        "custom_components.plum_ecomax.connection.EcomaxConnection.has_thermostats",
        True,
    ):
        await setup_config_entry()

    entity_registry = er.async_get(hass)
    thermostat_entity_id = "climate.ecomax_thermostat_1_thermostat"
    assert entity_registry.async_get(thermostat_entity_id) is None

    thermostat = Thermostat(write_queue=Mock(spec=asyncio.Queue), parent=ecomax_p)
    await thermostat.load(
        {
            "state": 0,
            "current_temp": 20.0,
            "target_temp": 16.0,
            "contacts": False,
        }
    )
    await ecomax_p.dispatch(ATTR_THERMOSTATS, {0: thermostat})
    await hass.async_block_till_done()

    assert entity_registry.async_get(thermostat_entity_id) is not None
    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityStateAttribute.CURRENT_TEMPERATURE] == 20.0
    assert state.attributes[ClimateEntityStateAttribute.TARGET_TEMPERATURE] == 16.0


@pytest.mark.usefixtures("ecomax_p")
async def test_thermostat_set_preset_mode_before_parameters_arrive(
    hass: HomeAssistant,
    ecomax_p: EcoMAX,
    setup_config_entry,
    async_set_preset_mode,
    caplog,
) -> None:
    """Test async_set_preset_mode warns and skips when mode is not loaded."""
    thermostat = Thermostat(write_queue=Mock(spec=asyncio.Queue), parent=ecomax_p)
    await thermostat.load(
        {
            "state": 0,
            "current_temp": 20.0,
            "target_temp": 16.0,
            "contacts": False,
        }
    )
    await ecomax_p.load({ATTR_THERMOSTATS: {0: thermostat}})

    with patch(
        "custom_components.plum_ecomax.connection.EcomaxConnection.has_thermostats",
        True,
    ):
        await setup_config_entry()

    thermostat_entity_id = "climate.ecomax_thermostat_1_thermostat"
    with patch("pyplumio.devices.Device.set_nowait") as mock_set_nowait:
        state = await async_set_preset_mode(hass, thermostat_entity_id, PRESET_COMFORT)

    mock_set_nowait.assert_not_called()
    assert (
        "Cannot set preset mode before thermostat parameters are loaded" in caplog.text
    )
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityStateAttribute.PRESET_MODE] == PRESET_SCHEDULE


@pytest.mark.usefixtures("ecomax_p", "thermostats")
async def test_thermostat_parameters_refresh_bounds_when_target_name_unchanged(
    hass: HomeAssistant,
    connection: EcomaxConnection,
    setup_config_entry,
    async_set_preset_mode,
) -> None:
    """Test min/max bounds refresh on thermostat_parameters dispatch."""
    await setup_config_entry()
    thermostat_entity_id = "climate.ecomax_thermostat_1_thermostat"
    await async_set_preset_mode(hass, thermostat_entity_id, PRESET_COMFORT)

    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityCapabilityAttribute.MIN_TEMP] == 10.0
    assert state.attributes[ClimateEntityCapabilityAttribute.MAX_TEMP] == 35.0

    await connection.device.thermostats[0].dispatch(
        ATTR_THERMOSTAT_PARAMETERS,
        [
            (0, ParameterValues(value=2, min_value=0, max_value=7)),
            (9, ParameterValues(value=200, min_value=140, max_value=260)),
            (10, ParameterValues(value=150, min_value=100, max_value=200)),
        ],
    )

    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.attributes[ClimateEntityCapabilityAttribute.MIN_TEMP] == 14.0
    assert state.attributes[ClimateEntityCapabilityAttribute.MAX_TEMP] == 26.0


@pytest.mark.usefixtures("ecomax_p", "thermostats")
async def test_thermostat_unsubscribes_on_unload(
    hass: HomeAssistant,
    connection: EcomaxConnection,
    config_entry: MockConfigEntry,
    setup_config_entry,
    frozen_time,
) -> None:
    """Test unloading config entry unsubscribes all thermostat callbacks."""
    unsubscribe_spies: dict[str, Mock] = {}
    original_subscribe = Thermostat.subscribe

    def _capture_subscribe(self: Thermostat, name: str, callback) -> Mock:
        unsubscribe = original_subscribe(self, name, callback)
        unsubscribe_spy = Mock(wraps=unsubscribe)
        unsubscribe_spies[name] = unsubscribe_spy
        return unsubscribe_spy

    with patch.object(
        Thermostat, "subscribe", autospec=True, side_effect=_capture_subscribe
    ):
        await setup_config_entry()

    expected_keys = {
        "mode",
        "state",
        "contacts",
        "current_temp",
        "target_temp",
        ATTR_THERMOSTAT_PARAMETERS,
    }
    assert set(unsubscribe_spies) == expected_keys

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()

    for unsubscribe_spy in unsubscribe_spies.values():
        unsubscribe_spy.assert_called_once_with()

    thermostat = connection.device.thermostats[0]
    with patch(
        "custom_components.plum_ecomax.climate.EcomaxClimate.async_write_ha_state"
    ) as mock_write_state:
        frozen_time.move_to("12:00:10")
        await thermostat.dispatch("current_temp", 22.5)
        await thermostat.dispatch("state", HA_TO_EM_MODE[PRESET_ECO])
        await thermostat.dispatch("contacts", True)
        await thermostat.dispatch("target_temp", 19.0)
        await thermostat.dispatch("mode", HA_TO_EM_MODE[PRESET_COMFORT])
        await thermostat.dispatch(
            ATTR_THERMOSTAT_PARAMETERS,
            [(0, ParameterValues(value=2, min_value=0, max_value=7))],
        )
        await hass.async_block_till_done()

    mock_write_state.assert_not_called()
    state = hass.states.get("climate.ecomax_thermostat_1_thermostat")
    assert isinstance(state, State)
    assert state.state == "unavailable"


@pytest.mark.usefixtures("ecomax_p", "thermostats")
async def test_thermostat_availability_on_disconnect(
    hass: HomeAssistant,
    connection: EcomaxConnection,
    setup_config_entry,
) -> None:
    """Test thermostat availability reflects connection state."""
    connected_event = asyncio.Event()
    connected_event.set()
    with patch(
        "custom_components.plum_ecomax.connection.EcomaxConnection.connected",
        connected_event,
        create=True,
    ):
        await setup_config_entry()
        thermostat_entity_id = "climate.ecomax_thermostat_1_thermostat"
        state = hass.states.get(thermostat_entity_id)
        assert isinstance(state, State)
        assert state.state == HVACMode.HEAT

        connection.connected.clear()
        await connection.device.dispatch(ATTR_CONNECTED, False)
        await hass.async_block_till_done()
        state = hass.states.get(thermostat_entity_id)
        assert isinstance(state, State)
        assert state.state == "unavailable"

        connection.connected.set()
        await connection.device.dispatch(ATTR_CONNECTED, True)
        await hass.async_block_till_done()
        state = hass.states.get(thermostat_entity_id)
        assert isinstance(state, State)
        assert state.state == HVACMode.HEAT


@pytest.mark.usefixtures("ecomax_p")
async def test_thermostat_deferred_until_backing_key_arrives(
    hass: HomeAssistant,
    ecomax_p: EcoMAX,
    setup_config_entry,
) -> None:
    """Test thermostat with no backing keys defers until first key arrives."""
    thermostat = Thermostat(write_queue=Mock(spec=asyncio.Queue), parent=ecomax_p)
    await ecomax_p.load({ATTR_THERMOSTATS: {0: thermostat}})

    with patch(
        "custom_components.plum_ecomax.connection.EcomaxConnection.has_thermostats",
        True,
    ):
        await setup_config_entry()

    thermostat_entity_id = "climate.ecomax_thermostat_1_thermostat"
    entity_registry = er.async_get(hass)
    assert entity_registry.async_get(thermostat_entity_id) is None

    await thermostat.dispatch("current_temp", 21.5)
    await hass.async_block_till_done()

    assert entity_registry.async_get(thermostat_entity_id) is not None
    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert state.state == HVACMode.HEAT
    assert state.attributes[ClimateEntityStateAttribute.CURRENT_TEMPERATURE] == 21.5

    # Subsequent sibling key updates state without double-registering.
    await thermostat.dispatch("contacts", True)
    await hass.async_block_till_done()
    state = hass.states.get(thermostat_entity_id)
    assert isinstance(state, State)
    assert (
        state.attributes[ClimateEntityStateAttribute.HVAC_ACTION] == HVACAction.HEATING
    )
