"""Sensor for Econet300."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from importlib import resources
import json
import logging
import re
from typing import Any, Final, Self

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorExtraStoredData,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    STATE_UNAVAILABLE,
    EntityCategory,
    UnitOfMass,
    UnitOfTime,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    EventStateReportedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_state_report_event,
)

from .api import Econet300Api
from .common import EconetDataCoordinator
from .common_functions import (
    camel_to_snake,
    ecoster_exists,
    ecoster_panel_exists,
    get_latest_alarm,
    get_tile_electrical_power,
    is_ecomax360i_controller,
    is_ecosol_controller,
    mixer_exists,
    parse_alarm_entry,
    resolve_information_param_id,
)
from .const import (
    AIR_VALVE_CONTROLLER_ID,
    AIR_VALVE_SENSOR_MAP,
    API_REG_PARAMS_URI,
    BINARY_SENSOR_MAP_KEY,
    CDP_ID_TO_REGPARAMS,
    COMPONENT_LAMBDA,
    CONF_CUSTOM_ENTITIES,
    DEFAULT_SENSOR_STATE_CLASS,
    DEVICE_CLASS_FUEL_METER,
    DEVICE_INFO_CONTROLLER_NAME,
    DOMAIN,
    ECOMAX360I_SENSORS,
    ECOSOL_SENSORS,
    ECOSTER_SENSOR_KEY_PREFIXES,
    EDIT_PARAMS_DATA_SENSOR_MAP,
    ENTITY_CATEGORY,
    ENTITY_PRECISION,
    ENTITY_SENSOR_DEVICE_CLASS_MAP,
    ENTITY_UNIT_MAP,
    ENTITY_VALUE_PROCESSOR,
    FUEL_MAX_SUB_INTERVAL_SECONDS,
    INFORMATION_PARAMS_SENSOR_MAP,
    MIXER_PUMP_BINARY_SENSOR_KEYS,
    NUMBER_OF_AVAILABLE_ECOSTERS,
    NUMBER_OF_AVAILABLE_MIXERS,
    SENSITIVE_PARAM_KEYS,
    SENSOR_ENUM_OPTIONS,
    SENSOR_FUEL_STREAM,
    SENSOR_MAP_KEY,
    SENSOR_MIXER_KEY,
    SERVICE_API,
    SERVICE_COORDINATOR,
    SERVICE_FUEL_SENSOR,
    STATE_CLASS_MAP,
    UNIT_NAME_TO_HA_UNIT,
)
from .entity import (
    EconetEntity,
    EcoSterEntity,
    LambdaEntity,
    MixerEntity,
    _create_base_device_info,
    get_device_info_for_component,
)

_LOGGER = logging.getLogger(__name__)


def _load_translated_entity_keys(entity_domain: str) -> set[str]:
    """Load translation keys declared in strings.json for a given entity domain."""
    try:
        with (
            resources.files(__package__)
            .joinpath("strings.json")
            .open("r", encoding="utf-8") as f
        ):
            payload = json.load(f) or {}
        entities = (payload.get("entity") or {}).get(entity_domain) or {}
        return set(entities.keys())
    except Exception:  # noqa: BLE001 — diagnostics helper must never break setup  # pragma: no cover
        return set()


_TRANSLATED_SENSOR_TRANSLATION_KEYS: set[str] = _load_translated_entity_keys("sensor")


# Suffixes used by the ecoNET protocol for the real-time "running now" state of a
# component whose base key means "connected/present" (e.g. pumpCO/pumpCOWorks,
# blowFan1/blowFan1Active).
_RUNNING_STATE_SUFFIXES = ("Works", "Active")


def _param_value(
    key: str,
    data_reg_params: dict[str, Any],
    data_sys_params: dict[str, Any],
) -> Any:
    """Return a parameter value, preferring regParams over sysParams."""
    if key in data_reg_params:
        return data_reg_params[key]
    return data_sys_params.get(key)


def _binary_sensor_owned_keys() -> set[str]:
    """Return keys owned by the binary sensor platform."""
    return set().union(*BINARY_SENSOR_MAP_KEY.values()) | MIXER_PUMP_BINARY_SENSOR_KEYS


def _running_state_base_keys() -> dict[str, str]:
    """Map each base key to its ``*Works``/``*Active`` binary counterpart."""
    counterparts: dict[str, str] = {}
    for key in _binary_sensor_owned_keys():
        for suffix in _RUNNING_STATE_SUFFIXES:
            if key.endswith(suffix):
                counterparts[key.removesuffix(suffix)] = key
                break
    return counterparts


def _raw_boolean_keys_with_binary_counterparts(
    sensor_keys: set[str],
    data_reg_params: dict[str, Any],
    data_sys_params: dict[str, Any],
) -> set[str]:
    """Return raw boolean keys that duplicate a ``*Works``/``*Active`` binary entity.

    In the ecoNET protocol the base key (e.g. ``pumpCO``, ``blowFan1``) means the
    component is connected/present, while the ``*Works``/``*Active`` counterpart
    (e.g. ``pumpCOWorks``, ``blowFan1Active``) is the real-time "running now"
    state exposed as a binary sensor. Only the running-state binary sensor is
    kept; the base boolean is dropped from the plain sensor sweep.
    """
    counterparts = _running_state_base_keys()
    available_keys = set(data_reg_params) | set(data_sys_params)
    return {
        key
        for key in sensor_keys
        if isinstance(_param_value(key, data_reg_params, data_sys_params), bool)
        and (counterpart := counterparts.get(key)) is not None
        and counterpart in available_keys
    }


def _raw_payload_sensor_keys(
    sensor_keys: set[str],
    data_reg_params: dict[str, Any],
    data_sys_params: dict[str, Any],
) -> set[str]:
    """Return keys whose raw payload cannot be a useful HA sensor state."""
    return {
        key
        for key in sensor_keys
        if isinstance(_param_value(key, data_reg_params, data_sys_params), (dict, list))
    }


def _resolve_sensor_name(key: str, explicit_name: str | None) -> str | None:
    """Resolve a non-empty display name for all-sensors dynamic keys."""
    if explicit_name:
        return explicit_name
    tkey = camel_to_snake(str(key))
    if tkey in _TRANSLATED_SENSOR_TRANSLATION_KEYS:
        return None
    return str(key)


def _safe_native_value(value: Any) -> Any:
    """Ensure Home Assistant-compatible sensor state."""
    if value is None:
        return None
    if isinstance(value, (int, float, bool)):
        return value
    if isinstance(value, str):
        stripped = value.strip()
        if stripped == "":
            return None
        return value if len(value) <= 255 else value[:252] + "..."
    text = str(value)
    return text if len(text) <= 255 else text[:252] + "..."


# Unit time divisor: convert seconds to hours for kg/h integration
_UNIT_TIME_HOURS: Final = Decimal(3600)


@dataclass(frozen=True)
class EconetSensorEntityDescription(SensorEntityDescription):
    """Describes ecoNET sensor entity."""

    process_val: Callable[[Any], Any] = lambda x: x  # noqa: E731
    component: str | None = None  # Component for device grouping (huw, mixer_1, etc.)


class EconetHealthSensor(SensorEntity):
    """Diagnostic sensor exposing ecoNET300 coordinator health.

    These sensors are intentionally created unconditionally - independent of the
    controller model or which parameters the device exposes - so integration
    health stays observable even while the physical device is offline or
    returning stale data. They read from the coordinator ``_health`` block:

    - ``stale_seconds``: age of the most recent successful poll, in seconds
      (DURATION). Keeps growing while the device is unreachable.
    - ``consecutive_failures``: count of consecutive failed update cycles; 0
      after a successful poll.
    - ``last_success_ts``: wall-clock time of the last successful update,
      exposed as a TIMESTAMP (timezone-aware ``datetime``).

    All three are DIAGNOSTIC entities and become available as soon as the
    coordinator has produced any data.
    """

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: EconetDataCoordinator,
        api: Econet300Api,
        key: str,
        translation_key: str,
        unit: str | None = None,
        device_class: SensorDeviceClass | None = None,
        state_class: SensorStateClass | None = None,
    ) -> None:
        """Initialize a coordinator-health diagnostic sensor."""
        self.coordinator = coordinator
        self.api = api
        self._health_key = key
        self._attr_translation_key = translation_key
        self._attr_unique_id = f"{api.uid}-health-{key}"
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        self._attr_state_class = state_class
        # Timestamps render their own value; numeric health values show no decimals.
        self._attr_suggested_display_precision = (
            None if device_class == SensorDeviceClass.TIMESTAMP else 0
        )

    @property
    def device_info(self) -> DeviceInfo | None:
        """Return the main ecoNET300 device info for this entity."""
        return EconetEntity(self.coordinator, self.api).device_info

    @property
    def available(self) -> bool:
        """Return True once the coordinator has data to report."""
        return self.coordinator.data is not None

    @property
    def native_value(self):
        """Return the value for this health key from coordinator data."""
        health = (self.coordinator.data or {}).get("_health", {})
        value = health.get(self._health_key)
        if self._attr_device_class == SensorDeviceClass.TIMESTAMP:
            if isinstance(value, (int, float)) and value:
                return datetime.fromtimestamp(value, tz=UTC)
            return None
        return value

    async def async_added_to_hass(self) -> None:
        """Subscribe to coordinator updates when added to Home Assistant."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )


class EconetSensor(EconetEntity, SensorEntity):
    """Represents an ecoNET sensor entity."""

    entity_description: EconetSensorEntityDescription

    def __init__(
        self,
        entity_description: EconetSensorEntityDescription,
        coordinator: EconetDataCoordinator,
        api: Econet300Api,
    ):
        """Initialize a new ecoNET sensor entity."""
        self.entity_description = entity_description
        self.api = api
        self._attr_native_value = None
        self._raw_value: Any = None
        super().__init__(coordinator, api)

    @property
    def device_info(self) -> DeviceInfo | None:
        """Return device info based on entity component."""
        component = getattr(self.entity_description, "component", None)
        if component:
            return get_device_info_for_component(
                component,
                self.api,
                single_device=self.coordinator.single_device_tree,
                via_device_id=self.coordinator.controller_device_id,
            )
        # Fall back to parent class device_info (main boiler device)
        return super().device_info

    @property
    def options(self) -> list[str] | None:
        """Return options for ENUM sensors."""
        return SENSOR_ENUM_OPTIONS.get(self.entity_description.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra state attributes for the sensor."""
        attrs: dict[str, Any] = {}
        if self._raw_value is not None:
            attrs["raw_value"] = self._raw_value
        return attrs

    def _sync_state(self, value) -> None:
        """Synchronize the state of the sensor entity."""
        self._raw_value = value
        native_value = _safe_native_value(self.entity_description.process_val(value))
        self._attr_native_value = native_value

        description = self.entity_description
        if isinstance(native_value, (int, float)) and not isinstance(
            native_value, bool
        ):
            # Numeric value: restore the entity-description metadata in case a
            # previous non-numeric update cleared it. HA resolves ``_attr_*``
            # before ``entity_description.*``, so leaving these nulled would
            # permanently break statistics/long-term graphs for the entity.
            self._attr_state_class = description.state_class
            self._attr_suggested_display_precision = (
                description.suggested_display_precision
            )
            self._attr_native_unit_of_measurement = (
                description.native_unit_of_measurement
            )
            self._attr_device_class = description.device_class
        else:
            # Last-resort HA safety: never expose a non-numeric value as a
            # measurement sensor. This prevents listener crashes for dynamic
            # sysParams strings, dicts/lists converted to strings, passwords,
            # IPs, SSIDs, etc.
            self._attr_state_class = None
            self._attr_suggested_display_precision = None
            if description.key not in ENTITY_UNIT_MAP:
                self._attr_native_unit_of_measurement = None
            if description.key not in ENTITY_SENSOR_DEVICE_CLASS_MAP:
                self._attr_device_class = None

        self.async_write_ha_state()


class MixerSensor(MixerEntity, SensorEntity):
    """Mixer sensor class."""

    entity_description: EconetSensorEntityDescription

    def __init__(
        self,
        description: EconetSensorEntityDescription,
        coordinator: EconetDataCoordinator,
        api: Econet300Api,
        idx: int,
    ):
        """Initialize a new instance of the MixerSensor class."""
        super().__init__(description, coordinator, api, idx)
        self._attr_native_value = None

    def _sync_state(self, value) -> None:
        """Synchronize the state of the sensor entity."""
        self._attr_native_value = _safe_native_value(
            self.entity_description.process_val(value)
        )
        self.async_write_ha_state()


class LambdaSensors(LambdaEntity, SensorEntity):
    """Lambda sensor class."""

    entity_description: EconetSensorEntityDescription

    def __init__(
        self,
        description: EconetSensorEntityDescription,
        coordinator: EconetDataCoordinator,
        api: Econet300Api,
    ):
        """Initialize a new instance of the LambdaSensors class."""
        super().__init__(description, coordinator, api)
        self._attr_native_value = None

    def _sync_state(self, value) -> None:
        """Synchronize the state of the sensor entity."""
        self._attr_native_value = _safe_native_value(
            self.entity_description.process_val(value)
        )
        self.async_write_ha_state()


class EcoSterSensor(EcoSterEntity, SensorEntity):
    """EcoSter sensor class."""

    entity_description: EconetSensorEntityDescription

    def __init__(
        self,
        description: EconetSensorEntityDescription,
        coordinator: EconetDataCoordinator,
        api: Econet300Api,
        idx: int,
    ):
        """Initialize the EcoSter sensor."""
        self.entity_description = description
        self.api = api
        self._idx = idx
        super().__init__(description, coordinator, api, idx)

    def _sync_state(self, value) -> None:
        """Sync state."""
        _LOGGER.debug("EcoSter sensor sync state: %s", value)
        self._attr_native_value = _safe_native_value(
            self.entity_description.process_val(value)
        )
        self.async_write_ha_state()


class InformationDynamicSensor(EconetEntity, SensorEntity):
    """Dynamic sensor entity for Information category parameters (read-only)."""

    entity_description: EconetSensorEntityDescription

    @property
    def entity_registry_enabled_default(self) -> bool:
        """Return if entity should be enabled by default.

        CONFIG category entities are disabled by default.
        Other entities (DIAGNOSTIC or no category) are enabled.
        Sensors are typically read-only data, so they're enabled by default.
        """
        entity_category = getattr(self.entity_description, "entity_category", None)
        return entity_category != EntityCategory.CONFIG

    def __init__(
        self,
        entity_description: EconetSensorEntityDescription,
        coordinator: EconetDataCoordinator,
        api: Econet300Api,
        param_number: int,
    ):
        """Initialize a new Information dynamic sensor entity.

        Args:
            entity_description: Entity description
            coordinator: Data coordinator
            api: API instance
            param_number: Parameter number from merged data

        """
        self.entity_description = entity_description
        self.api = api
        self._param_number = param_number
        self._attr_native_value = None
        super().__init__(coordinator, api)

    def _sync_state(self, value) -> None:
        """Synchronize the state of the Information sensor entity."""
        _LOGGER.debug(
            "InformationDynamicSensor _sync_state for entity %s: %s",
            self.entity_description.key,
            value,
        )

        # Handle both dict and direct value
        if isinstance(value, dict) and "value" in value:
            val = value.get("value")
            self._attr_native_value = float(val) if val is not None else None
        elif isinstance(value, (int, float, str)) and value is not None:
            try:
                self._attr_native_value = float(value)
            except (ValueError, TypeError):
                self._attr_native_value = value
        else:
            self._attr_native_value = None

        self.async_write_ha_state()

    @property
    def native_value(self) -> float | None:
        """Return the native value of the sensor."""
        if self.coordinator.data is None:
            return None

        merged_data = self.coordinator.data.get("mergedData", {})
        if not merged_data:
            return None

        merged_parameters = merged_data.get("parameters", {})
        if not merged_parameters:
            return None

        # Find parameter by number
        for param in merged_parameters.values():
            if isinstance(param, dict) and param.get("number") == self._param_number:
                param_value = param.get("value")
                if param_value is not None:
                    try:
                        return float(param_value)
                    except (ValueError, TypeError):
                        return param_value
                break

        return None


def _decimal_state(state: str | None) -> Decimal | None:
    """Try to parse a state string as Decimal, returning None on failure."""
    try:
        return Decimal(state)  # type: ignore[arg-type]
    except (InvalidOperation, TypeError):
        return None


@dataclass
class FuelConsumptionExtraStoredData(SensorExtraStoredData):
    """Extra stored data for the fuel consumption sensor."""

    source_entity: str | None
    last_valid_state: Decimal | None

    def as_dict(self) -> dict[str, Any]:
        """Return a dict representation of the stored data."""
        data = super().as_dict()
        data["source_entity"] = self.source_entity
        data["last_valid_state"] = (
            str(self.last_valid_state) if self.last_valid_state else None
        )
        return data

    @classmethod
    def from_dict(cls, restored: dict[str, Any]) -> Self | None:
        """Initialize stored data from a dict."""
        extra = SensorExtraStoredData.from_dict(restored)
        if extra is None:
            return None

        source_entity = restored.get("source_entity")

        try:
            last_valid_state = (
                Decimal(str(restored["last_valid_state"]))
                if restored.get("last_valid_state")
                else None
            )
        except (InvalidOperation, TypeError):
            _LOGGER.error("Could not restore last_valid_state")
            return None

        return cls(
            extra.native_value,
            extra.native_unit_of_measurement,
            source_entity,
            last_valid_state,
        )


class _IntegrationTrigger:
    """Track what triggered the last integration."""

    STATE_EVENT = "state_event"
    TIME_ELAPSED = "time_elapsed"


class FuelConsumptionTotalSensor(RestoreSensor):
    """Sensor that tracks total fuel consumption via Riemann sum integration.

    Integrates the fuelStream rate sensor (kg/h) over time using the
    trapezoidal method. Follows HA Core IntegrationSensor patterns.
    Persists across restarts using RestoreSensor.
    Reset and calibration are available via service actions.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "fuel_consumption_total"
    _attr_device_class = DEVICE_CLASS_FUEL_METER  # type: ignore[assignment]
    _attr_native_unit_of_measurement = UnitOfMass.KILOGRAMS
    _attr_state_class = SensorStateClass.TOTAL
    _attr_should_poll = False
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:weight-kilogram"

    def __init__(
        self,
        hass: HomeAssistant,
        api: Econet300Api,
    ) -> None:
        """Initialize the fuel consumption total sensor.

        Args:
            hass: The Home Assistant instance
            api: The ecoNET API instance

        """
        self.hass = hass
        self._source_entity_id: str | None = None
        self._api = api
        self._attr_unique_id = f"{api.uid}-fuel_consumption_total"
        self._state: Decimal | None = None
        self._last_valid_state: Decimal | None = None
        self._last_reset_dt: datetime | None = None
        self._last_integration_time: datetime = datetime.now(tz=UTC)
        self._last_integration_trigger = _IntegrationTrigger.STATE_EVENT
        self._max_sub_interval = timedelta(seconds=FUEL_MAX_SUB_INTERVAL_SECONDS)
        self._max_sub_interval_exceeded_callback: CALLBACK_TYPE = lambda *args: None

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info for the main boiler device."""
        return _create_base_device_info(
            api=self._api,
            identifier=self._api.uid,
            name=DEVICE_INFO_CONTROLLER_NAME,
            include_model_id=True,
            include_hw_version=True,
        )

    @property
    def native_value(self) -> Decimal | None:
        """Return the current total fuel consumption."""
        if isinstance(self._state, Decimal):
            return round(self._state, 3)
        return self._state

    @property
    def last_reset(self) -> datetime | None:
        """Return the time of the last meter reset."""
        return self._last_reset_dt

    @property
    def extra_state_attributes(self) -> dict[str, str | None] | None:
        """Return extra state attributes."""
        return {"source": self._source_entity_id}

    @property
    def extra_restore_state_data(self) -> FuelConsumptionExtraStoredData:
        """Return sensor-specific state data to be restored."""
        return FuelConsumptionExtraStoredData(
            self.native_value,
            self.native_unit_of_measurement,
            self._source_entity_id,
            self._last_valid_state,
        )

    async def async_get_last_sensor_data(
        self,
    ) -> FuelConsumptionExtraStoredData | None:
        """Restore fuel consumption sensor extra stored data."""
        if (restored := await self.async_get_last_extra_data()) is None:
            return None
        return FuelConsumptionExtraStoredData.from_dict(restored.as_dict())

    async def async_reset_meter(self) -> None:
        """Reset the fuel consumption meter to zero."""
        _LOGGER.info("Resetting fuel consumption meter")
        self._state = Decimal(0)
        self._last_valid_state = Decimal(0)
        self._last_reset_dt = datetime.now(tz=UTC)
        self.async_write_ha_state()

    async def async_calibrate_meter(self, value: float) -> None:
        """Calibrate the fuel consumption meter to a specific value."""
        _LOGGER.info("Calibrating fuel consumption meter to %.3f kg", value)
        self._state = Decimal(str(value))
        self._last_valid_state = self._state
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Handle entity added to Home Assistant."""
        await super().async_added_to_hass()

        # Resolve the fuelStream source entity_id from the registry.
        # All entities are registered by the time async_added_to_hass runs.
        registry = er.async_get(self.hass)
        source_unique_id = f"{self._api.uid}-{SENSOR_FUEL_STREAM}"
        self._source_entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, source_unique_id
        )
        if not self._source_entity_id:
            _LOGGER.warning(
                "fuelStream sensor not found in registry (unique_id: %s), "
                "fuel consumption tracking will not work",
                source_unique_id,
            )
            return

        # Restore previous state
        if (last_sensor_data := await self.async_get_last_sensor_data()) is not None:
            self._state = (
                Decimal(str(last_sensor_data.native_value))
                if last_sensor_data.native_value
                else last_sensor_data.last_valid_state
            )
            self._last_valid_state = last_sensor_data.last_valid_state
            _LOGGER.debug(
                "Restored state %s and last_valid_state %s",
                self._state,
                self._last_valid_state,
            )

        # Restore last_reset from state attributes
        last_state = await self.async_get_last_state()
        if last_state and last_state.attributes:
            last_reset_str = last_state.attributes.get("last_reset")
            if last_reset_str:
                try:
                    self._last_reset_dt = datetime.fromisoformat(last_reset_str)
                except (ValueError, TypeError):
                    self._last_reset_dt = None

        # Schedule max_sub_interval check for initial source state
        source_state = self.hass.states.get(self._source_entity_id)
        self._schedule_max_sub_interval_if_numeric(source_state)
        self.async_on_remove(self._cancel_max_sub_interval_callback)

        # Listen to fuelStream sensor state changes
        self.async_on_remove(
            async_track_state_change_event(
                self.hass,
                self._source_entity_id,
                self._on_state_change_event,
            )
        )
        self.async_on_remove(
            async_track_state_report_event(
                self.hass,
                self._source_entity_id,
                self._on_state_report_event,
            )
        )

    # ------------------------------------------------------------------
    # Integration callbacks
    # ------------------------------------------------------------------

    @callback
    def _on_state_change_event(self, event: Event[EventStateChangedData]) -> None:
        """Handle source sensor state change."""
        self._cancel_max_sub_interval_callback()
        try:
            self._integrate(
                old_timestamp=None,
                new_timestamp=None,
                old_state=event.data["old_state"],
                new_state=event.data["new_state"],
            )
            self._last_integration_trigger = _IntegrationTrigger.STATE_EVENT
            self._last_integration_time = datetime.now(tz=UTC)
        finally:
            self._schedule_max_sub_interval_if_numeric(event.data["new_state"])

    @callback
    def _on_state_report_event(self, event: Event[EventStateReportedData]) -> None:
        """Handle source sensor state report (value unchanged but reported)."""
        new_state = event.data["new_state"]
        self._cancel_max_sub_interval_callback()
        try:
            self._integrate(
                old_timestamp=event.data["old_last_reported"],
                new_timestamp=new_state.last_reported if new_state else None,
                old_state=None,
                new_state=new_state,
            )
            self._last_integration_trigger = _IntegrationTrigger.STATE_EVENT
            self._last_integration_time = datetime.now(tz=UTC)
        finally:
            self._schedule_max_sub_interval_if_numeric(new_state)

    def _integrate(
        self,
        old_timestamp: datetime | None,
        new_timestamp: datetime | None,
        old_state: State | None,
        new_state: State | None,
    ) -> None:
        """Perform trapezoidal integration between two states."""
        if new_state is None:
            return

        if new_state.state == STATE_UNAVAILABLE:
            self._attr_available = False
            self.async_write_ha_state()
            return

        self._attr_available = True

        if old_state:
            # State changed - use old_state from event
            new_timestamp = new_state.last_updated
            old_state_str = old_state.state
            old_timestamp = old_state.last_reported
        else:
            # State reported without change
            old_state_str = new_state.state

        if old_timestamp is None and old_state is None:
            # First state, nothing to integrate yet
            self.async_write_ha_state()
            return

        # Validate both states as Decimal
        old_dec = _decimal_state(old_state_str)
        new_dec = _decimal_state(new_state.state)
        if old_dec is None or new_dec is None:
            self.async_write_ha_state()
            return

        if old_timestamp is None or new_timestamp is None:
            self.async_write_ha_state()
            return

        # Calculate elapsed time based on last trigger type
        if self._last_integration_trigger == _IntegrationTrigger.STATE_EVENT:
            elapsed_seconds = Decimal(
                str((new_timestamp - old_timestamp).total_seconds())
            )
        else:
            elapsed_seconds = Decimal(
                str((new_timestamp - self._last_integration_time).total_seconds())
            )

        if elapsed_seconds <= 0:
            return

        # Trapezoidal: (old + new) / 2 * elapsed_hours
        area = (old_dec + new_dec) / 2 * elapsed_seconds / _UNIT_TIME_HOURS

        if isinstance(self._state, Decimal):
            self._state += area
        else:
            self._state = area

        self._last_valid_state = self._state

        _LOGGER.debug(
            "Fuel integration: old=%.3f, new=%.3f, dt=%.1fs, "
            "area=%.6f kg, total=%.3f kg",
            old_dec,
            new_dec,
            elapsed_seconds,
            area,
            self._state,
        )
        self.async_write_ha_state()

    # ------------------------------------------------------------------
    # Max sub-interval: integrate even when source is constant
    # ------------------------------------------------------------------

    def _schedule_max_sub_interval_if_numeric(self, source_state: State | None) -> None:
        """Schedule integration if source stays constant beyond max_sub_interval."""
        if (
            source_state is not None
            and (source_dec := _decimal_state(source_state.state)) is not None
        ):

            @callback
            def _on_max_sub_interval_exceeded(now: datetime) -> None:
                """Integrate assuming constant rate, then reschedule."""
                elapsed_seconds = Decimal(
                    str((now - self._last_integration_time).total_seconds())
                )
                # Constant rate: area = rate * elapsed_hours
                area = source_dec * elapsed_seconds / _UNIT_TIME_HOURS

                if isinstance(self._state, Decimal):
                    self._state += area
                else:
                    self._state = area

                self._last_valid_state = self._state
                self.async_write_ha_state()

                self._last_integration_time = datetime.now(tz=UTC)
                self._last_integration_trigger = _IntegrationTrigger.TIME_ELAPSED

                # Reschedule for another interval
                self._schedule_max_sub_interval_if_numeric(source_state)

            self._max_sub_interval_exceeded_callback = async_call_later(
                self.hass,
                self._max_sub_interval,
                _on_max_sub_interval_exceeded,
            )

    def _cancel_max_sub_interval_callback(self) -> None:
        """Cancel any pending max_sub_interval callback."""
        self._max_sub_interval_exceeded_callback()


def create_sensor_entity_description(key: str) -> EconetSensorEntityDescription:
    """Create ecoNET300 sensor entity based on supplied key.

    Entity preservation rule:
    - default to MEASUREMENT state class so core numeric sensors keep long-term
      statistics; ``STATE_CLASS_MAP`` lists the keys to suppress to ``None``, and
      ``_sync_state`` nulls the state class at runtime for non-numeric values, so
      all-sensors string/enum keys never produce bogus statistics;
    - give unknown keys a real fallback name instead of a nameless "Boiler" entity;
    - keep old unique_id unchanged because key is unchanged.
    """
    _LOGGER.debug("Creating sensor entity description for key: %s", key)

    device_class = ENTITY_SENSOR_DEVICE_CLASS_MAP.get(key, None)
    entity_category = ENTITY_CATEGORY.get(key, None)
    native_unit_of_measurement = ENTITY_UNIT_MAP.get(key, None)
    state_class = STATE_CLASS_MAP.get(key, DEFAULT_SENSOR_STATE_CLASS)
    suggested_display_precision = ENTITY_PRECISION.get(key)

    # Keep component grouping disabled for controller/all-sensors entities to avoid
    # renaming existing entity display names to the device name ("Boiler").
    component = None

    entity_description = EconetSensorEntityDescription(
        key=key,
        name=_resolve_sensor_name(key, None),
        device_class=device_class,
        entity_category=entity_category,
        translation_key=camel_to_snake(key),
        native_unit_of_measurement=native_unit_of_measurement,
        state_class=state_class,
        suggested_display_precision=suggested_display_precision,
        process_val=ENTITY_VALUE_PROCESSOR.get(
            key,
            lambda x: (
                x if isinstance(x, (int, float, str, bool)) or x is None else str(x)
            ),
        ),
        component=component,
    )
    _LOGGER.debug(
        "Created sensor entity description: %s (component=%s)",
        entity_description,
        component,
    )
    return entity_description


def _controller_sensor_key_candidates(controller_id: str | None) -> set[str]:
    """Return sensor map keys for the main controller before ecoSTER filtering.

    ecoSOL controllers use ECOSOL_SENSORS (e.g. T1, P1 from regParams).
    ecoMAX360i uses ECOMAX360I_SENSORS (``curr`` register names from regParams).
    All other controllers use DEFAULT_SENSORS.
    """
    if is_ecosol_controller(controller_id):
        return ECOSOL_SENSORS.copy()
    if is_ecomax360i_controller(controller_id):
        return ECOMAX360I_SENSORS.copy()
    return SENSOR_MAP_KEY["_default"].copy()


def _append_controller_sensor(
    entities: list[EconetSensor],
    data_key: str,
    coordinator: EconetDataCoordinator,
    api: Econet300Api,
    source: str,
) -> None:
    """Create an all-sweep controller sensor for ``data_key`` and append it."""
    entities.append(
        EconetSensor(create_sensor_entity_description(data_key), coordinator, api)
    )
    _LOGGER.debug("Created sensor entity from %s: %s", source, data_key)


def _information_param_available(
    data_key: str, coordinator_data: dict[str, Any]
) -> bool:
    """Return True when an informationParams sensor should be created.

    Before informationParams has been read, keep the default slot map. Once it has,
    create only sensors whose slot exists here with the expected unit, since the
    numbering differs between heat pump units. H3.0.0 units have the electrical
    power only in the regParams tiles.
    """
    information_params = coordinator_data.get("informationParams")
    if not information_params:
        return data_key in INFORMATION_PARAMS_SENSOR_MAP
    if resolve_information_param_id(data_key, information_params) is not None:
        return True
    if data_key != "ElectricalPower":
        return False
    return get_tile_electrical_power(coordinator_data.get("tilesParams")) is not None


def create_controller_sensors(
    coordinator: EconetDataCoordinator, api: Econet300Api
) -> list[EconetSensor]:
    """Create controller sensor entities."""
    entities: list[EconetSensor] = []

    # Get the system and regular parameters from the coordinator
    if coordinator.data is None:
        _LOGGER.info("Coordinator data is None, no controller sensors will be created")
        return entities

    data_regParams = coordinator.data.get("regParams", {})
    if data_regParams is None:
        data_regParams = {}

    data_sysParams = coordinator.data.get("sysParams", {})
    if data_sysParams is None:
        data_sysParams = {}

    # Extract the controllerID from sysParams
    controller_id = data_sysParams.get("controllerID")

    sensor_keys = _controller_sensor_key_candidates(controller_id)
    # All-sensors: expose every readable value actually present on the device.
    if data_regParams:
        sensor_keys |= set(data_regParams.keys())
    if data_sysParams:
        sensor_keys |= set(data_sysParams.keys())
    # Never expose sensitive credentials/network identifiers as sensor states.
    sensor_keys -= SENSITIVE_PARAM_KEYS
    sensor_keys -= _raw_payload_sensor_keys(sensor_keys, data_regParams, data_sysParams)

    # Keys with a dedicated binary_sensor entity should not also be exposed as
    # raw sensors from the all-sensors sweep.
    sensor_keys -= _binary_sensor_owned_keys()
    sensor_keys -= _raw_boolean_keys_with_binary_counterparts(
        sensor_keys, data_regParams, data_sysParams
    )

    # Mixer and lambda sensors are owned by their dedicated creators
    # (create_mixer_sensors / create_lambda_sensors), which validate presence
    # and group the sensors on the correct child device. Remove their keys from
    # the all-sensors sweep so they are not duplicated on the main device with a
    # colliding unique_id (which would otherwise shadow the device-grouped one).
    sensor_keys -= set().union(*SENSOR_MIXER_KEY.values())
    sensor_keys -= SENSOR_MAP_KEY.get(COMPONENT_LAMBDA, set())

    # Drop any remaining mixer-specific keys (e.g. mixerPumpWorks{N}) for mixers
    # that are not physically connected (mixerTemp{N} is null).
    for mixer_num in range(1, NUMBER_OF_AVAILABLE_MIXERS + 1):
        if not mixer_exists(coordinator.data, mixer_num):
            sensor_keys -= {
                key
                for key in sensor_keys
                if re.fullmatch(rf"mixer[A-Za-z]*{mixer_num}", key)
            }

    if is_ecosol_controller(controller_id):
        _LOGGER.info("Using ecoSOL sensor mapping for controllerID: %s", controller_id)
    elif is_ecomax360i_controller(controller_id):
        _LOGGER.info(
            "Using ecoMAX360i sensor mapping for controllerID: %s", controller_id
        )
    else:
        _LOGGER.info(
            "Using default sensor mapping for controllerID: %s",
            controller_id or "None",
        )

    # Always filter out ecoSTER sensors from controller sensors since they are created as separate devices
    ecoSTER_sensors = SENSOR_MAP_KEY.get("ecoSter", set())
    sensor_keys = sensor_keys - ecoSTER_sensors
    _LOGGER.info(
        "Filtered out ecoSTER sensors from controller sensors: %s", ecoSTER_sensors
    )

    # Iterate through the selected keys and create sensors if valid data is found
    for data_key in sensor_keys:
        _LOGGER.debug(
            "Processing entity sensor data_key: %s from regParams & sysParams", data_key
        )
        if data_key in data_regParams:
            # Check if the value is not null before creating the sensor
            if data_regParams.get(data_key) is None:
                _LOGGER.info(
                    "%s in regParams is null, sensor will not be created.", data_key
                )
                continue
            _append_controller_sensor(entities, data_key, coordinator, api, "regParams")
        elif data_key in data_sysParams:
            if data_sysParams.get(data_key) is None:
                _LOGGER.info(
                    "%s in sysParams sensor value is null, sensor will not be created.",
                    data_key,
                )
                continue
            _append_controller_sensor(entities, data_key, coordinator, api, "sysParams")
        elif is_ecomax360i_controller(controller_id) and (
            _information_param_available(data_key, coordinator.data)
            or data_key in EDIT_PARAMS_DATA_SENSOR_MAP
        ):
            _append_controller_sensor(
                entities, data_key, coordinator, api, "editParams/informationParams"
            )
        else:
            _LOGGER.debug(
                "Key: %s is not mapped in regParams or sysParams, sensor entity will not be added.",
                data_key,
            )
    _LOGGER.info("Total sensor entities created: %d", len(entities))
    return entities


def can_add_mixer(key: str, coordinator: EconetDataCoordinator) -> bool:
    """Check if a mixer can be added."""
    if coordinator.data is None:
        return False

    reg_params = coordinator.data.get("regParams")
    if reg_params is None:
        reg_params = {}

    _LOGGER.debug(
        "Checking if mixer can be added for key: %s, data %s",
        key,
        reg_params,
    )
    return coordinator.has_reg_data(key) and reg_params.get(key) is not None


def create_mixer_sensor_entity_description(key: str) -> EconetSensorEntityDescription:
    """Create a sensor entity description for a mixer."""
    _LOGGER.debug("Creating Mixer entity sensor description for key: %s", key)
    entity_description = EconetSensorEntityDescription(
        key=key,
        translation_key=camel_to_snake(key),
        native_unit_of_measurement=ENTITY_UNIT_MAP.get(key, None),
        state_class=STATE_CLASS_MAP.get(key, DEFAULT_SENSOR_STATE_CLASS),
        device_class=ENTITY_SENSOR_DEVICE_CLASS_MAP.get(key, None),
        suggested_display_precision=ENTITY_PRECISION.get(key, 0),
        process_val=ENTITY_VALUE_PROCESSOR.get(key, lambda x: x),  # noqa: E731
    )
    _LOGGER.debug("Created Mixer entity description: %s", entity_description)
    return entity_description


def create_mixer_sensors(
    coordinator: EconetDataCoordinator, api: Econet300Api
) -> list[MixerSensor]:
    """Create individual sensor descriptions for mixer sensors."""
    entities: list[MixerSensor] = []

    if coordinator.data is None:
        _LOGGER.info("Coordinator data is None, no mixer sensors will be created")
        return entities

    reg_params = coordinator.data.get("regParams")
    if reg_params is None:
        reg_params = {}

    for key, mixer_keys in SENSOR_MIXER_KEY.items():
        # Check if all required mixer keys have valid (non-null) values
        if any(reg_params.get(mixer_key) is None for mixer_key in mixer_keys):
            _LOGGER.info("Mixer: %s will not be created due to invalid data.", key)
            continue

        # Create sensors for this mixer
        for mixer_key in mixer_keys:
            mixer_sensor_entity = create_mixer_sensor_entity_description(mixer_key)
            entities.append(MixerSensor(mixer_sensor_entity, coordinator, api, key))
            _LOGGER.debug("Added Mixer: %s, Sensor: %s", key, mixer_key)

    return entities


# Create Lambda sensor entity description and Lambda sensor


def create_lambda_sensor_entity_description(key: str) -> EconetSensorEntityDescription:
    """Create a sensor entity description for a Lambda."""
    _LOGGER.debug("Creating Lambda entity sensor description for key: %s", key)
    entity_description = EconetSensorEntityDescription(
        key=key,
        translation_key=camel_to_snake(key),
        native_unit_of_measurement=ENTITY_UNIT_MAP.get(key, None),
        state_class=STATE_CLASS_MAP.get(key, None),
        device_class=ENTITY_SENSOR_DEVICE_CLASS_MAP.get(key, None),
        suggested_display_precision=ENTITY_PRECISION.get(key, 0),
        process_val=ENTITY_VALUE_PROCESSOR.get(key, lambda x: x / 10),  # noqa: E731
    )
    _LOGGER.debug("Created LambdaSensors entity description: %s", entity_description)
    return entity_description


def create_lambda_sensors(coordinator: EconetDataCoordinator, api: Econet300Api):
    """Create controller sensor entities."""
    entities: list[LambdaSensors] = []
    if coordinator.data is None:
        _LOGGER.info("Coordinator data is None, no lambda sensors will be created")
        return entities

    sys_params = coordinator.data.get("sysParams", {})
    if sys_params is None:
        sys_params = {}

    # Check if moduleLambdaSoftVer is None
    if sys_params.get("moduleLambdaSoftVer") is None:
        _LOGGER.info("moduleLambdaSoftVer is None, no lambda sensors will be created")
        return entities

    coordinator_data = coordinator.data.get("regParams", {})
    if coordinator_data is None:
        coordinator_data = {}

    for data_key in SENSOR_MAP_KEY[COMPONENT_LAMBDA]:
        if data_key in coordinator_data:
            entities.append(
                LambdaSensors(
                    create_lambda_sensor_entity_description(data_key), coordinator, api
                )
            )
            _LOGGER.debug(
                "Key: %s mapped, lamda sensor entity will be added",
                data_key,
            )
            continue
        _LOGGER.debug(
            "Key: %s is not mapped, lamda sensor entity will not be added",
            data_key,
        )

    return entities


def create_ecoster_sensor_entity_description(key: str) -> EconetSensorEntityDescription:
    """Create a sensor entity description for an ecoSTER sensor."""
    _LOGGER.debug("Creating ecoSTER entity sensor description for key: %s", key)
    entity_description = EconetSensorEntityDescription(
        key=key,
        translation_key=camel_to_snake(key),
        native_unit_of_measurement=ENTITY_UNIT_MAP.get(key, None),
        state_class=STATE_CLASS_MAP.get(key, DEFAULT_SENSOR_STATE_CLASS),
        device_class=ENTITY_SENSOR_DEVICE_CLASS_MAP.get(key, None),
        suggested_display_precision=ENTITY_PRECISION.get(key, 0),
        process_val=ENTITY_VALUE_PROCESSOR.get(key, lambda x: x),  # noqa: E731
    )
    _LOGGER.debug("Created ecoSTER entity description: %s", entity_description)
    return entity_description


def create_ecoster_sensors(coordinator: EconetDataCoordinator, api: Econet300Api):
    """Create ecoSTER sensor entities."""
    entities: list[EcoSterSensor] = []
    if coordinator.data is None:
        _LOGGER.info("Coordinator data is None, no ecoSTER sensors will be created")
        return entities

    if not ecoster_exists(coordinator.data):
        _LOGGER.info("moduleEcoSTERSoftVer is None, no ecoSTER sensors will be created")
        return entities

    reg_params = coordinator.data.get("regParams") or {}

    for thermostat_idx in range(1, NUMBER_OF_AVAILABLE_ECOSTERS + 1):
        if not ecoster_panel_exists(coordinator.data, thermostat_idx):
            continue
        for prefix in ECOSTER_SENSOR_KEY_PREFIXES:
            key = f"{prefix}{thermostat_idx}"
            if reg_params.get(key) is None:
                continue
            entities.append(
                EcoSterSensor(
                    create_ecoster_sensor_entity_description(key),
                    coordinator,
                    api,
                    thermostat_idx,
                )
            )
            _LOGGER.debug("Created ecoSTER sensor: %s", key)

    _LOGGER.info("Created %d ecoSTER sensors", len(entities))
    return entities


# =============================================================================
# Unified custom sensors (user-selected via Options Flow)
# =============================================================================


class CustomSensor(EconetEntity, SensorEntity):
    """Sensor created from a user-selected parameter across any endpoint."""

    entity_description: EconetSensorEntityDescription

    def __init__(
        self,
        entity_description: EconetSensorEntityDescription,
        coordinator: EconetDataCoordinator,
        api: Econet300Api,
        source: str,
        param_key: str,
    ):
        """Initialize a custom sensor."""
        self.entity_description = entity_description
        self.api = api
        self._source = source
        self._param_key = param_key
        self._attr_native_value = None
        super().__init__(coordinator, api)

    @property
    def device_info(self) -> DeviceInfo | None:
        """Return device info based on entity component."""
        component = getattr(self.entity_description, "component", None)
        if component:
            return get_device_info_for_component(
                component,
                self.api,
                single_device=self.coordinator.single_device_tree,
                via_device_id=self.coordinator.controller_device_id,
            )
        return super().device_info

    def _lookup_value(self) -> Any:
        """Look up value from the configured data source."""
        if self.coordinator.data is None:
            return None
        if self._source == API_REG_PARAMS_URI:
            return (self.coordinator.data.get("regParams") or {}).get(self._param_key)
        # Both regParamsData and rmCurrentDataParams share the same numeric
        # ID space.  Use the full fallback chain for either source.
        return self._lookup_cdp_value()

    def _lookup_cdp_value(self) -> Any:
        """Resolve a rmCurrentDataParams value via multiple fallback sources.

        The rmCurrentDataParams endpoint only provides metadata (name, unit,
        special) — not current values.  The actual values live in regParams
        (named keys) or regParamsData (numeric IDs that share the same ID
        space as rmCurrentDataParams).

        Fallback order:
          1. CDP_ID_TO_REGPARAMS known mapping → regParams
          2. Name-to-camelCase heuristic → regParams
          3. regParamsData direct ID lookup (same ID space as CDP)
          4. paramsEdits (editable parameters with a value field)
          5. mergedData name-based search (configuration parameters)
        """
        reg_params = self.coordinator.data.get("regParams", {}) or {}

        # 1. Try known ID → regParams mapping
        rp_key = CDP_ID_TO_REGPARAMS.get(self._param_key)
        if rp_key and rp_key in reg_params:
            return reg_params[rp_key]

        # 2. Try name-based heuristic: convert CDP name to camelCase regParams key
        cdp_meta = (
            (self.coordinator.data.get("rmData") or {}).get("currentDataParams") or {}
        ).get(self._param_key)
        cdp_name = cdp_meta.get("name", "") if isinstance(cdp_meta, dict) else ""
        if cdp_name:
            guessed_key = self._cdp_name_to_camel(cdp_name)
            if guessed_key and guessed_key in reg_params:
                return reg_params[guessed_key]

        # 3. regParamsData shares the same numeric ID space as rmCurrentDataParams
        rpd = self.coordinator.data.get("regParamsData", {}) or {}
        rpd_value = rpd.get(self._param_key)
        if rpd_value is not None:
            return rpd_value

        # 4. Fall back to paramsEdits (editable parameters with a value field)
        edits = self.coordinator.data.get("paramsEdits", {}) or {}
        edit_param = edits.get(self._param_key)
        if isinstance(edit_param, dict) and "value" in edit_param:
            return edit_param["value"]

        # 5. Search mergedData parameters by exact name match
        merged = self.coordinator.data.get("mergedData")
        if cdp_name and isinstance(merged, dict):
            for param in merged.get("parameters", {}).values():
                if isinstance(param, dict) and param.get("name") == cdp_name:
                    return param.get("value")

        _LOGGER.debug(
            "CDP param %s (%s) could not be resolved from any data source",
            self._param_key,
            cdp_name or "unknown",
        )
        return None

    @staticmethod
    def _cdp_name_to_camel(name: str) -> str | None:
        """Convert an rmCurrentDataParams name to a likely regParams camelCase key.

        Examples:
            "Valve mixer 1"  → "valveMixer1"
            "Servo mixer 2"  → "servoMixer2"
            "Lighter"        → "lighter"
            "Fan"            → "fan"

        """
        if not name:
            return None
        parts = name.split()
        if not parts:
            return None
        return parts[0].lower() + "".join(p.capitalize() for p in parts[1:])

    def _sync_state(self, value) -> None:
        """Synchronize the sensor state."""
        if value is not None:
            try:
                self._attr_native_value = float(value)
            except (ValueError, TypeError):
                self._attr_native_value = None
        else:
            self._attr_native_value = None
        self.async_write_ha_state()


def create_custom_sensors(
    coordinator: EconetDataCoordinator,
    api: Econet300Api,
    custom_entities: dict[str, dict[str, Any]],
) -> list[CustomSensor]:
    """Create sensor entities from user-selected parameters.

    Args:
        coordinator: The data coordinator.
        api: The device API.
        custom_entities: Dict from entry.options[CONF_CUSTOM_ENTITIES],
            shaped as {unique_id: {"source": str, "key": str, "name": str,
            "entity_type": str, "component": str, "entity_category": str|None,
            "native_unit": str|None, "device_class": str|None,
            "precision": int|None}}.

    """
    entities: list[CustomSensor] = []

    for _uid, cfg in custom_entities.items():
        if cfg.get("entity_type") != "sensor":
            continue

        name = cfg.get("name", f"Parameter {cfg.get('key', _uid)}")
        source = cfg.get("source", "regParamsData")
        param_key = cfg.get("key", _uid)
        component = cfg.get("component")
        entity_key = f"custom_{source}_{param_key}"

        cat_str = cfg.get("entity_category")
        entity_category = EntityCategory.DIAGNOSTIC if cat_str == "diagnostic" else None

        native_unit_key = cfg.get("native_unit")
        native_unit = (
            UNIT_NAME_TO_HA_UNIT.get(native_unit_key) if native_unit_key else None
        )

        device_class_str = cfg.get("device_class")
        device_class = SensorDeviceClass(device_class_str) if device_class_str else None

        precision = cfg.get("precision")

        description = EconetSensorEntityDescription(
            key=entity_key,
            name=name,
            native_unit_of_measurement=native_unit,
            device_class=device_class,
            suggested_display_precision=precision,
            state_class=SensorStateClass.MEASUREMENT,
            entity_category=entity_category,
            component=component,
            has_entity_name=True,
        )

        entities.append(CustomSensor(description, coordinator, api, source, param_key))

    _LOGGER.info("Created %d custom sensors", len(entities))
    return entities


# =============================================================================
# Alarm sensors (sysParams.alarms + rmAlarmsNames)
# =============================================================================


class LastAlarmSensor(EconetEntity, SensorEntity):
    """Sensor showing the most recent alarm from sysParams.alarms."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: EconetDataCoordinator,
        api: Econet300Api,
    ) -> None:
        """Initialize the last alarm sensor."""
        self.entity_description = SensorEntityDescription(
            key="last_alarm",
            translation_key="last_alarm",
        )
        self.api = api
        self._alarm_attrs: dict[str, Any] = {}
        super().__init__(coordinator, api)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated alarm data from the coordinator."""
        if self.coordinator.data is None:
            return

        sys_params = self.coordinator.data.get("sysParams") or {}
        alarms: list[dict[str, Any]] = sys_params.get("alarms", [])
        alarm_names: dict[str, str] = (self.coordinator.data.get("rmData") or {}).get(
            "alarmsNames"
        ) or {}

        latest = get_latest_alarm(alarms, alarm_names)
        if latest is None:
            self._attr_native_value = "No alarms"
            self._alarm_attrs = {}
        else:
            self._attr_native_value = latest["description"]
            self._alarm_attrs = latest

        self.async_write_ha_state()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return alarm details as extra state attributes."""
        attrs = dict(self._alarm_attrs)
        # Add total alarm count
        if self.coordinator.data:
            sys_params = self.coordinator.data.get("sysParams") or {}
            attrs["alarm_count"] = len(sys_params.get("alarms", []))
        return attrs

    async def async_added_to_hass(self) -> None:
        """Sync initial state when entity is added."""
        await super().async_added_to_hass()
        self._handle_coordinator_update()


class AlarmCountSensor(EconetEntity, SensorEntity):
    """Sensor showing total number of alarms in sysParams history."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: EconetDataCoordinator,
        api: Econet300Api,
    ) -> None:
        """Initialize the alarm count sensor."""
        self.entity_description = SensorEntityDescription(
            key="alarm_count",
            translation_key="alarm_count",
        )
        self.api = api
        self._recent_alarms: list[dict[str, Any]] = []
        super().__init__(coordinator, api)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated alarm data from the coordinator."""
        if self.coordinator.data is None:
            return

        sys_params = self.coordinator.data.get("sysParams") or {}
        alarms: list[dict[str, Any]] = sys_params.get("alarms", [])
        alarm_names: dict[str, str] = (self.coordinator.data.get("rmData") or {}).get(
            "alarmsNames"
        ) or {}

        self._attr_native_value = len(alarms)
        self._recent_alarms = [parse_alarm_entry(a, alarm_names) for a in alarms[:5]]
        self.async_write_ha_state()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return recent alarms as extra state attributes."""
        return {
            "recent_alarms": self._recent_alarms,
        }

    async def async_added_to_hass(self) -> None:
        """Sync initial state when entity is added."""
        await super().async_added_to_hass()
        self._handle_coordinator_update()


class AirValveSensor(EconetEntity, SensorEntity):
    """Report a combustion air valve opening from regParamsData."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: EconetDataCoordinator,
        api: Econet300Api,
        key: str,
        parameter_id: str,
    ) -> None:
        """Initialize a read-only air valve sensor."""
        self.entity_description = SensorEntityDescription(key=key, translation_key=key)
        self._parameter_id = parameter_id
        super().__init__(coordinator, api)

    @property
    def native_value(self) -> int | float | None:
        """Return the valve opening in percent."""
        data = (self.coordinator.data or {}).get("regParamsData") or {}
        value = data.get(self._parameter_id)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        return value if 0 <= value <= 100 else None


def create_air_valve_sensors(
    coordinator: EconetDataCoordinator, api: Econet300Api
) -> list[AirValveSensor]:
    """Create air valve sensors for the verified wood boiler controller."""
    data = coordinator.data or {}
    sys_params = data.get("sysParams") or {}
    if sys_params.get("controllerID") != AIR_VALVE_CONTROLLER_ID:
        return []

    values = data.get("regParamsData") or {}
    return [
        AirValveSensor(coordinator, api, key, parameter_id)
        for key, parameter_id in AIR_VALVE_SENSOR_MAP.items()
        if parameter_id in values
    ]


def create_alarm_sensors(
    coordinator: EconetDataCoordinator, api: Econet300Api
) -> list[SensorEntity]:
    """Create alarm sensor entities from sysParams.alarms data.

    Only creates entities if alarm data is present in the coordinator.
    """
    entities: list[SensorEntity] = []

    if coordinator.data is None:
        return entities

    sys_params = coordinator.data.get("sysParams") or {}
    if "alarms" not in sys_params:
        _LOGGER.debug("No alarms key in sysParams, skipping alarm sensors")
        return entities

    entities.append(LastAlarmSensor(coordinator, api))
    entities.append(AlarmCountSensor(coordinator, api))
    _LOGGER.info("Created %d alarm sensors", len(entities))
    return entities


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> bool:
    """Set up the sensor platform."""

    def gather_entities(
        coordinator: EconetDataCoordinator, api: Econet300Api
    ) -> list[SensorEntity]:
        """Collect all sensor entities."""
        entities: list[SensorEntity] = []
        _LOGGER.info("Starting entity collection for sensors...")

        # Diagnostic health sensors: created unconditionally so integration
        # health is observable even when the device is offline/stale. See
        # EconetHealthSensor for the meaning of each health key.
        entities.extend(
            [
                EconetHealthSensor(
                    coordinator,
                    api,
                    "stale_seconds",
                    "health_data_age",
                    UnitOfTime.SECONDS,
                    SensorDeviceClass.DURATION,
                    SensorStateClass.MEASUREMENT,
                ),
                EconetHealthSensor(
                    coordinator,
                    api,
                    "consecutive_failures",
                    "health_consecutive_failures",
                ),
                EconetHealthSensor(
                    coordinator,
                    api,
                    "last_success_ts",
                    "health_last_success",
                    device_class=SensorDeviceClass.TIMESTAMP,
                ),
            ]
        )

        # Gather sensors dynamically based on the controller
        controller_sensors = create_controller_sensors(coordinator, api)
        _LOGGER.info("Collected %d controller sensors", len(controller_sensors))
        entities.extend(controller_sensors)
        entities.extend(create_air_valve_sensors(coordinator, api))

        # Gather mixer sensors
        mixer_sensors = create_mixer_sensors(coordinator, api)
        _LOGGER.info("Collected %d mixer sensors", len(mixer_sensors))
        entities.extend(mixer_sensors)

        # Gather lambda sensors
        lambda_sensors = create_lambda_sensors(coordinator, api)
        _LOGGER.info("Collected %d lambda sensors", len(lambda_sensors))
        entities.extend(lambda_sensors)

        # Gather ecoSTER sensors
        ecoster_sensors = create_ecoster_sensors(coordinator, api)
        _LOGGER.info("Collected %d ecoSTER sensors", len(ecoster_sensors))
        entities.extend(ecoster_sensors)

        # Gather alarm sensors from sysParams.alarms
        alarm_sensors = create_alarm_sensors(coordinator, api)
        _LOGGER.info("Collected %d alarm sensors", len(alarm_sensors))
        entities.extend(alarm_sensors)

        # Gather user-defined custom sensors from Options Flow
        custom_cfg = entry.options.get(CONF_CUSTOM_ENTITIES, {})
        if custom_cfg:
            custom_sensors = create_custom_sensors(coordinator, api, custom_cfg)
            _LOGGER.info("Collected %d custom sensors", len(custom_sensors))
            entities.extend(custom_sensors)

        _LOGGER.info("Total entities collected: %d", len(entities))
        return entities

    coordinator = hass.data[DOMAIN][entry.entry_id][SERVICE_COORDINATOR]
    api = hass.data[DOMAIN][entry.entry_id][SERVICE_API]

    # Collect entities synchronously
    entities = await hass.async_add_executor_job(gather_entities, coordinator, api)

    # Create fuel consumption total sensor if fuelStream is available.
    # Source entity_id is resolved later in async_added_to_hass (after
    # all entities are registered in HA) to avoid a race condition.
    if (
        coordinator.data
        and (coordinator.data.get("regParams") or {}).get(SENSOR_FUEL_STREAM)
        is not None
    ):
        fuel_sensor = FuelConsumptionTotalSensor(hass, api)
        entities.append(fuel_sensor)
        hass.data[DOMAIN][entry.entry_id][SERVICE_FUEL_SENSOR] = fuel_sensor
        _LOGGER.info("Created FuelConsumptionTotalSensor")
    else:
        _LOGGER.info(
            "%s not available, FuelConsumptionTotalSensor will not be created",
            SENSOR_FUEL_STREAM,
        )

    # Add entities to Home Assistant
    async_add_entities(entities)
    _LOGGER.info("Entities successfully added to Home Assistant")
    return True
