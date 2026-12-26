"""Common code for econet300 integration."""

from __future__ import annotations

import asyncio
import copy
from datetime import timedelta
import logging
import time
from typing import Any

import aiohttp
from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.issue_registry import (
    IssueSeverity,
    async_create_issue,
    async_delete_issue,
)
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ApiError, AuthError, Econet300Api
from .common_functions import (
    is_ecomax360i_controller,
    is_ecomax_em_controller,
    is_ecosol_controller,
    is_ecoster_connected,
)
from .const import (
    CONF_DEVICE_GROUPING,
    CONF_POLL_EDIT_PARAMS,
    CONF_POLL_REG_PARAMS,
    CONF_POLL_SYS_PARAMS,
    CONSECUTIVE_FAILURES_THRESHOLD,
    DEFAULT_DEVICE_GROUPING,
    DEFAULT_POLL_EDIT_PARAMS,
    DEFAULT_POLL_REG_PARAMS,
    DEFAULT_POLL_SYS_PARAMS,
    DEVICE_GROUPING_SINGLE,
    DOMAIN,
    EDIT_PARAM_TEMPERATURE_SETPOINTS,
    EDIT_PARAMS_CONFIRM_DELAY_SEC,
    EDIT_PARAMS_RETRY_DELAYS_SEC,
    EDIT_PARAMS_SHORT_TIMEOUT_SEC,
    REG_PARAMS_RETRY_DELAY_SEC,
    RM_ADDITIONAL_DATASET_KEYS,
    RM_CORE_DATASET_KEYS,
    RM_PROBE_RETRY_DELAYS_SEC,
    RM_PROBE_RETRY_INTERVAL_SEC,
    STALE_AFTER_SECONDS,
    UPDATE_TIMEOUT_FIRST_SEC,
    UPDATE_TIMEOUT_SEC,
)

_LOGGER = logging.getLogger(__name__)


def skip_params_edits(sys_params: dict[str, Any] | None) -> bool:
    """Determine whether paramsEdits should be skipped based on controllerID."""
    if sys_params is None:
        return False
    controller_id = sys_params.get("controllerID")

    unsupported_controllers = {
        "ecoMAX360i",
        "ecoSter",
        "SControl MK1",
    }

    if is_ecosol_controller(controller_id) or controller_id in unsupported_controllers:
        _LOGGER.debug(
            "Skipping paramsEdits due to controllerID: %s (endpoint not supported)",
            controller_id,
        )
        return True

    return False


def skip_edit_params(
    sys_params: dict[str, Any] | None, *, rm_supported: bool | None
) -> bool:
    """Determine whether editParams should be skipped.

    ecoMAX360i exposes its editable parameters there. Legacy ``em`` ecoMAX
    controllers without RM (ecoMAXX800R3, ...) use it for their writable
    temperature setpoints. Controllers with RM keep their current endpoints
    and only need ``editParams`` for a connected ecoSTER panel (``STER_*``).

    Only a definitive ``rm_supported is True`` skips the endpoint. ``False``
    and the inconclusive ``None`` both read it, so a pending probe cannot hide
    the legacy setpoints.
    """
    if sys_params is None:
        return True
    if is_ecomax360i_controller(sys_params.get("controllerID")):
        return False
    if is_ecomax_em_controller(sys_params) and rm_supported is not True:
        return False
    return not is_ecoster_connected(sys_params)


def _index_menu_limits(
    editable_params: dict[str, Any],
) -> dict[str, tuple[float, float, float]]:
    """Return ``(min, max, step)`` per parameter id from ``editableParams``.

    ``editableParams`` is keyed by menu item, not by parameter id. Each item is
    ``[param_id, unit, visible]``, optionally followed by ``min, max, step``.
    The ecoNET app prefers these limits over ``minv``/``maxv``/``mult`` in
    ``data``. A parameter can sit in several menus, all with the same limits.
    """
    limits: dict[str, tuple[float, float, float]] = {}
    for item in editable_params.values():
        if not isinstance(item, list) or len(item) < 6:
            continue
        try:
            native_min, native_max, native_step = (float(v) for v in item[3:6])
        except (TypeError, ValueError):
            continue
        if native_max > native_min and native_step > 0:
            limits.setdefault(str(item[0]), (native_min, native_max, native_step))
    return limits


def _guess_step(*numbers: float | None) -> float:
    """Return 0.1 if any of the numbers has decimals, otherwise 1.0."""
    has_decimals = any(
        number is not None and not float(number).is_integer() for number in numbers
    )
    return 0.1 if has_decimals else 1.0


def build_edit_param_catalog(
    edit_params: dict[str, Any] | None,
    *,
    include_keys: set[str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Build a normalized writable-parameter catalog from /econet/editParams.

    ``include_keys`` limits the catalog to the given parameter ids. Legacy
    ``em`` ecoMAX controllers only expose temperature setpoints as user
    controls, while ecoMAX360i uses the full catalog.
    """
    data = (edit_params or {}).get("data", {}) or {}
    menu_limits = _index_menu_limits(
        (edit_params or {}).get("editableParams", {}) or {}
    )
    catalog: dict[str, dict[str, Any]] = {}

    for pid, entry in data.items():
        pid_key = str(pid)
        if include_keys is not None and pid_key not in include_keys:
            continue
        try:
            if not isinstance(entry, dict):
                continue
            editable = bool(entry.get("edit"))
            name = (
                EDIT_PARAM_TEMPERATURE_SETPOINTS.get(pid_key)
                or entry.get("name")
                or f"Param {pid}"
            )
            value = entry.get("value")

            if not editable:
                continue
            if not isinstance(value, (int, float)):
                continue

            unit_code = entry.get("unit", 0)
            unit = None
            lname = str(name).lower()
            is_known_setpoint = pid_key in EDIT_PARAM_TEMPERATURE_SETPOINTS
            is_temperature = (
                unit_code == 1
                or is_known_setpoint
                or "temp" in lname
                or "setpoint" in lname
            )
            if is_temperature:
                unit = "°C"

            minv = entry.get("minv")
            maxv = entry.get("maxv")
            has_explicit_limits = False
            native_min = None
            native_max = None
            native_step = None

            if (
                isinstance(minv, (int, float))
                and isinstance(maxv, (int, float))
                and maxv > minv
            ):
                native_min = float(minv)
                native_max = float(maxv)
                has_explicit_limits = True

            menu = menu_limits.get(pid_key)
            if menu is not None:
                native_min, native_max, native_step = menu
                has_explicit_limits = True

            if native_step is None:
                mult = entry.get("mult")
                if isinstance(mult, (int, float)) and 0 < mult < 1:
                    native_step = float(mult)
                else:
                    native_step = _guess_step(value, native_min, native_max)

            if native_min is not None and native_max is not None:
                try:
                    fval = float(value)
                    native_min = min(native_min, fval)
                    native_max = max(native_max, fval)
                except (TypeError, ValueError):
                    pass

            kind = "number"
            options: list[str] | None = None
            expose_number = False
            # Only the known temperature setpoints must stay numbers. The rest
            # of the full ecoMAX360i catalog keeps its select/switch kinds.
            if (
                not is_known_setpoint
                and native_min is not None
                and native_max is not None
            ):
                if (
                    has_explicit_limits
                    and native_min == 0
                    and native_max == 1
                    and native_step in (1, 1.0)
                ):
                    kind = "switch"
                elif (
                    has_explicit_limits
                    and native_step in (1, 1.0)
                    and native_max.is_integer()
                    and native_min.is_integer()
                ):
                    span = int(native_max) - int(native_min)
                    if 0 <= span <= 20:
                        kind = "select"
                        options = [
                            str(v) for v in range(int(native_min), int(native_max) + 1)
                        ]
            elif not is_known_setpoint and value in (0, 1):
                kind = "switch"
                expose_number = True
                native_min = 0.0
                native_max = max(10.0, float(value))
                native_step = 1.0

            catalog[pid_key] = {
                "id": str(pid),
                "name": str(name),
                "value": float(value) if isinstance(value, float) else int(value),
                "editable": True,
                "unit": unit,
                "unit_code": unit_code,
                "min": native_min,
                "max": native_max,
                "step": native_step,
                "kind": kind,
                "options": options or [],
                "expose_number": expose_number,
            }
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Skipping malformed editParam %s", pid, exc_info=True)
            continue

    return catalog


class EconetDataCoordinator(DataUpdateCoordinator):
    """Econet data coordinator to handle data updates."""

    # Set by async_setup_entry() once the controller device is registered.
    controller_device_id: str | None = None

    def __init__(
        self,
        hass,
        api: Econet300Api,
        config_entry: ConfigEntry,
        options: dict[str, Any] | None = None,
    ) -> None:
        """Initialize coordinator."""
        options = options or {}
        self._poll_reg_params = int(
            options.get(CONF_POLL_REG_PARAMS, DEFAULT_POLL_REG_PARAMS)
        )
        self._poll_sys_params = int(
            options.get(CONF_POLL_SYS_PARAMS, DEFAULT_POLL_SYS_PARAMS)
        )
        self._poll_edit_params = int(
            options.get(CONF_POLL_EDIT_PARAMS, DEFAULT_POLL_EDIT_PARAMS)
        )
        self._device_grouping = options.get(
            CONF_DEVICE_GROUPING, DEFAULT_DEVICE_GROUPING
        )

        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN}_data_coordinator",
            update_interval=timedelta(seconds=max(5, self._poll_reg_params)),
        )
        self._api = api
        self._config_entry = config_entry
        self._options = options
        self._consecutive_failures = 0
        self._rm_supported: bool | None = None
        self._rm_probe_last_attempt: float = 0.0
        self._rm_probe_failures: int = 0
        self._rm_setup_unknown: bool = False
        self._first_update_done: bool = False
        self._last_success_ts: float = 0.0
        self._last_failure_ts: float = 0.0
        self._last_error: str = ""
        self._sys_params_last_fetch: float = 0.0
        self._edit_params_last_fetch: float = 0.0
        self._edit_params_last_attempt: float = 0.0
        self._edit_params_confirm_at: float = 0.0
        self._edit_params_force_refresh = True
        self._edit_params_failures = 0

    def has_sys_data(self, key: str) -> bool:
        """Check if data key is present in sysParams."""
        if self.data is None:
            return False
        return key in (self.data.get("sysParams") or {})

    def has_reg_data(self, key: str) -> bool:
        """Check if data key is present in regParams."""
        if self.data is None:
            return False
        return key in (self.data.get("regParams") or {})

    def has_param_edit_data(self, key: str) -> bool:
        """Check if parameter edit data key is present in paramsEdits."""
        if self.data is None:
            return False
        return key in (self.data.get("paramsEdits") or {})

    @property
    def single_device_tree(self) -> bool:
        """Return True when all entities should share one device."""
        return self._device_grouping == DEVICE_GROUPING_SINGLE

    def force_edit_params_refresh(self) -> None:
        """Force editParams refresh on the next coordinator update."""
        self._edit_params_force_refresh = True

    def store_edit_param_write(self, key: str, value: float) -> None:
        """Keep a written editParams value until editParams is read again.

        The controller applies the write after several seconds, so editParams
        is read again after EDIT_PARAMS_CONFIRM_DELAY_SEC instead of right away.
        """
        entry = ((self.data or {}).get("editParams") or {}).get(key)
        if isinstance(entry, dict):
            entry["value"] = value
        self._edit_params_confirm_at = time.time() + EDIT_PARAMS_CONFIRM_DELAY_SEC
        _LOGGER.debug(
            "Stored %s=%s, reading editParams again in %d s",
            key,
            value,
            EDIT_PARAMS_CONFIRM_DELAY_SEC,
        )

    def _edit_params_fetch_due(
        self, edit_params_full: dict[str, Any], now: float, is_ecomax360i: bool
    ) -> bool:
        """Return True when editParams should be requested in this update.

        On controllers other than ecoMAX360i, attempts before the first answer
        follow EDIT_PARAMS_RETRY_DELAYS_SEC and stop after the last delay.
        """
        if not edit_params_full and not is_ecomax360i:
            failures = self._edit_params_failures
            if failures == 0:
                return True
            if failures > len(EDIT_PARAMS_RETRY_DELAYS_SEC):
                return False
            delay = EDIT_PARAMS_RETRY_DELAYS_SEC[failures - 1]
            return now - self._edit_params_last_attempt >= delay

        if self._edit_params_confirm_at:
            # A setpoint was just written; an earlier read returns the old value.
            return now >= self._edit_params_confirm_at

        # poll_edit_params <= 0 disables interval polling: only fetch on an
        # explicit force-refresh or once to populate an empty catalog (never
        # unconditionally on every cycle).
        interval_due = (
            self._poll_edit_params > 0
            and (now - self._edit_params_last_fetch) >= self._poll_edit_params
        )
        return self._edit_params_force_refresh or not edit_params_full or interval_due

    def _log_edit_params_retry(self) -> None:
        """Log when editParams is retried, or that attempts have stopped."""
        failures = self._edit_params_failures
        if failures > len(EDIT_PARAMS_RETRY_DELAYS_SEC):
            _LOGGER.info(
                "editParams not available after %d attempts, "
                "not requesting it until the integration is reloaded",
                failures,
            )
            return
        _LOGGER.debug(
            "editParams not available, retrying in %d s",
            EDIT_PARAMS_RETRY_DELAYS_SEC[failures - 1],
        )

    async def _resolve_rm_support(self, now: float) -> bool | None:
        """Resolve RM support, retrying inconclusive probe results.

        A ``True``/``False`` probe result is definitive and cached for the
        config entry. ``None`` means a timeout, transport error, rate limit or
        server error: it is returned as unknown so callers can avoid treating
        an RM controller as legacy. Unknown results are rechecked later.
        """
        first_attempt = self._rm_probe_last_attempt == 0.0
        if (
            not first_attempt
            and (now - self._rm_probe_last_attempt) < RM_PROBE_RETRY_INTERVAL_SEC
        ):
            # Avoid probing a flaky endpoint on every poll.
            return None

        delays = RM_PROBE_RETRY_DELAYS_SEC if first_attempt else (0,)
        attempts = 0
        was_inconclusive = self._rm_probe_failures > 0
        for delay in delays:
            if delay:
                await asyncio.sleep(delay)
            result = await self._api.probe_rm_support()
            self._rm_probe_last_attempt = time.time()
            if result is not None:
                self._rm_supported = result
                self._rm_probe_failures = 0
                if not result:
                    _LOGGER.info("RM endpoint not available, skipping merged data")
                return result
            attempts += 1
            self._rm_probe_failures += 1
            _LOGGER.debug(
                "RM probe inconclusive (attempt %d), retrying",
                self._rm_probe_failures,
            )

        if was_inconclusive:
            _LOGGER.debug(
                "RM probe still inconclusive after %d more attempts", attempts
            )
        else:
            _LOGGER.info(
                "RM probe inconclusive after %d attempts; trying the RM path "
                "until it can be rechecked",
                attempts,
            )
        return None

    def _track_rm_setup_resolution(self, rm_supported: bool | None) -> None:
        """Reload once when an inconclusive startup probe resolves.

        ``async_config_entry_first_refresh()`` runs before the platforms are
        set up, so an unknown probe chooses a provisional entity set. When the
        probe later becomes definitive, a reload recreates the correct one.
        """
        if not self._first_update_done:
            self._rm_setup_unknown = rm_supported is None
            return
        if not (self._rm_setup_unknown and self._rm_supported is not None):
            return
        self._rm_setup_unknown = False
        _LOGGER.info(
            "RM support resolved after an inconclusive startup probe; "
            "reloading the integration to refresh entities"
        )
        if self.hass is not None:
            self.hass.config_entries.async_schedule_reload(self._config_entry.entry_id)

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from API endpoint."""
        _LOGGER.debug("Fetching data from API")

        last_data: dict[str, Any] = self.data or {}
        first_update = not self._first_update_done
        timeout = UPDATE_TIMEOUT_FIRST_SEC if first_update else UPDATE_TIMEOUT_SEC

        try:
            async with asyncio.timeout(timeout):
                now = time.time()

                sys_params = last_data.get("sysParams") or {}
                if (
                    not sys_params
                    or (now - self._sys_params_last_fetch) >= self._poll_sys_params
                ):
                    sys_params = await self._api.fetch_sys_params()
                    if not isinstance(sys_params, dict) or not sys_params:
                        raise ApiError("sysParams endpoint returned no usable data")  # noqa: TRY301 — reuse the ApiError keep-last-data path
                    self._sys_params_last_fetch = now

                # Resolve RM support before anything that depends on it. Keep
                # the value local so skip_edit_params and the catalog gate
                # cannot accidentally run before the probe.
                rm_supported = self._rm_supported
                if rm_supported is None:
                    rm_supported = await self._resolve_rm_support(now)
                self._track_rm_setup_resolution(rm_supported)

                if sys_params is None or skip_params_edits(sys_params):
                    params_edits = {}
                else:
                    params_edits = await self._api.fetch_param_edit_data()
                    if not isinstance(params_edits, dict):
                        params_edits = {}

                reg_params = await self._fetch_reg_params()
                reg_params_received_at = time.time()

                reg_params_data = await self._api.fetch_reg_params_data()
                if not isinstance(reg_params_data, dict):
                    reg_params_data = last_data.get("regParamsData") or {}

                edit_params_full = last_data.get("editParamsFull") or {}
                edit_params_data = last_data.get("editParams") or {}
                information_params = last_data.get("informationParams") or {}

                is_ecomax360i = is_ecomax360i_controller(sys_params.get("controllerID"))
                is_ecomax_em = is_ecomax_em_controller(sys_params)
                if skip_edit_params(sys_params, rm_supported=rm_supported):
                    edit_params_full = {}
                    edit_params_data = {}
                    information_params = {}
                elif self._edit_params_fetch_due(edit_params_full, now, is_ecomax360i):
                    # Legacy em controllers need editParams for their setpoints
                    # and ecoSTER controllers for the panel setpoints, so a
                    # module without the endpoint must not stall the update.
                    timeout_sec = (
                        None if is_ecomax360i else EDIT_PARAMS_SHORT_TIMEOUT_SEC
                    )
                    try:
                        raw = await self._api.fetch_edit_params(timeout_sec=timeout_sec)
                        if isinstance(raw, dict) and raw:
                            edit_params_full = copy.deepcopy(raw)
                            edit_params_data = edit_params_full.get("data") or {}
                            information_params = (
                                edit_params_full.get("informationParams") or {}
                            )
                            self._edit_params_last_fetch = now
                            self._edit_params_failures = 0
                            _LOGGER.debug(
                                "editParams read: %d parameters", len(edit_params_data)
                            )
                        else:
                            self._edit_params_failures += 1
                    except (ApiError, asyncio.TimeoutError, ClientError) as err:
                        self._edit_params_failures += 1
                        _LOGGER.warning(
                            "Failed to refresh editParams, keeping last data: %s",
                            err,
                        )
                    self._edit_params_last_attempt = now
                    self._edit_params_confirm_at = 0.0
                    self._edit_params_force_refresh = False
                    if not edit_params_full and not is_ecomax360i:
                        self._log_edit_params_retry()

                # An inconclusive probe must not hide RM entities: try the RM
                # path for True and for the unknown None case.
                rm_fetch = rm_supported is not False
                if rm_fetch:
                    rm_data = await self._fetch_rm_endpoint_data()
                    merged_data = None
                    try:
                        merged_data = await self._api.fetch_merged_rm_data(
                            sys_params=sys_params,
                        )
                    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
                        _LOGGER.warning(
                            "Failed to fetch merged parameter data in coordinator: %s",
                            e,
                        )
                else:
                    rm_data = {}
                    merged_data = None

                # ecoMAX360i gets the full generic editParams catalog. Legacy
                # ``em`` ecoMAX controllers without RM get only the temperature
                # setpoints, which are their only writable controls. Controllers
                # with RM data use mergedData and keep ``rmCurrNewParam``. While
                # the probe is inconclusive, build the legacy catalog only when
                # RM data is not available either.
                merged_parameters = (
                    (merged_data or {}).get("parameters") or {}
                    if isinstance(merged_data, dict)
                    else {}
                )
                edit_catalog: dict[str, dict[str, Any]] = {}
                if is_ecomax360i:
                    edit_catalog = build_edit_param_catalog(edit_params_full)
                elif is_ecomax_em and (
                    rm_supported is False
                    or (rm_supported is None and not merged_parameters)
                ):
                    edit_catalog = build_edit_param_catalog(
                        edit_params_full,
                        include_keys=set(EDIT_PARAM_TEMPERATURE_SETPOINTS),
                    )
                if not params_edits:
                    params_edits = {
                        pid: info.get("value") for pid, info in edit_catalog.items()
                    }

                self._first_update_done = True
                self._last_success_ts = reg_params_received_at
                self._last_error = ""
                self._on_successful_update()

                result = {
                    "sysParams": copy.deepcopy(sys_params),
                    "regParams": copy.deepcopy(reg_params),
                    "tilesParams": copy.deepcopy(self._api.tiles_params),
                    "regParamsData": copy.deepcopy(reg_params_data),
                    "paramsEdits": copy.deepcopy(params_edits),
                    "editParams": copy.deepcopy(edit_params_data),
                    "editParamsFull": copy.deepcopy(edit_params_full),
                    "editParamCatalog": copy.deepcopy(edit_catalog),
                    "informationParams": copy.deepcopy(information_params),
                    "rmData": rm_data,
                    "mergedData": merged_data,
                }

                # result is freshly allocated (each value already deep-copied
                # above), so _with_health can mutate it in place without copying.
                return self._with_health(result, online=True, copy_payload=False)
        except AuthError as err:
            _LOGGER.error("Authentication error: %s", err)
            raise ConfigEntryAuthFailed from err
        except ApiError as err:
            self._on_failed_update(err)
            if last_data:
                return self._with_health(last_data, online=False)
            raise UpdateFailed(f"Error communicating with API: {err}") from err
        except asyncio.TimeoutError as err:
            self._on_failed_update(err, reason=f"update timed out after {timeout}s")
            if last_data:
                return self._with_health(last_data, online=False)
            raise UpdateFailed(f"Update timed out after {timeout}s: {err}") from err
        except ClientError as err:
            self._on_failed_update(err)
            if last_data:
                return self._with_health(last_data, online=False)
            raise UpdateFailed(f"Connection failed: {err}") from err

    async def _fetch_reg_params(self) -> dict[str, Any]:
        """Fetch regParams, asking once more when the answer has no data."""
        reg_params = await self._api.fetch_reg_params()
        if isinstance(reg_params, dict) and reg_params:
            return reg_params

        _LOGGER.debug(
            "regParams returned no usable data, asking again in %ds",
            REG_PARAMS_RETRY_DELAY_SEC,
        )
        await asyncio.sleep(REG_PARAMS_RETRY_DELAY_SEC)
        reg_params = await self._api.fetch_reg_params()
        if not isinstance(reg_params, dict) or not reg_params:
            raise ApiError("regParams endpoint returned no usable data")
        return reg_params

    def _with_health(
        self, payload: dict[str, Any], *, online: bool, copy_payload: bool = True
    ) -> dict[str, Any]:
        """Add health metadata used by watchdog entities.

        ``copy_payload`` deep-copies the payload to avoid mutating live data
        (needed on the failure path, where ``payload`` is the live ``self.data``).
        The success path passes an already-fresh dict and can skip the copy.
        """
        data = copy.deepcopy(payload) if copy_payload else payload
        now = time.time()
        last_success_ts = self._last_success_ts or float(
            (data.get("_health") or {}).get("last_success_ts") or 0
        )
        stale_seconds = max(0, int(now - last_success_ts)) if last_success_ts else 0
        stale = bool(last_success_ts) and stale_seconds >= STALE_AFTER_SECONDS
        data["_health"] = {
            "online": bool(online),
            "stale": bool(stale),
            "stale_after_seconds": STALE_AFTER_SECONDS,
            "stale_seconds": stale_seconds,
            "last_success_ts": last_success_ts,
            "last_failure_ts": self._last_failure_ts,
            "consecutive_failures": self._consecutive_failures,
            "last_error": self._last_error,
            "poll_reg_params": self._poll_reg_params,
            "poll_sys_params": self._poll_sys_params,
            "poll_edit_params": self._poll_edit_params,
            "edit_params_failures": self._edit_params_failures,
            "rm_supported": getattr(self, "_rm_supported", None),
            "rm_probe_failures": getattr(self, "_rm_probe_failures", 0),
        }
        data["_ts"] = now
        return data

    def _on_successful_update(self) -> None:
        """Handle successful data update."""
        if self._consecutive_failures > 0:
            _LOGGER.info(
                "Device %s is available again after %d failed updates",
                self._config_entry.data.get("host", "unknown"),
                self._consecutive_failures,
            )
            self._consecutive_failures = 0
            async_delete_issue(
                self.hass, DOMAIN, f"connection_failed_{self._config_entry.entry_id}"
            )

    def _on_failed_update(
        self, err: Exception | None = None, reason: str | None = None
    ) -> None:
        """Handle failed data update.

        Logs once when the device becomes unavailable, at info level as the
        log-when-unavailable quality scale rule asks. Later failures in a row
        are logged at debug level; the repair issue tells the user when the
        device stays unavailable.
        """
        self._consecutive_failures += 1
        self._last_failure_ts = time.time()
        if reason is not None:
            self._last_error = reason
        elif err is not None:
            self._last_error = str(err) or err.__class__.__name__

        host = self._config_entry.data.get("host", "unknown")
        if self._consecutive_failures == 1:
            _LOGGER.info("Device %s is unavailable: %s", host, self._last_error)
        else:
            _LOGGER.debug(
                "Device %s still unavailable after %d failed updates: %s",
                host,
                self._consecutive_failures,
                self._last_error,
            )

        if self._consecutive_failures >= CONSECUTIVE_FAILURES_THRESHOLD:
            async_create_issue(
                self.hass,
                DOMAIN,
                f"connection_failed_{self._config_entry.entry_id}",
                is_fixable=True,
                # A restart resets the failure counter, so a stored issue would
                # never be deleted by _on_successful_update().
                is_persistent=False,
                severity=IssueSeverity.ERROR,
                translation_key="connection_failed",
                translation_placeholders={
                    "host": host,
                    "failures": str(self._consecutive_failures),
                },
            )

    async def _fetch_rm_endpoint_data(self) -> dict[str, Any]:
        """Fetch data from RM... endpoints for enhanced functionality."""
        rm_data: dict[str, Any] = {}

        try:
            # Calls go straight into gather. Holding the coroutines in a list
            # and awaiting them on the next line leaks them ("was never awaited")
            # when this update is cancelled while the module is offline.
            core_results = await asyncio.gather(
                self._api.fetch_rm_current_data_params(),
                self._api.fetch_rm_params_names(),
                self._api.fetch_rm_params_data(),
                self._api.fetch_rm_langs(),
                return_exceptions=True,
            )

            for index, key in enumerate(RM_CORE_DATASET_KEYS):
                result = core_results[index]
                rm_data[key] = (
                    {} if isinstance(result, Exception) or result is None else result
                )
                if isinstance(result, Exception):
                    _LOGGER.warning("Failed to fetch %s: %s", key, result)

            if rm_data.get("currentDataParams"):
                additional_results = await asyncio.gather(
                    self._api.fetch_rm_params_descs(),
                    self._api.fetch_rm_params_enums(),
                    self._api.fetch_rm_alarms_names(),
                    return_exceptions=True,
                )

                for index, key in enumerate(RM_ADDITIONAL_DATASET_KEYS):
                    result = additional_results[index]
                    rm_data[key] = (
                        {}
                        if isinstance(result, Exception) or result is None
                        else result
                    )
                    if isinstance(result, Exception):
                        _LOGGER.warning("Failed to fetch %s: %s", key, result)

            _LOGGER.debug(
                "Successfully fetched RM endpoint data: %s", list(rm_data.keys())
            )

        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
            _LOGGER.warning("Error fetching RM endpoint data: %s", e)

        return rm_data

    def has_rm_data(self, key: str) -> bool:
        """Check if RM data key is present in rmData."""
        if self.data is None or "rmData" not in self.data:
            return False
        return key in self.data["rmData"]

    def get_rm_data(self, key: str) -> dict[str, Any] | None:
        """Get RM data by key."""
        if not self.has_rm_data(key):
            return None
        return self.data["rmData"][key]
