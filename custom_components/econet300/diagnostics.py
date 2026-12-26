"""Diagnostics for the ecoNET300 integration."""

from __future__ import annotations

from collections.abc import Awaitable
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.loader import async_get_integration

from .api import Econet300Api
from .const import DOMAIN, SENSITIVE_PARAM_KEYS, SERVICE_API, SERVICE_COORDINATOR

# Data to redact from diagnostics. Shares a single source of truth with the
# sensor-creation filter so sensitive keys can never leak via either path.
TO_REDACT = sorted(SENSITIVE_PARAM_KEYS)

REDACTED = "**REDACTED**"
IPV4_ADDRESS = re.compile(r"\d{1,3}(?:\.\d{1,3}){3}")
MIN_DEVICE_ID_LENGTH = 20

# Shorter values under sensitive keys (for example "0") also occur as ordinary
# values elsewhere, so they are only redacted under their own key.
MIN_SECRET_VALUE_LENGTH = 4


def _looks_like_device_id(value: str) -> bool:
    """Return True for a UID or serial number: upper-case letters and digits."""
    if len(value) < MIN_DEVICE_ID_LENGTH:
        return False
    if not value.isalnum() or not value.isupper():
        return False
    return any(char.isdigit() for char in value)


def _is_sensitive_value(value: str, secrets: set[str]) -> bool:
    """Return True for a known secret, an IPv4 address or a device ID."""
    if value in secrets:
        return True
    if IPV4_ADDRESS.fullmatch(value):
        return True
    return _looks_like_device_id(value)


def _collect_secret_values(data: Any, to_redact: list[str]) -> set[str]:
    """Return the strings stored under sensitive keys anywhere in the data."""
    secrets: set[str] = set()
    if isinstance(data, dict):
        for key, value in data.items():
            is_secret_string = key in to_redact and isinstance(value, str)
            if is_secret_string and len(value) >= MIN_SECRET_VALUE_LENGTH:
                secrets.add(value)
            else:
                secrets |= _collect_secret_values(value, to_redact)
    elif isinstance(data, list):
        for item in data:
            secrets |= _collect_secret_values(item, to_redact)
    return secrets


def _redact_values(data: Any, to_redact: list[str], secrets: set[str]) -> Any:
    """Redact sensitive keys and sensitive values under any key."""
    if isinstance(data, dict):
        redacted: dict[str, Any] = {}
        for key, value in data.items():
            if key in to_redact:
                redacted[key] = REDACTED
            else:
                redacted[key] = _redact_values(value, to_redact, secrets)
        return redacted
    if isinstance(data, list):
        return [_redact_values(item, to_redact, secrets) for item in data]
    if isinstance(data, str) and _is_sensitive_value(data, secrets):
        return REDACTED
    return data


def _redact_data(data: Any, to_redact: list[str]) -> Any:
    """Redact sensitive data from a dictionary or list.

    Values are also redacted where they are not under a sensitive key: the
    editParams ``informationParams`` of heat pump controllers show a UID or
    serial number, the IP address and the gateway under plain menu numbers.
    """
    secrets = _collect_secret_values(data, to_redact)
    return _redact_values(data, to_redact, secrets)


def _snapshot_extended_fetch_result(value: Any, error: BaseException | None) -> Any:
    """Normalize one extended endpoint result for JSON diagnostics."""
    if error is not None:
        return {"_ha_diagnostics_fetch_failed": repr(error)}
    if value is not None:
        return value
    return {
        "_ha_diagnostics_unavailable": True,
        "_note": "null response, HTTP error, or endpoint not supported on this module",
    }


async def async_collect_extended_endpoint_snapshots(
    api: Econet300Api,
) -> dict[str, Any]:
    """Fetch optional RM and legacy endpoints for troubleshooting (matches fixture coverage).

    Each key mirrors data used under ``tests/fixtures/*/`` (rmParamsNames.json, etc.).
    Failures are isolated per endpoint so one timeout does not hide the rest.
    """
    specs: list[tuple[str, Awaitable[Any]]] = [
        ("edit_params", api.fetch_edit_params()),
        ("rm_params_names", api.fetch_rm_params_names("en")),
        ("rm_params_data", api.fetch_rm_params_data()),
        ("rm_params_descs", api.fetch_rm_params_descs("en")),
        ("rm_params_enums", api.fetch_rm_params_enums("en")),
        ("rm_params_units_names", api.fetch_rm_params_units_names()),
        ("rm_structure", api.fetch_rm_structure("en")),
        ("rm_current_data_params", api.fetch_rm_current_data_params("en")),
        ("rm_langs", api.fetch_rm_langs()),
        ("rm_existing_langs", api.fetch_rm_existing_langs()),
        ("rm_locks_names", api.fetch_rm_locks_names("en")),
        ("rm_alarms_names", api.fetch_rm_alarms_names("en")),
    ]

    out: dict[str, Any] = {}
    for key, awaitable in specs:
        err: BaseException | None = None
        result: Any = None
        try:
            result = await awaitable
        except Exception as e:  # noqa: BLE001 — isolate failures per endpoint for diagnostics
            err = e
        out[key] = _snapshot_extended_fetch_result(result, err)

    # Raw probes — capture status + body (including error payloads) for endpoints
    # the integration does NOT consume but that help identify protocol/controller
    # variants (e.g. heat-pump gm3_pomp vs pellet boiler). See issue #231.
    out["raw_probes"] = await async_collect_raw_endpoint_probes(api)

    return out


# Endpoints (or parts of them) the integration does not use, but whose response
# shape (or error payload) is useful for triage. Keep this list short and readable.
RAW_PROBE_ENDPOINTS: tuple[tuple[str, str, bool], ...] = (
    # (probe_key, endpoint_path, with_uid)
    ("rm_device_list", "rmDeviceList", False),
    ("rm_current_data_object", "rmCurrentDataObject", False),
    ("legacy_sys", "sys", False),
    ("rm_params_data_no_uid", "rmParamsData", False),
    # The integration keeps only "curr"; tilesParams and schemaParams have values
    # that are not in "curr" on some heat pumps (#286).
    ("reg_params_full", "regParams", False),
)


async def _probe_one_raw_endpoint(
    api: Econet300Api,
    endpoint: str,
    *,
    timeout_sec: float,
    with_uid: bool,
) -> dict[str, Any]:
    """Run a single raw probe and never raise — return the error in the result dict."""
    try:
        return await api.fetch_raw_endpoint(
            endpoint, timeout_sec=timeout_sec, with_uid=with_uid
        )
    except Exception as e:  # noqa: BLE001 — diagnostics must isolate failures
        return {"status": None, "body": None, "error": repr(e)}


async def async_collect_raw_endpoint_probes(
    api: Econet300Api,
    *,
    timeout_sec: float = 5.0,
) -> dict[str, Any]:
    """Probe diagnostic-only endpoints, preserving status + body for each result.

    Unlike :func:`async_collect_extended_endpoint_snapshots`, this never collapses
    a non-200 response to ``None`` — the device's error string is exactly what we
    need to identify protocol/controller variants in user reports.
    """
    return {
        key: await _probe_one_raw_endpoint(
            api, endpoint, timeout_sec=timeout_sec, with_uid=with_uid
        )
        for key, endpoint, with_uid in RAW_PROBE_ENDPOINTS
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    try:
        # Get integration version
        try:
            integration = await async_get_integration(hass, entry.domain)
            integration_version = (
                str(integration.version) if integration.version else "unknown"
            )
        except (ImportError, ValueError, KeyError):
            integration_version = "unknown"

        coordinator_data = {}
        api_info = {}
        connection_status = {}

        # Get integration data if available
        if entry.entry_id in hass.data.get(DOMAIN, {}):
            integration_data = hass.data[DOMAIN][entry.entry_id]
            coordinator = integration_data.get(SERVICE_COORDINATOR)
            api = integration_data.get(SERVICE_API)

            # Get coordinator data
            if coordinator:
                try:
                    coordinator_data = {
                        "last_update_success": getattr(
                            coordinator, "last_update_success", None
                        ),
                        "last_update_time": coordinator.last_update_time.isoformat()
                        if hasattr(coordinator, "last_update_time")
                        and coordinator.last_update_time
                        else None,
                        "data": getattr(coordinator, "data", None) or {},
                    }
                except (AttributeError, TypeError, ValueError) as e:
                    coordinator_data = {
                        "error": f"Failed to get coordinator data: {e!s}"
                    }

            # Get API information
            if api:
                try:
                    api_info = {
                        "host": getattr(api, "host", None),
                        "uid": getattr(api, "uid", None),
                        "model_id": getattr(api, "model_id", None),
                        "sw_rev": getattr(api, "sw_rev", None),
                        "hw_ver": getattr(api, "hw_ver", None),
                    }
                except (AttributeError, TypeError, ValueError) as e:
                    api_info = {"error": f"Failed to get API info: {e!s}"}

                # Raw coordinator-style endpoints + extended RM/editParams (fixture parity)
                try:
                    api_endpoint_data = {
                        "sys_params": await api.fetch_sys_params(),
                        "reg_params": await api.fetch_reg_params(),
                        "reg_params_data": await api.fetch_reg_params_data(),
                        "param_edit_data": await api.fetch_param_edit_data(),
                        "extended_endpoints": await async_collect_extended_endpoint_snapshots(
                            api
                        ),
                    }
                except (
                    AttributeError,
                    TypeError,
                    ValueError,
                    KeyError,
                    ConnectionError,
                    TimeoutError,
                ) as e:
                    api_endpoint_data = {
                        "error": f"Failed to fetch API endpoint data: {e!s}"
                    }
            else:
                api_endpoint_data = {"error": "API not available"}

        # Get connection status
        try:
            connection_status = {
                "entry_state": entry.state.value
                if hasattr(entry.state, "value")
                else str(entry.state),
                "disabled_by": entry.disabled_by.value
                if entry.disabled_by and hasattr(entry.disabled_by, "value")
                else str(entry.disabled_by),
                "pref_disable_new_entities": getattr(
                    entry, "pref_disable_new_entities", None
                ),
                "pref_disable_polling": getattr(entry, "pref_disable_polling", None),
            }
        except (AttributeError, TypeError, ValueError) as e:
            connection_status = {"error": f"Failed to get connection status: {e!s}"}

        return {
            "integration_version": integration_version,
            "entry_data": _redact_data(dict(entry.data), TO_REDACT),
            "entry_options": getattr(entry, "options", {}),
            "connection_status": connection_status,
            "api_info": _redact_data(api_info, TO_REDACT),
            "coordinator_data": _redact_data(coordinator_data, TO_REDACT),
            "api_endpoint_data": _redact_data(api_endpoint_data, TO_REDACT),
        }
    except (AttributeError, TypeError, ValueError, KeyError) as e:
        return {
            "error": f"Failed to get config entry diagnostics: {e!s}",
            "entry_data": _redact_data(dict(entry.data), TO_REDACT),
        }


async def async_get_device_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry, device: DeviceEntry
) -> dict[str, Any]:
    """Return diagnostics for a device."""
    try:
        # Get integration version
        try:
            integration = await async_get_integration(hass, entry.domain)
            integration_version = (
                str(integration.version) if integration.version else "unknown"
            )
        except (ImportError, ValueError, KeyError):
            integration_version = "unknown"

        device_data = {}

        # Get device information
        try:
            device_data = {
                "device_id": device.id,
                "name": device.name,
                "manufacturer": device.manufacturer,
                "model": device.model,
                "sw_version": device.sw_version,
                "hw_version": device.hw_version,
                "identifiers": list(device.identifiers),
                "connections": list(device.connections),
                "suggested_area": device.suggested_area,
                "disabled_by": device.disabled_by.value
                if device.disabled_by and hasattr(device.disabled_by, "value")
                else str(device.disabled_by),
            }
        except (AttributeError, TypeError, ValueError) as e:
            device_data = {"error": f"Failed to get device info: {e!s}"}

        # Get entities associated with this device
        entity_data: dict[str, Any] = {"entity_count": 0, "entities": []}
        try:
            entity_registry = er.async_get(hass)
            device_entities = [
                entity_registry.async_get(entity_id)
                for entity_id in entity_registry.entities
                if entity_registry.entities[entity_id].device_id == device.id
            ]

            entity_data["entity_count"] = len(device_entities)

            for entity in device_entities:
                if entity is None:
                    continue

                # Get current entity state
                entity_state = hass.states.get(entity.entity_id)
                current_value = None
                unit_of_measurement = None
                attributes = {}

                if entity_state:
                    current_value = entity_state.state
                    unit_of_measurement = entity_state.attributes.get(
                        "unit_of_measurement"
                    )
                    # Get key attributes (limit to avoid too much data)
                    key_attributes = [
                        "device_class",
                        "state_class",
                        "friendly_name",
                        "icon",
                        "entity_category",
                        "last_updated",
                        "last_changed",
                    ]
                    attributes = {
                        attr: entity_state.attributes.get(attr)
                        for attr in key_attributes
                        if entity_state.attributes.get(attr) is not None
                    }

                entity_info = {
                    "entity_id": entity.entity_id,
                    "name": entity.name,
                    "platform": entity.platform,
                    "disabled_by": entity.disabled_by.value
                    if entity.disabled_by and hasattr(entity.disabled_by, "value")
                    else str(entity.disabled_by),
                    "current_value": current_value,
                    "unit_of_measurement": unit_of_measurement,
                    "attributes": attributes,
                }
                entities_list = entity_data["entities"]
                if isinstance(entities_list, list):
                    entities_list.append(entity_info)
        except (AttributeError, TypeError, ValueError, KeyError, ImportError) as e:
            entity_data = {"error": f"Failed to get entity info: {e!s}"}

        # Get current data for this device from coordinator
        coordinator_data = {}
        try:
            if entry.entry_id in hass.data.get(DOMAIN, {}):
                integration_data = hass.data[DOMAIN][entry.entry_id]
                coordinator = integration_data.get(SERVICE_COORDINATOR)

                if coordinator and coordinator.data:
                    # Filter data relevant to this device
                    device_uid = device.identifiers
                    if device_uid:
                        # Get the UID from device identifiers
                        device_uid_str = (
                            next(iter(device_uid))[1] if device_uid else None
                        )
                        if device_uid_str:
                            coordinator_data = {
                                "device_uid": device_uid_str,
                                "last_update": coordinator.last_update_time.isoformat()
                                if hasattr(coordinator, "last_update_time")
                                and coordinator.last_update_time
                                else None,
                                "data_available": bool(coordinator.data),
                            }
        except (AttributeError, TypeError, ValueError, KeyError) as e:
            coordinator_data = {"error": f"Failed to get coordinator data: {e!s}"}

        # Get raw API endpoint data for troubleshooting
        api_endpoint_data = {}
        try:
            if entry.entry_id in hass.data.get(DOMAIN, {}):
                integration_data = hass.data[DOMAIN][entry.entry_id]
                api = integration_data.get(SERVICE_API)

                if api:
                    try:
                        api_endpoint_data = {
                            "sys_params": await api.fetch_sys_params(),
                            "reg_params": await api.fetch_reg_params(),
                            "reg_params_data": await api.fetch_reg_params_data(),
                            "param_edit_data": await api.fetch_param_edit_data(),
                            "extended_endpoints": await async_collect_extended_endpoint_snapshots(
                                api
                            ),
                        }
                    except (
                        AttributeError,
                        TypeError,
                        ValueError,
                        KeyError,
                        ConnectionError,
                        TimeoutError,
                    ) as e:
                        api_endpoint_data = {
                            "error": f"Failed to fetch API endpoint data: {e!s}"
                        }
        except (AttributeError, TypeError, ValueError, KeyError) as e:
            api_endpoint_data = {"error": f"Failed to get API endpoint data: {e!s}"}

    except (AttributeError, TypeError, ValueError, KeyError) as e:
        return {
            "error": f"Failed to get device diagnostics: {e!s}",
            "device_info": {"device_id": device.id if device else "unknown"},
        }
    else:
        return {
            "integration_version": integration_version,
            "device_info": _redact_data(device_data, TO_REDACT),
            "entity_info": entity_data,
            "coordinator_data": _redact_data(coordinator_data, TO_REDACT),
            "api_endpoint_data": _redact_data(api_endpoint_data, TO_REDACT),
        }
