"""Common utility functions for the ecoNET-300 integration.

This module contains helper functions for:
- Name conversion (camelCase to snake_case)
- Translation key generation
- Parameter type detection (number, switch, select, sensor)
- Parameter validation and locking

For detailed documentation on the validation layer and entity type detection,
see: docs/DYNAMIC_ENTITY_VALIDATION.md
"""

from __future__ import annotations

from collections.abc import Generator
import datetime
import logging
import re
from typing import Any

from .const import (
    COMPONENT_BOILER,
    COMPONENT_BUFFER,
    COMPONENT_HUW,
    COMPONENT_LAMBDA,
    COMPONENT_MIXER_1,
    COMPONENT_MIXER_2,
    COMPONENT_MIXER_3,
    COMPONENT_MIXER_4,
    COMPONENT_MIXER_5,
    COMPONENT_MIXER_6,
    COMPONENT_SOLAR,
    DEFAULT_COMPONENT_STATUS,
    INFORMATION_PARAMS_ALTERNATE_IDS,
    INFORMATION_PARAMS_EXPECTED_UNIT,
    INFORMATION_PARAMS_SENSOR_MAP,
    NUMBER_OF_AVAILABLE_MIXERS,
    SCHEDULE_TYPE_REVERSE_MAP,
    STATIC_REGPARAMS_DATA_IDS,
)

_LOGGER = logging.getLogger(__name__)

# Matches ``ecoSOL``, ``ecoSOL 301``, ``ecoSOL400``, etc. (sysParams controllerID)
_ECOSOL_CONTROLLER_ID_RE = re.compile(r"ecoSOL(?:\s*\d+)?\Z")


def is_ecosol_controller(controller_id: str | None) -> bool:
    """Return True when controllerID is any ecoSOL solar-controller model.

    Covers the base name and numbered variants (``ecoSOL [n]``), with or without
    a space before the digits, as returned by different modules.
    """
    if not controller_id or not isinstance(controller_id, str):
        return False
    return bool(_ECOSOL_CONTROLLER_ID_RE.fullmatch(controller_id.strip()))


def is_ecomax360i_controller(controller_id: str | None) -> bool:
    """Return True when sysParams controllerID is ecoMAX360i (schema-based regParams ``curr``)."""
    if not controller_id or not isinstance(controller_id, str):
        return False
    return controller_id.strip() == "ecoMAX360i"


def is_ecomax_em_controller(sys_params: dict[str, Any] | None) -> bool:
    """Return True for ecoMAX-family controllers using the ``em`` protocol.

    These controllers (ecoMAXX800R3, ecoMAX850P-R, ecoMAX860P3-O, ...) expose
    their writable setpoints through ``editParams`` and ``newParam`` instead of
    the static ``paramsEdits`` / RM endpoints. ecoMAX360i is excluded: it uses
    the ``gm3_pomp`` protocol and has its own handling.
    """
    if not sys_params:
        return False
    if str(sys_params.get("protocolType") or "").lower() != "em":
        return False
    controller_id = sys_params.get("controllerID")
    if not isinstance(controller_id, str):
        return False
    return controller_id.strip().lower().startswith("ecomax")


def camel_to_snake(key: str) -> str:
    """Convert camel case return from API to snake case to match translations keys structure."""
    # Handle special cases first
    special_mappings = {
        "ecoSter": "ecoster",
        "ecoSOL": "ecosol",
        "ecoMAX": "ecomax",
        "ecoNET": "econet",
    }

    # Apply special mappings
    for camel_case, snake_case in special_mappings.items():
        if camel_case in key:
            key = key.replace(camel_case, snake_case)

    # Now apply the standard camel to snake conversion
    key = re.sub("(.)([A-Z][a-z]+)", r"\1_\2", key)
    return re.sub("([a-z0-9])([A-Z])", r"\1_\2", key).lower()


def generate_translation_key(name: str) -> str:
    """Convert parameter name to Home Assistant translation key."""
    # Replace common characters
    key = name.replace(" ", "_")
    key = key.replace("%", "percent")
    key = key.replace(".", "")
    key = key.replace("-", "_")
    key = key.replace("(", "")
    key = key.replace(")", "")
    key = key.replace(":", "")
    key = key.replace("'", "")
    key = key.replace('"', "")

    # Convert to lowercase
    key = key.lower()

    # Handle specific patterns: mixer 3 room therm -> mixer3_room_therm
    # Pattern: word + space + number + space + word -> word + number + underscore + word
    key = re.sub(r"(\w+)_(\d+)_(\w+)", r"\1\2_\3", key)

    # Handle other similar patterns: word + number + space + word -> word + number + underscore + word
    return re.sub(r"(\w+)(\d+)_(\w+)", r"\1\2_\3", key)


def extract_device_group_from_name(
    name: str | None, for_information: bool = False
) -> tuple[int | None, str | None]:
    """Extract device group from parameter name using heuristics.

    Analyzes parameter names to determine the most appropriate device grouping
    based on keywords like "mixer 1", "lambda", "boiler", "HUW", etc.

    This helps correctly group parameters that may be miscategorized in the
    ecoNET rmStructure data (e.g., mixer parameters under "Chimney sweep mode").

    Args:
        name: Parameter name (e.g., "Heating curve. mixer 2", "Lambda sensor")
        for_information: If True, returns Information-type categories for sensors
                        If False, returns Settings-type categories for numbers

    Returns:
        Tuple of (category_index, category_name) for the matched device group,
        or (None, None) if no specific device pattern is found.

    Category indices (from rmCatsNames):
        - Settings: 2=Boiler, 3=HUW, 5-8=Mixer 1-4, 32=Buffer, 43=Lambda
        - Information: 16-19=Information mixer 1-4

    """
    if not name:
        return None, None

    name_lower = name.lower()

    # Check for mixer patterns (highest priority for mixer-specific params)
    # Matches: "mixer 1", "mixer1", "Mixer 2", etc.
    mixer_match = re.search(r"mixer\s*(\d+)", name_lower)
    if mixer_match:
        mixer_num = int(mixer_match.group(1))
        if 1 <= mixer_num <= NUMBER_OF_AVAILABLE_MIXERS:
            if for_information:
                # Information mixer devices use formula: 15 + mixer_num
                return 15 + mixer_num, f"Information mixer {mixer_num}"
            # Mixer settings use formula: 4 + mixer_num
            return 4 + mixer_num, f"Mixer {mixer_num} settings"

    # Check for lambda sensor
    if "lambda" in name_lower:
        return 43, "Lambda sensor"

    # Check for HUW (Hot Utility Water / DHW)
    # Case-insensitive check for "huw" or "dhw"
    if "huw" in name_lower or "dhw" in name_lower:
        return 3, "HUW settings"

    # Check for buffer
    if "buffer" in name_lower:
        return 32, "Buffer settings"

    # Check for boiler/burner/feed/feeder/fan/blow-in/air/fuel/oxygen (all part of boiler system)
    if any(
        keyword in name_lower
        for keyword in [
            "boiler",
            "burner",
            "feed",
            "feeder",
            "fan",
            "blow",
            "air",
            "fuel",
            "oxygen",
        ]
    ):
        return 2, "Boiler settings"

    # Check for alarm-related parameters (system-wide)
    if "alarm" in name_lower:
        return 1, "Information"

    return None, None


def is_binary_enum(enum_values: list[str] | None) -> bool:
    """Check if enum represents a binary ON/OFF type switch.

    Binary enums have exactly 2 values representing ON/OFF states.
    Note: Only checks the first 2 values since enum.values may have
    incorrect mappings from the API.

    Args:
        enum_values: List of enum option strings (e.g., ["OFF", "ON"])

    Returns:
        True if first 2 enum values represent binary state patterns

    """
    if not enum_values or len(enum_values) < 2:
        return False

    # Take only first 2 values (min/max determines actual option count)
    check_values = enum_values[:2]
    values_lower = [v.lower() for v in check_values]

    # Common binary patterns
    binary_patterns = [
        {"off", "on"},
        {"no", "yes"},
        {"disable", "enable"},
        {"disabled", "enabled"},
        {"inactive", "active"},
        {"false", "true"},
        {"0", "1"},
    ]

    return set(values_lower) in binary_patterns


def get_on_off_values(
    enum_values: list[str], enum_first: int = 0
) -> tuple[int, int] | None:
    """Get the API values for OFF and ON states from enum.

    Analyzes enum values to determine which index represents OFF and ON,
    then returns the corresponding API values (enum_first + index).

    Args:
        enum_values: List of enum option strings (e.g., ["OFF", "ON"])
        enum_first: First value offset from enum data (default 0)

    Returns:
        Tuple of (off_value, on_value) for API calls, or None if not binary

    """
    if not enum_values:
        return None

    # Take only first 2 values (min/max determines actual option count)
    check_values = enum_values[:2] if len(enum_values) >= 2 else enum_values

    if len(check_values) != 2:
        return None

    values_lower = [v.lower() for v in check_values]

    # Patterns where first value is OFF
    off_first_patterns = ["off", "no", "disable", "disabled", "inactive", "false", "0"]

    # Patterns where first value is ON
    on_first_patterns = ["on", "yes", "enable", "enabled", "active", "true", "1"]

    # Determine which index is OFF and which is ON
    if values_lower[0] in off_first_patterns:
        # First value is OFF (index 0), second is ON (index 1)
        return enum_first, enum_first + 1

    if values_lower[0] in on_first_patterns:
        # First value is ON (index 0), second is OFF (index 1)
        return enum_first + 1, enum_first

    # Default: assume first is OFF, second is ON
    return enum_first, enum_first + 1


def _get_num_options(param: dict) -> int | None:
    """Calculate number of options from min/max values.

    Args:
        param: Parameter dictionary from mergedData

    Returns:
        Number of options if calculable, None otherwise

    """
    minv = param.get("minv")
    maxv = param.get("maxv")

    if minv is None or maxv is None:
        return None

    try:
        return int(maxv) - int(minv) + 1
    except (ValueError, TypeError):
        return None


def should_be_select_entity(param: dict) -> bool:
    """Check if parameter should be a Select entity.

    Select entities are for editable parameters with enum having 3+ values.
    Uses min/max range to determine option count, as enum.values may have
    incorrect mappings.

    Args:
        param: Parameter dictionary from mergedData

    Returns:
        True if parameter should be a Select entity

    """
    if not param.get("edit", False):
        return False

    # Locked parameters should not be editable selects
    if is_parameter_locked(param):
        return False

    enum_data = param.get("enum")
    if not enum_data:
        return False

    # Use min/max to determine actual number of options (more reliable)
    num_options = _get_num_options(param)
    if num_options is not None:
        return num_options >= 3

    # Fallback to enum.values length when min/max unavailable
    # Simply check if there are 3+ options - the binary pattern check is not
    # relevant for length-based detection since is_binary_enum only examines
    # the first 2 values and would incorrectly filter enums like ["off", "on", "auto"]
    enum_values = enum_data.get("values", [])
    return len(enum_values) >= 3


def should_be_switch_entity(param: dict) -> bool:
    """Check if parameter should be a Switch entity.

    Switch entities are for editable parameters with binary enum (2 values).
    Uses min/max range to determine option count, as enum.values may have
    incorrect mappings.

    Args:
        param: Parameter dictionary from mergedData

    Returns:
        True if parameter should be a Switch entity

    """
    if not param.get("edit", False):
        return False

    # Locked parameters should not be editable switches
    if is_parameter_locked(param):
        return False

    enum_data = param.get("enum")
    if not enum_data:
        return False

    enum_values = enum_data.get("values", [])

    # Use min/max to determine actual number of options (more reliable)
    num_options = _get_num_options(param)
    if num_options is not None:
        # Must have exactly 2 options
        if num_options != 2:
            return False
    # Fallback: require exactly 2 enum values when min/max unavailable or invalid
    # This prevents 3+ option enums (e.g., ["off", "on", "auto"]) from being
    # misclassified as switches just because their first 2 values match a binary pattern
    elif len(enum_values) != 2:
        return False

    # Check if enum values represent binary pattern
    return is_binary_enum(enum_values)


def round_to_step(value: float, step: float) -> int | float:
    """Round a value to the nearest step, ready to send to the controller.

    Whole numbers become ``int`` because some firmwares ignore ``"21.0"``.
    Rounding to the step's decimals keeps 21.5 from being sent as
    21.500000000000004.
    """
    step_decimals = len(f"{step:f}".rstrip("0").partition(".")[2])
    rounded = round(round(value / step) * step, step_decimals)
    if rounded.is_integer():
        return int(rounded)
    return rounded


def mixer_exists(coordinator_data: dict | None, mixer_num: int) -> bool:
    """Check if a mixer exists by verifying regParams data.

    Mixers that don't exist in the boiler will have None values for their
    temperature sensors. This function checks if the mixer temperature
    data is available.

    Args:
        coordinator_data: Coordinator data dict containing regParams
        mixer_num: Mixer number (1-6)

    Returns:
        True if mixer has valid temperature data, False otherwise

    """
    if not coordinator_data:
        return False

    reg_params = coordinator_data.get("regParams", {})
    if not reg_params:
        return False

    mixer_temp_key = f"mixerTemp{mixer_num}"
    return reg_params.get(mixer_temp_key) is not None


def is_ecoster_connected(sys_params: dict | None) -> bool:
    """Check if ecoSTER panel is connected by verifying moduleEcoSTERSoftVer.

    If moduleEcoSTERSoftVer is None, no ecoSTER panel is connected
    and ecoSTER-related entities should not be created.

    Args:
        sys_params: sysParams endpoint data

    Returns:
        True if ecoSTER is connected, False otherwise

    """
    if not sys_params:
        return False

    return sys_params.get("moduleEcoSTERSoftVer") is not None


def ecoster_exists(coordinator_data: dict | None) -> bool:
    """Check if ecoSTER panel is connected using coordinator data.

    Args:
        coordinator_data: Coordinator data dict containing sysParams

    Returns:
        True if ecoSTER is connected, False otherwise

    """
    if not coordinator_data:
        return False

    return is_ecoster_connected(coordinator_data.get("sysParams"))


def ecoster_panel_exists(coordinator_data: dict | None, ecoster_num: int) -> bool:
    """Check if an ecoSTER panel is connected to the given slot.

    regParams reports every slot the controller supports. An empty slot has a
    null room temperature (and mode 255), while its other values are leftovers.

    Args:
        coordinator_data: Coordinator data dict containing regParams
        ecoster_num: ecoSTER slot number (1-8)

    Returns:
        True if the slot reports a room temperature, False otherwise

    """
    if not coordinator_data:
        return False

    reg_params = coordinator_data.get("regParams") or {}
    return reg_params.get(f"ecoSterTemp{ecoster_num}") is not None


def is_ecoster_related(param: dict) -> bool:
    """Check if a parameter is related to ecoSTER panel.

    Checks if the parameter description mentions ecoSTER.

    Args:
        param: Parameter dictionary from mergedData

    Returns:
        True if parameter is ecoSTER-related, False otherwise

    """
    description = param.get("description", "")
    return "ecoster" in description.lower()


def validate_parameter_data(param: dict) -> tuple[bool, str]:
    """Validate parameter from mergedData before entity creation.

    Performs comprehensive validation of parameter data to ensure
    it has all required fields and valid values before creating entities.

    Args:
        param: Parameter dictionary from mergedData

    Returns:
        Tuple of (is_valid, error_message). If valid, error_message is empty.

    """
    # Check required fields
    if not param.get("key"):
        return False, "Missing parameter key"

    if not param.get("name"):
        return False, "Missing parameter name"

    # Validate numeric range if editable number (has unit_name, no enum)
    is_editable = param.get("edit", False)
    has_unit = bool(param.get("unit_name"))
    has_enum = "enum" in param and param.get("enum") is not None

    if is_editable and has_unit and not has_enum:
        minv = param.get("minv")
        maxv = param.get("maxv")

        if minv is None or maxv is None:
            return False, "Missing min/max for editable number parameter"

        try:
            min_float = float(minv)
            max_float = float(maxv)
            if min_float >= max_float:
                return False, f"Invalid min/max range: {minv} >= {maxv}"
        except (ValueError, TypeError):
            return False, f"Non-numeric min/max values: {minv}, {maxv}"

    # Validate enum if present
    enum_data = param.get("enum")
    if enum_data is not None:
        if not isinstance(enum_data, dict):
            return False, "Invalid enum structure (not a dict)"

        enum_values = enum_data.get("values")
        if enum_values is not None and not isinstance(enum_values, list):
            return False, "Invalid enum values (not a list)"

        if enum_values is not None and len(enum_values) == 0:
            return False, "Empty enum values list"

    return True, ""


def find_merged_param_by_key(merged_data: dict | None, key: str) -> dict | None:
    """Find a mergedData parameter dict by its ``key`` field.

    mergedData parameters are indexed by their numeric id, but each entry also
    carries a stable ``key`` (e.g. ``preset_mixer1_temperature``). Static,
    regParams-based entities that lack a ``param_id`` use this helper to resolve
    their mergedData counterpart so shared metadata (lock flags, lock reason,
    description) can be reused.

    Args:
        merged_data: The ``mergedData`` payload from the coordinator.
        key: The parameter ``key`` to match.

    Returns:
        The matching parameter dict, or None if not found.

    """
    if not merged_data:
        return None
    parameters = merged_data.get("parameters") or {}
    for param in parameters.values():
        if isinstance(param, dict) and param.get("key") == key:
            return param
    return None


# Tokens used to recognise the heater-mode (summer/winter) parameter and its
# enum options across controllers that report native-language values.
_HEATER_MODE_WINTER_TOKENS = {"winter", "zima"}
_HEATER_MODE_SUMMER_TOKENS = {"summer", "lato"}
_HEATER_MODE_AUTO_TOKENS = {"auto"}


def find_heater_mode_param(merged_data: dict | None) -> dict | None:
    """Find the heater-mode (summer/winter) parameter in mergedData.

    The heater-mode write ID differs between controllers (e.g. ``55`` on
    ecoMAX810P-L but ``58`` on ecoMAX860D3-HB), so the static
    ``select.heater_mode`` entity resolves it from mergedData instead of a
    hardcoded constant. Detection order:

    1. Parameter whose ``key`` is ``summer_mode``.
    2. Else first editable ``unit == 31`` parameter whose enum values contain
       both a winter token (winter/zima) and a summer token (summer/lato).
    3. Else first parameter whose ``name`` mentions ``lato`` or ``summer mode``.
    4. Else None (legacy RM-less modules use the hardcoded fallback).

    Args:
        merged_data: The ``mergedData`` payload from the coordinator.

    Returns:
        The matching parameter dict, or None when not found.

    """
    if not merged_data:
        return None

    by_key = find_merged_param_by_key(merged_data, "summer_mode")
    if by_key is not None:
        return by_key

    parameters = merged_data.get("parameters") or {}

    for param in parameters.values():
        if not isinstance(param, dict) or not param.get("edit", False):
            continue
        if param.get("unit") != 31:
            continue
        values = [
            str(v).lower() for v in (param.get("enum") or {}).get("values", []) if v
        ]
        has_winter = any(v in _HEATER_MODE_WINTER_TOKENS for v in values)
        has_summer = any(v in _HEATER_MODE_SUMMER_TOKENS for v in values)
        if has_winter and has_summer:
            return param

    for param in parameters.values():
        if not isinstance(param, dict):
            continue
        name = str(param.get("name", "")).lower()
        if "lato" in name or "summer mode" in name:
            return param

    return None


def _heater_mode_value_range(param: dict) -> tuple[int, int]:
    """Return the inclusive (lo, hi) value range for a heater-mode parameter.

    Uses ``minv``/``maxv`` when available, otherwise spans the full enum array.
    Shared by option/value conversion so they all honor the same constraint.
    """
    enum_data = param.get("enum") or {}
    values = enum_data.get("values") or []
    first = enum_data.get("first", 0)

    minv = param.get("minv")
    maxv = param.get("maxv")
    if isinstance(minv, (int, float)) and isinstance(maxv, (int, float)):
        return int(minv), int(maxv)
    return first, first + len(values) - 1


def get_heater_mode_options(param: dict) -> list[str]:
    """Return the heater-mode options limited by the parameter's value range.

    The enum array can repeat values (e.g. ``[Zima, Lato, Auto, Zima, Lato]``)
    and may expose more entries than the controller actually allows, so the
    options are derived from the ``minv..maxv`` range and de-duplicated while
    preserving order. On ecoMAX860D3-HB (``maxv == 1``) this trims ``Auto``.

    Args:
        param: The heater-mode parameter dict from mergedData.

    Returns:
        Ordered list of unique native-language option strings.

    """
    enum_data = param.get("enum") or {}
    values = enum_data.get("values") or []
    first = enum_data.get("first", 0)
    lo, hi = _heater_mode_value_range(param)

    options: list[str] = []
    for value in range(lo, hi + 1):
        idx = value - first
        if 0 <= idx < len(values):
            option = values[idx]
            if option and option not in options:
                options.append(option)
    return options


def heater_mode_value_to_option(param: dict, value: int) -> str | None:
    """Map a numeric heater-mode value to its native-language option string."""
    enum_data = param.get("enum") or {}
    values = enum_data.get("values") or []
    first = enum_data.get("first", 0)
    idx = int(value) - first
    return values[idx] if 0 <= idx < len(values) else None


def heater_mode_option_to_value(param: dict, option: str) -> int | None:
    """Map a native-language option back to its value within the minv..maxv range.

    The enum array can repeat values, so the search is limited to the valid
    ``minv..maxv`` range (matching ``get_heater_mode_options``) to avoid
    returning an earlier out-of-range index for a duplicated option.
    """
    enum_data = param.get("enum") or {}
    values = enum_data.get("values") or []
    first = enum_data.get("first", 0)
    lo, hi = _heater_mode_value_range(param)

    for value in range(lo, hi + 1):
        idx = value - first
        if 0 <= idx < len(values) and values[idx] == option:
            return value
    return None


def heater_mode_icon(option: str | None) -> str:
    """Return an mdi icon for a heater-mode option, language-independent."""
    if not option:
        return "mdi:thermostat"
    token = option.lower()
    if token in _HEATER_MODE_WINTER_TOKENS:
        return "mdi:snowflake"
    if token in _HEATER_MODE_SUMMER_TOKENS:
        return "mdi:weather-sunny"
    if token in _HEATER_MODE_AUTO_TOKENS:
        return "mdi:thermostat-auto"
    return "mdi:thermostat"


def is_parameter_locked(param: dict) -> bool:
    """Check if parameter is locked using existing mergedData field.

    The lock status is determined by the rmStructure endpoint and
    added to parameters during the merge process in api.py.

    Args:
        param: Parameter dictionary from mergedData

    Returns:
        True if parameter is locked and cannot be modified

    """
    return param.get("locked", False)


def get_lock_reason(param: dict) -> str | None:
    """Get human-readable lock reason from mergedData.

    Lock reasons come from the rmLocksNames endpoint and provide
    user-friendly explanations for why a parameter is locked.

    Examples of lock reasons:
        - "Requires turn off the controller."
        - "Weather control enabled."
        - "HUW mode off."
        - "Function unavailable."
        - "Lambda sensor calibration in progress"

    Args:
        param: Parameter dictionary from mergedData

    Returns:
        Lock reason string if available, None otherwise

    """
    return param.get("lock_reason")


def detect_connected_components(reg_params: dict | None) -> dict[str, bool]:
    """Detect which physical components are connected based on regParams data.

    Checks temperature sensors and status values to determine if each
    component is physically connected to the boiler system.

    Args:
        reg_params: regParams data from coordinator containing sensor readings

    Returns:
        Dictionary mapping component names to connection status

    """
    if not reg_params:
        return DEFAULT_COMPONENT_STATUS.copy()

    def is_connected(key: str) -> bool:
        """Check if a sensor value indicates component is connected."""
        val = reg_params.get(key)
        return (
            val is not None
            and val != -1
            and (not isinstance(val, (int, float)) or val > 0)
        )

    return {
        COMPONENT_BOILER: True,  # Boiler is always present
        COMPONENT_HUW: is_connected("tempCWU"),
        COMPONENT_MIXER_1: is_connected("mixerTemp1"),
        COMPONENT_MIXER_2: is_connected("mixerTemp2"),
        COMPONENT_MIXER_3: is_connected("mixerTemp3"),
        COMPONENT_MIXER_4: is_connected("mixerTemp4"),
        COMPONENT_MIXER_5: is_connected("mixerTemp5"),
        COMPONENT_MIXER_6: is_connected("mixerTemp6"),
        COMPONENT_LAMBDA: reg_params.get("lambdaStatus") is not None,
        COMPONENT_BUFFER: is_connected("tempUpperBuffer")
        or is_connected("tempLowerBuffer"),
        COMPONENT_SOLAR: is_connected("tempSolarCollector"),
    }


def get_entity_component(
    name: str | None,
    key: str | None,
    description: str | None = None,
    sequence_num: int | None = None,
) -> str:
    """Determine which component an entity belongs to based on name/key/description.

    Analyzes parameter name, key, and description to assign it to the appropriate
    physical component device.

    Args:
        name: Parameter name (e.g., "HUW preset temperature")
        key: Parameter key (e.g., "huw_preset_temperature")
        description: Parameter description for additional context
        sequence_num: Sequence number for duplicate parameters (1-4 for mixers)

    Returns:
        Component identifier: "boiler", "huw", "mixer_1" through "mixer_6",
        "lambda", "buffer", or "solar"

    """
    if not name and not key:
        return COMPONENT_BOILER

    # Combine name, key, and description for pattern matching
    text = f"{name or ''} {key or ''} {description or ''}".lower()

    # Check for specific mixer (numbered patterns have highest priority)
    mixer_components = [
        COMPONENT_MIXER_1,
        COMPONENT_MIXER_2,
        COMPONENT_MIXER_3,
        COMPONENT_MIXER_4,
        COMPONENT_MIXER_5,
        COMPONENT_MIXER_6,
    ]
    for i in range(1, NUMBER_OF_AVAILABLE_MIXERS + 1):
        if f"mixer{i}" in text or f"mixer {i}" in text or f"mixer_{i}" in text:
            return mixer_components[i - 1]

    # Check for HUW/CWU (hot utility water / hot tap water)
    if "huw" in text or "cwu" in text:
        return COMPONENT_HUW

    # Check for Lambda sensor
    if "lambda" in text:
        return COMPONENT_LAMBDA

    # Check for Buffer
    if "buffer" in text:
        return COMPONENT_BUFFER

    # Check for Solar
    if "solar" in text:
        return COMPONENT_SOLAR

    # If description mentions "mixer" generically and we have a sequence number,
    # use the sequence number to assign to the correct mixer
    if sequence_num and 1 <= sequence_num <= 4:
        if "mixer" in text:
            return mixer_components[sequence_num - 1]

    # Default to boiler
    return COMPONENT_BOILER


def get_validated_entity_component(
    name: str | None,
    key: str | None,
    description: str | None = None,
    sequence_num: int | None = None,
    coordinator_data: dict | None = None,
) -> str:
    """Determine and validate component assignment for an entity.

    Determines which component an entity belongs to, and validates
    that the component actually exists (e.g., mixer is connected).
    Falls back to COMPONENT_BOILER if the target component doesn't exist.

    This is the primary function to use for device assignment - it combines
    pattern detection from get_entity_component() with hardware validation.

    Args:
        name: Parameter name (e.g., "HUW preset temperature")
        key: Parameter key (e.g., "huw_preset_temperature")
        description: Parameter description for additional context
        sequence_num: Sequence number for duplicate parameters (1-4 for mixers)
        coordinator_data: Coordinator data for validation (regParams, etc.)

    Returns:
        Component identifier: COMPONENT_BOILER, COMPONENT_HUW, COMPONENT_MIXER_1 through
        COMPONENT_MIXER_4, COMPONENT_LAMBDA, COMPONENT_BUFFER, or COMPONENT_SOLAR

    """
    # First, determine the ideal component based on patterns
    component = get_entity_component(name, key, description, sequence_num)

    # Validate mixer exists before assigning
    if component.startswith("mixer_") and coordinator_data:
        mixer_num = int(component.split("_")[1])
        if not mixer_exists(coordinator_data, mixer_num):
            _LOGGER.debug(
                "Mixer %d doesn't exist, entity '%s' assigned to boiler instead",
                mixer_num,
                name or key,
            )
            return COMPONENT_BOILER

    # Add validation for other components (lambda, buffer, solar, huw)
    # when hardware detection is available

    return component


def _detect_param_context(description: str | None) -> str | None:
    """Detect parameter context from description.

    Args:
        description: Parameter description text

    Returns:
        Context type: "mixer", "huw", "circuit", "buffer", or None

    """
    if not description:
        return None

    desc_lower = description.lower()

    if "mixer" in desc_lower:
        return "mixer"
    if any(kw in desc_lower for kw in ["hot water", "huw", "dhw", "tap water"]):
        return "huw"
    if "thermostat" in desc_lower and "room" in desc_lower:
        return "circuit"
    if "buffer" in desc_lower:
        return "buffer"

    return None


def get_duplicate_display_name(
    param_name: str,
    sequence_num: int,
    description: str | None = None,
) -> str:
    """Generate display name for duplicate parameters with meaningful suffix.

    For parameters that appear multiple times (e.g., same name for Mixer 1-4),
    this function determines the appropriate suffix based on the description.

    Args:
        param_name: Original parameter name (e.g., "Off by thermostat")
        sequence_num: Sequence number (1, 2, 3, 4) for the duplicate
        description: Parameter description for component detection

    Returns:
        Display name with appropriate suffix:
        - "Off by thermostat (Mixer 1)" for mixer-related params
        - "Parameter Name (HUW)" for HUW-related params
        - "Parameter Name 1" as fallback for unknown params

    """
    context = _detect_param_context(description)

    if context == "mixer":
        return f"{param_name} (Mixer {sequence_num})"
    if context == "huw":
        return f"{param_name} (HUW {sequence_num})" if sequence_num > 1 else param_name
    if context == "circuit":
        return f"{param_name} (Circuit {sequence_num})"
    if context == "buffer":
        return (
            f"{param_name} (Buffer {sequence_num})" if sequence_num > 1 else param_name
        )

    # Fallback: use simple numbering
    return f"{param_name} {sequence_num}"


def get_duplicate_entity_key(
    base_key: str,
    sequence_num: int,
    description: str | None = None,
) -> str:
    """Generate entity key for duplicate parameters with meaningful suffix.

    Args:
        base_key: Base entity key (e.g., "off_by_thermostat")
        sequence_num: Sequence number (1, 2, 3, 4) for the duplicate
        description: Parameter description for component detection

    Returns:
        Entity key with appropriate suffix:
        - "off_by_thermostat_mixer_1" for mixer-related params
        - "param_name_1" as fallback

    """
    context = _detect_param_context(description)

    if context == "mixer":
        return f"{base_key}_mixer_{sequence_num}"
    if context == "huw":
        return f"{base_key}_huw_{sequence_num}" if sequence_num > 1 else base_key
    if context == "circuit":
        return f"{base_key}_circuit_{sequence_num}"
    if context == "buffer":
        return f"{base_key}_buffer_{sequence_num}" if sequence_num > 1 else base_key

    # Fallback: use simple numbering
    return f"{base_key}_{sequence_num}"


def is_regparams_data_id_mapped(param_id: str) -> bool:
    """Check if a regParamsData ID is already handled by a static entity.

    Args:
        param_id: The string ID from regParamsData

    Returns:
        True if the ID is in NUMBER_MAP, SELECT_KEY_POST_INDEX, or SELECT_KEY_GET_INDEX

    """
    return param_id in STATIC_REGPARAMS_DATA_IDS


# =============================================================================
# Schedule decoding helpers (ecoMAX "em" protocol bitmask schedules)
# =============================================================================


def decode_ecomax_schedule_day(day_bytes: list[int]) -> list[dict]:
    """Decode a 6-byte ecoMAX day schedule into 48 half-hour time slots.

    Each byte encodes 8 half-hour slots as bits (MSB-first).
    6 bytes x 8 bits = 48 slots = 24 hours.

    Args:
        day_bytes: List of 6 integers (0-255), one per 4-hour block.

    Returns:
        List of 48 dicts with "start", "end", and "active" keys.

    """
    slots: list[dict] = []
    for byte_idx, byte_val in enumerate(day_bytes):
        bits = format(byte_val, "08b")
        for bit_idx, bit in enumerate(bits):
            slot_number = byte_idx * 8 + bit_idx
            hour = slot_number // 2
            minute = (slot_number % 2) * 30
            end_minute = minute + 30
            end_hour = hour + end_minute // 60
            end_minute = end_minute % 60
            slots.append(
                {
                    "start": f"{hour:02d}:{minute:02d}",
                    "end": f"{end_hour:02d}:{end_minute:02d}",
                    "active": bit == "1",
                }
            )
    return slots


def decode_ecomax_schedule_metadata(metadata: list[int] | None) -> dict:
    """Extract metadata from the 8th element of an ecoMAX schedule array.

    The metadata array has 4 values:
        [on_off_mode, decrease_value, min_decrease, max_decrease]

    Args:
        metadata: List of 4 integers, or None.

    Returns:
        Dictionary with decoded metadata fields.

    """
    if not metadata or len(metadata) < 4:
        return {}
    return {
        "on_off_mode": metadata[0],
        "decrease_value": metadata[1],
        "min_decrease": metadata[2],
        "max_decrease": metadata[3],
    }


def merge_active_slot_ranges(
    slots: list[dict],
) -> list[tuple[datetime.time, datetime.time]]:
    """Merge consecutive active slots into (start, end) time-range tuples.

    Args:
        slots: List of slot dicts from decode_ecomax_schedule_day.

    Returns:
        List of (start_time, end_time) tuples for each active range.
        An end_time of 00:00 represents midnight (end of day).

    """
    if not slots:
        return []

    ranges: list[tuple[datetime.time, datetime.time]] = []
    range_start: str | None = None

    for slot in slots:
        if slot["active"] and range_start is None:
            range_start = slot["start"]
        elif not slot["active"] and range_start is not None:
            ranges.append((_parse_time(range_start), _parse_time(slot["start"])))
            range_start = None

    if range_start is not None:
        ranges.append((_parse_time(range_start), datetime.time(0, 0)))

    return ranges


def _parse_time(time_str: str) -> datetime.time:
    """Parse "HH:MM" string to datetime.time."""
    h, m = time_str.split(":")
    return datetime.time(int(h), int(m))


def summarize_schedule_slots(slots: list[dict]) -> str:
    """Generate a human-readable summary of active time ranges.

    Merges consecutive active slots into ranges like "06:00-12:00, 20:00-00:00".

    Args:
        slots: List of slot dicts from decode_ecomax_schedule_day.

    Returns:
        Comma-separated string of active time ranges, or "all_off" / "all_on".

    """
    if not slots:
        return "all_off"

    active_count = sum(1 for s in slots if s["active"])
    if active_count == 0:
        return "all_off"
    if active_count == len(slots):
        return "all_on"

    ranges = merge_active_slot_ranges(slots)
    return ", ".join(
        f"{r[0].strftime('%H:%M')}-{r[1].strftime('%H:%M')}" for r in ranges
    )


# =============================================================================
# Schedule iteration helpers
# =============================================================================


def schedule_component(friendly_name: str) -> str | None:
    """Map a schedule friendly name to its device-grouping component.

    Mixer and water-heater schedules are grouped with their respective
    devices; all other schedule types stay on the main controller device.
    """
    if friendly_name.startswith("mixer_"):
        return friendly_name
    if friendly_name in ("water_heater", "water_heater_2"):
        return COMPONENT_HUW
    return None


def get_ecomax_schedules(sys_params: dict[str, Any] | None) -> dict[str, list]:
    """Return the ecoMAX weekly schedules from sysParams, keyed by API key.

    ecoSOL (gm3) controllers report named schedules with 24 hourly values for
    working_days, saturday and sunday. Those are dicts, cannot be decoded as
    ecoMAX bitmasks and are left out.
    """
    raw_schedules = (sys_params or {}).get("schedules") or {}
    schedules = raw_schedules.get("ecomaxSchedules", raw_schedules) or {}
    return {
        str(api_key): schedule
        for api_key, schedule in schedules.items()
        if isinstance(schedule, list)
    }


def iter_device_schedules(
    coordinator_data: dict[str, Any] | None,
) -> Generator[tuple[str, str, str | None], None, None]:
    """Yield (friendly_name, api_key, component) for each valid device schedule.

    Iterates over ecomaxSchedules from sysParams, resolves friendly names,
    determines device component grouping, and skips disconnected mixers.

    Args:
        coordinator_data: Full coordinator data dict.

    Yields:
        Tuples of (friendly_name, api_key, component) for each valid schedule.

    """
    if not coordinator_data:
        return

    for key in get_ecomax_schedules(coordinator_data.get("sysParams")):
        friendly_name = SCHEDULE_TYPE_REVERSE_MAP.get(key, key)
        component = schedule_component(friendly_name)

        if component and component.startswith("mixer_"):
            mixer_num = int(component.split("_")[1])
            if not mixer_exists(coordinator_data, mixer_num):
                _LOGGER.debug(
                    "Skipping schedule for component %s - Mixer %d not connected",
                    component,
                    mixer_num,
                )
                continue

        yield friendly_name, key, component


# =============================================================================
# Alarm parsing helpers (sysParams.alarms + rmAlarmsNames)
# =============================================================================


def parse_alarm_entry(
    alarm: dict[str, Any],
    alarm_names: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Parse a single alarm entry from sysParams.alarms.

    Resolves the numeric alarm code to a human-readable description using
    the rmAlarmsNames mapping. Handles both int and string code types.

    Args:
        alarm: Raw alarm dict with code, fromDate, toDate, service keys.
        alarm_names: Optional code-to-description mapping from rmAlarmsNames.

    Returns:
        Enriched alarm dict with description, is_active, and original fields.

    """
    code = alarm.get("code")
    code_str = str(code) if code is not None else "unknown"

    description = f"Alarm {code_str}"
    if alarm_names and code_str in alarm_names:
        description = alarm_names[code_str].replace("\\n", " ").strip()

    to_date = alarm.get("toDate")

    return {
        "alarm_code": code,
        "description": description,
        "from_date": alarm.get("fromDate"),
        "to_date": to_date,
        "is_active": to_date is None,
        "service": alarm.get("service", False),
    }


def get_latest_alarm(
    alarms: list[dict[str, Any]],
    alarm_names: dict[str, str] | None = None,
) -> dict[str, Any] | None:
    """Get the most recent alarm entry, parsed with description.

    The alarms array from sysParams is ordered most-recent-first.

    Args:
        alarms: List of alarm dicts from sysParams.alarms.
        alarm_names: Optional code-to-description mapping from rmAlarmsNames.

    Returns:
        Parsed alarm dict for the most recent entry, or None if empty.

    """
    if not alarms:
        return None
    return parse_alarm_entry(alarms[0], alarm_names)


def get_active_alarm(
    alarms: list[dict[str, Any]],
    alarm_names: dict[str, str] | None = None,
) -> dict[str, Any] | None:
    """Get the currently active alarm (toDate is None), if any.

    When toDate is null/None the alarm is still ongoing. Code 255 means
    "Alarm continues!" in the rmAlarmsNames mapping.

    Args:
        alarms: List of alarm dicts from sysParams.alarms.
        alarm_names: Optional code-to-description mapping from rmAlarmsNames.

    Returns:
        Parsed alarm dict for the active alarm, or None if no alarm is active.

    """
    for alarm in alarms:
        if alarm.get("toDate") is None:
            return parse_alarm_entry(alarm, alarm_names)
    return None


def has_active_alarm(alarms: list[dict[str, Any]]) -> bool:
    """Check if any alarm in the list is currently active.

    Args:
        alarms: List of alarm dicts from sysParams.alarms.

    Returns:
        True if any alarm has toDate == None (still active).

    """
    return any(alarm.get("toDate") is None for alarm in alarms)


def resolve_information_param_id(
    key: str, information_params: dict[str, Any] | None
) -> str | None:
    """Return the informationParams ID holding sensor ``key`` on this controller.

    The numbering differs between ecoMAX360i heat pump units, so each candidate slot is
    checked for the expected unit index before use. Enumerated values (third field 1,
    such as "off") are skipped. The value itself is not checked, so a slot that briefly
    reports "---" still resolves and its sensor is created.
    """
    if not information_params:
        return None
    candidates: list[str] = []
    if key in INFORMATION_PARAMS_SENSOR_MAP:
        candidates.append(INFORMATION_PARAMS_SENSOR_MAP[key])
    candidates.extend(INFORMATION_PARAMS_ALTERNATE_IDS.get(key, ()))
    expected_unit = INFORMATION_PARAMS_EXPECTED_UNIT.get(key)
    for param_id in candidates:
        entry = information_params.get(param_id)
        if not (isinstance(entry, list) and len(entry) > 1):
            continue
        values = entry[1]
        if not (isinstance(values, list) and values and isinstance(values[0], list)):
            continue
        if expected_unit is None:
            return param_id
        first = values[0]
        if len(first) < 2 or first[1] != expected_unit:
            continue
        if len(first) > 2 and first[2] == 1:
            continue
        return param_id
    return None


def _tile_value_and_unit(tile: Any) -> tuple[Any, int | None]:
    """Return the value and unit index of a tile, shaped [[[value, unit, type]], ...]."""
    try:
        value, unit = tile[0][0][:2]
    except (IndexError, KeyError, TypeError, ValueError):
        return None, None
    return value, unit


def get_tile_electrical_power(tiles_params: Any) -> Any:
    """Return the electrical power from the regParams tiles, or None if not found.

    H3.0.0 heat pump units have no electrical power in informationParams, only in
    ``tilesParams`` (#286). Tiles have no parameter IDs and their positions differ
    between controllers, but the electrical power is the kW tile right after the
    energy counter tile. Without exactly one energy counter the match would be a
    guess, so nothing is returned.
    """
    if not isinstance(tiles_params, list):
        return None
    energy_unit = INFORMATION_PARAMS_EXPECTED_UNIT["PeriodicEnergyConsumption"]
    power_unit = INFORMATION_PARAMS_EXPECTED_UNIT["ElectricalPower"]

    tiles = [_tile_value_and_unit(tile) for tile in tiles_params]
    energy_positions = [
        position for position, (_, unit) in enumerate(tiles) if unit == energy_unit
    ]
    if len(energy_positions) != 1:
        return None
    power_position = energy_positions[0] + 1
    if power_position >= len(tiles):
        return None
    value, unit = tiles[power_position]
    return value if unit == power_unit else None
