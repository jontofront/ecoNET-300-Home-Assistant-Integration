"""Tests for coordinator health diagnostics and polling options.

Covers PR #234 hardening features:
- ``EconetDataCoordinator._with_health`` (online/stale metadata, keep-last-data)
- failure/success bookkeeping (``_on_failed_update`` / ``_on_successful_update``)
- ``EconetOnlineBinarySensor`` (connectivity diagnostic)
- ``EconetHealthSensor`` (data age / failures / last-success timestamp)
- ``polling_settings`` options-flow step (schema defaults + save/reload)
"""

import asyncio
import copy
from datetime import UTC, datetime
import time
from typing import Any, NamedTuple, cast
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch
import warnings

from aiohttp import ClientError
import pytest

from custom_components.econet300.binary_sensor import EconetOnlineBinarySensor
from custom_components.econet300.common import EconetDataCoordinator
from custom_components.econet300.config_flow import EconetOptionsFlowHandler
from custom_components.econet300.const import (
    CONF_POLL_EDIT_PARAMS,
    CONF_POLL_REG_PARAMS,
    CONF_POLL_SYS_PARAMS,
    CONSECUTIVE_FAILURES_THRESHOLD,
    DEFAULT_POLL_EDIT_PARAMS,
    DEFAULT_POLL_REG_PARAMS,
    DEFAULT_POLL_SYS_PARAMS,
    EDIT_PARAMS_CONFIRM_DELAY_SEC,
    EDIT_PARAMS_RETRY_DELAYS_SEC,
    EDIT_PARAMS_SHORT_TIMEOUT_SEC,
    RM_PROBE_RETRY_INTERVAL_SEC,
    STALE_AFTER_SECONDS,
)
from custom_components.econet300.sensor import EconetHealthSensor
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass


def _bare_coordinator(**overrides) -> EconetDataCoordinator:
    """Build a coordinator instance without running DataUpdateCoordinator.__init__.

    Only the attributes used by the pure health/bookkeeping methods are set, so
    we can exercise them without a real Home Assistant instance.
    """
    coord = object.__new__(EconetDataCoordinator)
    coord._last_success_ts = overrides.get("last_success_ts", 0.0)
    coord._last_failure_ts = overrides.get("last_failure_ts", 0.0)
    coord._consecutive_failures = overrides.get("consecutive_failures", 0)
    coord._last_error = overrides.get("last_error", "")
    coord._poll_reg_params = overrides.get("poll_reg_params", 15)
    coord._poll_sys_params = overrides.get("poll_sys_params", 300)
    coord._poll_edit_params = overrides.get("poll_edit_params", 300)
    coord._edit_params_failures = overrides.get("edit_params_failures", 0)
    return coord


def _make_api() -> MagicMock:
    """Create a mock API with the attributes entities read."""
    api = MagicMock()
    api.uid = "test-uid"
    api.model_id = "ecoMAX360i"
    api.host = "http://test"
    api.sw_rev = "1.0"
    api.hw_ver = "hw1"
    return api


# ============================================================================
# _with_health
# ============================================================================


class TestWithHealth:
    """Test the coordinator health-metadata wrapper."""

    def test_online_fresh_data_is_not_stale(self):
        now = time.time()
        coord = _bare_coordinator(last_success_ts=now)

        result = coord._with_health({"regParams": {"tempCO": 50}}, online=True)
        health = result["_health"]

        assert health["online"] is True
        assert health["stale"] is False
        assert health["stale_seconds"] < 5
        assert health["stale_after_seconds"] == STALE_AFTER_SECONDS
        assert result["regParams"] == {"tempCO": 50}
        assert "_ts" in result

    def test_includes_poll_intervals_and_failures(self):
        coord = _bare_coordinator(
            last_success_ts=time.time(),
            poll_reg_params=20,
            poll_sys_params=120,
            poll_edit_params=0,
            consecutive_failures=2,
            edit_params_failures=1,
            last_error="boom",
        )

        health = coord._with_health({}, online=False)["_health"]

        assert health["poll_reg_params"] == 20
        assert health["poll_sys_params"] == 120
        assert health["poll_edit_params"] == 0
        assert health["consecutive_failures"] == 2
        assert health["edit_params_failures"] == 1
        assert health["last_error"] == "boom"

    def test_includes_rm_probe_state(self):
        coord = _bare_coordinator(last_success_ts=time.time())
        coord._rm_supported = None
        coord._rm_probe_failures = 2

        health = coord._with_health({}, online=True)["_health"]

        assert health["rm_supported"] is None
        assert health["rm_probe_failures"] == 2

    def test_marks_stale_when_last_success_is_old(self):
        old = time.time() - (STALE_AFTER_SECONDS + 30)
        coord = _bare_coordinator(last_success_ts=old)

        health = coord._with_health({}, online=False)["_health"]

        assert health["online"] is False
        assert health["stale"] is True
        assert health["stale_seconds"] >= STALE_AFTER_SECONDS

    def test_never_succeeded_is_not_stale(self):
        coord = _bare_coordinator(last_success_ts=0.0)

        health = coord._with_health({}, online=True)["_health"]

        assert health["stale"] is False
        assert health["stale_seconds"] == 0

    def test_falls_back_to_payload_last_success_ts(self):
        old = time.time() - 100
        coord = _bare_coordinator(last_success_ts=0.0)

        health = coord._with_health(
            {"_health": {"last_success_ts": old}}, online=False
        )["_health"]

        assert health["last_success_ts"] == old
        assert 95 <= health["stale_seconds"] <= 120

    def test_does_not_mutate_input_payload(self):
        payload = {"regParams": {"tempCO": 1}}
        coord = _bare_coordinator(last_success_ts=time.time())

        coord._with_health(payload, online=True)

        assert "_health" not in payload


# ============================================================================
# editParams polling gate (poll_edit_params == 0 means "disable")
# ============================================================================


def _update_ready_coordinator(
    *,
    poll_edit_params: int = 300,
    last_data: dict | None = None,
    force_refresh: bool = False,
    edit_last_fetch: float = 0.0,
    sys_params: dict | None = None,
    edit_params: dict | None = None,
    edit_failures: int = 0,
    edit_last_attempt: float = 0.0,
    rm_supported: bool | None = False,
    probe_rm_support: bool = False,
) -> tuple[EconetDataCoordinator, MagicMock]:
    """Build a coordinator wired for ``_async_update_data`` (ecoMAX360i default).

    ecoMAX360i always reaches the ``editParams`` fetch branch (``skip_edit_params``
    returns False), so the polling gate is exercised with it. RM support is
    forced off to keep the success path minimal.
    """
    coord = object.__new__(EconetDataCoordinator)
    api = MagicMock()
    api.fetch_sys_params = AsyncMock(
        return_value=sys_params or {"controllerID": "ecoMAX360i"}
    )
    api.fetch_reg_params = AsyncMock(return_value={"tempCO": 50})
    api.fetch_reg_params_data = AsyncMock(return_value={})
    api.fetch_param_edit_data = AsyncMock(return_value={})
    api.fetch_edit_params = AsyncMock(
        return_value=edit_params or {"data": {}, "informationParams": {}}
    )
    api.probe_rm_support = AsyncMock(return_value=probe_rm_support)

    coord._api = api
    # _async_update_data reads ``self.data`` (``None`` on the very first run).
    coord.data = cast("dict[str, Any]", last_data)
    coord.hass = MagicMock()
    coord._config_entry = MagicMock()
    coord._config_entry.entry_id = "test-entry-id"
    coord._rm_supported = rm_supported
    coord._rm_probe_last_attempt = 0.0
    coord._rm_probe_failures = 0
    coord._rm_setup_unknown = False
    coord._first_update_done = False
    coord._sys_params_last_fetch = 0.0
    coord._poll_sys_params = 300
    coord._poll_reg_params = 15
    coord._poll_edit_params = poll_edit_params
    coord._edit_params_last_fetch = edit_last_fetch
    coord._edit_params_last_attempt = edit_last_attempt
    coord._edit_params_force_refresh = force_refresh
    coord._edit_params_failures = edit_failures
    coord._edit_params_confirm_at = 0.0
    coord._consecutive_failures = 0
    coord._last_success_ts = 0.0
    coord._last_failure_ts = 0.0
    coord._last_error = ""
    return coord, api


@pytest.mark.asyncio
async def test_data_age_measures_from_reg_params_response():
    """Use receipt of the retained live payload as the age reference."""
    coord, api = _update_ready_coordinator()
    now = 100.0

    async def fetch_live_data():
        nonlocal now
        now = 103.0
        return {"tempCO": 50}

    async def fetch_extra_data():
        nonlocal now
        now = 107.0
        return {}

    api.fetch_reg_params.side_effect = fetch_live_data
    api.fetch_reg_params_data.side_effect = fetch_extra_data
    with patch("custom_components.econet300.common.time") as clock:
        clock.time.side_effect = lambda: now
        result = await coord._async_update_data()

    assert result["_health"]["last_success_ts"] == 103.0
    assert result["_health"]["stale_seconds"] == 4


@pytest.mark.asyncio
async def test_failed_poll_keeps_receipt_time_of_retained_payload():
    """Keep the age reference when a later request discards a new live response."""
    coord, api = _update_ready_coordinator(last_data={"regParams": {"tempCO": 50}})
    coord._last_success_ts = 100.0
    api.fetch_reg_params.return_value = {"tempCO": 55}
    api.fetch_reg_params_data.side_effect = ClientError("Extra data unavailable")

    with patch("custom_components.econet300.common.time") as clock:
        clock.time.return_value = 110.0
        result = await coord._async_update_data()

    assert result["regParams"] == {"tempCO": 50}
    assert not result["_health"]["online"]
    assert result["_health"]["last_success_ts"] == 100.0
    assert result["_health"]["stale_seconds"] == 10


class TestEditParamsPollingGate:
    """Test that poll_edit_params == 0 disables editParams interval polling."""

    @pytest.mark.asyncio
    async def test_zero_interval_does_not_refetch_when_catalog_present(self):
        # Regression for the OR-branch bug: 0 must mean "disable", not "fetch
        # every cycle". With a populated catalog and no force-refresh, no fetch.
        coord, api = _update_ready_coordinator(
            poll_edit_params=0,
            last_data={"editParamsFull": {"data": {}}},
            force_refresh=False,
            edit_last_fetch=time.time(),
        )

        await coord._async_update_data()

        api.fetch_edit_params.assert_not_called()

    @pytest.mark.asyncio
    async def test_zero_interval_still_fetches_to_populate_empty_catalog(self):
        coord, api = _update_ready_coordinator(
            poll_edit_params=0,
            last_data=None,
            force_refresh=False,
        )

        await coord._async_update_data()

        api.fetch_edit_params.assert_called_once()

    @pytest.mark.asyncio
    async def test_zero_interval_still_fetches_on_force_refresh(self):
        coord, api = _update_ready_coordinator(
            poll_edit_params=0,
            last_data={"editParamsFull": {"data": {}}},
            force_refresh=True,
        )

        await coord._async_update_data()

        api.fetch_edit_params.assert_called_once()
        assert coord._edit_params_force_refresh is False

    @pytest.mark.asyncio
    async def test_positive_interval_refetches_when_due(self):
        coord, api = _update_ready_coordinator(
            poll_edit_params=10,
            last_data={"editParamsFull": {"data": {}}},
            force_refresh=False,
            edit_last_fetch=time.time() - 30,
        )

        await coord._async_update_data()

        api.fetch_edit_params.assert_called_once()

    @pytest.mark.asyncio
    async def test_positive_interval_skips_when_not_due(self):
        coord, api = _update_ready_coordinator(
            poll_edit_params=300,
            last_data={"editParamsFull": {"data": {}}},
            force_refresh=False,
            edit_last_fetch=time.time(),
        )

        await coord._async_update_data()

        api.fetch_edit_params.assert_not_called()


class TestEditParamsControllerGate:
    """Test which controllers fetch editParams and build the generic catalog."""

    @pytest.mark.asyncio
    async def test_ecoster_controller_fetches_editparams_without_catalog(
        self, load_fixture
    ):
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAX860D3-HB", "sysParams.json"),
            edit_params=load_fixture("ecoMAX860D3-HB", "editParams.json"),
        )

        result = await coord._async_update_data()

        api.fetch_edit_params.assert_called_once_with(
            timeout_sec=EDIT_PARAMS_SHORT_TIMEOUT_SEC
        )
        assert result["editParams"]["STER_TEMP_DAY_1"]["value"] == 25.0
        assert result["editParamCatalog"] == {}

    @pytest.mark.asyncio
    async def test_non_ecomax_controller_without_ecoster_skips_editparams(
        self, load_fixture
    ):
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoSOL", "sysParams.json"),
        )

        result = await coord._async_update_data()

        api.fetch_edit_params.assert_not_called()
        assert result["editParams"] == {}
        assert result["editParamCatalog"] == {}

    @pytest.mark.asyncio
    async def test_em_ecomax_without_ecoster_builds_setpoint_catalog(
        self, load_fixture
    ):
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAXX800R3", "sysParams.json"),
            edit_params=load_fixture("ecoMAXX800R3", "editParams.json"),
        )

        result = await coord._async_update_data()

        api.fetch_edit_params.assert_called_once_with(
            timeout_sec=EDIT_PARAMS_SHORT_TIMEOUT_SEC
        )
        assert set(result["editParamCatalog"]) == {
            "CO_TEMP_SET",
            "CWU_SET_TEMP",
            "MIX_SET_TEMP_2",
            "MIX_SET_TEMP_3",
        }
        assert result["editParamCatalog"]["CO_TEMP_SET"]["name"] == (
            "Boiler temperature setpoint"
        )

    @pytest.mark.asyncio
    async def test_em_ecomax_with_rm_support_skips_editparams(self, load_fixture):
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAX810P-L", "sysParams.json"),
            rm_supported=True,
        )
        coord._fetch_rm_endpoint_data = AsyncMock(return_value={})
        api.fetch_merged_rm_data = AsyncMock(return_value={"parameters": {}})

        result = await coord._async_update_data()

        api.fetch_edit_params.assert_not_called()
        assert result["editParams"] == {}
        assert result["editParamCatalog"] == {}

    @pytest.mark.asyncio
    async def test_em_ecomax_probes_rm_before_reading_editparams(self, load_fixture):
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAXX800R3", "sysParams.json"),
            edit_params=load_fixture("ecoMAXX800R3", "editParams.json"),
            rm_supported=None,
            probe_rm_support=False,
        )

        result = await coord._async_update_data()

        api.probe_rm_support.assert_awaited_once()
        api.fetch_edit_params.assert_called_once_with(
            timeout_sec=EDIT_PARAMS_SHORT_TIMEOUT_SEC
        )
        assert "CO_TEMP_SET" in result["editParamCatalog"]

    @pytest.mark.asyncio
    async def test_rm_probe_true_skips_editparams(self, load_fixture):
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAX810P-L", "sysParams.json"),
            rm_supported=None,
            probe_rm_support=True,
        )
        coord._fetch_rm_endpoint_data = AsyncMock(return_value={})
        api.fetch_merged_rm_data = AsyncMock(return_value={"parameters": {}})

        result = await coord._async_update_data()
        await coord._async_update_data()

        api.probe_rm_support.assert_awaited_once()
        api.fetch_edit_params.assert_not_called()
        assert result["editParams"] == {}

    @pytest.mark.asyncio
    async def test_em_ecomax_with_rm_and_ecoster_still_reads_editparams(
        self, load_fixture
    ):
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAX860D3-HB", "sysParams.json"),
            edit_params=load_fixture("ecoMAX860D3-HB", "editParams.json"),
            rm_supported=True,
        )
        coord._fetch_rm_endpoint_data = AsyncMock(return_value={})
        api.fetch_merged_rm_data = AsyncMock(return_value={"parameters": {"1": {}}})

        result = await coord._async_update_data()

        api.fetch_edit_params.assert_called_once()
        # RM controllers do not build the legacy setpoint catalog.
        assert result["editParamCatalog"] == {}

    @pytest.mark.asyncio
    async def test_rm_probe_runs_before_other_fetches(self, load_fixture):
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAXX800R3", "sysParams.json"),
            edit_params=load_fixture("ecoMAXX800R3", "editParams.json"),
            rm_supported=None,
            probe_rm_support=False,
        )

        await coord._async_update_data()

        called = [call[0] for call in api.mock_calls]
        probe_index = called.index("probe_rm_support")
        for name in (
            "fetch_param_edit_data",
            "fetch_reg_params",
            "fetch_reg_params_data",
            "fetch_edit_params",
        ):
            assert probe_index < called.index(name)

    @pytest.mark.asyncio
    async def test_rm_controller_without_merged_params_has_no_catalog(
        self, load_fixture
    ):
        """The legacy catalog gate follows RM support, not mergedData presence."""
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAX860D3-HB", "sysParams.json"),
            edit_params=load_fixture("ecoMAX860D3-HB", "editParams.json"),
            rm_supported=True,
        )
        coord._fetch_rm_endpoint_data = AsyncMock(return_value={})
        api.fetch_merged_rm_data = AsyncMock(return_value={"parameters": {}})

        result = await coord._async_update_data()

        api.fetch_edit_params.assert_called_once()
        assert result["editParamCatalog"] == {}

    @pytest.mark.asyncio
    async def test_transient_rm_probe_is_retried_then_cached(
        self, load_fixture, monkeypatch
    ):
        """A timeout is retried and is not cached as "no RM support"."""
        monkeypatch.setattr(
            "custom_components.econet300.common.RM_PROBE_RETRY_DELAYS_SEC",
            (0, 0, 0),
        )
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAXX800R3", "sysParams.json"),
            edit_params=load_fixture("ecoMAXX800R3", "editParams.json"),
            rm_supported=None,
        )
        coord._fetch_rm_endpoint_data = AsyncMock(return_value={})
        api.probe_rm_support = AsyncMock(side_effect=[None, True])
        api.fetch_merged_rm_data = AsyncMock(return_value={"parameters": {}})

        result = await coord._async_update_data()

        assert api.probe_rm_support.await_count == 2
        assert coord._rm_supported is True
        assert coord._rm_probe_failures == 0
        assert result["editParamCatalog"] == {}
        coord.hass.config_entries.async_schedule_reload.assert_not_called()

    @pytest.mark.asyncio
    async def test_inconclusive_rm_probe_is_not_cached(self, load_fixture, monkeypatch):
        """An inconclusive probe is retried and never cached as unsupported."""
        monkeypatch.setattr(
            "custom_components.econet300.common.RM_PROBE_RETRY_DELAYS_SEC",
            (0, 0, 0),
        )
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAXX800R3", "sysParams.json"),
            edit_params=load_fixture("ecoMAXX800R3", "editParams.json"),
            rm_supported=None,
        )
        coord._fetch_rm_endpoint_data = AsyncMock(return_value={})
        api.fetch_merged_rm_data = AsyncMock(return_value={"parameters": {}})
        api.probe_rm_support = AsyncMock(return_value=None)

        result = await coord._async_update_data()

        assert api.probe_rm_support.await_count == 3
        assert coord._rm_supported is None
        assert coord._rm_probe_failures == 3
        # The RM path is attempted; the legacy catalog is the fallback when no
        # mergedData parameters are available.
        assert "CO_TEMP_SET" in result["editParamCatalog"]
        coord.hass.config_entries.async_schedule_reload.assert_not_called()

        # Within the retry interval the inconclusive probe is not repeated.
        await coord._async_update_data()
        assert api.probe_rm_support.await_count == 3

        # After the interval a fresh probe can recover to RM support.
        coord._rm_probe_last_attempt = time.time() - RM_PROBE_RETRY_INTERVAL_SEC - 1
        api.probe_rm_support = AsyncMock(return_value=True)
        api.fetch_merged_rm_data = AsyncMock(return_value={"parameters": {"1": {}}})

        recovered = await coord._async_update_data()

        assert coord._rm_supported is True
        assert recovered["editParamCatalog"] == {}
        coord.hass.config_entries.async_schedule_reload.assert_called_once_with(
            "test-entry-id"
        )

    @pytest.mark.asyncio
    async def test_inconclusive_probe_resolves_to_legacy_and_reloads(
        self, load_fixture, monkeypatch
    ):
        """A later definitive False reloads once to create the legacy entities."""
        monkeypatch.setattr(
            "custom_components.econet300.common.RM_PROBE_RETRY_DELAYS_SEC",
            (0, 0, 0),
        )
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAXX800R3", "sysParams.json"),
            edit_params=load_fixture("ecoMAXX800R3", "editParams.json"),
            rm_supported=None,
        )
        coord._fetch_rm_endpoint_data = AsyncMock(return_value={})
        api.fetch_merged_rm_data = AsyncMock(return_value={"parameters": {}})
        api.probe_rm_support = AsyncMock(return_value=None)

        await coord._async_update_data()
        assert coord._rm_setup_unknown is True

        coord._rm_probe_last_attempt = time.time() - RM_PROBE_RETRY_INTERVAL_SEC - 1
        api.probe_rm_support = AsyncMock(return_value=False)

        result = await coord._async_update_data()

        assert coord._rm_supported is False
        assert "CO_TEMP_SET" in result["editParamCatalog"]
        coord.hass.config_entries.async_schedule_reload.assert_called_once_with(
            "test-entry-id"
        )

    @pytest.mark.asyncio
    async def test_definitive_rm_probe_does_not_reload(self, load_fixture):
        """A definitive first probe sets up the correct entities without reload."""
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAXX800R3", "sysParams.json"),
            edit_params=load_fixture("ecoMAXX800R3", "editParams.json"),
            rm_supported=None,
            probe_rm_support=False,
        )

        await coord._async_update_data()
        await coord._async_update_data()

        assert api.probe_rm_support.await_count == 1
        coord.hass.config_entries.async_schedule_reload.assert_not_called()

    @pytest.mark.asyncio
    async def test_ecomax360i_builds_generic_catalog(self):
        coord, api = _update_ready_coordinator(
            edit_params={
                "data": {
                    "1280": {
                        "edit": True,
                        "name": "Boiler temp",
                        "value": 55,
                        "minv": 40,
                        "maxv": 80,
                    }
                }
            },
        )

        result = await coord._async_update_data()

        api.fetch_edit_params.assert_called_once_with(timeout_sec=None)
        assert "1280" in result["editParamCatalog"]


class TestEditParamsRetryBackoff:
    """Test editParams retries before it first answers (non-ecoMAX360i)."""

    @pytest.mark.parametrize(
        ("failures", "elapsed", "expected"),
        [
            (0, 0, True),
            (1, 59, False),
            (1, 60, True),
            (2, 179, False),
            (2, 180, True),
            (3, 539, False),
            (3, 540, True),
            (4, 1619, False),
            (4, 1620, True),
            (5, 10**6, False),
        ],
    )
    def test_retry_delays_are_1_3_9_27_minutes(self, failures, elapsed, expected):
        now = time.time()
        coord, _ = _update_ready_coordinator(
            edit_failures=failures, edit_last_attempt=now - elapsed
        )

        assert coord._edit_params_fetch_due({}, now, is_ecomax360i=False) is expected

    @pytest.mark.asyncio
    async def test_stops_after_last_retry(self, load_fixture, caplog):
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAX850R2-X", "sysParams.json"),
        )
        api.fetch_edit_params = AsyncMock(return_value=None)
        caplog.set_level("INFO")

        for _ in range(10):
            await coord._async_update_data()
            # Pretend every retry delay has already passed.
            coord._edit_params_last_attempt = 0.0

        first_attempt_and_retries = 1 + len(EDIT_PARAMS_RETRY_DELAYS_SEC)
        assert api.fetch_edit_params.await_count == first_attempt_and_retries
        assert "not requesting it until the integration is reloaded" in caplog.text

    @pytest.mark.asyncio
    async def test_answered_endpoint_keeps_polling_after_failures(self, load_fixture):
        coord, api = _update_ready_coordinator(
            sys_params=load_fixture("ecoMAX860D3-HB", "sysParams.json"),
            last_data={"editParamsFull": {"data": {"STER_TEMP_DAY_1": {}}}},
            edit_failures=10,
        )

        await coord._async_update_data()

        api.fetch_edit_params.assert_called_once_with(
            timeout_sec=EDIT_PARAMS_SHORT_TIMEOUT_SEC
        )

    @pytest.mark.asyncio
    async def test_ecomax360i_retries_without_backoff(self):
        coord, api = _update_ready_coordinator(
            edit_failures=10, edit_last_attempt=time.time()
        )

        await coord._async_update_data()

        api.fetch_edit_params.assert_called_once_with(timeout_sec=None)


class TestEditParamsWriteConfirm:
    """Test that a written ecoSTER setpoint is not replaced by an early read."""

    def _coordinator(self, load_fixture, **kwargs):
        edit_params = load_fixture("ecoMAX860D3-HB", "editParams.json")
        return _update_ready_coordinator(
            sys_params=load_fixture("ecoMAX860D3-HB", "sysParams.json"),
            edit_params=edit_params,
            last_data={
                "editParams": copy.deepcopy(edit_params["data"]),
                "editParamsFull": edit_params,
            },
            **kwargs,
        )

    def test_write_schedules_confirm_read(self, load_fixture):
        coord, _ = self._coordinator(load_fixture)
        before = time.time()

        coord.store_edit_param_write("STER_TEMP_DAY_1", 26.0)

        assert coord._edit_params_confirm_at >= before + EDIT_PARAMS_CONFIRM_DELAY_SEC

    @pytest.mark.asyncio
    async def test_written_value_kept_until_confirm_delay(self, load_fixture):
        # editParams interval is already due, but the read must wait.
        coord, api = self._coordinator(load_fixture, edit_last_fetch=0.0)

        coord.store_edit_param_write("STER_TEMP_DAY_1", 26.0)
        result = await coord._async_update_data()

        api.fetch_edit_params.assert_not_called()
        assert result["editParams"]["STER_TEMP_DAY_1"]["value"] == 26.0

    @pytest.mark.asyncio
    async def test_editparams_read_again_after_confirm_delay(self, load_fixture):
        coord, api = self._coordinator(load_fixture, edit_last_fetch=time.time())
        coord.store_edit_param_write("STER_TEMP_DAY_1", 26.0)
        coord._edit_params_confirm_at = time.time() - 1

        result = await coord._async_update_data()

        api.fetch_edit_params.assert_called_once()
        assert result["editParams"]["STER_TEMP_DAY_1"]["value"] == 25.0
        assert coord._edit_params_confirm_at == 0.0


# ============================================================================
# failure / success bookkeeping
# ============================================================================


class TestFailureBookkeeping:
    """Test failure counter, last-error capture and repair-issue handling."""

    def test_failed_update_increments_and_records_error(self):
        coord = _bare_coordinator(consecutive_failures=0)
        coord.hass = MagicMock()
        coord._config_entry = MagicMock(entry_id="e1")

        with patch("custom_components.econet300.common.async_create_issue") as create:
            coord._on_failed_update(ValueError("connection refused"))

        assert coord._consecutive_failures == 1
        assert coord._last_failure_ts > 0
        assert coord._last_error == "connection refused"
        create.assert_not_called()

    def test_failed_update_creates_issue_at_threshold(self):
        coord = _bare_coordinator(
            consecutive_failures=CONSECUTIVE_FAILURES_THRESHOLD - 1
        )
        coord.hass = MagicMock()
        coord._config_entry = MagicMock(entry_id="e1")

        with patch("custom_components.econet300.common.async_create_issue") as create:
            coord._on_failed_update(TimeoutError())

        assert coord._consecutive_failures == CONSECUTIVE_FAILURES_THRESHOLD
        create.assert_called_once()
        assert create.call_args.kwargs["is_persistent"] is False

    def test_failed_update_uses_class_name_when_message_empty(self):
        coord = _bare_coordinator(consecutive_failures=0)
        coord.hass = MagicMock()
        coord._config_entry = MagicMock(entry_id="e1")

        with patch("custom_components.econet300.common.async_create_issue"):
            coord._on_failed_update(TimeoutError())

        assert coord._last_error == "TimeoutError"

    def test_successful_update_resets_and_clears_issue(self):
        coord = _bare_coordinator(consecutive_failures=3)
        coord.hass = MagicMock()
        coord._config_entry = MagicMock(entry_id="e1")

        with patch("custom_components.econet300.common.async_delete_issue") as delete:
            coord._on_successful_update()

        assert coord._consecutive_failures == 0
        delete.assert_called_once()

    def test_unavailable_is_logged_once_at_info(self, caplog):
        """Test only the first failure in a row is logged above debug level."""
        coord = _bare_coordinator(consecutive_failures=0)
        coord.hass = MagicMock()
        coord._config_entry = MagicMock(entry_id="e1", data={"host": "10.10.1.77"})
        caplog.set_level("DEBUG", logger="custom_components.econet300.common")

        with patch("custom_components.econet300.common.async_create_issue"):
            for _ in range(3):
                coord._on_failed_update(ValueError("connection refused"))

        above_debug = [r for r in caplog.records if r.levelname != "DEBUG"]
        assert [(r.levelname, r.getMessage()) for r in above_debug] == [
            ("INFO", "Device 10.10.1.77 is unavailable: connection refused")
        ]

    def test_available_again_is_logged_at_info(self, caplog):
        """Test the recovery after failures is logged once at info level."""
        coord = _bare_coordinator(consecutive_failures=3)
        coord.hass = MagicMock()
        coord._config_entry = MagicMock(entry_id="e1", data={"host": "10.10.1.77"})
        caplog.set_level("INFO", logger="custom_components.econet300.common")

        with patch("custom_components.econet300.common.async_delete_issue"):
            coord._on_successful_update()
            coord._on_successful_update()

        assert [r.getMessage() for r in caplog.records] == [
            "Device 10.10.1.77 is available again after 3 failed updates"
        ]

    def test_failed_update_reason_replaces_error_text(self):
        """Test a timeout is recorded with a readable reason."""
        coord = _bare_coordinator(consecutive_failures=0)
        coord.hass = MagicMock()
        coord._config_entry = MagicMock(entry_id="e1")

        with patch("custom_components.econet300.common.async_create_issue"):
            coord._on_failed_update(TimeoutError(), reason="update timed out after 30s")

        assert coord._last_error == "update timed out after 30s"


class TestRmEndpointFetch:
    """Test the parallel RM endpoint fetch does not leak coroutines."""

    @staticmethod
    def _coordinator_with_api(api: MagicMock) -> EconetDataCoordinator:
        coord = object.__new__(EconetDataCoordinator)
        coord._api = api
        return coord

    @pytest.mark.asyncio
    async def test_results_follow_endpoint_order(self) -> None:
        """Test each RM answer is stored under its dataset key."""
        api = MagicMock()
        api.fetch_rm_current_data_params = AsyncMock(return_value={"current": 1})
        api.fetch_rm_params_names = AsyncMock(return_value={"names": 1})
        api.fetch_rm_params_data = AsyncMock(side_effect=TimeoutError("slow"))
        api.fetch_rm_langs = AsyncMock(return_value=None)
        api.fetch_rm_params_descs = AsyncMock(return_value={"descs": 1})
        api.fetch_rm_params_enums = AsyncMock(return_value=None)
        api.fetch_rm_alarms_names = AsyncMock(side_effect=TimeoutError("slow"))
        coord = self._coordinator_with_api(api)

        result = await coord._fetch_rm_endpoint_data()

        assert result["currentDataParams"] == {"current": 1}
        assert result["paramsNames"] == {"names": 1}
        assert result["paramsData"] == {}
        assert result["langs"] == {}
        assert result["paramsDescs"] == {"descs": 1}
        assert result["paramsEnums"] == {}
        assert result["alarmsNames"] == {}

    @pytest.mark.asyncio
    async def test_cancel_does_not_warn_about_unawaited_coroutines(self) -> None:
        """Test cancelling an offline update does not leak RM coroutines."""

        async def hang() -> None:
            await asyncio.sleep(30)

        api = MagicMock()
        for name in (
            "fetch_rm_current_data_params",
            "fetch_rm_params_names",
            "fetch_rm_params_data",
            "fetch_rm_langs",
        ):
            setattr(api, name, hang)
        coord = self._coordinator_with_api(api)

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", RuntimeWarning)
            task = asyncio.create_task(coord._fetch_rm_endpoint_data())
            await asyncio.sleep(0)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            await asyncio.sleep(0)

        leaked = [item for item in caught if "never awaited" in str(item.message)]
        assert leaked == []


class TestRegParamsRetry:
    """Test regParams is asked once more when the module answers without data."""

    LAST_DATA: dict[str, Any] = {
        "sysParams": {"controllerID": "ecoMAX360i"},
        "regParams": {"tempCO": 40},
    }

    @pytest.mark.asyncio
    async def test_second_answer_is_used(self):
        """Test one answer without data does not fail the update (#255)."""
        coord, api = _update_ready_coordinator()
        api.fetch_reg_params = AsyncMock(side_effect=[None, {"tempCO": 50}])

        with patch(
            "custom_components.econet300.common.asyncio.sleep", AsyncMock()
        ) as sleep:
            data = await coord._async_update_data()

        assert api.fetch_reg_params.await_count == 2
        sleep.assert_awaited_once()
        assert data["regParams"] == {"tempCO": 50}
        assert data["_health"]["online"] is True
        assert coord._consecutive_failures == 0

    @pytest.mark.asyncio
    async def test_two_answers_without_data_keep_last_data(self):
        """Test the update fails and keeps the last data after the retry."""
        coord, api = _update_ready_coordinator(last_data=copy.deepcopy(self.LAST_DATA))
        coord._config_entry = MagicMock(entry_id="e1", data={"host": "10.10.1.77"})
        api.fetch_reg_params = AsyncMock(return_value={})

        with patch("custom_components.econet300.common.asyncio.sleep", AsyncMock()):
            data = await coord._async_update_data()

        assert api.fetch_reg_params.await_count == 2
        assert data["regParams"] == {"tempCO": 40}
        assert data["_health"]["online"] is False
        assert coord._consecutive_failures == 1
        assert coord._last_error == "regParams endpoint returned no usable data"


# ============================================================================
# EconetOnlineBinarySensor
# ============================================================================


class TestEconetOnlineBinarySensor:
    """Test the live-polling connectivity diagnostic sensor."""

    def _sensor(self, data) -> EconetOnlineBinarySensor:
        coordinator = MagicMock()
        coordinator.data = data
        return EconetOnlineBinarySensor(coordinator, _make_api())

    def test_unique_id(self):
        sensor = self._sensor({"_health": {"online": True}})
        assert sensor.unique_id == "test-uid-health-online"

    def test_is_on_true_when_online(self):
        sensor = self._sensor({"_health": {"online": True}})
        assert sensor.available is True
        assert sensor.is_on is True

    def test_is_on_false_when_offline(self):
        sensor = self._sensor({"_health": {"online": False}})
        assert sensor.is_on is False

    def test_unavailable_without_data(self):
        sensor = self._sensor(None)
        assert sensor.available is False
        assert sensor.is_on is False

    def test_extra_state_attributes(self):
        sensor = self._sensor(
            {
                "_health": {
                    "online": True,
                    "stale": False,
                    "stale_seconds": 7,
                    "consecutive_failures": 0,
                    "poll_reg_params": 15,
                }
            }
        )
        attrs = sensor.extra_state_attributes
        assert attrs["stale_seconds"] == 7
        assert attrs["poll_reg_params"] == 15
        assert "last_error" in attrs


# ============================================================================
# EconetHealthSensor
# ============================================================================


class TestEconetHealthSensor:
    """Test the coordinator-health diagnostic sensors."""

    def _coordinator(self, health) -> MagicMock:
        coordinator = MagicMock()
        coordinator.data = {"_health": health}
        return coordinator

    def test_numeric_value_passthrough(self):
        coordinator = self._coordinator({"stale_seconds": 42})
        sensor = EconetHealthSensor(
            coordinator,
            _make_api(),
            "stale_seconds",
            "health_data_age",
            device_class=SensorDeviceClass.DURATION,
            state_class=SensorStateClass.MEASUREMENT,
        )
        assert sensor.native_value == 42
        assert sensor._attr_suggested_display_precision == 0

    def test_consecutive_failures_value(self):
        coordinator = self._coordinator({"consecutive_failures": 3})
        sensor = EconetHealthSensor(
            coordinator,
            _make_api(),
            "consecutive_failures",
            "health_consecutive_failures",
        )
        assert sensor.native_value == 3

    def test_timestamp_value_is_timezone_aware(self):
        ts = 1700000000.0
        coordinator = self._coordinator({"last_success_ts": ts})
        sensor = EconetHealthSensor(
            coordinator,
            _make_api(),
            "last_success_ts",
            "health_last_success",
            device_class=SensorDeviceClass.TIMESTAMP,
        )
        assert sensor.native_value == datetime.fromtimestamp(ts, tz=UTC)
        assert sensor._attr_suggested_display_precision is None

    def test_timestamp_zero_is_none(self):
        coordinator = self._coordinator({"last_success_ts": 0})
        sensor = EconetHealthSensor(
            coordinator,
            _make_api(),
            "last_success_ts",
            "health_last_success",
            device_class=SensorDeviceClass.TIMESTAMP,
        )
        assert sensor.native_value is None

    def test_unavailable_without_data(self):
        coordinator = MagicMock()
        coordinator.data = None
        sensor = EconetHealthSensor(
            coordinator, _make_api(), "stale_seconds", "health_data_age"
        )
        assert sensor.available is False


# ============================================================================
# polling_settings options flow
# ============================================================================


class _PollingFlowMocks(NamedTuple):
    """Options-flow handler with typed MagicMock stand-ins for HA flow methods."""

    handler: EconetOptionsFlowHandler
    hass: MagicMock
    show_form: MagicMock
    create_entry: MagicMock


class TestPollingSettingsOptionsFlow:
    """Test the polling-settings options-flow step."""

    def _handler(self) -> _PollingFlowMocks:
        handler = EconetOptionsFlowHandler()
        hass = MagicMock()
        handler.hass = hass
        show_form = MagicMock(return_value={"type": "form"})
        create_entry = MagicMock(return_value={"type": "create_entry"})
        handler.async_show_form = show_form
        handler.async_create_entry = create_entry
        return _PollingFlowMocks(handler, hass, show_form, create_entry)

    @pytest.mark.asyncio
    async def test_form_uses_defaults_when_unconfigured(self):
        mocks = self._handler()
        with patch.object(
            EconetOptionsFlowHandler, "config_entry", new_callable=PropertyMock
        ) as cfg:
            cfg.return_value = MagicMock(options={})
            await mocks.handler.async_step_polling_settings(None)

        mocks.show_form.assert_called_once()
        kwargs = mocks.show_form.call_args.kwargs
        assert kwargs["step_id"] == "polling_settings"

        defaults = {
            marker.schema: marker.default() for marker in kwargs["data_schema"].schema
        }
        assert defaults[CONF_POLL_REG_PARAMS] == DEFAULT_POLL_REG_PARAMS
        assert defaults[CONF_POLL_SYS_PARAMS] == DEFAULT_POLL_SYS_PARAMS
        assert defaults[CONF_POLL_EDIT_PARAMS] == DEFAULT_POLL_EDIT_PARAMS

    @pytest.mark.asyncio
    async def test_form_uses_existing_options_as_defaults(self):
        mocks = self._handler()
        with patch.object(
            EconetOptionsFlowHandler, "config_entry", new_callable=PropertyMock
        ) as cfg:
            cfg.return_value = MagicMock(options={CONF_POLL_REG_PARAMS: 30})
            await mocks.handler.async_step_polling_settings(None)

        kwargs = mocks.show_form.call_args.kwargs
        defaults = {
            marker.schema: marker.default() for marker in kwargs["data_schema"].schema
        }
        assert defaults[CONF_POLL_REG_PARAMS] == 30

    @pytest.mark.asyncio
    async def test_submit_saves_options_and_reloads(self):
        mocks = self._handler()
        user_input = {
            CONF_POLL_REG_PARAMS: 20,
            CONF_POLL_SYS_PARAMS: 120,
            CONF_POLL_EDIT_PARAMS: 0,
        }
        with patch.object(
            EconetOptionsFlowHandler, "config_entry", new_callable=PropertyMock
        ) as cfg:
            cfg.return_value = MagicMock(options={"existing": True}, entry_id="e1")
            await mocks.handler.async_step_polling_settings(user_input)

        mocks.create_entry.assert_called_once()
        saved = mocks.create_entry.call_args.kwargs["data"]
        assert saved[CONF_POLL_REG_PARAMS] == 20
        assert saved[CONF_POLL_EDIT_PARAMS] == 0
        assert saved["existing"] is True
        mocks.hass.config_entries.async_reload.assert_called_once_with("e1")
