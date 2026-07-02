import pytest
from mc2db_clients.base_client import MC2DBBaseClient, MCPRequest
from mc2db_clients.notarzt_dashboard import NotarztDashboard
from mc2db_clients.chirurgie_dashboard import ChirurgieDashboard
from mc2db_clients.qm_reporting import QMReporting


class TestMCPRequest:
    def test_default_values(self):
        req = MCPRequest(method="test.method")
        assert req.method == "test.method"
        assert req.jsonrpc == "2.0"
        assert req.params == {}
        assert req.id == 1

    def test_with_params(self):
        req = MCPRequest(method="test.method", params={"key": "value"})
        assert req.params["key"] == "value"


class TestMC2DBBaseClient:
    def test_default_url(self):
        client = MC2DBBaseClient()
        assert client._base_url == "https://127.0.0.1:5329"

    def test_custom_url(self):
        client = MC2DBBaseClient("https://maludb.klinik.local")
        assert client._base_url == "https://maludb.klinik.local"

    def test_bearer_token(self):
        client = MC2DBBaseClient(bearer_token="test-token")
        assert client._bearer_token == "test-token"

    def test_headers_without_token(self):
        client = MC2DBBaseClient()
        headers = client._headers()
        assert "Content-Type" in headers
        assert "Authorization" not in headers

    def test_headers_with_token(self):
        client = MC2DBBaseClient(bearer_token="my-token")
        headers = client._headers()
        assert headers["Authorization"] == "Bearer my-token"

    def test_build_request(self):
        client = MC2DBBaseClient()
        req = client._build_request("maludb.test", {"param": "value"})
        assert req.method == "maludb.test"
        assert req.params["param"] == "value"


class TestNotarztDashboard:
    @pytest.fixture
    def dashboard(self):
        return NotarztDashboard()

    def test_get_active_bay_patients(self, dashboard):
        result = dashboard.get_active_bay_patients("3")
        req = result
        assert req.method == "maludb.retrieval.search"
        params = req.params
        assert params["intent"] == "specific_recall"
        assert "trauma" in params["partitions"]
        assert params["query_hints"]["active_pool_filter"] == "bay_3"

    def test_get_episode_summary(self, dashboard):
        result = dashboard.get_episode_summary("M20260702001")
        assert result.method == "maludb.episodes.get"
        assert result.params["fall_nr"] == "M20260702001"
        assert result.params["include_sources"] is True

    def test_get_triage_timeline(self, dashboard):
        result = dashboard.get_triage_timeline("3")
        assert result.method == "maludb.prompts.render"
        assert result.params["prompt_name"] == "triage-timeline"

    def test_get_all_triage_red_patients(self, dashboard):
        result = dashboard.get_all_triage_red_patients()
        assert result.params["intent"] == "set_scan"
        assert result.params["predicate"]["triage_level"] == "red"


class TestChirurgieDashboard:
    @pytest.fixture
    def dashboard(self):
        return ChirurgieDashboard()

    def test_get_surgery_plan(self, dashboard):
        result = dashboard.get_surgery_plan("M20260702001")
        assert result.method == "maludb.retrieval.search"
        assert result.params["verb"] == "requires"
        assert "surgery" in result.params["partitions"]

    def test_get_similar_cases(self, dashboard):
        result = dashboard.get_similar_cases("M20260702001")
        assert result.method == "maludb.retrieval.search"
        assert result.params["limit"] == 5
        assert result.params["intent"] == "similarity_recall"

    def test_get_skill_package(self, dashboard):
        result = dashboard.get_skill_package("Notfall-Laparotomie")
        assert result.method == "maludb.skills.get"
        assert result.params["skill_name"] == "Notfall-Laparotomie"


class TestQMReporting:
    @pytest.fixture
    def qm(self):
        return QMReporting()

    def test_get_polytrauma_sepsis_rate(self, qm):
        result = qm.get_polytrauma_sepsis_rate(
            "2026-01-01", "2026-07-01"
        )
        assert result["method"] == "maludb.qm.aggregate"
        assert result["params"]["anonymized"] is True

    def test_get_average_length_of_stay(self, qm):
        result = qm.get_average_length_of_stay("S00-T14", "2026-01-01", "2026-07-01")
        assert result["params"]["query_type"] == "length_of_stay"

    def test_export_omop_cdm(self, qm):
        result = qm.export_omop_cdm("2026-01-01", "2026-07-01")
        assert result["method"] == "maludb.qm.export"
        assert result["params"]["target_format"] == "omop_cdm"
        assert result["params"]["anonymized"] is True
        assert "0-17" in result["params"]["age_groups"]

    def test_get_labor_alarm_statistics(self, qm):
        result = qm.get_labor_alarm_statistics("2026-01-01", "2026-07-01")
        assert result["method"] == "maludb.qm.aggregate"
        assert result["params"]["query_type"] == "lab_alarm_statistics"
