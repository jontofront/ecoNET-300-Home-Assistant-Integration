"""Basic tests for ecoNET300 sensors."""

import copy
import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfEnergy

from custom_components.econet300.binary_sensor import (
    _controller_binary_sensor_keys,
    async_setup_entry as binary_sensor_async_setup_entry,
    create_binary_sensors,
    create_ecoster_binary_sensors,
)
from custom_components.econet300.common_functions import (
    ecoster_panel_exists,
    get_tile_electrical_power,
    is_ecomax360i_controller,
    is_ecosol_controller,
    resolve_information_param_id,
)
from custom_components.econet300.const import (
    COMPONENT_LAMBDA,
    DEFAULT_BINARY_SENSORS,
    DEFAULT_SENSORS,
    DOMAIN,
    ECOMAX360I_SENSORS,
    ECOSOL_BINARY_SENSORS,
    ECOSOL_CONTROLLER_MAP_REFERENCE_KEY,
    ECOSOL_SENSORS,
    ECOSTER_BINARY_SENSOR_KEY_PREFIXES,
    ECOSTER_BINARY_SENSORS,
    ECOSTER_SENSOR_KEY_PREFIXES,
    ECOSTER_SENSORS,
    EDIT_PARAMS_DATA_SENSOR_MAP,
    ENTITY_SENSOR_DEVICE_CLASS_MAP,
    ENTITY_UNIT_MAP,
    ENTITY_VALUE_PROCESSOR,
    INFORMATION_PARAMS_SENSOR_MAP,
    NUMBER_OF_AVAILABLE_ECOSTERS,
    SENSITIVE_PARAM_KEYS,
    SENSOR_ENUM_OPTIONS,
    SENSOR_MAP_KEY,
    SENSOR_MODE_MAPPING,
    SENSOR_STATUS_CO_MAPPING,
    SERVICE_API,
    SERVICE_COORDINATOR,
    STATE_CLASS_MAP,
    STATE_UNKNOWN,
)
from custom_components.econet300.entity import EconetEntity
from custom_components.econet300.sensor import (
    AlarmCountSensor,
    EconetSensor,
    EconetSensorEntityDescription,
    _controller_sensor_key_candidates,
    can_add_mixer,
    create_air_valve_sensors,
    create_controller_sensors,
    create_ecoster_sensors,
    create_sensor_entity_description,
)


class TestEconetSensorBasic:
    """Test basic sensor functionality."""

    # ruff: noqa: PLR6301
    def test_create_sensor_entity_description(self):
        """Test creating a sensor entity description."""
        # Test with a simple key
        description = create_sensor_entity_description("tempCO")

        assert description.key == "tempCO"
        assert description.translation_key == "temp_co"
        assert description.process_val is not None

    # ruff: noqa: PLR6301
    @pytest.mark.parametrize(
        "key",
        [
            "tempCO",
            "boilerPower",
            "boilerPowerKW",
            "fuelLevel",
            "tempCWU",
            "tempFeeder",
            "fanPower",
            "tempFlueGas",
            "tempBack",
            "quality",
            "signal",
        ],
    )
    def test_core_numeric_sensors_default_to_measurement(self, key: str) -> None:
        """Core numeric sensors must keep MEASUREMENT for long-term statistics."""
        description = create_sensor_entity_description(key)
        assert description.state_class == SensorStateClass.MEASUREMENT

    # ruff: noqa: PLR6301
    @pytest.mark.parametrize("key", ["mode", "statusCO", "controllerID"])
    def test_suppressed_keys_have_no_state_class(self, key: str) -> None:
        """Enum/status/string keys stay suppressed to None (no bogus statistics)."""
        description = create_sensor_entity_description(key)
        assert description.state_class is None

    # ruff: noqa: PLR6301
    @pytest.mark.parametrize(
        "key",
        ["ActualFlowTemp", "ActualReturnTemp", "Circuit1DesiredLWT"],
    )
    def test_ecomax360i_temperature_sensors_ignore_off_state(self, key: str) -> None:
        """ecoMAX360i temperature sensors should not publish off as numeric state."""
        description = create_sensor_entity_description(key)

        assert description.process_val("off") is None
        assert description.process_val("") is None
        assert description.process_val("34.5") == 34.5

    @pytest.mark.parametrize("key", ["mode", "transmission"])
    def test_enum_sensor_unknown_fallback_is_in_options(self, key: str) -> None:
        """Enum sensors must include STATE_UNKNOWN in options when processor can return it."""
        options = SENSOR_ENUM_OPTIONS.get(key)
        assert options is not None, f"Missing SENSOR_ENUM_OPTIONS for {key}"
        assert STATE_UNKNOWN in options, (
            f"STATE_UNKNOWN not in options for {key} — HA rejects the state"
        )

        processor = ENTITY_VALUE_PROCESSOR.get(key)
        assert processor is not None
        assert processor(9999) == STATE_UNKNOWN

    # ruff: noqa: PLR6301
    def test_mode_reuses_official_status_co_mapping(self) -> None:
        """Mode and transmission reuse SENSOR_STATUS_CO_MAPPING (ecoNET Mode{} / #247)."""
        mode_proc = ENTITY_VALUE_PROCESSOR["mode"]
        status_proc = ENTITY_VALUE_PROCESSOR["statusCO"]
        transmission_proc = ENTITY_VALUE_PROCESSOR["transmission"]

        assert SENSOR_MODE_MAPPING is SENSOR_STATUS_CO_MAPPING
        assert mode_proc(1) == "stop"
        assert mode_proc(2) == "fire_up"
        assert mode_proc(6) == "cleaning"
        assert mode_proc(1) == status_proc(1)
        assert mode_proc(6) == status_proc(6)
        assert transmission_proc(1) == "stop"
        assert transmission_proc(6) == "cleaning"

    # ruff: noqa: PLR6301
    def test_can_add_mixer_with_valid_data(self):
        """Test can_add_mixer with valid data."""
        # Create a mock coordinator with valid data
        mock_coordinator = Mock()
        mock_coordinator.data = {"regParams": {"mixerTemp1": 25.5}}
        mock_coordinator.has_reg_data.return_value = True

        # Test with valid mixer data
        result = can_add_mixer("mixerTemp1", mock_coordinator)
        assert result is True

    # ruff: noqa: PLR6301
    def test_can_add_mixer_with_invalid_data(self):
        """Test can_add_mixer with invalid data."""
        # Create a mock coordinator with invalid data
        mock_coordinator = Mock()
        mock_coordinator.data = {"regParams": {"mixerTemp1": None}}
        mock_coordinator.has_reg_data.return_value = True

        # Test with None value
        result = can_add_mixer("mixerTemp1", mock_coordinator)
        assert result is False

    # ruff: noqa: PLR6301
    def test_can_add_mixer_with_missing_data(self):
        """Test can_add_mixer with missing data."""
        # Create a mock coordinator with missing data
        mock_coordinator = Mock()
        mock_coordinator.data = {"regParams": {}}
        mock_coordinator.has_reg_data.return_value = False

        # Test with missing data
        result = can_add_mixer("mixerTemp1", mock_coordinator)
        assert result is False


class TestEconetSensorEntityDescription:
    """Test sensor entity description."""

    # ruff: noqa: PLR6301
    def test_entity_description_creation(self):
        """Test creating an entity description."""
        description = EconetSensorEntityDescription(
            key="testSensor", name="Test Sensor", process_val=lambda x: x * 2
        )

        assert description.key == "testSensor"
        assert description.name == "Test Sensor"
        assert description.process_val(5) == 10

    # ruff: noqa: PLR6301
    def test_entity_description_default_process_val(self):
        """Test default process_val function."""
        description = EconetSensorEntityDescription(key="testSensor")

        # Default process_val should return the value as-is
        assert description.process_val(42) == 42
        assert description.process_val("test") == "test"


class TestIsEcosolController:
    """Pattern match for sysParams controllerID (ecoSOL [n] product line)."""

    @pytest.mark.parametrize(
        "cid",
        [
            "ecoSOL",
            "ecoSOL 301",
            "ecoSOL 400",
            "ecoSOL 500",
            "ecoSOL500",
            "  ecoSOL 301  ",
        ],
    )
    def test_matches_ecosol_models(self, cid: str) -> None:
        assert is_ecosol_controller(cid)

    @pytest.mark.parametrize(
        "cid",
        [
            None,
            "",
            "ecoMAX860P3-V",
            "ecoSOL not_a_model",
            "ecosol 301",
        ],
    )
    def test_rejects_non_ecosol(self, cid: str | None) -> None:
        assert not is_ecosol_controller(cid)


class TestIsEcomax360iController:
    """sysParams controllerID for schema-style regParams (ecoMAX360 / 360i line)."""

    def test_matches_ecoMAX360i(self) -> None:
        assert is_ecomax360i_controller("ecoMAX360i")
        assert is_ecomax360i_controller("  ecoMAX360i  ")

    @pytest.mark.parametrize(
        "cid",
        [
            None,
            "",
            "ecoMAX360",
            "ecoMAX360i TOUCH",
            "ecoMAX860P3-V",
        ],
    )
    def test_rejects_other(self, cid: str | None) -> None:
        assert not is_ecomax360i_controller(cid)


class TestSensorMappingLogic:
    """Test sensor mapping logic for different controllerIDs."""

    # ruff: noqa: PLR6301
    @pytest.mark.parametrize(
        "cid",
        [
            "ecoSOL",
            "ecoSOL 301",
            "ecoSOL 400",
            "ecoSOL 500",
            "ecoSOL500",
        ],
    )
    def test_ecosol_models_use_ecosol_sensors(self, cid: str):
        """All ecoSOL [n] controllerIDs use ECOSOL_SENSORS (issues #219, #220)."""
        keys = _controller_sensor_key_candidates(cid)
        ecoSTER_stripped = keys - SENSOR_MAP_KEY.get("ecoSter", set())
        assert keys == ECOSOL_SENSORS
        assert ecoSTER_stripped == ECOSOL_SENSORS
        assert is_ecosol_controller(cid)

    # ruff: noqa: PLR6301
    def test_non_ecosol_controllers_use_default_sensors(self):
        """Boiler and other controllers use DEFAULT_SENSORS."""
        for controller_id in (
            "ecoMAX860P3-V",
            "SControl MK1",
            None,
        ):
            keys = _controller_sensor_key_candidates(controller_id)
            assert keys == DEFAULT_SENSORS

    def test_ecomax360i_uses_ecomax360i_sensors(self) -> None:
        """ecoMAX360i uses ``curr`` register keys, not boiler DEFAULT_SENSORS."""
        keys = _controller_sensor_key_candidates("ecoMAX360i")
        assert keys == ECOMAX360I_SENSORS
        assert "tempCO" not in keys
        assert "TempCircuit3" in keys

    @pytest.mark.parametrize("cid", ["ecoSOL", "ecoSOL 400", "ecoSOL500"])
    def test_ecosol_models_use_ecosol_binary_sensors(self, cid: str) -> None:
        """All ecoSOL controllers use ECOSOL_BINARY_SENSORS (issue #291)."""
        assert _controller_binary_sensor_keys(cid) == ECOSOL_BINARY_SENSORS

    @pytest.mark.parametrize("cid", ["ecoMAX860P3-V", "ecoMAX360i", None])
    def test_other_controllers_use_default_binary_sensors(
        self, cid: str | None
    ) -> None:
        """Non-ecoSOL controllers use DEFAULT_BINARY_SENSORS without ecoSTER keys."""
        keys = _controller_binary_sensor_keys(cid)
        assert keys == DEFAULT_BINARY_SENSORS - ECOSTER_BINARY_SENSORS

    # ruff: noqa: PLR6301
    def test_reference_mappings_exist_for_documentation(self):
        """SENSOR_MAP_KEY holds per-device sets; ecoSOL [n] reference matches runtime."""
        assert SENSOR_MAP_KEY[ECOSOL_CONTROLLER_MAP_REFERENCE_KEY] == ECOSOL_SENSORS
        assert SENSOR_MAP_KEY["ecoMAX360i"] == ECOMAX360I_SENSORS
        for cid in ("ecoSter", "lambda"):
            assert cid in SENSOR_MAP_KEY
            assert SENSOR_MAP_KEY[cid] != DEFAULT_SENSORS

    # ruff: noqa: PLR6301
    def test_unknown_controllers_use_default_sensors(self):
        """Unknown controllerID values use DEFAULT_SENSORS."""
        unknown_controllers = [
            "ecoMAX860D3-HB",
            "ecoMAX860P4-O MINI MATIC",
            "ecoMAX850P-R",
            "ecoMAX850R2-X",
            "ecoMAX810P-L TOUCH",
            "ecoMAX860P2-N TOUCH",
            "UnknownController",
        ]

        for controller_id in unknown_controllers:
            assert _controller_sensor_key_candidates(controller_id) == DEFAULT_SENSORS

    # ruff: noqa: PLR6301
    def test_default_sensors_comprehensive(self):
        """Test that DEFAULT_SENSORS contains comprehensive sensor set."""
        # Verify DEFAULT_SENSORS contains expected sensor types
        expected_sensors = {
            "tempCO",  # Boiler temperature
            "tempCWU",  # Hot water temperature
            "boilerPower",  # Boiler power
            "mode",  # Operation mode
            "statusCO",  # Boiler status
        }

        # All expected sensors should be in DEFAULT_SENSORS
        for sensor in expected_sensors:
            assert sensor in DEFAULT_SENSORS, (
                f"Expected sensor {sensor} not in DEFAULT_SENSORS"
            )

    # ruff: noqa: PLR6301
    def test_create_controller_sensors_ecosol301_fixture(self):
        """EcoSOL 301 regParams produce T1/P1 sensors, not boiler tempCO (issue #219)."""
        fixture_dir = Path(__file__).parent / "fixtures" / "ecoSOL301"
        reg_params = json.loads(
            (fixture_dir / "regParams.json").read_text(encoding="utf-8")
        )
        sys_params = json.loads(
            (fixture_dir / "sysParams.json").read_text(encoding="utf-8")
        )
        mock_coordinator = Mock()
        mock_coordinator.data = {"regParams": reg_params, "sysParams": sys_params}
        mock_api = Mock()

        entities = create_controller_sensors(mock_coordinator, mock_api)
        keys = {e.entity_description.key for e in entities}

        assert "T1" in keys
        assert "P1" in keys
        assert "tempCO" not in keys

    def test_create_controller_sensors_ecomax360_fixture(self) -> None:
        """ecoMAX360i ``curr`` keys produce circuit sensors, not boiler tempCO."""
        fixture_dir = Path(__file__).parent / "fixtures" / "ecoMAX360"
        reg_raw = json.loads(
            (fixture_dir / "regParams.json").read_text(encoding="utf-8")
        )
        reg_params = reg_raw.get("curr") or reg_raw
        sys_params = json.loads(
            (fixture_dir / "sysParams.json").read_text(encoding="utf-8")
        )
        mock_coordinator = Mock()
        mock_coordinator.data = {"regParams": reg_params, "sysParams": sys_params}
        mock_api = Mock()

        entities = create_controller_sensors(mock_coordinator, mock_api)
        keys = {e.entity_description.key for e in entities}

        assert "TempCircuit3" in keys
        assert "quality" in keys
        assert "tempCO" not in keys
        # editParams / informationParams-only keys (not in regParams/sysParams)
        assert "TargetFlowTemp" in keys
        assert "COP" in keys
        assert "AXENREGISTER64" in keys

    def test_sensitive_sysparams_keys_are_not_exposed(self) -> None:
        """Credentials/network keys in sysParams must never become sensors."""
        fixture_dir = Path(__file__).parent / "fixtures" / "ecoMAX810P-L"
        reg_params = json.loads(
            (fixture_dir / "regParams.json").read_text(encoding="utf-8")
        )
        sys_params = json.loads(
            (fixture_dir / "sysParams.json").read_text(encoding="utf-8")
        )
        # Guard: the fixture must actually contain the sensitive keys we filter,
        # otherwise this test would pass vacuously.
        present_sensitive = SENSITIVE_PARAM_KEYS & set(sys_params)
        assert present_sensitive, "fixture lacks sensitive keys to validate filtering"

        mock_coordinator = Mock()
        mock_coordinator.data = {"regParams": reg_params, "sysParams": sys_params}
        mock_api = Mock()

        entities = create_controller_sensors(mock_coordinator, mock_api)
        keys = {e.entity_description.key for e in entities}

        assert keys.isdisjoint(SENSITIVE_PARAM_KEYS)

    def test_raw_payload_sysparams_are_not_exposed_as_sensors(self) -> None:
        """List/dict payloads should stay attributes or diagnostics, not states."""
        fixture_dir = Path(__file__).parent / "fixtures" / "ecoMAX920P1-T"
        reg_params = json.loads(
            (fixture_dir / "regParams.json").read_text(encoding="utf-8")
        )
        sys_params = json.loads(
            (fixture_dir / "sysParams.json").read_text(encoding="utf-8")
        )
        sys_params["debugPayload"] = {"nested": True}
        sys_params["debugList"] = [{"value": 1}]
        assert isinstance(sys_params.get("alarms"), list)

        mock_coordinator = Mock()
        mock_coordinator.data = {"regParams": reg_params, "sysParams": sys_params}
        mock_api = Mock()

        entities = create_controller_sensors(mock_coordinator, mock_api)
        keys = {e.entity_description.key for e in entities}

        assert keys.isdisjoint({"alarms", "debugList", "debugPayload"})

    def test_binary_values_are_not_duplicated_as_sensors(self) -> None:
        """Binary sensor values should not also appear as raw sensors."""
        fixture_dir = Path(__file__).parent / "fixtures" / "ecoMAX920P1-T"
        reg_params = json.loads(
            (fixture_dir / "regParams.json").read_text(encoding="utf-8")
        )
        sys_params = json.loads(
            (fixture_dir / "sysParams.json").read_text(encoding="utf-8")
        )
        # Guards for the duplicated values visible in Home Assistant.
        assert "lan" in sys_params
        assert "fan" in reg_params
        assert "fanWorks" in reg_params
        assert "lighter" in reg_params
        assert "lighterWorks" in reg_params
        # Base ("connected") keys whose *Active/*Works run-state counterpart is a
        # binary sensor must be dropped from the plain sensor sweep too.
        assert "blowFan1" in reg_params
        assert "blowFan1Active" in reg_params
        assert "alarmOutput" in reg_params
        assert "alarmOutputWorks" in reg_params

        mock_coordinator = Mock()
        mock_coordinator.data = {"regParams": reg_params, "sysParams": sys_params}
        mock_api = Mock()

        entities = create_controller_sensors(mock_coordinator, mock_api)
        keys = {e.entity_description.key for e in entities}

        assert "tempCO" in keys
        assert keys.isdisjoint(
            {
                "fan",
                "fanWorks",
                "lan",
                "lighter",
                "lighterWorks",
                "alarmOutput",
                "alarmOutputWorks",
                "blowFan1",
                "blowFan1Active",
                "blowFan2",
                "blowFan2Active",
            }
        )

    def test_absent_mixer_setpoints_not_exposed_by_all_sensors(self) -> None:
        """All-sensors sweep must not create setpoints for unconnected mixers.

        On ecoMAX810P-L only Mixer 1 is connected (mixerTemp1 has a value);
        mixerTemp2/3/4 are null while mixerSetTemp2/3/4 still report values.
        The controller all-sensors sweep must not turn those phantom setpoints
        into "Mixer N target temperature" sensors (issue: device split logic).
        """
        fixture_dir = Path(__file__).parent / "fixtures" / "ecoMAX810P-L"
        reg_raw = json.loads(
            (fixture_dir / "regParams.json").read_text(encoding="utf-8")
        )
        reg_params = reg_raw.get("curr") or reg_raw
        sys_params = json.loads(
            (fixture_dir / "sysParams.json").read_text(encoding="utf-8")
        )
        # Guard: the fixture must contain phantom setpoints to validate filtering.
        assert reg_params.get("mixerTemp2") is None
        assert reg_params.get("mixerSetTemp2") is not None

        mock_coordinator = Mock()
        mock_coordinator.data = {"regParams": reg_params, "sysParams": sys_params}
        mock_api = Mock()

        entities = create_controller_sensors(mock_coordinator, mock_api)
        keys = {e.entity_description.key for e in entities}

        # Mixer temp/setpoint keys are owned by create_mixer_sensors(); the
        # all-sensors sweep must not emit any of them (connected or not).
        for mixer_num in (1, 2, 3, 4):
            assert f"mixerSetTemp{mixer_num}" not in keys
            assert f"mixerTemp{mixer_num}" not in keys
        # Phantom mixer pump sensors for unconnected mixers are dropped too.
        for mixer_num in (2, 3, 4):
            assert f"mixerPumpWorks{mixer_num}" not in keys

    def test_lambda_keys_not_duplicated_by_all_sensors(self) -> None:
        """Lambda sensors are owned by create_lambda_sensors, not the sweep.

        The all-sensors sweep must not emit lambda keys; otherwise their
        unique_ids collide with the device-grouped Lambda sensors and Home
        Assistant ignores one of them (observed: ``...-lambdaStatus`` already
        exists).
        """
        fixture_dir = Path(__file__).parent / "fixtures" / "ecoMAX810P-L"
        reg_raw = json.loads(
            (fixture_dir / "regParams.json").read_text(encoding="utf-8")
        )
        reg_params = reg_raw.get("curr") or reg_raw
        sys_params = json.loads(
            (fixture_dir / "sysParams.json").read_text(encoding="utf-8")
        )
        lambda_keys = SENSOR_MAP_KEY[COMPONENT_LAMBDA]
        # Guard: the fixture must actually expose lambda values to validate.
        assert lambda_keys & set(reg_params), "fixture lacks lambda keys to validate"

        mock_coordinator = Mock()
        mock_coordinator.data = {"regParams": reg_params, "sysParams": sys_params}
        mock_api = Mock()

        entities = create_controller_sensors(mock_coordinator, mock_api)
        keys = {e.entity_description.key for e in entities}

        assert keys.isdisjoint(lambda_keys)


ALL_FIXTURE_NAMES = sorted(
    path.name
    for path in (Path(__file__).parent / "fixtures").iterdir()
    if path.is_dir()
)

# Fixtures not listed here have no ecoSTER panel connected.
ECOSTER_CONNECTED_SLOTS: dict[str, set[int]] = {
    "SControl MK1": {1, 2},
    "SControl_EM892": {1},
    "ecoMAX850P-R": {1},
    "ecoMAX850R2-X": {1, 2},
    "ecoMAX860D3-HB": {1, 2},
    "ecoMAX860P3-O": {1},
    "ecoMAX920P1-O": {1},
    "ecoMAX920P1-T": {1},
}


class TestEcosterEntityCreation:
    """Test ecoSTER sensor and binary sensor creation from fixtures."""

    @staticmethod
    def _coordinator(load_fixture, fixture_name: str) -> Mock:
        """Return a coordinator mock with the fixture regParams and sysParams."""
        reg_raw = load_fixture(fixture_name, "regParams.json")
        coordinator = Mock()
        coordinator.data = {
            "regParams": reg_raw.get("curr") or reg_raw,
            "sysParams": load_fixture(fixture_name, "sysParams.json"),
        }
        return coordinator

    def test_entities_per_panel_on_ecomax860d3_hb(self, load_fixture) -> None:
        """Test each connected panel gets its entities and empty slot 3 none."""
        coordinator = self._coordinator(load_fixture, "ecoMAX860D3-HB")

        sensors = create_ecoster_sensors(coordinator, Mock())
        binary_sensors = create_ecoster_binary_sensors(coordinator, Mock())

        assert {(e.entity_description.key, e._idx) for e in sensors} == {
            ("ecoSterTemp1", 1),
            ("ecoSterSetTemp1", 1),
            ("ecoSterMode1", 1),
            ("ecoSterTemp2", 2),
            ("ecoSterSetTemp2", 2),
            ("ecoSterMode2", 2),
        }
        assert {(e.entity_description.key, e._idx) for e in binary_sensors} == {
            ("ecoSterContacts1", 1),
            ("ecoSterDaySched1", 1),
            ("ecoSterContacts2", 2),
            ("ecoSterDaySched2", 2),
        }

    @pytest.mark.parametrize("fixture_name", ALL_FIXTURE_NAMES)
    def test_entities_only_for_connected_slots(
        self, load_fixture, fixture_name
    ) -> None:
        """Test every fixture gets ecoSTER entities only for connected slots."""
        coordinator = self._coordinator(load_fixture, fixture_name)
        expected_slots = ECOSTER_CONNECTED_SLOTS.get(fixture_name, set())
        panel_slots = {
            slot
            for slot in range(1, NUMBER_OF_AVAILABLE_ECOSTERS + 1)
            if ecoster_panel_exists(coordinator.data, slot)
        }

        sensors = create_ecoster_sensors(coordinator, Mock())
        binary_sensors = create_ecoster_binary_sensors(coordinator, Mock())

        assert panel_slots == expected_slots
        assert {e._idx for e in sensors} == expected_slots
        assert {e._idx for e in binary_sensors} == expected_slots

    @pytest.mark.parametrize(
        ("prefixes", "keys"),
        [
            (ECOSTER_SENSOR_KEY_PREFIXES, ECOSTER_SENSORS),
            (ECOSTER_BINARY_SENSOR_KEY_PREFIXES, ECOSTER_BINARY_SENSORS),
        ],
    )
    def test_key_prefixes_match_ecoster_key_sets(self, prefixes, keys) -> None:
        """Test the key prefixes give exactly the ecoSTER key sets."""
        indexes = range(1, NUMBER_OF_AVAILABLE_ECOSTERS + 1)

        assert {f"{prefix}{idx}" for prefix in prefixes for idx in indexes} == keys


class TestBinarySensorSetup:
    """Test the binary sensor platform setup on the controller fixtures."""

    def test_ecosol500_controller_binary_sensors(self, load_fixture) -> None:
        """Test ecoSOL 500 gets its connectivity binary sensors once."""
        coordinator = TestEcosterEntityCreation._coordinator(load_fixture, "ecoSOL500")

        entities = create_binary_sensors(coordinator, Mock())

        assert sorted(e.entity_description.key for e in entities) == [
            "ecosrvHttps",
            "fuelConsumptionCalc",
            "lan",
            "mainSrv",
            "wifi",
        ]

    @pytest.mark.asyncio
    @pytest.mark.parametrize("fixture_name", ALL_FIXTURE_NAMES)
    async def test_setup_creates_each_unique_id_once(
        self, load_fixture, fixture_name
    ) -> None:
        """Test no binary sensor unique ID is created twice (issue #291)."""
        coordinator = TestEcosterEntityCreation._coordinator(load_fixture, fixture_name)
        api = Mock(uid="test-uid")
        entry = Mock(entry_id="entry", options={})
        hass = Mock()
        hass.data = {
            DOMAIN: {"entry": {SERVICE_COORDINATOR: coordinator, SERVICE_API: api}}
        }
        async_add_entities = Mock()

        await binary_sensor_async_setup_entry(hass, entry, async_add_entities)

        entities = async_add_entities.call_args.args[0]
        unique_ids = [entity.unique_id for entity in entities]
        assert len(unique_ids) == len(set(unique_ids))


class TestAlarmCountSensor:
    """Test alarm history presentation attributes."""

    def test_alarm_count_exposes_structured_history(self) -> None:
        """Recent alarm attributes expose structured data for the frontend."""
        entity = object.__new__(AlarmCountSensor)
        entity.coordinator = Mock()
        entity.coordinator.data = {
            "sysParams": {
                "alarms": [
                    {
                        "code": 7,
                        "fromDate": "2026-04-24 21:36:06",
                        "service": False,
                        "toDate": "2026-04-24 21:40:00",
                    },
                    {
                        "code": 0,
                        "fromDate": "2026-06-01 22:51:31",
                        "service": False,
                        "toDate": None,
                    },
                ]
            },
            "rmData": {"alarmsNames": {"0": "Alarm continues!", "7": "Sensor error"}},
        }
        entity.async_write_ha_state = Mock()

        AlarmCountSensor._handle_coordinator_update(entity)
        attrs = entity.extra_state_attributes

        assert entity._attr_native_value == 2
        # Presentation belongs to the frontend, so only structured data is exposed.
        assert set(attrs) == {"recent_alarms"}
        first, second = attrs["recent_alarms"]
        assert first["description"] == "Sensor error"
        assert first["is_active"] is False
        assert second["description"] == "Alarm continues!"
        assert second["is_active"] is True


class TestGetDataSourcesTuple:
    """Test _get_data_sources returns the correct 6-tuple structure."""

    @staticmethod
    def _build_entity(coordinator_data: dict | None) -> EconetEntity:
        """Create a minimal entity wired to coordinator data."""
        entity = object.__new__(EconetEntity)
        entity.coordinator = Mock()
        entity.coordinator.data = coordinator_data
        return entity

    def test_returns_six_element_tuple(self) -> None:
        """_get_data_sources returns a 6-tuple with all data sources."""
        coord_data = {
            "sysParams": {"controllerID": "ecoMAX360i"},
            "regParams": {"tempCO": 65.5},
            "paramsEdits": {"k": 1},
            "mergedData": {"parameters": {}},
            "editParams": {"1211": {"value": 0}},
            "informationParams": {"221": [True, [[0, 1, 0]]]},
        }
        entity = self._build_entity(coord_data)
        sources = entity._get_data_sources()
        assert len(sources) == 6
        assert sources[0] == coord_data["sysParams"]
        assert sources[1] == coord_data["regParams"]
        assert sources[2] == coord_data["paramsEdits"]
        assert sources[3] == coord_data["mergedData"]
        assert sources[4] == coord_data["editParams"]
        assert sources[5] == coord_data["informationParams"]

    def test_defaults_missing_keys_to_empty_dict(self) -> None:
        """Missing data keys default to empty dicts (backward compatibility)."""
        coord_data = {
            "sysParams": {"controllerID": "ecoMAX860P3-V"},
            "regParams": {"tempCO": 65.5},
            "paramsEdits": {},
        }
        entity = self._build_entity(coord_data)
        sources = entity._get_data_sources()
        assert len(sources) == 6
        assert sources[4] == {}  # editParams
        assert sources[5] == {}  # informationParams

    def test_none_coordinator_data(self) -> None:
        """None coordinator data yields all empty dicts."""
        entity = self._build_entity(None)
        sources = entity._get_data_sources()
        assert len(sources) == 6
        assert all(s == {} for s in sources)


class TestEditParamsSensorMaps:
    """Validate INFORMATION_PARAMS_SENSOR_MAP and EDIT_PARAMS_DATA_SENSOR_MAP."""

    def test_info_params_keys_in_ecomax360i_sensors(self) -> None:
        """All informationParams sensor keys should be in ECOMAX360I_SENSORS."""
        for key in INFORMATION_PARAMS_SENSOR_MAP:
            assert key in ECOMAX360I_SENSORS, (
                f"{key} in INFORMATION_PARAMS_SENSOR_MAP but missing from ECOMAX360I_SENSORS"
            )

    def test_periodic_energy_consumption_is_energy_total(self) -> None:
        """Energy counter 204 is reported in Wh and must be a resettable total.

        The controller reports this in watt-hours (unit index 11), not kWh, and
        it can be zeroed via the EreaseEnergy parameter - so TOTAL_INCREASING,
        which tolerates resets, rather than TOTAL.
        """
        key = "PeriodicEnergyConsumption"
        assert INFORMATION_PARAMS_SENSOR_MAP[key] == "204"
        assert ENTITY_UNIT_MAP[key] == UnitOfEnergy.WATT_HOUR
        assert ENTITY_SENSOR_DEVICE_CLASS_MAP[key] == SensorDeviceClass.ENERGY
        assert STATE_CLASS_MAP[key] == SensorStateClass.TOTAL_INCREASING
        # informationParams yields strings; without _numeric_or_none the sensor
        # would keep a string native_value and _sync_state would drop state_class.
        processor = ENTITY_VALUE_PROCESSOR[key]
        assert processor("12119.5") == 12119.5
        assert processor("off") is None

    @pytest.mark.parametrize("key", ["totalEnergy", "periodicEnergy"])
    def test_electric_boiler_energy_is_energy_dashboard_ready(self, key: str) -> None:
        """Electric boiler energy counters (#237) suit the Energy Dashboard."""
        description = create_sensor_entity_description(key)
        assert description.native_unit_of_measurement == UnitOfEnergy.KILO_WATT_HOUR
        assert description.device_class == SensorDeviceClass.ENERGY
        assert description.state_class == SensorStateClass.TOTAL_INCREASING
        assert description.process_val("1234.5") == 1234.5
        assert description.process_val(None) is None

    def test_wifi_signal_string_keeps_measurement(self) -> None:
        """The Wi-Fi signal arrives as a string like "-79" (#275).

        A string value makes _sync_state drop the state class at runtime, so
        Home Assistant stops the long-term statistics of the sensor.
        """
        description = create_sensor_entity_description("signal")
        assert description.process_val("-79") == -79
        assert description.process_val("") is None
        assert description.process_val(0) == 0

        sensor = object.__new__(EconetSensor)
        sensor.entity_description = description
        sensor._raw_value = None
        sensor.async_write_ha_state = Mock()
        sensor._sync_state("-79")
        assert sensor._attr_native_value == -79
        assert sensor._attr_state_class == SensorStateClass.MEASUREMENT
        assert sensor._attr_suggested_display_precision == 0

    def test_weather_temp_not_connected_is_unknown(self) -> None:
        """TempWthr 999 means the outdoor sensor is not connected (#237)."""
        process = create_sensor_entity_description("TempWthr").process_val
        assert process(999) is None
        assert process(999.0) is None
        assert process(18.4) == 18.4
        assert process(-12) == -12

    def test_edit_params_keys_in_ecomax360i_sensors(self) -> None:
        """All editParams.data sensor keys should be in ECOMAX360I_SENSORS."""
        for key in EDIT_PARAMS_DATA_SENSOR_MAP:
            assert key in ECOMAX360I_SENSORS, (
                f"{key} in EDIT_PARAMS_DATA_SENSOR_MAP but missing from ECOMAX360I_SENSORS"
            )

    def test_info_params_ids_in_cf8_fixture(self) -> None:
        """IDs in INFORMATION_PARAMS_SENSOR_MAP must exist in ecoMAX360-cf8 fixture."""
        fixture = (
            Path(__file__).parent / "fixtures" / "ecoMAX360-cf8" / "editParams.json"
        )
        edit_params = json.loads(fixture.read_text(encoding="utf-8"))
        info_params = edit_params.get("informationParams", {})
        for key, param_id in INFORMATION_PARAMS_SENSOR_MAP.items():
            assert param_id in info_params, (
                f"INFORMATION_PARAMS_SENSOR_MAP['{key}'] = '{param_id}' "
                f"not found in ecoMAX360-cf8 informationParams"
            )

    def test_edit_params_ids_in_cf8_fixture(self) -> None:
        """IDs in EDIT_PARAMS_DATA_SENSOR_MAP must exist in ecoMAX360-cf8 fixture."""
        fixture = (
            Path(__file__).parent / "fixtures" / "ecoMAX360-cf8" / "editParams.json"
        )
        edit_params = json.loads(fixture.read_text(encoding="utf-8"))
        data_section = edit_params.get("data", {})
        for key, param_id in EDIT_PARAMS_DATA_SENSOR_MAP.items():
            assert param_id in data_section, (
                f"EDIT_PARAMS_DATA_SENSOR_MAP['{key}'] = '{param_id}' "
                f"not found in ecoMAX360-cf8 editParams.data"
            )


class TestLookupValueEditParams:
    """Test _lookup_value() resolves from editParams and informationParams."""

    @staticmethod
    def _build_entity(key: str, coordinator_data: dict) -> EconetEntity:
        """Create a minimal entity wired to coordinator data."""
        entity = object.__new__(EconetEntity)
        entity.coordinator = Mock()
        entity.coordinator.data = coordinator_data
        entity.entity_description = Mock()
        entity.entity_description.key = key
        entity.entity_description.param_id = None
        return entity

    def test_lookup_from_information_params(self) -> None:
        """_lookup_value() extracts value from informationParams for mapped sensors."""
        fixture = (
            Path(__file__).parent / "fixtures" / "ecoMAX360-cf8" / "editParams.json"
        )
        edit_params = json.loads(fixture.read_text(encoding="utf-8"))
        coord_data = {
            "sysParams": {},
            "regParams": {},
            "paramsEdits": {},
            "mergedData": {},
            "editParams": edit_params.get("data", {}),
            "informationParams": edit_params.get("informationParams", {}),
        }
        entity = self._build_entity("ActualDHWTemp", coord_data)
        val = entity._lookup_value()
        assert val == "42.4"

    def test_lookup_from_edit_params_data(self) -> None:
        """_lookup_value() extracts value from editParams.data for mapped sensors."""
        fixture = (
            Path(__file__).parent / "fixtures" / "ecoMAX360-cf8" / "editParams.json"
        )
        edit_params = json.loads(fixture.read_text(encoding="utf-8"))
        coord_data = {
            "sysParams": {},
            "regParams": {},
            "paramsEdits": {},
            "mergedData": {},
            "editParams": edit_params.get("data", {}),
            "informationParams": edit_params.get("informationParams", {}),
        }
        entity = self._build_entity("AXENREGISTER64", coord_data)
        val = entity._lookup_value()
        assert val == 0

    def test_regparams_takes_precedence(self) -> None:
        """RegParams values should be returned before editParams for shared keys."""
        coord_data = {
            "sysParams": {},
            "regParams": {"TempCWU": 43.5},
            "paramsEdits": {},
            "mergedData": {},
            "editParams": {},
            "informationParams": {"61": [True, [["42.4", 1, 0]]]},
        }
        entity = self._build_entity("TempCWU", coord_data)
        val = entity._lookup_value()
        assert val == 43.5

    def test_cop_from_information_params(self) -> None:
        """COP sensor resolves from informationParams ID 221."""
        fixture = (
            Path(__file__).parent / "fixtures" / "ecoMAX360-cf8" / "editParams.json"
        )
        edit_params = json.loads(fixture.read_text(encoding="utf-8"))
        coord_data = {
            "sysParams": {},
            "regParams": {},
            "paramsEdits": {},
            "mergedData": {},
            "editParams": edit_params.get("data", {}),
            "informationParams": edit_params.get("informationParams", {}),
        }
        entity = self._build_entity("COP", coord_data)
        val = entity._lookup_value()
        assert val == 0

    def test_scop_from_information_params(self) -> None:
        """SCOP sensor resolves from informationParams ID 222."""
        fixture = (
            Path(__file__).parent / "fixtures" / "ecoMAX360-cf8" / "editParams.json"
        )
        edit_params = json.loads(fixture.read_text(encoding="utf-8"))
        coord_data = {
            "sysParams": {},
            "regParams": {},
            "paramsEdits": {},
            "mergedData": {},
            "editParams": edit_params.get("data", {}),
            "informationParams": edit_params.get("informationParams", {}),
        }
        entity = self._build_entity("SCOP", coord_data)
        val = entity._lookup_value()
        assert val == 4.67


@pytest.mark.parametrize(
    ("model", "values", "expected"),
    [
        ("ecoMAX860D1-H", {"132": 0, "133": 25}, [0, 25]),
        ("ecoMAX860D1-H", {"133": 34}, [34]),
        ("ecoMAX860D1-H", {"132": None, "133": True}, [None, None]),
        ("ecoMAX860D1-H", {"132": -1, "133": 255}, [None, None]),
        ("ecoMAX860D1-H", {}, []),
        ("ecoMAX360i", {"132": 0, "133": 25}, []),
    ],
)
def test_air_valve_sensors(
    model: str, values: dict[str, int | bool | None], expected: list[int | None]
) -> None:
    """Only the verified controller exposes the percentage sensors."""
    coordinator = Mock(
        data={"sysParams": {"controllerID": model}, "regParamsData": values}
    )
    sensors = create_air_valve_sensors(coordinator, Mock(uid="boiler"))
    assert [sensor.native_value for sensor in sensors] == expected


def test_air_valve_sensors_ecomax860d1_h_fixture() -> None:
    """The ecoMAX860D1-H diagnostics report PAV at 98 % and SAV at 50 %."""
    fixture_dir = Path(__file__).parent / "fixtures" / "ecoMAX860D1-H"
    sys_params = json.loads((fixture_dir / "sysParams.json").read_text("utf-8"))
    reg_params_data = json.loads(
        (fixture_dir / "regParamsData.json").read_text("utf-8")
    )
    coordinator = Mock(data={"sysParams": sys_params, "regParamsData": reg_params_data})

    sensors = create_air_valve_sensors(coordinator, Mock(uid="boiler"))

    assert [sensor.entity_description.key for sensor in sensors] == [
        "primary_air_valve",
        "secondary_air_valve",
    ]
    assert [sensor.native_value for sensor in sensors] == [98, 50]


class TestInformationParamsLayouts:
    """informationParams numbering differs between ecoMAX360i heat pump units.

    ``ecoMAX360-cf8`` has an H4.0.0 unit (informationParams 186), ``ecoMAX360i-h2`` an
    H2.0.0 unit, where 211 is the flow rate and 201 the electrical power. ``ecoMAX360i``
    has an H3.0.0 unit (informationParams 156), where 22 is a temperature and 35 the
    fan speed.
    """

    @staticmethod
    def _load(fixture: str, name: str) -> dict:
        path = Path(__file__).parent / "fixtures" / fixture / f"{name}.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def _coordinator(self, fixture: str, with_information_params: bool = True) -> Mock:
        reg_raw = self._load(fixture, "regParams")
        coordinator = Mock()
        coordinator.data = {
            "regParams": reg_raw.get("curr") or reg_raw,
            "sysParams": self._load(fixture, "sysParams"),
        }
        if with_information_params:
            coordinator.data["informationParams"] = self._load(fixture, "editParams")[
                "informationParams"
            ]
        return coordinator

    def test_h4_unit_keeps_default_ids(self) -> None:
        """Every sensor in the default map resolves to its default slot on H4."""
        info = self._load("ecoMAX360-cf8", "editParams")["informationParams"]
        for key, param_id in INFORMATION_PARAMS_SENSOR_MAP.items():
            assert resolve_information_param_id(key, info) == param_id, key
        assert resolve_information_param_id("ElectricalEnergyHeating", info) is None

    def test_h2_unit_skips_slots_with_another_unit(self) -> None:
        """On H2 the default slots hold other values and are skipped."""
        info = self._load("ecoMAX360i-h2", "editParams")["informationParams"]
        # 211 is L/min, 221/222 are enumerated on/off values, 204 is the COP (no unit)
        assert info["211"][1][0][1] == 30
        assert info["222"][1][0][2] == 1
        assert resolve_information_param_id("ElectricalPower", info) == "201"
        assert resolve_information_param_id("ThermalPower", info) == "202"
        assert resolve_information_param_id("FlowRate", info) == "211"
        assert resolve_information_param_id("COP", info) == "204"
        assert resolve_information_param_id("SCOP", info) == "205"
        assert resolve_information_param_id("PeriodicEnergyConsumption", info) is None
        assert resolve_information_param_id("ElectricalEnergyDHW", info) == "191"
        assert resolve_information_param_id("ElectricalEnergyHeating", info) == "192"
        assert resolve_information_param_id("HeatEnergyDHW", info) == "194"
        assert resolve_information_param_id("HeatEnergyHeating", info) == "195"
        assert resolve_information_param_id("FanSpeed", info) == "22"
        # keys without an expected unit use the default map unchanged
        assert resolve_information_param_id("ActualDHWTemp", info) == "61"

    def test_h4_unit_sensor_entities(self) -> None:
        """H4 gets the default informationParams sensors and no H2 counters."""
        keys = {
            e.entity_description.key
            for e in create_controller_sensors(
                self._coordinator("ecoMAX360-cf8"), Mock()
            )
        }
        assert set(INFORMATION_PARAMS_SENSOR_MAP) <= keys
        assert "ElectricalEnergyHeating" not in keys

    def test_h2_unit_sensor_entities(self) -> None:
        """H2 entities read the resolved slots; no sensor for a missing counter."""
        coordinator = self._coordinator("ecoMAX360i-h2")
        info = coordinator.data["informationParams"]
        entities = {
            e.entity_description.key: e
            for e in create_controller_sensors(coordinator, Mock())
        }
        assert "PeriodicEnergyConsumption" not in entities
        assert entities["ElectricalPower"]._lookup_value() == info["201"][1][0][0]
        assert entities["FlowRate"]._lookup_value() == info["211"][1][0][0]
        assert (
            entities["ElectricalEnergyHeating"]._lookup_value()
            == (info["192"][1][0][0])
        )

    def test_h3_unit_fan_speed_reads_slot_35(self) -> None:
        """On H3, slot 22 is a temperature, so the fan speed comes from slot 35."""
        coordinator = self._coordinator("ecoMAX360i")
        info = coordinator.data["informationParams"]
        assert info["156"][1][0][0] == "H3.0.0"
        assert info["22"][1][0][1] == 1
        entities = {
            e.entity_description.key: e
            for e in create_controller_sensors(coordinator, Mock())
        }
        assert entities["FanSpeed"]._lookup_value() == info["35"][1][0][0]

    def test_sensors_created_before_information_params_is_read(self) -> None:
        """Without informationParams yet, the default sensors are still created."""
        coordinator = self._coordinator("ecoMAX360i-h2", with_information_params=False)
        keys = {
            e.entity_description.key
            for e in create_controller_sensors(coordinator, Mock())
        }
        assert set(INFORMATION_PARAMS_SENSOR_MAP) <= keys
        assert "ElectricalEnergyHeating" not in keys

    def test_missing_value_keeps_slot(self) -> None:
        """A slot that briefly reports "---" still resolves, so its sensor is created."""
        info = copy.deepcopy(
            self._load("ecoMAX360-cf8", "editParams")["informationParams"]
        )
        info["211"][1][0][0] = "---"
        assert resolve_information_param_id("ElectricalPower", info) == "211"

    def test_enumerated_value_is_skipped(self) -> None:
        """An enumerated value with the right unit index is not used."""
        info = copy.deepcopy(
            self._load("ecoMAX360i-h2", "editParams")["informationParams"]
        )
        info["204"][1][0][2] = 1
        assert resolve_information_param_id("COP", info) is None

    # tilesParams 82-88 of the H3.0.0 unit in #286, whose owner read 2.85 kW.
    H3_TILES = [
        [[["28.2", 1, 0]], True, False, None, None, None, None],
        [[[0, 9, 0]], True, False, None, None, None, None],
        [[[7651.92, 11, 0]], True, True, None, None, None, None],
        [[[2.85, 7, 0]], True, True, None, None, None, None],
        [[[0, 7, 0]], True, False, None, None, None, None],
        [[[89, 28, 0]], True, True, None, None, None, None],
        [[[0, 7, 0]], True, False, None, None, None, None],
    ]

    def test_h3_unit_electrical_power_comes_from_tiles(self) -> None:
        """H3 has no electrical power in informationParams, only in the tiles (#286)."""
        coordinator = self._coordinator("ecoMAX360i")
        coordinator.data["tilesParams"] = self.H3_TILES
        entities = {
            e.entity_description.key: e
            for e in create_controller_sensors(coordinator, Mock())
        }
        assert entities["ElectricalPower"]._lookup_value() == 2.85
        assert "ThermalPower" not in entities

    def test_h3_unit_without_power_tile_has_no_sensor(self) -> None:
        """Without a matching tile no sensor is created that is always unknown."""
        coordinator = self._coordinator("ecoMAX360i")
        coordinator.data["tilesParams"] = self.H3_TILES[:2]
        keys = {
            e.entity_description.key
            for e in create_controller_sensors(coordinator, Mock())
        }
        assert "ElectricalPower" not in keys

    @pytest.mark.parametrize("fixture", ["ecoMAX360-cf8", "ecoMAX360i-h2"])
    def test_other_units_ignore_the_tiles(self, fixture: str) -> None:
        """H2 and H4 units keep reading the electrical power from informationParams."""
        coordinator = self._coordinator(fixture)
        coordinator.data["tilesParams"] = self.H3_TILES
        info = coordinator.data["informationParams"]
        slot = resolve_information_param_id("ElectricalPower", info)
        entities = {
            e.entity_description.key: e
            for e in create_controller_sensors(coordinator, Mock())
        }
        assert entities["ElectricalPower"]._lookup_value() == info[slot][1][0][0]

    def test_energy_tile_position_in_cf8_fixture(self) -> None:
        """On H4 the tile before the power is the counter known as slot 203/204."""
        tiles = self._load("ecoMAX360-cf8", "regParams")["tilesParams"]
        info = self._load("ecoMAX360-cf8", "editParams")["informationParams"]
        energy_tiles = [tile[0][0][0] for tile in tiles if tile[0][0][1] == 11]
        assert energy_tiles == [info["204"][1][0][0]]
        assert get_tile_electrical_power(tiles) == "0.0"

    @pytest.mark.parametrize(
        "tiles",
        [
            None,
            [],
            [None, [], [[]], [[[1]]]],
            H3_TILES[:3],
            [*H3_TILES, H3_TILES[2]],
            [H3_TILES[2], H3_TILES[5]],
        ],
        ids=["none", "empty", "malformed", "energy last", "two counters", "not kW"],
    )
    def test_no_guess_without_a_clear_power_tile(self, tiles: list | None) -> None:
        """Tiles have no IDs, so an unclear list gives no value."""
        assert get_tile_electrical_power(tiles) is None
