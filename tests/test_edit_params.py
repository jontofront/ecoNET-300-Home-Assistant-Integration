"""Tests for the editParams catalog and editable-parameter entities.

Covers PR #234:
- ``build_edit_param_catalog`` (number/switch/select detection, skips, limits)
- ``_create_edit_param_numbers`` / ``_create_edit_param_selects`` /
  ``_create_edit_param_switches`` entity factories.

Covers issue #236:
- ``create_ecoster_number_entities`` / ``EcoSterNumber`` (ecoSTER setpoints
  ``STER_*_{N}`` read from editParams and written via newParam).
"""

from typing import cast
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.components.number import NumberDeviceClass
from homeassistant.const import UnitOfTemperature
from homeassistant.exceptions import HomeAssistantError
import pytest

from custom_components.econet300.api import Econet300Api
from custom_components.econet300.common import (
    build_edit_param_catalog,
    skip_edit_params,
)
from custom_components.econet300.common_functions import is_ecomax_em_controller
from custom_components.econet300.const import (
    DOMAIN,
    EDIT_PARAM_TEMPERATURE_SETPOINTS,
)
from custom_components.econet300.entity import device_info_as_dict
from custom_components.econet300.number import (
    EcoSterNumber,
    EditParamNumber,
    MixerNumber,
    _create_edit_param_numbers,
    create_ecoster_number_entities,
    create_number_entity_description,
    setup_ecoster_number_entities,
)
from custom_components.econet300.select import (
    EditParamSelect,
    _create_edit_param_selects,
)
from custom_components.econet300.switch import (
    EditParamSwitch,
    _create_edit_param_switches,
)


def _make_api() -> MagicMock:
    """Create a mock API with the attributes editParams entities read."""
    api = MagicMock()
    api.uid = "test-uid"
    api.model_id = "ecoMAX360i"
    api.host = "http://test"
    api.sw_rev = "1.0"
    api.hw_ver = "hw1"
    return api


# ============================================================================
# build_edit_param_catalog
# ============================================================================


class TestBuildEditParamCatalog:
    """Test normalization of /econet/editParams into a writable catalog."""

    def test_empty_input(self):
        assert build_edit_param_catalog({}) == {}
        assert build_edit_param_catalog(None) == {}

    def test_number_with_explicit_limits(self):
        raw = {
            "data": {
                "1280": {
                    "edit": True,
                    "name": "Boiler temp",
                    "value": 55,
                    "unit": 1,
                    "minv": 40,
                    "maxv": 80,
                }
            }
        }
        item = build_edit_param_catalog(raw)["1280"]
        assert item["kind"] == "number"
        assert item["unit"] == "°C"
        assert item["min"] == 40
        assert item["max"] == 80
        assert item["step"] == 1.0
        assert item["value"] == 55

    def test_binary_zero_one_becomes_switch(self):
        raw = {
            "data": {
                "10": {
                    "edit": True,
                    "name": "Pump enable",
                    "value": 1,
                    "minv": 0,
                    "maxv": 1,
                }
            }
        }
        item = build_edit_param_catalog(raw)["10"]
        assert item["kind"] == "switch"
        assert item["unit"] is None

    def test_small_integer_range_becomes_select(self):
        raw = {
            "data": {
                "20": {
                    "edit": True,
                    "name": "Mode",
                    "value": 2,
                    "minv": 0,
                    "maxv": 5,
                }
            }
        }
        item = build_edit_param_catalog(raw)["20"]
        assert item["kind"] == "select"
        assert item["options"] == ["0", "1", "2", "3", "4", "5"]

    def test_limits_from_editable_params_list(self):
        raw = {
            "data": {"30": {"edit": True, "name": "Setting", "value": 50}},
            "editableParams": {"5018": [30, 0, True, 10, 90, 5]},
        }
        item = build_edit_param_catalog(raw)["30"]
        assert item["min"] == 10
        assert item["max"] == 90
        assert item["step"] == 5
        assert item["kind"] == "number"

    def test_editable_params_matched_by_param_id_not_by_key(self):
        """Issue #273: the key is a menu item; the param id is the first element."""
        raw = {
            "data": {
                "30": {"edit": True, "name": "Setting", "value": 50},
                "40": {"edit": True, "name": "Other", "value": 2.5},
            },
            "editableParams": {"30": [40, 0, True, 0, 4, 0.1]},
        }
        catalog = build_edit_param_catalog(raw)

        assert catalog["30"]["min"] is None
        assert catalog["30"]["step"] == 1.0
        assert catalog["40"]["min"] == 0
        assert catalog["40"]["max"] == 4
        assert catalog["40"]["step"] == 0.1

    def test_editable_params_step_overrides_whole_number_guess(self):
        """Issue #273: a value of 21.0 must not force a 1 °C step."""
        raw = {
            "data": {
                "238": {
                    "edit": True,
                    "name": "Circuit1ComfortTemp",
                    "value": 21.0,
                    "minv": 10,
                    "maxv": 35,
                    "mult": 1,
                }
            },
            "editableParams": {"31": [238, 1, False, 10.0, 35.0, 0.1]},
        }
        item = build_edit_param_catalog(raw)["238"]
        assert item["kind"] == "number"
        assert item["step"] == 0.1

    def test_editable_params_without_limits_keep_data_limits(self):
        raw = {
            "data": {
                "103": {
                    "edit": True,
                    "name": "HDWTSetPoint",
                    "value": 45,
                    "unit": 1,
                    "minv": 20,
                    "maxv": 55,
                }
            },
            "editableParams": {"103": [103, 1, True]},
        }
        item = build_edit_param_catalog(raw)["103"]
        assert item["min"] == 20
        assert item["max"] == 55
        assert item["step"] == 1.0

    @pytest.mark.parametrize("controller", ["ecoMAX360i", "ecoMAX360-cf8"])
    def test_circuit_setpoints_use_tenth_degree_step(self, load_fixture, controller):
        """Issue #273: Comfort/Eco setpoints and hysteresis accept 0.1 °C."""
        catalog = build_edit_param_catalog(load_fixture(controller, "editParams.json"))

        for pid in ("238", "239", "240", "288", "289", "290", "946", "947"):
            assert catalog[pid]["kind"] == "number", catalog[pid]["name"]
            assert catalog[pid]["step"] == 0.1, catalog[pid]["name"]
        assert catalog["238"]["min"] == 10
        assert catalog["238"]["max"] == 35

    def test_temperature_correction_is_number_from_fixture(self, load_fixture):
        """Korekta_temperatury has only menu limits (-5..5 °C), it is not a switch."""
        catalog = build_edit_param_catalog(
            load_fixture("ecoMAX360i", "editParams.json")
        )
        item = catalog["10413"]

        assert item["kind"] == "number"
        assert item["expose_number"] is False
        assert (item["min"], item["max"], item["step"]) == (-5, 5, 0.1)

    def test_zero_one_without_limits_exposes_number(self):
        raw = {"data": {"40": {"edit": True, "name": "Flag", "value": 0}}}
        item = build_edit_param_catalog(raw)["40"]
        assert item["kind"] == "switch"
        assert item["expose_number"] is True

    def test_skips_non_editable(self):
        raw = {"data": {"50": {"edit": False, "name": "RO", "value": 5}}}
        assert "50" not in build_edit_param_catalog(raw)

    def test_skips_non_numeric_value(self):
        raw = {"data": {"60": {"edit": True, "name": "Text", "value": "abc"}}}
        assert "60" not in build_edit_param_catalog(raw)

    def test_skips_malformed_entry(self):
        raw = {"data": {"70": "not-a-dict"}}
        assert build_edit_param_catalog(raw) == {}

    def test_em_controller_setpoint_catalog_from_fixture(self, load_fixture):
        """ecoMAXX800R3 exposes only temperature setpoints via editParams."""
        catalog = build_edit_param_catalog(
            load_fixture("ecoMAXX800R3", "editParams.json"),
            include_keys=set(EDIT_PARAM_TEMPERATURE_SETPOINTS),
        )

        assert set(catalog) == {
            "CO_TEMP_SET",
            "CWU_SET_TEMP",
            "MIX_SET_TEMP_2",
            "MIX_SET_TEMP_3",
        }
        assert catalog["CO_TEMP_SET"] == {
            "id": "CO_TEMP_SET",
            "name": "Boiler temperature setpoint",
            "value": 65,
            "editable": True,
            "unit": "°C",
            "unit_code": 1,
            "min": 50.0,
            "max": 85.0,
            "step": 1.0,
            "kind": "number",
            "options": [],
            "expose_number": False,
        }
        assert catalog["CWU_SET_TEMP"]["name"] == "Hot water temperature setpoint"
        assert catalog["MIX_SET_TEMP_2"]["name"] == "Mixer 2 temperature setpoint"
        assert catalog["MIX_SET_TEMP_3"]["name"] == "Mixer 3 temperature setpoint"
        assert all(item["kind"] == "number" for item in catalog.values())

    def test_temperature_parameters_stay_numbers(self):
        """A 20 °C range must not turn a temperature setpoint into a select."""
        raw = {
            "data": {
                "CO_TEMP_SET": {
                    "edit": True,
                    "value": 65,
                    "unit": 1,
                    "minv": 65,
                    "maxv": 85,
                }
            }
        }

        item = build_edit_param_catalog(raw)["CO_TEMP_SET"]

        assert item["kind"] == "number"
        assert item["options"] == []

    def test_ecomax360i_non_setpoint_temperatures_stay_selects(self, load_fixture):
        """The setpoint rule must not turn existing ecoMAX360i selects into numbers."""
        catalog = build_edit_param_catalog(
            load_fixture("ecoMAX360i", "editParams.json")
        )
        expected_selects = {
            "104",  # HDWTSetPointDownHist
            "191",  # BuforTempStartHydraulicHist
            "262",  # Circuit1TempReduction
            "312",  # Circuit2TempReduction
            "362",  # Circuit3TempReduction
            "481",  # HeatSourceTempInc
            "487",  # HeatSourceTempIncBuffer
            "764",  # Circuit6TempReduction
            "784",  # Circuit6MixerCoolBaseTemp
            "789",  # Circuit2MixerCoolBaseTemp
            "814",  # Circuit7TempReduction
            "834",  # Circuit7MixerCoolBaseTemp
            "839",  # Circuit3MixerCoolBaseTemp
            "970",  # Circuit4TempReduction
            "990",  # Circuit4MixerCoolBaseTemp
            "1021",  # Circuit5TempReduction
            "1041",  # Circuit5MixerCoolBaseTemp
            "1073",  # SmartGridIncreaseForCwu
            "1074",  # SmartGridIncreaseForBufferHeating
            "1075",  # SmartGridDecreaseForBufferCooling
            "1076",  # SmartGridIncreaseForWaterHeatingCircuit1
            "1486",  # DefrostMinHdwTemp
        }

        assert {
            pid for pid in expected_selects if catalog[pid]["kind"] == "select"
        } == expected_selects

    def test_ecomax360i_real_temperature_setpoints_stay_numbers(self, load_fixture):
        catalog = build_edit_param_catalog(
            load_fixture("ecoMAX360i", "editParams.json")
        )

        for pid in ("103", "183", "238"):
            assert catalog[pid]["kind"] == "number"


class TestEmControllerSupport:
    """Detection of legacy em ecoMAX controllers that use editParams writes."""

    def test_ecomaxx800r3_is_em_ecomax(self, load_fixture):
        sys_params = load_fixture("ecoMAXX800R3", "sysParams.json")

        assert is_ecomax_em_controller(sys_params) is True
        assert skip_edit_params(sys_params, rm_supported=False) is False

    def test_em_ecomax_with_rm_support_skips_edit_params(self, load_fixture):
        sys_params = load_fixture("ecoMAXX800R3", "sysParams.json")

        assert skip_edit_params(sys_params, rm_supported=True) is True

    def test_em_ecomax_with_unknown_rm_support_reads_edit_params(self, load_fixture):
        sys_params = load_fixture("ecoMAXX800R3", "sysParams.json")

        assert skip_edit_params(sys_params, rm_supported=None) is False

    def test_skip_edit_params_requires_rm_supported(self, load_fixture):
        sys_params = load_fixture("ecoMAXX800R3", "sysParams.json")

        with pytest.raises(TypeError):
            skip_edit_params(sys_params)

    def test_em_ecomax_with_ecoster_still_reads_edit_params(self, load_fixture):
        sys_params = load_fixture("ecoMAX850P-R", "sysParams.json")

        assert skip_edit_params(sys_params, rm_supported=True) is False

    def test_ecosol_is_not_em_ecomax(self, load_fixture):
        sys_params = load_fixture("ecoSOL", "sysParams.json")

        assert is_ecomax_em_controller(sys_params) is False
        assert skip_edit_params(sys_params, rm_supported=False) is True


# ============================================================================
# entity factories
# ============================================================================


def _catalog() -> dict:
    """Build a representative catalog covering all entity kinds."""
    raw = {
        "data": {
            "n1": {
                "edit": True,
                "name": "Boiler temp",
                "value": 55,
                "unit": 1,
                "minv": 40,
                "maxv": 80,
            },
            "s1": {
                "edit": True,
                "name": "Pump",
                "value": 1,
                "minv": 0,
                "maxv": 1,
            },
            "sel1": {
                "edit": True,
                "name": "Mode",
                "value": 2,
                "minv": 0,
                "maxv": 5,
            },
            "e1": {"edit": True, "name": "Flag", "value": 0},
            "ro": {"edit": False, "name": "RO", "value": 9},
        }
    }
    return build_edit_param_catalog(raw)


def _coordinator(catalog: dict) -> MagicMock:
    coordinator = MagicMock()
    coordinator.data = {"editParamCatalog": catalog}
    return coordinator


class TestCreateEditParamEntities:
    """Test the per-platform editParams entity factories."""

    def test_numbers_include_number_and_expose_number(self):
        catalog = _catalog()
        entities = _create_edit_param_numbers(_coordinator(catalog), _make_api())

        assert all(isinstance(e, EditParamNumber) for e in entities)
        numbers = cast("list[EditParamNumber]", entities)
        assert {e._pid for e in numbers} == {"n1", "e1"}

    def test_switches_match_switch_kind(self):
        catalog = _catalog()
        entities = _create_edit_param_switches(_coordinator(catalog), _make_api())

        assert all(isinstance(e, EditParamSwitch) for e in entities)
        switches = cast("list[EditParamSwitch]", entities)
        assert {e._pid for e in switches} == {"s1", "e1"}

    def test_selects_match_select_kind(self):
        catalog = _catalog()
        entities = _create_edit_param_selects(_coordinator(catalog), _make_api())

        assert len(entities) == 1
        assert isinstance(entities[0], EditParamSelect)
        select = cast("EditParamSelect", entities[0])
        assert select._pid == "sel1"

    def test_expose_number_uses_value_suffix_unique_id(self):
        catalog = _catalog()
        entities = _create_edit_param_numbers(_coordinator(catalog), _make_api())
        numbers = cast("list[EditParamNumber]", entities)
        by_pid = {e._pid: e for e in numbers}

        assert by_pid["n1"].unique_id == "test-uid-edit_n1"
        assert by_pid["e1"].unique_id == "test-uid-edit_e1_value"

    def test_number_native_value_and_limits(self):
        catalog = _catalog()
        entities = _create_edit_param_numbers(_coordinator(catalog), _make_api())
        numbers = cast("list[EditParamNumber]", entities)
        number = next(e for e in numbers if e._pid == "n1")

        assert number.native_value == 55
        assert number.native_min_value == 40
        assert number.native_max_value == 80

    def test_select_current_option_for_value_in_options(self):
        catalog = _catalog()
        select = _create_edit_param_selects(_coordinator(catalog), _make_api())[0]
        select = cast("EditParamSelect", select)

        assert select.options == ["0", "1", "2", "3", "4", "5"]
        assert select.current_option == "2"

    def test_select_current_option_none_when_value_not_in_options(self):
        """HA contract: current_option must be one of options or None."""
        catalog = _catalog()
        # Device reports a value outside the declared options list.
        catalog["sel1"]["value"] = 9
        select = _create_edit_param_selects(_coordinator(catalog), _make_api())[0]
        select = cast("EditParamSelect", select)

        assert "9" not in select.options
        assert select.current_option is None

    def test_select_current_option_none_when_value_missing(self):
        catalog = _catalog()
        catalog["sel1"]["value"] = None
        select = _create_edit_param_selects(_coordinator(catalog), _make_api())[0]
        select = cast("EditParamSelect", select)

        assert select.current_option is None

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("requested", "sent"),
        [(21.5, 21.5), (20.3, 20.3), (21.0, 21), (21.04, 21), (21.56, 21.6)],
    )
    async def test_number_write_rounds_to_tenth_step(self, requested, sent):
        """Issue #273: 21.5 is sent as 21.5, not rounded to 22 or float noise."""
        catalog = {
            "238": {
                "name": "Circuit1ComfortTemp",
                "unit": "°C",
                "min": 10.0,
                "max": 35.0,
                "step": 0.1,
                "value": 21.0,
                "kind": "number",
            }
        }
        coordinator = _coordinator(catalog)
        coordinator.async_request_refresh = AsyncMock()
        api = _make_api()
        api.set_param = AsyncMock(return_value=True)
        number = EditParamNumber(coordinator, api, "238")

        await number.async_set_native_value(requested)

        api.set_param.assert_awaited_once_with("238", sent)
        assert type(api.set_param.await_args.args[1]) is type(sent)


# ============================================================================
# Legacy em ecoMAX setpoints (ecoMAXX800R3)
# ============================================================================


def _em_coordinator(load_fixture, *, include_mixers: bool = True) -> MagicMock:
    """Build a coordinator mock for the ecoMAXX800R3 editParams setpoints."""
    raw = load_fixture("ecoMAXX800R3", "editParams.json")
    catalog = build_edit_param_catalog(
        raw,
        include_keys=set(EDIT_PARAM_TEMPERATURE_SETPOINTS),
    )
    coordinator = MagicMock()
    coordinator.data = {
        "sysParams": load_fixture("ecoMAXX800R3", "sysParams.json"),
        "regParams": (
            load_fixture("ecoMAXX800R3", "regParams.json") if include_mixers else {}
        ),
        "paramsEdits": {},
        "editParams": raw.get("data", {}),
        "editParamCatalog": catalog,
        "mergedData": None,
    }
    coordinator.async_request_refresh = AsyncMock()
    return coordinator


class TestEmSetpointEntities:
    """Setpoint-only entities for legacy em ecoMAX controllers."""

    def test_boiler_and_dhw_are_created_without_generic_mixer_duplicates(
        self, load_fixture
    ):
        coordinator = _em_coordinator(load_fixture)
        api = _make_api()

        entities = _create_edit_param_numbers(coordinator, api)
        numbers = cast("list[EditParamNumber]", entities)

        assert {e._pid for e in numbers} == {"CO_TEMP_SET", "CWU_SET_TEMP"}
        by_pid = {e._pid: e for e in numbers}
        assert by_pid["CO_TEMP_SET"].name == "Boiler temperature setpoint"
        assert by_pid["CWU_SET_TEMP"].name == "Hot water temperature setpoint"
        assert by_pid["CO_TEMP_SET"].native_min_value == 50
        assert by_pid["CO_TEMP_SET"].native_max_value == 85
        assert by_pid["CO_TEMP_SET"].native_step == 1
        assert by_pid["CO_TEMP_SET"].native_unit_of_measurement == "°C"

    def test_mixer_setpoint_created_when_no_mixer_entity_exists(self, load_fixture):
        coordinator = _em_coordinator(load_fixture, include_mixers=False)

        numbers = cast(
            "list[EditParamNumber]",
            _create_edit_param_numbers(coordinator, _make_api()),
        )

        assert {e._pid for e in numbers} == {
            "CO_TEMP_SET",
            "CWU_SET_TEMP",
            "MIX_SET_TEMP_2",
            "MIX_SET_TEMP_3",
        }

    def test_native_value_prefers_pending_edit_params_write(self, load_fixture):
        """A written value stays visible until editParams is read again."""
        coordinator = _em_coordinator(load_fixture)
        coordinator.data["editParams"]["CO_TEMP_SET"]["value"] = 70
        number = EditParamNumber(coordinator, _make_api(), "CO_TEMP_SET")

        assert number.native_value == 70

    @pytest.mark.asyncio
    async def test_boiler_setpoint_write_uses_named_param(self, load_fixture):
        coordinator = _em_coordinator(load_fixture)
        api = _make_api()
        api.set_param = AsyncMock(return_value=True)
        number = EditParamNumber(coordinator, api, "CO_TEMP_SET")

        await number.async_set_native_value(66)

        api.set_param.assert_awaited_once_with("CO_TEMP_SET", 66)
        coordinator.store_edit_param_write.assert_called_once_with("CO_TEMP_SET", 66)

    def test_mixer_setpoint_is_enabled_by_default(self, load_fixture):
        coordinator = _em_coordinator(load_fixture)
        description = create_number_entity_description("mixerSetTemp2", None)
        mixer = MixerNumber(description, coordinator, _make_api(), 2)

        assert mixer.entity_registry_enabled_default is True

    @pytest.mark.asyncio
    async def test_mixer_setpoint_write_uses_edit_params_key(self, load_fixture):
        coordinator = _em_coordinator(load_fixture)
        api = _make_api()
        api.set_param = AsyncMock(return_value=True)
        description = create_number_entity_description("mixerSetTemp2", None)
        mixer = MixerNumber(description, coordinator, api, 2)
        mixer._attr_native_value = 40
        mixer.async_write_ha_state = MagicMock()

        await mixer.async_set_native_value(42)

        api.set_param.assert_awaited_once_with("MIX_SET_TEMP_2", 42)

    @pytest.mark.asyncio
    async def test_mixer_limits_come_from_edit_params(self, load_fixture):
        coordinator = _em_coordinator(load_fixture)
        api = _make_api()
        api.get_param_limits = AsyncMock(return_value=None)
        description = create_number_entity_description("mixerSetTemp2", None)
        mixer = MixerNumber(description, coordinator, api, 2)
        mixer.async_write_ha_state = MagicMock()

        await mixer.async_set_limits_values()

        assert mixer.native_min_value == 15
        assert mixer.native_max_value == 55
        assert mixer.native_step == 1
        api.get_param_limits.assert_not_awaited()

    def test_known_setpoint_uses_temperature_device_class(self, load_fixture):
        coordinator = _em_coordinator(load_fixture)
        number = EditParamNumber(coordinator, _make_api(), "CO_TEMP_SET")

        assert number.device_class == NumberDeviceClass.TEMPERATURE

    @pytest.mark.parametrize("pid", ["103", "183", "238"])
    def test_ecomax360i_temperature_numbers_keep_no_device_class(
        self, load_fixture, pid
    ):
        """360i real setpoints keep v1.3.9 behaviour (no °F conversion).

        The temperature device class is deliberately limited to the legacy
        ``EDIT_PARAM_TEMPERATURE_SETPOINTS`` keys. On ecoMAX360i it would also
        apply to hystereses and offsets, which Home Assistant would convert
        wrongly for °F users.
        """
        raw = load_fixture("ecoMAX360i", "editParams.json")
        catalog = build_edit_param_catalog(raw)
        assert catalog[pid]["kind"] == "number"
        assert catalog[pid]["unit"] == "°C"

        coordinator = MagicMock()
        coordinator.data = {
            "editParams": raw.get("data", {}),
            "editParamCatalog": catalog,
        }
        number = EditParamNumber(coordinator, _make_api(), pid)

        assert number.native_unit_of_measurement == "°C"
        assert number.device_class is None

    @pytest.mark.asyncio
    async def test_mixer_write_keeps_static_key_without_edit_param_catalog(
        self, load_fixture
    ):
        """Controllers with RM keep using rmCurrNewParam for mixer writes."""
        coordinator = _em_coordinator(load_fixture)
        coordinator.data["editParamCatalog"] = {}
        api = _make_api()
        api.set_param = AsyncMock(return_value=True)
        description = create_number_entity_description("mixerSetTemp2", None)
        mixer = MixerNumber(description, coordinator, api, 2)
        mixer._attr_native_value = 40
        mixer.async_write_ha_state = MagicMock()

        await mixer.async_set_native_value(42)

        api.set_param.assert_awaited_once_with("mixerSetTemp2", 42)

    @pytest.mark.asyncio
    async def test_mixer_limits_ignore_edit_params_without_catalog(self, load_fixture):
        """Limits fall back to the static endpoint when no legacy catalog exists."""
        coordinator = _em_coordinator(load_fixture)
        coordinator.data["editParamCatalog"] = {}
        api = _make_api()
        api.get_param_limits = AsyncMock(return_value=None)
        description = create_number_entity_description("mixerSetTemp2", None)
        mixer = MixerNumber(description, coordinator, api, 2)
        mixer.async_write_ha_state = MagicMock()

        await mixer.async_set_limits_values()

        api.get_param_limits.assert_awaited_once_with("mixerSetTemp2")


# ============================================================================
# ecoSTER setpoint numbers (issue #236)
# ============================================================================


def _ecoster_coordinator(load_fixture, controller: str = "ecoMAX860D3-HB"):
    """Build a coordinator mock with sysParams and editParams from fixtures."""
    edit_params = load_fixture(controller, "editParams.json")
    coordinator = MagicMock()
    coordinator.single_device_tree = False
    coordinator.async_request_refresh = AsyncMock()
    coordinator.data = {
        "sysParams": load_fixture(controller, "sysParams.json"),
        "editParams": edit_params.get("data", {}),
        "editParamsFull": edit_params,
    }
    return coordinator


def _ecoster_numbers(coordinator, api=None) -> dict[str, EcoSterNumber]:
    """Create ecoSTER numbers and index them by entity key."""
    entities = create_ecoster_number_entities(coordinator, api or _make_api())
    return {e.entity_description.key: e for e in entities}


class TestCreateEcoSterNumbers:
    """Test which ecoSTER setpoint numbers are created from editParams."""

    def test_two_panels_from_ecomax860d3_fixture(self, load_fixture):
        numbers = _ecoster_numbers(_ecoster_coordinator(load_fixture))

        params = (
            "STER_TEMP_ANTIFREEZ",
            "STER_TEMP_DAY",
            "STER_TEMP_NIGHT",
            "STER_TEMP_SET_PARTY",
            "STER_TEMP_SET_SUMMER",
        )
        expected = {f"{param}_{idx}" for param in params for idx in (1, 2)}
        assert set(numbers) == expected

    def test_single_panel_from_ecomax850p_fixture(self, load_fixture):
        coordinator = _ecoster_coordinator(load_fixture, "ecoMAX850P-R")
        numbers = _ecoster_numbers(coordinator)

        assert "STER_TEMP_DAY_1" in numbers
        assert not any(key.endswith("_2") for key in numbers)

    def test_no_numbers_without_ecoster_panel(self, load_fixture):
        coordinator = _ecoster_coordinator(load_fixture)
        coordinator.data["sysParams"]["moduleEcoSTERSoftVer"] = None

        assert _ecoster_numbers(coordinator) == {}

    def test_no_numbers_without_coordinator_data(self):
        coordinator = MagicMock()
        coordinator.data = None

        assert _ecoster_numbers(coordinator) == {}

    def test_skips_invalid_entries(self, load_fixture):
        coordinator = _ecoster_coordinator(load_fixture)
        edit_params = coordinator.data["editParams"]
        edit_params["STER_TEMP_DAY_1"]["edit"] = False
        del edit_params["STER_TEMP_NIGHT_1"]["maxv"]
        edit_params["STER_TEMP_DAY_2"]["value"] = None

        numbers = _ecoster_numbers(coordinator)

        assert "STER_TEMP_DAY_1" not in numbers
        assert "STER_TEMP_NIGHT_1" not in numbers
        assert "STER_TEMP_DAY_2" not in numbers
        assert "STER_TEMP_NIGHT_2" in numbers

    def test_only_day_and_night_enabled_by_default(self, load_fixture):
        numbers = _ecoster_numbers(_ecoster_coordinator(load_fixture))

        enabled = {k for k, e in numbers.items() if e.entity_registry_enabled_default}
        assert enabled == {
            "STER_TEMP_DAY_1",
            "STER_TEMP_DAY_2",
            "STER_TEMP_NIGHT_1",
            "STER_TEMP_NIGHT_2",
        }


class TestFetchEditParams:
    """Test the regular and short editParams requests."""

    @staticmethod
    def _api() -> tuple[Econet300Api, MagicMock]:
        client = MagicMock()
        client.host = "http://192.168.1.1"
        client.get = AsyncMock(return_value={"data": {}})
        client.get_with_short_timeout = AsyncMock(return_value=None)
        return Econet300Api(client, MagicMock()), client

    @pytest.mark.asyncio
    async def test_short_request_when_timeout_given(self):
        api, client = self._api()

        result = await api.fetch_edit_params(timeout_sec=5)

        assert result is None
        client.get_with_short_timeout.assert_awaited_once_with(
            "http://192.168.1.1/econet/editParams", timeout_sec=5
        )
        client.get.assert_not_called()

    @pytest.mark.asyncio
    async def test_regular_request_by_default(self):
        api, client = self._api()

        result = await api.fetch_edit_params()

        assert result == {"data": {}}
        client.get.assert_awaited_once_with("http://192.168.1.1/econet/editParams")
        client.get_with_short_timeout.assert_not_called()


class TestSetupEcoSterNumbers:
    """Test that ecoSTER numbers are also added when editParams arrives later."""

    def test_returns_numbers_when_editparams_loaded(self, load_fixture):
        coordinator = _ecoster_coordinator(load_fixture)

        entities = setup_ecoster_number_entities(
            coordinator, _make_api(), MagicMock(), MagicMock()
        )

        assert len(entities) == 10
        coordinator.async_add_listener.assert_not_called()

    def test_adds_numbers_once_editparams_arrives(self, load_fixture):
        coordinator = _ecoster_coordinator(load_fixture)
        loaded = {
            key: coordinator.data.pop(key) for key in ("editParams", "editParamsFull")
        }
        entry = MagicMock()
        add_entities = MagicMock()

        entities = setup_ecoster_number_entities(
            coordinator, _make_api(), entry, add_entities
        )
        on_update = coordinator.async_add_listener.call_args.args[0]
        on_update()
        coordinator.data.update(loaded)
        on_update()
        on_update()

        assert entities == []
        add_entities.assert_called_once()
        assert len(add_entities.call_args.args[0]) == 10
        entry.async_on_unload.assert_called_once_with(
            coordinator.async_add_listener.return_value
        )

    def test_no_listener_without_ecoster_panel(self, load_fixture):
        coordinator = _ecoster_coordinator(load_fixture, "ecoMAX810P-L")

        entities = setup_ecoster_number_entities(
            coordinator, _make_api(), MagicMock(), MagicMock()
        )

        assert entities == []
        coordinator.async_add_listener.assert_not_called()


class TestEcoSterNumber:
    """Test EcoSterNumber state, metadata and writes."""

    def test_description_from_editparams_entry(self, load_fixture):
        number = _ecoster_numbers(_ecoster_coordinator(load_fixture))["STER_TEMP_DAY_2"]

        assert number.native_min_value == 10.0
        assert number.native_max_value == 35.0
        assert number.native_step == 0.1
        assert number.device_class == NumberDeviceClass.TEMPERATURE
        assert number.native_unit_of_measurement == UnitOfTemperature.CELSIUS
        assert number.translation_key == "ster_temp_day"
        assert number.translation_placeholders == {"index": "2"}

    def test_unique_id_and_ecoster_device(self, load_fixture):
        number = _ecoster_numbers(_ecoster_coordinator(load_fixture))["STER_TEMP_DAY_2"]

        assert number.unique_id == "test-uid-STER_TEMP_DAY_2"
        device_info = number.device_info
        assert device_info is not None
        fields = device_info_as_dict(device_info)
        assert fields["identifiers"] == {(DOMAIN, "test-uid-ecoster-2")}

    def test_value_synced_from_editparams(self, load_fixture):
        number = _ecoster_numbers(_ecoster_coordinator(load_fixture))["STER_TEMP_DAY_1"]

        with patch.object(number, "async_write_ha_state"):
            number._sync_state(number._lookup_value())

        assert number.native_value == 25.0

    def test_unavailable_when_entry_disappears(self, load_fixture):
        coordinator = _ecoster_coordinator(load_fixture)
        number = _ecoster_numbers(coordinator)["STER_TEMP_DAY_1"]
        assert number.available is True

        del coordinator.data["editParams"]["STER_TEMP_DAY_1"]

        assert number.available is False

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("requested", "sent"),
        [(22.6, 22.6), (22.0, 22), (22.649999999, 22.6)],
    )
    async def test_set_value_writes_via_set_param(self, load_fixture, requested, sent):
        coordinator = _ecoster_coordinator(load_fixture)
        api = _make_api()
        api.set_param = AsyncMock(return_value=True)
        number = _ecoster_numbers(coordinator, api)["STER_TEMP_DAY_2"]

        with patch.object(number, "async_write_ha_state"):
            await number.async_set_native_value(requested)

        api.set_param.assert_awaited_once_with("STER_TEMP_DAY_2", sent)
        assert type(api.set_param.await_args.args[1]) is type(sent)
        assert number.native_value == float(sent)
        coordinator.store_edit_param_write.assert_called_once_with(
            "STER_TEMP_DAY_2", sent
        )
        coordinator.async_request_refresh.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_set_value_failure_raises(self, load_fixture):
        coordinator = _ecoster_coordinator(load_fixture)
        api = _make_api()
        api.set_param = AsyncMock(return_value=False)
        number = _ecoster_numbers(coordinator, api)["STER_TEMP_DAY_1"]

        with pytest.raises(HomeAssistantError):
            await number.async_set_native_value(21.5)

        coordinator.store_edit_param_write.assert_not_called()
