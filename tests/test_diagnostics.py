"""Tests for ecoNET300 diagnostics functionality.

Tests data redaction, diagnostic functions availability, and edge cases.
"""

import logging
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.econet300.api import (
    AuthError,
    Econet300Api,
    EconetClient,
    _basic_auth_header,
    _sanitize_url_for_logging,
)
from custom_components.econet300.config_flow import EconetOptionsFlowHandler
from custom_components.econet300.diagnostics import (
    RAW_PROBE_ENDPOINTS,
    TO_REDACT,
    _redact_data,
    _snapshot_extended_fetch_result,
    async_collect_extended_endpoint_snapshots,
    async_collect_raw_endpoint_probes,
    async_get_config_entry_diagnostics,
    async_get_device_diagnostics,
)


def _mock_session() -> MagicMock:
    """Return a session whose get() answers 200 with an empty data list."""
    response = MagicMock()
    response.status = 200
    response.json = AsyncMock(return_value={"data": []})
    response.text = AsyncMock(return_value='{"data": []}')
    response.__aenter__.return_value = response
    response.__aexit__.return_value = False
    session = MagicMock()
    session.get = AsyncMock(return_value=response)
    return session


class TestDataRedaction:
    """Test data redaction functionality."""

    def test_simple_data_redaction(self):
        """Test simple data redaction."""
        test_data = {
            "host": "192.168.1.100",
            "username": "test_user",
            "password": "secret_password",
            "safe_data": "this_is_safe",
        }
        redacted = _redact_data(test_data, TO_REDACT)

        assert redacted["host"] == "**REDACTED**"
        assert redacted["username"] == "**REDACTED**"
        assert redacted["password"] == "**REDACTED**"
        assert redacted["safe_data"] == "this_is_safe"

    def test_nested_data_redaction(self):
        """Test nested data redaction."""
        test_data = {
            "api_info": {
                "host": "192.168.1.100",
                "username": "test_user",
            },
            "safe_data": "this_is_safe",
        }
        redacted = _redact_data(test_data, TO_REDACT)

        assert redacted["api_info"]["host"] == "**REDACTED**"
        assert redacted["api_info"]["username"] == "**REDACTED**"
        assert redacted["safe_data"] == "this_is_safe"

    def test_complex_nested_data_redaction(self):
        """Test deeply nested data redaction."""
        test_data = {
            "config": {
                "host": "192.168.1.100",
                "credentials": {
                    "username": "admin",
                    "password": "admin123",
                },
            },
            "data": {
                "temperature": 25.5,
                "status": "online",
            },
        }
        redacted = _redact_data(test_data, TO_REDACT)

        assert redacted["config"]["host"] == "**REDACTED**"
        assert redacted["config"]["credentials"]["username"] == "**REDACTED**"
        assert redacted["config"]["credentials"]["password"] == "**REDACTED**"
        assert redacted["data"]["temperature"] == 25.5
        assert redacted["data"]["status"] == "online"

    def test_uid_redacted_in_information_params(self):
        """The module UID shown in editParams informationParams is redacted too."""
        fake_uid = "TESTUID0000000000000001"
        test_data = {
            "sys_params": {"uid": fake_uid},
            "extended_endpoints": {
                "edit_params": {
                    "informationParams": {
                        "215": [True, [[fake_uid, 0, 0]]],
                        "61": [True, [["47.5", 1, 0]]],
                    }
                }
            },
        }
        redacted = _redact_data(test_data, TO_REDACT)

        info = redacted["extended_endpoints"]["edit_params"]["informationParams"]
        assert redacted["sys_params"]["uid"] == "**REDACTED**"
        assert info["215"] == [True, [["**REDACTED**", 0, 0]]]
        assert info["61"] == [True, [["47.5", 1, 0]]]

    def test_ip_addresses_redacted_outside_sensitive_keys(self):
        """IPv4 values are redacted wherever they appear; versions stay."""
        test_data = {
            "informationParams": {"230": [True, [["192.168.20.100", 0, 0]]]},
            "reg_params_data": {"165": "10.10.1.1", "166": "255.255.255.0"},
            "softVer": "3.2.3881",
        }
        redacted = _redact_data(test_data, TO_REDACT)

        assert redacted["informationParams"]["230"] == [True, [["**REDACTED**", 0, 0]]]
        assert redacted["reg_params_data"] == {
            "165": "**REDACTED**",
            "166": "**REDACTED**",
        }
        assert redacted["softVer"] == "3.2.3881"

    def test_serial_number_redacted_without_known_uid(self):
        """UID-like serial numbers are redacted; names and zero strings stay."""
        test_data = {
            "informationParams": {"154": [True, [["SERIAL0000000000000001", 0, 0]]]},
            "funcdata": {"Alarmy_i_monity": {"value": "00000000000000000000000000"}},
            "data": {"1281": {"name": "EPowerWorldRegisters144"}},
        }
        redacted = _redact_data(test_data, TO_REDACT)

        assert redacted["informationParams"]["154"] == [True, [["**REDACTED**", 0, 0]]]
        assert redacted["funcdata"] == test_data["funcdata"]
        assert redacted["data"] == test_data["data"]

    def test_short_secret_value_not_redacted_elsewhere(self):
        """A short value under a sensitive key does not hide equal values."""
        test_data = {"key": "0", "data": {"mode": "0"}}
        redacted = _redact_data(test_data, TO_REDACT)

        assert redacted["key"] == "**REDACTED**"
        assert redacted["data"]["mode"] == "0"


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_non_dict_data_unchanged(self):
        """Test that non-dict data is returned unchanged."""
        assert _redact_data("not_a_dict", TO_REDACT) == "not_a_dict"

    def test_empty_dict_handled(self):
        """Test empty dict is handled correctly."""
        empty_dict: dict[str, Any] = {}
        assert _redact_data(empty_dict, TO_REDACT) == {}

    def test_none_data_handled(self):
        """Test None data is handled correctly."""
        assert _redact_data(None, TO_REDACT) is None

    def test_list_data_unchanged(self):
        """Test list data is returned unchanged."""
        list_data = ["item1", "item2"]
        assert _redact_data(list_data, TO_REDACT) == ["item1", "item2"]


class TestToRedactList:
    """Test TO_REDACT list validation."""

    def test_to_redact_is_list(self):
        """Test TO_REDACT is a list."""
        assert isinstance(TO_REDACT, list)

    def test_to_redact_not_empty(self):
        """Test TO_REDACT is not empty."""
        assert len(TO_REDACT) > 0

    @pytest.mark.parametrize(
        "expected_key",
        ["host", "username", "password"],
    )
    def test_expected_keys_in_to_redact(self, expected_key):
        """Test expected sensitive keys are in TO_REDACT."""
        assert expected_key in TO_REDACT


class TestLogUrlRedaction:
    """Test that passwords in request URLs are hidden in log messages."""

    @pytest.mark.parametrize(
        ("url", "expected"),
        [
            (
                "http://h/econet/rmParamsData?uid=U&password=secret",
                "http://h/econet/rmParamsData?uid=U&password=***REDACTED***",
            ),
            (
                "http://h/econet/rmStructure?uid=U&password=secret&lang=en",
                "http://h/econet/rmStructure?uid=U&password=***REDACTED***&lang=en",
            ),
            (
                "http://h/econet/rmAccess?password=secret",
                "http://h/econet/rmAccess?password=***REDACTED***",
            ),
            (
                "http://h/econet/rmParamsDescs?uid=U&lang=en",
                "http://h/econet/rmParamsDescs?uid=U&lang=en",
            ),
        ],
    )
    def test_sanitize_url_for_logging(self, url, expected):
        """Test the password value is replaced and other parameters are kept."""
        assert _sanitize_url_for_logging(url) == expected

    @pytest.mark.asyncio
    @pytest.mark.parametrize("method", ["get", "get_with_fix_quotes"])
    async def test_client_debug_log_hides_password(self, method, caplog):
        """Test request URLs are logged without the password."""
        client = EconetClient("192.168.1.100", "user", "pass", _mock_session())
        url = "http://192.168.1.100/econet/rmParamsData?uid=U&password=secret"

        with caplog.at_level(logging.DEBUG, logger="custom_components.econet300.api"):
            await getattr(client, method)(url)

        assert "password=***REDACTED***" in caplog.text
        assert "secret" not in caplog.text


class TestClientAuth:
    """Test every request sends the Basic Authorization header."""

    @pytest.mark.parametrize(
        ("username", "password", "expected"),
        [
            ("admin", "admin", "Basic YWRtaW46YWRtaW4="),
            ("user", "pässwörd", "Basic dXNlcjpw5HNzd/ZyZA=="),
        ],
        ids=["ascii", "latin1"],
    )
    def test_basic_auth_header(self, username, password, expected):
        """Test the header matches the one aiohttp's BasicAuth built."""
        assert _basic_auth_header(username, password) == expected

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "method", ["get", "get_with_short_timeout", "probe_raw", "get_with_fix_quotes"]
    )
    async def test_request_sends_authorization_header(self, method):
        """Test the credentials go in the headers, not in the deprecated auth."""
        session = _mock_session()
        client = EconetClient("192.168.1.100", "admin", "admin", session)

        await getattr(client, method)("http://192.168.1.100/econet/sysParams")

        kwargs = session.get.call_args.kwargs
        assert kwargs["headers"] == {"Authorization": "Basic YWRtaW46YWRtaW4="}
        assert "auth" not in kwargs

    @pytest.mark.asyncio
    async def test_service_authentication_sends_authorization_header(self):
        """Test the rmAccess request also sends the Authorization header."""
        session = _mock_session()
        session.get = MagicMock(return_value=session.get.return_value)
        client = EconetClient("192.168.1.100", "admin", "admin", session)
        api = Econet300Api(client, MagicMock())

        await api._authenticate_service("0000")

        kwargs = session.get.call_args.kwargs
        assert kwargs["headers"] == {"Authorization": "Basic YWRtaW46YWRtaW4="}
        assert "auth" not in kwargs


class TestExtendedEndpointSnapshots:
    """Extended API endpoint snapshots for diagnostics / fixtures."""

    def test_snapshot_extended_fetch_result_ok(self):
        """Successful fetch returns payload unchanged."""
        assert _snapshot_extended_fetch_result({"k": 1}, None) == {"k": 1}

    def test_snapshot_extended_fetch_result_error(self):
        """Exceptions become a structured error dict."""
        out = _snapshot_extended_fetch_result(None, ValueError("x"))
        assert out["_ha_diagnostics_fetch_failed"]

    def test_snapshot_extended_fetch_result_unavailable(self):
        """None result becomes unavailable placeholder."""
        out = _snapshot_extended_fetch_result(None, None)
        assert out["_ha_diagnostics_unavailable"] is True

    @pytest.mark.asyncio
    async def test_collect_extended_isolates_per_endpoint(self):
        """One failing coroutine must not break other keys."""
        api = MagicMock()
        api.fetch_edit_params = AsyncMock(return_value={"edit": True})
        api.fetch_rm_params_names = AsyncMock(side_effect=RuntimeError("rm fail"))
        api.fetch_rm_params_data = AsyncMock(return_value=None)
        api.fetch_rm_params_descs = AsyncMock(return_value=None)
        api.fetch_rm_params_enums = AsyncMock(return_value=None)
        api.fetch_rm_params_units_names = AsyncMock(return_value=None)
        api.fetch_rm_structure = AsyncMock(return_value=None)
        api.fetch_rm_current_data_params = AsyncMock(return_value=None)
        api.fetch_rm_langs = AsyncMock(return_value=None)
        api.fetch_rm_existing_langs = AsyncMock(return_value=None)
        api.fetch_rm_locks_names = AsyncMock(return_value=None)
        api.fetch_rm_alarms_names = AsyncMock(return_value=None)
        api.fetch_raw_endpoint = AsyncMock(
            return_value={"status": 200, "body": {}, "error": None}
        )

        out = await async_collect_extended_endpoint_snapshots(api)

        assert out["edit_params"] == {"edit": True}
        assert "_ha_diagnostics_fetch_failed" in out["rm_params_names"]
        assert out["rm_params_data"]["_ha_diagnostics_unavailable"] is True
        assert "raw_probes" in out
        assert isinstance(out["raw_probes"], dict)


class TestRawEndpointProbes:
    """Raw probes that capture HTTP status + body for diagnostic-only endpoints."""

    def test_probe_list_covers_known_diagnostic_endpoints(self):
        """The probe list must include the endpoints reported in issue #231."""
        keys = {key for key, _, _ in RAW_PROBE_ENDPOINTS}
        # See issue #231: device-side errors on these endpoints distinguish
        # heat-pump (gm3_pomp) variants from boiler controllers.
        assert "rm_device_list" in keys
        assert "rm_current_data_object" in keys
        assert "legacy_sys" in keys
        assert "rm_params_data_no_uid" in keys

    def test_probe_list_uses_correct_endpoint_paths(self):
        """Endpoint paths must match the live API names (no leading slash)."""
        spec = {
            key: (endpoint, with_uid) for key, endpoint, with_uid in RAW_PROBE_ENDPOINTS
        }
        assert spec["rm_device_list"] == ("rmDeviceList", False)
        assert spec["rm_current_data_object"] == ("rmCurrentDataObject", False)
        assert spec["legacy_sys"] == ("sys", False)
        assert spec["reg_params_full"] == ("regParams", False)

    @pytest.mark.asyncio
    async def test_probes_capture_status_and_body(self):
        """A successful probe should preserve status + body verbatim."""
        api = MagicMock()
        api.fetch_raw_endpoint = AsyncMock(
            return_value={"status": 200, "body": {"k": "v"}, "error": None}
        )
        out = await async_collect_raw_endpoint_probes(api, timeout_sec=1.0)

        assert set(out.keys()) == {key for key, _, _ in RAW_PROBE_ENDPOINTS}
        for probe in out.values():
            assert probe["status"] == 200
            assert probe["body"] == {"k": "v"}
            assert probe["error"] is None

    @pytest.mark.asyncio
    async def test_probes_capture_device_error_payloads(self):
        """A 200 response containing the device's error string must be preserved."""
        # Heat-pump gm3_pomp returns 200 + JSON error body for unsupported endpoints.
        api = MagicMock()
        api.fetch_raw_endpoint = AsyncMock(
            return_value={
                "status": 200,
                "body": {
                    "error": "'Controller' object has no attribute 'onrmDeviceList'"
                },
                "error": None,
            }
        )
        out = await async_collect_raw_endpoint_probes(api)
        assert (
            out["rm_device_list"]["body"]["error"]
            == "'Controller' object has no attribute 'onrmDeviceList'"
        )

    @pytest.mark.asyncio
    async def test_probes_isolate_per_endpoint_failures(self):
        """A raised exception on one probe must not break the others."""
        api = MagicMock()
        results_iter = iter(
            [
                {"status": 200, "body": {}, "error": None},
                Exception("boom"),
                {"status": 404, "body": None, "error": None},
                {"status": None, "body": None, "error": "TimeoutError()"},
                {"status": 200, "body": {"curr": {}}, "error": None},
            ]
        )

        async def fake_fetch(*_args, **_kwargs):
            value = next(results_iter)
            if isinstance(value, Exception):
                raise value
            return value

        api.fetch_raw_endpoint = AsyncMock(side_effect=fake_fetch)
        out = await async_collect_raw_endpoint_probes(api)

        # All probes are present even though one raised
        assert len(out) == len(RAW_PROBE_ENDPOINTS)
        # The raising probe is captured as an error dict
        any_with_error = [p for p in out.values() if p.get("error")]
        assert any_with_error, "expected at least one probe to surface an error"


class TestCoordinatorDataKeysInDiagnostics:
    """Verify coordinator data shape includes editParams/informationParams."""

    def test_coordinator_data_includes_edit_params_keys(self):
        """Coordinator data dict should contain editParams and informationParams."""
        coordinator_data = {
            "sysParams": {"controllerID": "ecoMAX360i"},
            "regParams": {},
            "regParamsData": {},
            "paramsEdits": {},
            "editParams": {"1211": {"value": 0}},
            "informationParams": {"221": [True, [[0, 1, 0]]]},
            "rmData": {},
            "mergedData": None,
        }
        assert "editParams" in coordinator_data
        assert "informationParams" in coordinator_data
        redacted = _redact_data(coordinator_data, TO_REDACT)
        assert "editParams" in redacted
        assert "informationParams" in redacted
        assert redacted["editParams"]["1211"]["value"] == 0

    def test_coordinator_data_non_ecomax360i_empty(self):
        """Non-ecoMAX360i controllers should have empty editParams/informationParams."""
        coordinator_data = {
            "sysParams": {"controllerID": "ecoMAX860P3-V"},
            "regParams": {},
            "regParamsData": {},
            "paramsEdits": {},
            "editParams": {},
            "informationParams": {},
            "rmData": {},
            "mergedData": None,
        }
        assert coordinator_data["editParams"] == {}
        assert coordinator_data["informationParams"] == {}


class TestDiagnosticsReportSummary:
    """Pure-function summary used by the options-flow diagnostics step."""

    def _summarize(self, **overrides):
        from custom_components.econet300.config_flow import EconetOptionsFlowHandler

        defaults = {
            "sys_params": {
                "controllerID": "ecoMAX360i",
                "protocolType": "gm3_pomp",
                "uid": "ABCDEF",
            },
            "reg_params": {"TempCWU": 47.5, "TempBuforDown": 37.6},
            "extended": {
                "raw_probes": {
                    "rm_device_list": {"status": 200, "body": {}, "error": None},
                    "legacy_sys": {"status": None, "body": None, "error": "Timeout()"},
                }
            },
            "errors": [],
        }
        defaults.update(overrides)
        return EconetOptionsFlowHandler._summarize_report(  # noqa: SLF001
            defaults["sys_params"],
            defaults["reg_params"],
            defaults["extended"],
            defaults["errors"],
        )

    def test_summary_includes_controller_and_protocol(self):
        """Summary should surface controllerID and protocolType for triage."""
        summary = self._summarize()
        assert "ecoMAX360i" in summary
        assert "gm3_pomp" in summary

    def test_summary_reports_uid_presence(self):
        """UID presence is the most common config-flow failure cause; surface it."""
        with_uid = self._summarize()
        assert "uid in sysParams: True" in with_uid

        without_uid = self._summarize(
            sys_params={"controllerID": "ecoMAX360i", "protocolType": "gm3_pomp"}
        )
        assert "uid in sysParams: False" in without_uid

    def test_summary_includes_reg_params_count(self):
        """A non-zero reg_params count tells us the device is responsive."""
        summary = self._summarize()
        assert "regParams keys: 2" in summary

    def test_summary_includes_raw_probe_status_lines(self):
        """Each raw probe should contribute one status line."""
        summary = self._summarize()
        assert "rm_device_list: status=200" in summary
        # Probes with errors include the error repr
        assert "legacy_sys" in summary
        assert "Timeout()" in summary

    def test_summary_handles_collection_errors(self):
        """Collection errors are surfaced as their own block."""
        summary = self._summarize(errors=["sysParams: TimeoutError()"])
        assert "Collection errors:" in summary
        assert "sysParams: TimeoutError()" in summary

    def test_summary_handles_non_dict_sys_params(self):
        """Defensive: sys_params can be None when fetch fails."""
        summary = self._summarize(sys_params=None, reg_params=None)
        assert "controllerID:" in summary
        assert "regParams keys: 0" in summary

    def test_summary_mentions_log_marker(self):
        """User must know which log marker to grep for."""
        summary = self._summarize()
        assert "ECONET300_DIAGNOSTICS_REPORT" in summary


class TestApiRawEndpointHelper:
    """Econet300Api.fetch_raw_endpoint() URL construction + delegation."""

    @pytest.mark.asyncio
    async def test_fetch_raw_endpoint_without_uid(self):
        """URL is built without a uid query string when with_uid=False."""
        from custom_components.econet300.api import Econet300Api
        from custom_components.econet300.mem_cache import MemCache

        client = MagicMock()
        client.host = "http://192.168.1.100"
        client.probe_raw = AsyncMock(
            return_value={"status": 200, "body": {}, "error": None}
        )

        api = Econet300Api(client, MemCache())
        await api.fetch_raw_endpoint("rmDeviceList", timeout_sec=2.5)

        client.probe_raw.assert_awaited_once_with(
            "http://192.168.1.100/econet/rmDeviceList", timeout_sec=2.5
        )

    @pytest.mark.asyncio
    async def test_fetch_raw_endpoint_with_uid_appends_query(self):
        """URL appends ?uid=<uid> when with_uid=True."""
        from custom_components.econet300.api import Econet300Api
        from custom_components.econet300.mem_cache import MemCache

        client = MagicMock()
        client.host = "http://192.168.1.100"
        client.probe_raw = AsyncMock(
            return_value={"status": 200, "body": {}, "error": None}
        )

        api = Econet300Api(client, MemCache())
        api._uid = "TEST_UID"  # noqa: SLF001 — direct attr access OK in tests
        await api.fetch_raw_endpoint("rmParamsData", with_uid=True, timeout_sec=1.0)

        client.probe_raw.assert_awaited_once_with(
            "http://192.168.1.100/econet/rmParamsData?uid=TEST_UID", timeout_sec=1.0
        )


class TestDiagnosticFunctions:
    """Test diagnostic functions availability."""

    def test_async_get_config_entry_diagnostics_callable(self):
        """Test async_get_config_entry_diagnostics is callable."""
        assert callable(async_get_config_entry_diagnostics)

    def test_async_get_device_diagnostics_callable(self):
        """Test async_get_device_diagnostics is callable."""
        assert callable(async_get_device_diagnostics)


class TestUnloadedEntryDiagnostics:
    """Diagnostics of an entry whose setup failed (#304)."""

    @staticmethod
    async def _diagnostics(make_api: AsyncMock) -> dict[str, Any]:
        """Return the diagnostics of an entry that is not in hass.data."""
        hass = MagicMock()
        hass.data = {}
        entry = MagicMock()
        entry.entry_id = "not-loaded"
        entry.data = {"host": "192.168.1.5", "username": "user", "password": "secret"}
        integration = MagicMock(version="1.5.0")
        module = "custom_components.econet300.diagnostics"
        with (
            patch(f"{module}.make_api", make_api),
            patch(
                f"{module}.async_get_integration",
                AsyncMock(return_value=integration),
            ),
        ):
            return await async_get_config_entry_diagnostics(hass, entry)

    @pytest.mark.asyncio
    async def test_reads_endpoints_when_module_answers(self):
        """The raw responses are included although regParams has no data."""
        api = AsyncMock()
        api.fetch_sys_params.return_value = {"controllerID": "ecoMAX360i"}
        api.fetch_reg_params.return_value = None

        result = await self._diagnostics(AsyncMock(return_value=api))

        endpoint_data = result["api_endpoint_data"]
        assert endpoint_data["sys_params"] == {"controllerID": "ecoMAX360i"}
        assert endpoint_data["reg_params"] is None
        assert "raw_probes" in endpoint_data["extended_endpoints"]

    @pytest.mark.asyncio
    async def test_reports_error_when_module_is_offline(self):
        """The file is still created, without the address from the error message."""
        offline = AsyncMock(side_effect=ConnectionError("no route to 192.168.1.5"))

        result = await self._diagnostics(offline)

        assert "ConnectionError" in result["api_endpoint_data"]["error"]
        assert "192.168.1.5" not in str(result)

    @pytest.mark.asyncio
    async def test_reports_error_when_an_endpoint_needs_login(self):
        """A 401 from one endpoint does not break the download."""
        api = AsyncMock()
        api.fetch_reg_params.side_effect = AuthError

        result = await self._diagnostics(AsyncMock(return_value=api))

        assert "AuthError" in result["api_endpoint_data"]["error"]

    @pytest.mark.asyncio
    async def test_configure_report_explains_missing_api(self):
        """The report from the Configure menu gives a message, not a KeyError."""
        flow = EconetOptionsFlowHandler()
        flow.hass = MagicMock()
        flow.hass.data = {}
        flow.handler = "not-loaded"

        _, summary = await flow._build_diagnostics_report()

        assert "not initialized" in summary


class TestMockDiagnosticIntegration:
    """Test mock diagnostic integration without HA dependencies."""

    def test_config_entry_data_redaction(self):
        """Test config entry data is redacted correctly."""
        mock_config_entry_data = {
            "host": "192.168.1.100",
            "username": "test_user",
            "password": "test_password",
            "polling_interval": 30,
        }
        redacted = _redact_data(mock_config_entry_data, TO_REDACT)

        assert redacted["host"] == "**REDACTED**"
        assert redacted["polling_interval"] == 30

    def test_device_data_preserved(self):
        """Test device data is preserved correctly."""
        mock_device_data = {
            "device_id": "test_device_id",
            "name": "ecoNET300 Test Device",
            "manufacturer": "PLUM",
            "model": "ecoNET300",
            "sw_version": "1.0.0",
        }
        redacted = _redact_data(mock_device_data, TO_REDACT)

        assert redacted["name"] == "ecoNET300 Test Device"
        assert redacted["manufacturer"] == "PLUM"

    def test_entity_data_preserved(self):
        """Test entity data is preserved correctly."""
        mock_entity_data = {
            "entity_id": "sensor.econet300_temperature",
            "name": "Temperature",
            "state": "25.5",
            "attributes": {
                "unit_of_measurement": "°C",
                "device_class": "temperature",
            },
        }
        redacted = _redact_data(mock_entity_data, TO_REDACT)

        assert redacted["state"] == "25.5"
        assert redacted["attributes"]["unit_of_measurement"] == "°C"
