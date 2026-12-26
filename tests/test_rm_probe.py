"""Tests for RM endpoint probe and no-RM coordinator behavior."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.econet300.api import Econet300Api
from custom_components.econet300.common import EconetDataCoordinator
from custom_components.econet300.const import API_RM_DATA_KEY, RM_PROBE_TIMEOUT_SEC


def _probe_api(result: dict) -> tuple[Econet300Api, MagicMock]:
    """Build an API whose raw RM probe returns ``result``."""
    client = MagicMock()
    client.host = "http://192.168.1.1"
    client.probe_raw = AsyncMock(return_value=result)
    api = Econet300Api(client, MagicMock())
    api._uid = "test-uid"
    return api, client


class TestProbeRmSupport:
    """Test API.probe_rm_support()."""

    @pytest.mark.asyncio
    async def test_probe_returns_true_when_response_has_data_key(self):
        """When the endpoint returns API_RM_DATA_KEY, probe_rm_support is True."""
        api, client = _probe_api(
            {"status": 200, "body": {API_RM_DATA_KEY: [{"value": 1}]}, "error": None}
        )

        result = await api.probe_rm_support()

        assert result is True
        call_kw = client.probe_raw.call_args
        assert call_kw[1]["timeout_sec"] == RM_PROBE_TIMEOUT_SEC

    @pytest.mark.asyncio
    async def test_probe_returns_false_when_endpoint_is_missing(self):
        """404 is a definitive "no RM API" answer."""
        api, _ = _probe_api({"status": 404, "body": None, "error": None})

        assert await api.probe_rm_support() is False

    @pytest.mark.asyncio
    async def test_probe_returns_false_when_unauthorized(self):
        """401 is treated as unsupported, matching the previous behaviour."""
        api, _ = _probe_api({"status": 401, "body": None, "error": None})

        assert await api.probe_rm_support() is False

    @pytest.mark.asyncio
    async def test_probe_returns_false_when_response_has_no_data_key(self):
        """A 200 error payload is a definitive unsupported answer."""
        api, _ = _probe_api(
            {
                "status": 200,
                "body": {"error": "need more than 2 values to unpack"},
                "error": None,
            }
        )

        assert await api.probe_rm_support() is False

    @pytest.mark.asyncio
    async def test_probe_returns_none_on_transport_error(self):
        """A timeout or transport error is inconclusive and must be retried."""
        api, _ = _probe_api({"status": None, "body": None, "error": "TimeoutError()"})

        assert await api.probe_rm_support() is None

    @pytest.mark.asyncio
    async def test_probe_returns_none_on_server_error(self):
        """A 5xx response is inconclusive and must be retried."""
        api, _ = _probe_api({"status": 503, "body": None, "error": None})

        assert await api.probe_rm_support() is None

    @pytest.mark.asyncio
    async def test_probe_returns_none_on_rate_limit(self):
        """429 is transient and must be retried."""
        api, _ = _probe_api({"status": 429, "body": None, "error": None})

        assert await api.probe_rm_support() is None

    @pytest.mark.asyncio
    async def test_probe_returns_false_when_ok_body_is_not_json(self):
        """A 200 without JSON RM data is a definitive unsupported answer."""
        api, _ = _probe_api(
            {"status": 200, "body": "<html>login</html>", "error": None}
        )

        assert await api.probe_rm_support() is False


class TestCoordinatorNoRmEndpoints:
    """Test coordinator skips RM/merged when the probe returns False."""

    @pytest.mark.asyncio
    async def test_coordinator_skips_rm_and_merged_when_probe_false(
        self, hass, load_fixture
    ):
        """When probe_rm_support returns False, result has rmData={}, mergedData=None."""
        sys_params = load_fixture("ecoSOL", "sysParams.json") or {}
        reg_params = load_fixture("ecoSOL", "regParams.json") or {}
        reg_params_data = load_fixture("ecoSOL", "regParamsData.json") or {}

        mock_api = MagicMock(spec=Econet300Api)
        mock_api.fetch_sys_params = AsyncMock(return_value=sys_params)
        mock_api.fetch_param_edit_data = AsyncMock(return_value={})
        mock_api.fetch_reg_params = AsyncMock(return_value=reg_params)
        mock_api.fetch_reg_params_data = AsyncMock(return_value=reg_params_data)
        mock_api.probe_rm_support = AsyncMock(return_value=False)
        mock_api.tiles_params = [[[["49.4", 1, 0]], True, True]]

        config_entry = MagicMock()
        config_entry.entry_id = "test-entry-id"
        config_entry.data = {"host": "192.168.1.1"}

        coordinator = EconetDataCoordinator(hass, mock_api, config_entry)
        coordinator._rm_supported = None

        result = await coordinator._async_update_data()

        assert result["sysParams"] == sys_params
        assert result["regParams"] == reg_params
        assert result["tilesParams"] == mock_api.tiles_params
        assert result["regParamsData"] == reg_params_data
        assert result["rmData"] == {}
        assert result["mergedData"] is None
        # editParams/informationParams skipped for ecoSOL (no ecoSTER, no setpoints)
        assert result["editParams"] == {}
        assert result["informationParams"] == {}
        mock_api.probe_rm_support.assert_called_once()
        mock_api.fetch_merged_rm_data.assert_not_called()

    @pytest.mark.asyncio
    async def test_coordinator_fetches_edit_params_for_ecomax360i(
        self, hass, load_fixture
    ):
        """When controllerID is ecoMAX360i, editParams and informationParams are populated."""
        sys_params = load_fixture("ecoMAX360i", "sysParams.json") or {}
        reg_params = load_fixture("ecoMAX360i", "regParams.json") or {}
        edit_params_fixture = load_fixture("ecoMAX360i", "editParams.json") or {}

        mock_api = MagicMock(spec=Econet300Api)
        mock_api.fetch_sys_params = AsyncMock(return_value=sys_params)
        mock_api.fetch_param_edit_data = AsyncMock(return_value={})
        mock_api.fetch_reg_params = AsyncMock(return_value=reg_params)
        mock_api.fetch_reg_params_data = AsyncMock(return_value={})
        mock_api.fetch_edit_params = AsyncMock(return_value=edit_params_fixture)
        mock_api.probe_rm_support = AsyncMock(return_value=False)

        config_entry = MagicMock()
        config_entry.entry_id = "test-entry-id"
        config_entry.data = {"host": "192.168.1.1"}

        coordinator = EconetDataCoordinator(hass, mock_api, config_entry)
        coordinator._rm_supported = None

        result = await coordinator._async_update_data()

        assert result["editParams"] == edit_params_fixture.get("data", {})
        assert result["informationParams"] == edit_params_fixture.get(
            "informationParams", {}
        )
        mock_api.fetch_edit_params.assert_called_once()
