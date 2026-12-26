"""Test dynamic number and select entity creation."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from homeassistant.components.number import NumberEntity as HANumberEntity
from homeassistant.components.select import SelectEntityDescription
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
import pytest

from custom_components.econet300.api import Econet300Api
from custom_components.econet300.common import EconetDataCoordinator

# Category functions removed - category support eliminated
from custom_components.econet300.number import (
    MixerNumber,
    async_setup_entry,
    create_dynamic_number_entity_description,
    create_number_entity_description,
    should_be_number_entity,
)
from custom_components.econet300.common_functions import find_heater_mode_param
from custom_components.econet300.select import (
    EconetDynamicSelect,
    EconetSelect,
    HeaterModeSelectError,
    create_dynamic_selects,
    should_be_select_entity,
)

# List of fixtures to test - only those with mergedData.json
FIXTURES_WITH_MERGED_DATA = ["ecoMAX810P-L", "ecoMAX860P3-O", "ecoMAX920P1-O"]

# All available fixtures for basic tests
ALL_FIXTURES = [
    "ecoMAX810P-L",
    "ecoMAX360",
    "ecoMAX360-cf8",
    "ecoMAX360i",
    "ecoSOL",
    "ecoSOL301",
    "SControl MK1",
    "ecoMAX850P-R",
    "ecoMAX850R2-X",
    "ecoMAX860D3-HB",
    "ecoMAX860P2-N",
    "ecoMAX860P3-O",
    "ecoMAX860P3-V",
    "ecoMAX920P1-O",
    "ecoSOL500",
]


def load_fixture(fixture_name: str, filename: str) -> dict | None:
    """Load a fixture file, return None if not found."""
    fixture_path = Path(__file__).parent / "fixtures" / fixture_name / filename
    if not fixture_path.exists():
        return None
    with fixture_path.open(encoding="utf-8") as f:
        return json.load(f)


class TestDynamicNumberEntities:
    """Test dynamic number entity creation."""

    @pytest.fixture
    def mock_merged_data(self):
        """Load mock merged parameter data."""
        fixture_path = (
            Path(__file__).parent / "fixtures" / "ecoMAX810P-L" / "mergedData.json"
        )
        with fixture_path.open(encoding="utf-8") as f:
            return json.load(f)

    @pytest.fixture
    def mock_api(self, mock_merged_data):
        """Create a mock API with merged data."""
        api = MagicMock(spec=Econet300Api)
        api.fetch_merged_rm_data = AsyncMock(return_value=mock_merged_data)
        return api

    @pytest.fixture
    def mock_coordinator(self, mock_merged_data):
        """Create a mock coordinator with merged data."""
        coordinator = MagicMock(spec=EconetDataCoordinator)
        coordinator.data = {
            "sysParams": {"controllerId": "ecoMAX810P-L"},
            "regParams": {},
            "paramsEdits": {},
            "mergedData": mock_merged_data,
        }
        return coordinator

    def test_should_be_number_entity(self):
        """Test should_be_number_entity function."""
        # Test number entity candidate (no enum key at all)
        number_param = {"unit_name": "%", "edit": True}
        assert should_be_number_entity(number_param) is True

        # Test select entity candidate (has enum)
        select_param = {
            "unit_name": "",
            "edit": True,
            "enum": {"values": ["Off", "On"]},
        }
        assert should_be_number_entity(select_param) is False

        # Test read-only parameter
        readonly_param = {"unit_name": "%", "edit": False}
        assert should_be_number_entity(readonly_param) is False

        # Test parameter with unit but no edit
        no_edit_param = {"unit_name": "°C", "edit": False}
        assert should_be_number_entity(no_edit_param) is False

    def test_create_dynamic_number_entity_description(self):
        """Test create_dynamic_number_entity_description function."""
        param = {
            "unit_name": "%",
            "minv": 15,
            "maxv": 100,
            "key": "test_parameter",
            "name": "Test Parameter",
        }

        entity_desc = create_dynamic_number_entity_description("0", param)

        assert entity_desc.key == "test_parameter"
        assert entity_desc.translation_key == "test_parameter"
        assert entity_desc.native_min_value == 15.0
        assert entity_desc.native_max_value == 100.0
        assert entity_desc.native_step == 1.0
        # Unit mapping should work
        assert entity_desc.native_unit_of_measurement is not None

    def test_create_dynamic_number_entity_description_temperature(self):
        """Test temperature parameter entity description."""
        param = {
            "unit_name": "°C",
            "minv": 20,
            "maxv": 85,
            "key": "mixer_temp",
            "name": "Mixer Temperature",
        }

        entity_desc = create_dynamic_number_entity_description("69", param)

        assert entity_desc.key == "mixer_temp"
        assert entity_desc.translation_key == "mixer_temp"
        assert entity_desc.native_min_value == 20.0
        assert entity_desc.native_max_value == 85.0
        assert entity_desc.native_step == 1.0

    def test_create_dynamic_number_entity_description_large_range(self):
        """Test parameter with large range gets step 5."""
        param = {
            "unit_name": "kW",  # Use a unit that's not in the special list
            "minv": 0,
            "maxv": 255,
            "key": "large_range_param",
            "name": "Large Range Parameter",
        }

        entity_desc = create_dynamic_number_entity_description("100", param)

        assert entity_desc.native_min_value == 0.0
        assert entity_desc.native_max_value == 255.0
        assert entity_desc.native_step == 5.0  # Large range should get step 5

    @pytest.mark.asyncio
    async def test_dynamic_number_entity_creation(
        self, hass, mock_config_entry, mock_api, mock_coordinator
    ):
        """Test dynamic number entity creation in async_setup_entry."""

        # Mock the hass.data structure
        hass.data = {
            "econet300": {
                mock_config_entry.entry_id: {
                    "api": mock_api,
                    "coordinator": mock_coordinator,
                }
            }
        }

        # Mock async_add_entities
        mock_add_entities = MagicMock(spec=AddEntitiesCallback)

        # Call the setup function
        await async_setup_entry(hass, mock_config_entry, mock_add_entities)

        # Verify that entities were added
        mock_add_entities.assert_called_once()
        entities = mock_add_entities.call_args[0][0]

        # Should have created number entities (EconetNumber, categories removed)
        assert len(entities) > 0
        # All entities should be NumberEntity instances (base class)
        assert all(isinstance(entity, HANumberEntity) for entity in entities)

        # Check that we have the expected number of entities
        # This is approximate since it depends on the fixture data and filtering logic
        # (service parameters may be disabled, some become switches/selects, etc.)
        assert len(entities) >= 25  # At least 25 number entities should be created

    @pytest.mark.asyncio
    async def test_mixer_setpoint_id_does_not_hide_other_parameter(
        self, hass, mock_config_entry, mock_api, mock_coordinator, mock_merged_data
    ):
        """data_id 1287 is mixerSetTemp1 in NUMBER_MAP but a feeder setting here (#308)."""
        feeder_param = mock_merged_data["parameters"]["7"]
        assert feeder_param["data_id"] == "1287"
        hass.data = {
            "econet300": {
                mock_config_entry.entry_id: {
                    "api": mock_api,
                    "coordinator": mock_coordinator,
                }
            }
        }
        mock_add_entities = MagicMock(spec=AddEntitiesCallback)

        await async_setup_entry(hass, mock_config_entry, mock_add_entities)

        param_ids = {
            entity.entity_description.key: entity.entity_description.param_id
            for entity in mock_add_entities.call_args[0][0]
        }
        assert param_ids.get(feeder_param["key"]) == "7"

    @pytest.mark.asyncio
    async def test_fallback_to_legacy_method(self, hass, mock_config_entry):
        """Test fallback to legacy method when merged data is unavailable."""

        # Create API that returns None for merged data
        mock_api = MagicMock(spec=Econet300Api)
        mock_api.fetch_merged_rm_data = AsyncMock(return_value=None)

        # Create coordinator WITHOUT mergedData to trigger fallback
        mock_coordinator_no_merged = MagicMock(spec=EconetDataCoordinator)
        mock_coordinator_no_merged.data = {
            "sysParams": {"controllerId": "ecoMAX810P-L"},
            "regParams": {},
            "paramsEdits": {},
            "mergedData": None,  # No merged data triggers legacy fallback
        }

        # Mock the hass.data structure
        hass.data = {
            "econet300": {
                mock_config_entry.entry_id: {
                    "api": mock_api,
                    "coordinator": mock_coordinator_no_merged,
                }
            }
        }

        # Mock async_add_entities
        mock_add_entities = MagicMock(spec=AddEntitiesCallback)

        # Call the setup function
        await async_setup_entry(hass, mock_config_entry, mock_add_entities)

        # Verify that entities were added (legacy method)
        mock_add_entities.assert_called_once()
        entities = mock_add_entities.call_args[0][0]

        # Should have created some entities from NUMBER_MAP
        assert len(entities) >= 0  # Could be 0 if no legacy entities are available

    def test_entity_properties_from_real_data(self, mock_merged_data):
        """Test entity properties using real fixture data."""
        # Find a number entity candidate from real data
        number_candidates = []
        for param_id, param in mock_merged_data["parameters"].items():
            if should_be_number_entity(param):
                number_candidates.append((param_id, param))
                if len(number_candidates) >= 3:  # Test first 3
                    break

        assert len(number_candidates) > 0, (
            "Should have number entity candidates in fixture data"
        )

        for param_id, param in number_candidates:
            entity_desc = create_dynamic_number_entity_description(param_id, param)

            # Verify basic properties - entity key uses param key directly
            assert entity_desc.key == param["key"]
            assert entity_desc.translation_key == param["key"]
            assert entity_desc.native_min_value == float(param["minv"])
            assert entity_desc.native_max_value == float(param["maxv"])

            # Verify unit mapping
            unit_name = param["unit_name"]
            if unit_name in ["%", "°C", "sek.", "min.", "h.", "r/min", "kW"]:
                assert entity_desc.native_unit_of_measurement is not None

            # Verify step calculation
            if unit_name in {"%", "°C"} or unit_name in ["sek.", "min.", "h."]:
                assert entity_desc.native_step == 1.0
            elif float(param["maxv"]) - float(param["minv"]) > 100:
                assert entity_desc.native_step == 5.0
            else:
                assert entity_desc.native_step == 1.0

    def test_error_handling_in_entity_creation(self):
        """Test error handling when creating entity descriptions."""
        # Test with invalid parameter data
        invalid_param = {
            "unit_name": "%",
            "minv": "invalid",  # Invalid min value
            "maxv": 100,
            "key": "test",
        }

        with pytest.raises((ValueError, TypeError)):
            create_dynamic_number_entity_description("0", invalid_param)

        # Test with missing required fields - should work with defaults
        incomplete_param = {
            "unit_name": "%"
            # Missing minv, maxv, key - should use defaults
        }

        # This should not raise an error because of defaults
        entity_desc = create_dynamic_number_entity_description("0", incomplete_param)
        assert entity_desc.native_min_value == 0.0  # Default min
        assert entity_desc.native_max_value == 100.0  # Default max
        assert entity_desc.translation_key == "parameter_0"  # Default key

    def test_multiple_categories_parameter_structure(self, mock_merged_data):
        """Test that parameters can have multiple categories in merged data."""
        # Test the data structure that would be created by the API
        # Create a mock parameter with multiple categories
        test_param = {
            "name": "Test Parameter",
            "number": 123,
            "categories": ["Information", "Boiler settings"],  # Multiple categories
            "category": "Information",  # First category for backward compatibility
            "unit_name": "%",
            "edit": True,
            "key": "test_param",
        }

        # Verify structure that API would create
        assert "categories" in test_param
        assert "category" in test_param
        assert isinstance(test_param["categories"], list)
        assert isinstance(test_param["category"], str)
        assert len(test_param["categories"]) > 1
        assert (
            test_param["category"] == test_param["categories"][0]
        )  # First category for backward compatibility

        # Verify that the fixture data has the expected structure
        # (In real usage, categories would be added by the API processing)
        assert "parameters" in mock_merged_data
        assert isinstance(mock_merged_data["parameters"], dict)

        # Verify that some parameters have the basic fields
        params_with_keys = []
        for param_id, param in mock_merged_data["parameters"].items():
            if isinstance(param, dict) and "key" in param:
                params_with_keys.append((param_id, param))

        assert len(params_with_keys) > 0, "Should have parameters with key field"

    def test_entity_key_generation(self, mock_merged_data):
        """Test that entity keys use param key directly."""
        # Create a test parameter
        test_param = {
            "name": "Test Parameter",
            "unit_name": "%",
            "minv": 0,
            "maxv": 100,
            "key": "test_param",
            "edit": True,
        }

        entity_desc = create_dynamic_number_entity_description("123", test_param)

        # Verify entity key uses param key directly
        assert entity_desc.key == "test_param", (
            f"Entity key {entity_desc.key} should equal param key"
        )
        assert entity_desc.translation_key == "test_param", (
            "Translation key should equal param key"
        )

    def test_entity_description_from_merged_data(self, mock_merged_data):
        """Test create_dynamic_number_entity_description with real merged data parameter."""
        # Get a test parameter
        test_param = None
        test_param_id = None
        for param_id, param in mock_merged_data["parameters"].items():
            if isinstance(param, dict) and "key" in param:
                test_param = param
                test_param_id = param_id
                break

        assert test_param is not None, "Should have test parameter"
        assert test_param_id is not None, "Should have test parameter ID"

        entity_desc = create_dynamic_number_entity_description(
            test_param_id, test_param
        )

        # Verify entity key uses param key directly
        assert entity_desc.key == test_param["key"], "Entity key should equal param key"

        # Verify other properties are preserved
        assert entity_desc.translation_key == test_param["key"]
        assert entity_desc.native_min_value == float(test_param.get("minv", 0))
        assert entity_desc.native_max_value == float(test_param.get("maxv", 100))


class TestMultipleFixtures:
    """Test with multiple device fixtures."""

    @pytest.mark.parametrize("fixture_name", ALL_FIXTURES)
    def test_fixture_sys_params_exists(self, fixture_name):
        """Test that sysParams.json exists and is valid for each fixture."""
        sys_params = load_fixture(fixture_name, "sysParams.json")
        assert sys_params is not None, f"sysParams.json missing for {fixture_name}"
        assert isinstance(sys_params, dict), (
            f"sysParams should be dict for {fixture_name}"
        )

    @pytest.mark.parametrize("fixture_name", ALL_FIXTURES)
    def test_fixture_reg_params_exists(self, fixture_name):
        """Test that regParams.json exists and is valid for each fixture."""
        reg_params = load_fixture(fixture_name, "regParams.json")
        assert reg_params is not None, f"regParams.json missing for {fixture_name}"
        assert isinstance(reg_params, dict), (
            f"regParams should be dict for {fixture_name}"
        )

    @pytest.mark.parametrize("fixture_name", ALL_FIXTURES)
    def test_fixture_controller_id(self, fixture_name):
        """Test that each fixture has a valid controllerID."""
        sys_params = load_fixture(fixture_name, "sysParams.json")
        assert sys_params is not None
        # Check for controllerID or controllerId (case may vary)
        controller_id = sys_params.get("controllerID") or sys_params.get("controllerId")
        assert controller_id is not None, f"controllerID missing for {fixture_name}"

    @pytest.mark.parametrize("fixture_name", FIXTURES_WITH_MERGED_DATA)
    def test_merged_data_structure(self, fixture_name):
        """Test mergedData.json structure for fixtures that have it."""
        merged_data = load_fixture(fixture_name, "mergedData.json")
        assert merged_data is not None, f"mergedData.json missing for {fixture_name}"
        assert "parameters" in merged_data, "mergedData should have parameters"
        assert isinstance(merged_data["parameters"], dict)
        assert len(merged_data["parameters"]) > 0, "Should have parameters"

    @pytest.mark.parametrize("fixture_name", FIXTURES_WITH_MERGED_DATA)
    def test_number_entity_candidates_from_merged_data(self, fixture_name):
        """Test that we can find number entity candidates in mergedData."""
        merged_data = load_fixture(fixture_name, "mergedData.json")
        assert merged_data is not None

        number_candidates = []
        for param_id, param in merged_data["parameters"].items():
            if should_be_number_entity(param):
                number_candidates.append((param_id, param))

        assert len(number_candidates) > 0, (
            f"Should have number entity candidates in {fixture_name}"
        )

    @pytest.mark.parametrize(
        ("fixture_name", "expected_keys"),
        [
            ("ecoMAX810P-L", ["controllerID", "uid", "softVer"]),
            ("ecoMAX860D3-HB", ["controllerID", "uid", "softVer"]),
            ("ecoMAX920P1-O", ["controllerID", "uid", "softVer"]),
            ("ecoMAX360", ["controllerID", "uid"]),
            ("ecoMAX360i", ["controllerID", "uid", "softVer"]),
            ("ecoSOL", ["controllerID", "uid"]),
            ("ecoSOL301", ["controllerID", "uid"]),
            ("SControl MK1", ["controllerID", "uid"]),
        ],
    )
    def test_sys_params_expected_keys(self, fixture_name, expected_keys):
        """Test that sysParams has expected keys for each device type."""
        sys_params = load_fixture(fixture_name, "sysParams.json")
        if sys_params is None:
            pytest.skip(f"sysParams.json not available for {fixture_name}")

        for key in expected_keys:
            # Check case-insensitive
            found = any(k.lower() == key.lower() for k in sys_params)
            assert found, f"Expected key {key} not found in {fixture_name} sysParams"

    @pytest.mark.parametrize("fixture_name", ALL_FIXTURES)
    def test_reg_params_has_values(self, fixture_name):
        """Test that regParams has actual values."""
        reg_params = load_fixture(fixture_name, "regParams.json")
        if reg_params is None:
            pytest.skip(f"regParams.json not available for {fixture_name}")

        assert len(reg_params) > 0, f"regParams should have values for {fixture_name}"

    @pytest.mark.parametrize(
        ("fixture_name", "device_type"),
        [
            ("ecoMAX810P-L", "ecoMAX"),
            ("ecoMAX360", "ecoMAX"),
            ("ecoMAX360-cf8", "ecoMAX"),
            ("ecoMAX360i", "ecoMAX"),
            ("ecoMAX850P-R", "ecoMAX"),
            ("ecoMAX850R2-X", "ecoMAX"),
            ("ecoMAX860D3-HB", "ecoMAX"),
            ("ecoMAX860P2-N", "ecoMAX"),
            ("ecoMAX860P3-O", "ecoMAX"),
            ("ecoMAX860P3-V", "ecoMAX"),
            ("ecoMAX920P1-O", "ecoMAX"),
            ("ecoSOL", "ecoSOL"),
            ("ecoSOL301", "ecoSOL"),
            ("ecoSOL500", "ecoSOL"),
            ("SControl MK1", "SControl"),
        ],
    )
    def test_device_type_detection(self, fixture_name, device_type):
        """Test that device type can be detected from controllerID."""
        sys_params = load_fixture(fixture_name, "sysParams.json")
        if sys_params is None:
            pytest.skip(f"sysParams.json not available for {fixture_name}")

        controller_id = sys_params.get("controllerID") or sys_params.get("controllerId")
        assert controller_id is not None

        # Verify device type is in controllerID
        assert (
            device_type in controller_id or device_type.lower() in controller_id.lower()
        ), f"Device type {device_type} not found in controllerID {controller_id}"


def _first_select_candidate(merged_data: dict) -> tuple[str, dict]:
    """Return the first dynamic-select-worthy parameter from mergedData."""
    for pid, param in merged_data.get("parameters", {}).items():
        if should_be_select_entity(param) and param.get("enum", {}).get("values"):
            return pid, param
    raise AssertionError("Fixture has no dynamic select candidates")


class TestDynamicSelectEntities:
    """Regression tests for :class:`EconetDynamicSelect`.

    These tests pin the fix for issue #225 (dynamic select "Save" failure)
    and form the seed for future select-focused tests. Adding the
    ``ecoMAX920P1-O`` fixture also makes it possible to exercise the
    select builder against a device that ships with 20+ enum parameters.
    """

    @pytest.fixture(
        params=["ecoMAX810P-L", "ecoMAX860P3-O", "ecoMAX920P1-O"],
    )
    def merged_data(self, request):
        """Load mergedData.json for each fixture known to contain selects."""
        data = load_fixture(request.param, "mergedData.json")
        if data is None:
            pytest.skip(f"mergedData.json missing for {request.param}")
        return data

    @pytest.fixture
    def mock_coordinator(self, merged_data):
        """Create a mock coordinator exposing mergedData."""
        coordinator = MagicMock(spec=EconetDataCoordinator)
        coordinator.data = {
            "sysParams": {"controllerID": "ecoMAX920P1-O"},
            "regParams": {},
            "paramsEdits": {},
            "mergedData": merged_data,
        }
        coordinator.last_update_success = True
        return coordinator

    @pytest.fixture
    def mock_api(self):
        """Create a mock API that simulates a successful parameter write."""
        api = MagicMock(spec=Econet300Api)
        api.set_param = AsyncMock(return_value=True)
        api.set_param_by_index = AsyncMock(return_value=True)
        api.uid = "test-uid"
        return api

    def _build_entity(
        self, mock_coordinator, mock_api, merged_data
    ) -> tuple[EconetDynamicSelect, str, dict]:
        param_id, param = _first_select_candidate(merged_data)
        description = SelectEntityDescription(
            key=param.get("key") or f"param_{param_id}",
            name=param.get("name", "select"),
            translation_key=param.get("key") or f"param_{param_id}",
        )
        entity = EconetDynamicSelect(
            description, mock_coordinator, mock_api, param_id, param
        )
        entity.async_write_ha_state = MagicMock()  # type: ignore[method-assign]
        return entity, param_id, param

    def test_fixture_has_select_candidates(self, merged_data):
        """Every merged-data fixture should expose at least one select."""
        candidates = [
            pid
            for pid, param in merged_data.get("parameters", {}).items()
            if should_be_select_entity(param)
        ]
        assert candidates, "fixture should contain dynamic select candidates"

    @pytest.mark.asyncio
    async def test_async_select_option_uses_param_index_endpoint(
        self, mock_coordinator, mock_api, merged_data
    ):
        """Regression for issue #225: saving must hit rmNewParam, not newParam.

        The controller silently ignores ``newParamName=<numeric id>`` writes,
        so dynamic selects have to use ``set_param_by_index`` (rmNewParam) the
        same way :class:`EconetDynamicSwitch` does.
        """
        entity, _, param = self._build_entity(mock_coordinator, mock_api, merged_data)
        chosen_option = next(v for v in entity.options if v)

        await entity.async_select_option(chosen_option)

        mock_api.set_param.assert_not_called()
        mock_api.set_param_by_index.assert_awaited_once()

        called_index, called_value = mock_api.set_param_by_index.await_args.args
        expected_index = param.get("number", entity._param_id)  # noqa: SLF001
        expected_value = (
            entity._enum_values.index(chosen_option)  # noqa: SLF001
            + entity._first_index  # noqa: SLF001
        )
        assert called_index == expected_index
        assert called_value == expected_value
        assert entity.current_option == chosen_option

    @pytest.mark.asyncio
    async def test_async_select_option_failure_raises(
        self, mock_coordinator, mock_api, merged_data
    ):
        """A failed write must surface as HomeAssistantError and not mutate state."""
        entity, _, _ = self._build_entity(mock_coordinator, mock_api, merged_data)
        mock_api.set_param_by_index = AsyncMock(return_value=False)
        previous_option = entity.current_option
        chosen_option = next(v for v in entity.options if v and v != previous_option)

        with pytest.raises(HomeAssistantError):
            await entity.async_select_option(chosen_option)

        assert entity.current_option == previous_option

    @pytest.mark.asyncio
    async def test_async_select_option_invalid_raises(
        self, mock_coordinator, mock_api, merged_data
    ):
        """An option not in the enum list must raise without calling the API."""
        entity, _, _ = self._build_entity(mock_coordinator, mock_api, merged_data)

        with pytest.raises(HomeAssistantError):
            await entity.async_select_option("__not_a_real_option__")

        mock_api.set_param.assert_not_called()
        mock_api.set_param_by_index.assert_not_called()


class TestMixerNumberLock:
    """Lock detection for static (regParams-based) mixer setpoints.

    ``mixerSetTemp{N}`` entities have no ``param_id`` and must resolve their
    lock state from the mergedData ``preset_mixer{N}_temperature`` parameter.
    """

    @pytest.fixture
    def merged_data(self):
        """Load ecoMAX810P-L mergedData (preset_mixer1_temperature is locked)."""
        return load_fixture("ecoMAX810P-L", "mergedData.json")

    def _build_mixer_number(
        self, merged_data, idx: int
    ) -> tuple[MixerNumber, MagicMock]:
        coordinator = MagicMock(spec=EconetDataCoordinator)
        coordinator.data = {
            "sysParams": {"controllerID": "ecoMAX810P-L"},
            "regParams": {f"mixerSetTemp{idx}": 41, f"mixerTemp{idx}": 40},
            "paramsEdits": {},
            "mergedData": merged_data,
        }
        coordinator.single_device_tree = False
        coordinator.last_update_success = True

        api = MagicMock(spec=Econet300Api)
        api.uid = "test-uid"
        api.set_param = AsyncMock(return_value=False)
        api.get_param_limits = AsyncMock(return_value=None)

        description = create_number_entity_description(f"mixerSetTemp{idx}", None)
        entity = MixerNumber(description, coordinator, api, idx)
        entity.hass = MagicMock()
        return entity, api

    def test_locked_mixer_setpoint_detected(self, merged_data):
        """Mixer 1 setpoint resolves the lock from preset_mixer1_temperature."""
        entity, _ = self._build_mixer_number(merged_data, 1)

        assert entity._is_parameter_locked() is True  # noqa: SLF001
        assert entity._get_lock_reason() == "Weather control enabled."  # noqa: SLF001
        assert entity.icon == "mdi:lock"
        attrs = entity.extra_state_attributes
        assert attrs.get("locked") is True
        assert attrs.get("lock_reason") == "Weather control enabled."

    @pytest.mark.asyncio
    async def test_locked_mixer_setpoint_write_raises(self, merged_data):
        """Writing a locked mixer setpoint surfaces a HomeAssistantError popup."""
        entity, api = self._build_mixer_number(merged_data, 1)

        with pytest.raises(HomeAssistantError):
            await entity.async_set_native_value(50)

        # Locked check happens before the API call, so no write is attempted.
        api.set_param.assert_not_called()

    @pytest.mark.asyncio
    async def test_device_rejected_write_raises(self, merged_data):
        """A device-rejected write (set_param False) surfaces a popup error."""
        # Mixer 2 setpoint is not locked in this fixture, so the lock gate passes
        # and the API is actually called (returning False to simulate rejection).
        entity, api = self._build_mixer_number(merged_data, 2)
        assert entity._is_parameter_locked() is False  # noqa: SLF001

        with pytest.raises(HomeAssistantError):
            await entity.async_set_native_value(50)

        api.set_param.assert_awaited_once()


class TestHeaterModeSelectWrite:
    """Static select.heater_mode resolves write ID from mergedData (issue #235)."""

    def _build_entity(
        self, fixture_name: str, controller_id: str
    ) -> tuple[EconetSelect, MagicMock]:
        merged_data = load_fixture(fixture_name, "mergedData.json")
        heater_param = find_heater_mode_param(merged_data)

        coordinator = MagicMock(spec=EconetDataCoordinator)
        coordinator.data = {
            "sysParams": {"controllerID": controller_id},
            "regParams": {},
            "paramsEdits": {},
            "regParamsData": {"2049": 0},
            "mergedData": merged_data,
        }
        coordinator.single_device_tree = False
        coordinator.last_update_success = True

        api = MagicMock(spec=Econet300Api)
        api.uid = "test-uid"
        api.set_param = AsyncMock(return_value=True)
        api.set_param_by_index = AsyncMock(return_value=True)

        description = SelectEntityDescription(
            key="heater_mode",
            name="Heater Mode",
            translation_key="heater_mode",
        )
        entity = EconetSelect(description, coordinator, api, "heaterMode", heater_param)
        entity.async_write_ha_state = MagicMock()  # type: ignore[method-assign]
        return entity, api

    @pytest.mark.asyncio
    async def test_write_uses_param_index_810p_l(self):
        """ecoMAX810P-L writes heater mode through set_param_by_index(55, ...)."""
        entity, api = self._build_entity("ecoMAX810P-L", "ecoMAX810P-L")

        assert entity.options == ["Winter", "Summer", "Auto"]
        await entity.async_select_option("Summer")

        api.set_param.assert_not_called()
        api.set_param_by_index.assert_awaited_once_with(55, 1)
        assert entity.current_option == "Summer"

    @pytest.mark.asyncio
    async def test_write_uses_param_index_860d3_hb(self):
        """ecoMAX860D3-HB writes heater mode through set_param_by_index(58, ...)."""
        entity, api = self._build_entity("ecoMAX860D3-HB", "ecoMAX860D3-HB")

        assert entity.options == ["Winter", "Summer"]
        await entity.async_select_option("Summer")

        api.set_param.assert_not_called()
        api.set_param_by_index.assert_awaited_once_with(58, 1)
        assert entity.current_option == "Summer"
        assert entity.icon == "mdi:weather-sunny"

    @pytest.mark.asyncio
    async def test_write_falls_back_to_set_param_without_merged_data(self):
        """No mergedData -> legacy set_param('55', value) path is used."""
        coordinator = MagicMock(spec=EconetDataCoordinator)
        coordinator.data = {
            "sysParams": {"controllerID": "legacy"},
            "regParams": {},
            "paramsEdits": {},
            "regParamsData": {"2049": 0},
        }
        coordinator.single_device_tree = False
        coordinator.last_update_success = True

        api = MagicMock(spec=Econet300Api)
        api.uid = "test-uid"
        api.set_param = AsyncMock(return_value=True)
        api.set_param_by_index = AsyncMock(return_value=True)

        description = SelectEntityDescription(
            key="heater_mode",
            name="Heater Mode",
            translation_key="heater_mode",
        )
        entity = EconetSelect(description, coordinator, api, "heaterMode", None)
        entity.async_write_ha_state = MagicMock()  # type: ignore[method-assign]

        assert entity.options == ["Winter", "Summer", "Auto"]
        assert entity.icon is None
        await entity.async_select_option("Summer")

        api.set_param_by_index.assert_not_called()
        api.set_param.assert_awaited_once_with("55", 1)

    @pytest.mark.asyncio
    async def test_locked_heater_mode_write_raises(self):
        """A locked merged param blocks the write and raises before any API call."""
        merged_data = load_fixture("ecoMAX810P-L", "mergedData.json")
        heater_param = find_heater_mode_param(merged_data)
        assert heater_param is not None
        heater_param["locked"] = True
        heater_param["lock_reason"] = "Weather control enabled."

        coordinator = MagicMock(spec=EconetDataCoordinator)
        coordinator.data = {
            "sysParams": {"controllerID": "ecoMAX810P-L"},
            "regParamsData": {"2049": 0},
            "mergedData": merged_data,
        }
        coordinator.single_device_tree = False
        coordinator.last_update_success = True

        api = MagicMock(spec=Econet300Api)
        api.uid = "test-uid"
        api.set_param = AsyncMock(return_value=True)
        api.set_param_by_index = AsyncMock(return_value=True)

        description = SelectEntityDescription(
            key="heater_mode",
            name="Heater Mode",
            translation_key="heater_mode",
        )
        entity = EconetSelect(description, coordinator, api, "heaterMode", heater_param)
        entity.async_write_ha_state = MagicMock()  # type: ignore[method-assign]

        assert entity.icon == "mdi:lock"
        with pytest.raises(HeaterModeSelectError):
            await entity.async_select_option("Summer")

        api.set_param.assert_not_called()
        api.set_param_by_index.assert_not_called()


class TestHeaterModeDedup:
    """create_dynamic_selects must not duplicate the static heater_mode entity."""

    def test_no_duplicate_heater_mode_dynamic_select(self):
        """The heater-mode param is skipped in dynamic select creation."""
        merged_data = load_fixture("ecoMAX810P-L", "mergedData.json")
        heater_param = find_heater_mode_param(merged_data)
        assert heater_param is not None
        heater_number = heater_param.get("number", heater_param.get("index"))

        coordinator = MagicMock(spec=EconetDataCoordinator)
        coordinator.data = {
            "sysParams": {"controllerID": "ecoMAX810P-L"},
            "regParams": {},
            "mergedData": merged_data,
        }
        coordinator.single_device_tree = False
        coordinator.last_update_success = True

        api = MagicMock(spec=Econet300Api)
        api.uid = "test-uid"

        selects = create_dynamic_selects(coordinator, api)
        dynamic_numbers = {
            getattr(s, "_param", {}).get(
                "number", getattr(s, "_param", {}).get("index")
            )
            for s in selects
        }
        assert heater_number not in dynamic_numbers
