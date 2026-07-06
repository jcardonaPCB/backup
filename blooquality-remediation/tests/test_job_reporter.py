"""
Tests for app/reporting — ProfilingApiClient, TokenManager, reporter.

All external calls are mocked:
  - app.reporting.client._fetch_id_token   (GCP metadata server)
  - google.oauth2.id_token.fetch_id_token  (GoogleSAAuth)
  - requests.get                           (tokeninfo endpoint)
  - requests.Session.post                  (profiling API)

No Spark session, no real network traffic.
"""

import os

# etcd3 ships old protobuf stubs that are incompatible with protobuf ≥ 4.x C extension.
# Setting this before protobuf is first imported forces the pure-Python implementation,
# which accepts the legacy descriptor API used by etcd3.
os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")
import time
import uuid
from typing import Any
from unittest.mock import MagicMock, Mock, patch

import pytest
import requests

from app.config.settings import AppSettings
from app.remediation import TokenManager
from app.reporting.auth import GoogleSAAuth, TokenInfo
from app.reporting.client import ProfilingApiClient, _build_session, _RETRY_STATUSES
from app.reporting.reporter import report_job_complete


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures / constants
# ─────────────────────────────────────────────────────────────────────────────

FAKE_TOKEN    = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.fake.signature"
FAKE_RUN_ID   = str(uuid.uuid4())
FAKE_JOB      = "blooquality-procibernetica-90f2168e-driver"
FAKE_TENANT   = "test-tenant"
FAKE_AUDIENCE = "http://blooquality-api.bloo.svc"

VALID_TOKENINFO = {
    "email": "profiling-sa@my-project.iam.gserviceaccount.com",
    "aud":   FAKE_AUDIENCE,
    "exp":   str(int(time.time()) + 3600),
    "sub":   "123456789",
}

FAKE_PAYLOAD: dict[str, Any] = {
    "jobType": "REMEDIATION",
    "jobName": FAKE_JOB,
    "runId":   FAKE_RUN_ID,
    "costData": {
        "cpuMillicoreSeconds": 652,
        "memMibSeconds":       437,
        "durationSeconds":     99,
    },
}


@pytest.fixture
def mock_fetch_gcp_token():
    """Mock the GCP metadata server token fetch inside client.py."""
    with patch("app.reporting.client._fetch_id_token", return_value=FAKE_TOKEN) as m:
        yield m


@pytest.fixture
def mock_fetch_id_token():
    """Mock google.oauth2.id_token.fetch_id_token used by GoogleSAAuth."""
    with patch(
        "app.reporting.auth.google_id_token.fetch_id_token",
        return_value=FAKE_TOKEN,
    ) as m:
        yield m


@pytest.fixture
def mock_tokeninfo_ok():
    resp = Mock()
    resp.status_code = 200
    resp.raise_for_status = Mock()
    resp.json.return_value = VALID_TOKENINFO
    with patch("app.reporting.auth.http_requests.get", return_value=resp) as m:
        yield m


@pytest.fixture
def mock_job_cost_data():
    with patch.object(TokenManager, "job_cost_data", return_value=FAKE_PAYLOAD) as m:
        yield m


def _settings(**overrides) -> AppSettings:
    defaults = dict(
        api_scheme="http",
        api_host="blooquality-api.bloo.svc",
        api_port=8080,
        api_jobs_complete_path="/internal/jobs/complete",
        api_timeout_s=10,
        api_retries=3,
        api_skip_auth=False,
    )
    defaults.update(overrides)
    # _env_file=None prevents reading .env (which may have stale/extra fields)
    return AppSettings(_env_file=None, **defaults)


def _client(tenant: str = FAKE_TENANT, session=None, **setting_overrides) -> ProfilingApiClient:
    """Build a ProfilingApiClient with a mock session and test settings."""
    sess = session or Mock(spec=requests.Session)
    resp = Mock()
    resp.status_code = 200
    resp.raise_for_status = Mock()
    sess.post.return_value = resp
    return ProfilingApiClient(tenant=tenant, session=sess, settings=_settings(**setting_overrides))


# ─────────────────────────────────────────────────────────────────────────────
# GoogleSAAuth — id_token generation
# ─────────────────────────────────────────────────────────────────────────────

class TestGoogleSAAuthGetIdToken:
    def test_returns_token_from_fetch(self, mock_fetch_id_token):
        assert GoogleSAAuth(audience=FAKE_AUDIENCE).get_id_token() == FAKE_TOKEN

    def test_calls_fetch_with_correct_audience(self, mock_fetch_id_token):
        GoogleSAAuth(audience=FAKE_AUDIENCE).get_id_token()
        _, call_audience = mock_fetch_id_token.call_args[0]
        assert call_audience == FAKE_AUDIENCE

    def test_passes_google_request_object(self, mock_fetch_id_token):
        from google.auth.transport.requests import Request as GoogleRequest
        GoogleSAAuth(audience=FAKE_AUDIENCE).get_id_token()
        call_request, _ = mock_fetch_id_token.call_args[0]
        assert isinstance(call_request, GoogleRequest)

    def test_propagates_google_auth_error(self):
        with patch(
            "app.reporting.auth.google_id_token.fetch_id_token",
            side_effect=Exception("no credentials found"),
        ):
            with pytest.raises(Exception, match="no credentials found"):
                GoogleSAAuth(audience=FAKE_AUDIENCE).get_id_token()


# ─────────────────────────────────────────────────────────────────────────────
# GoogleSAAuth — token validation
# ─────────────────────────────────────────────────────────────────────────────

class TestGoogleSAAuthValidateToken:
    def test_returns_token_info_on_valid_token(self, mock_tokeninfo_ok):
        info = GoogleSAAuth(audience=FAKE_AUDIENCE).validate_token(FAKE_TOKEN)
        assert isinstance(info, TokenInfo)
        assert info.email == VALID_TOKENINFO["email"]
        assert info.audience == VALID_TOKENINFO["aud"]

    def test_calls_tokeninfo_with_token_param(self, mock_tokeninfo_ok):
        GoogleSAAuth(audience=FAKE_AUDIENCE).validate_token(FAKE_TOKEN)
        _, kwargs = mock_tokeninfo_ok.call_args
        assert kwargs["params"]["id_token"] == FAKE_TOKEN

    def test_calls_google_tokeninfo_url(self, mock_tokeninfo_ok):
        GoogleSAAuth(audience=FAKE_AUDIENCE).validate_token(FAKE_TOKEN)
        assert mock_tokeninfo_ok.call_args[0][0] == "https://oauth2.googleapis.com/tokeninfo"

    def test_raises_on_error_description(self):
        resp = Mock()
        resp.raise_for_status = Mock()
        resp.json.return_value = {"error_description": "Invalid token"}
        with patch("app.reporting.auth.http_requests.get", return_value=resp):
            with pytest.raises(ValueError, match="Token inválido"):
                GoogleSAAuth(audience=FAKE_AUDIENCE).validate_token(FAKE_TOKEN)

    def test_raises_on_http_400(self):
        resp = Mock()
        resp.raise_for_status.side_effect = requests.exceptions.HTTPError(
            response=Mock(status_code=400)
        )
        with patch("app.reporting.auth.http_requests.get", return_value=resp):
            with pytest.raises(requests.exceptions.HTTPError):
                GoogleSAAuth(audience=FAKE_AUDIENCE).validate_token("bad-token")

    def test_raises_on_network_error(self):
        with patch(
            "app.reporting.auth.http_requests.get",
            side_effect=requests.exceptions.ConnectionError("timeout"),
        ):
            with pytest.raises(requests.exceptions.ConnectionError):
                GoogleSAAuth(audience=FAKE_AUDIENCE).validate_token(FAKE_TOKEN)


# ─────────────────────────────────────────────────────────────────────────────
# ProfilingApiClient — HTTP client
# ─────────────────────────────────────────────────────────────────────────────

class TestProfilingApiClient:
    def _make_mock_session(self, status_code: int = 200, raise_error=None):
        resp = Mock()
        resp.status_code = status_code
        if raise_error:
            resp.raise_for_status.side_effect = raise_error
        else:
            resp.raise_for_status = Mock()
        session = Mock(spec=requests.Session)
        session.post.return_value = resp
        return session

    def test_posts_to_configured_url(self, mock_fetch_gcp_token):
        cfg = _settings(api_scheme="http", api_host="blooquality-api.bloo.svc",
                        api_port=8080, api_jobs_complete_path="/internal/jobs/complete")
        session = self._make_mock_session()
        client = ProfilingApiClient(tenant=FAKE_TENANT, session=session, settings=cfg)
        client.post_job_complete(FAKE_PAYLOAD)
        assert session.post.call_args[0][0] == "http://blooquality-api.bloo.svc:8080/internal/jobs/complete"

    def test_sends_x_google_id_token_header(self, mock_fetch_gcp_token):
        session = self._make_mock_session()
        client = ProfilingApiClient(tenant=FAKE_TENANT, session=session, settings=_settings())
        client.post_job_complete(FAKE_PAYLOAD)
        headers = session.post.call_args[1]["headers"]
        assert headers["X-Google-Id-Token"] == f"Bearer {FAKE_TOKEN}"

    def test_sends_x_bloo_tenant_header(self, mock_fetch_gcp_token):
        session = self._make_mock_session()
        client = ProfilingApiClient(tenant=FAKE_TENANT, session=session, settings=_settings())
        client.post_job_complete(FAKE_PAYLOAD)
        headers = session.post.call_args[1]["headers"]
        assert headers["X-Bloo-Tenant"] == FAKE_TENANT

    def test_tenant_header_value_matches_constructor_arg(self, mock_fetch_gcp_token):
        tenant = "procibernetica"
        session = self._make_mock_session()
        client = ProfilingApiClient(tenant=tenant, session=session, settings=_settings())
        client.post_job_complete(FAKE_PAYLOAD)
        headers = session.post.call_args[1]["headers"]
        assert headers["X-Bloo-Tenant"] == tenant

    def test_skip_auth_sends_tenant_header(self):
        """X-Bloo-Tenant must be present even when auth is skipped."""
        session = self._make_mock_session()
        client = ProfilingApiClient(tenant=FAKE_TENANT, session=session,
                                    settings=_settings(api_skip_auth=True))
        client.post_job_complete(FAKE_PAYLOAD)
        headers = session.post.call_args[1]["headers"]
        assert headers["X-Bloo-Tenant"] == FAKE_TENANT

    def test_skip_auth_omits_id_token_header(self):
        """API_SKIP_AUTH=true → no X-Google-Id-Token header."""
        session = self._make_mock_session()
        client = ProfilingApiClient(tenant=FAKE_TENANT, session=session,
                                    settings=_settings(api_skip_auth=True))
        client.post_job_complete(FAKE_PAYLOAD)
        headers = session.post.call_args[1]["headers"]
        assert "X-Google-Id-Token" not in headers

    def test_sends_json_content_type_header(self, mock_fetch_gcp_token):
        session = self._make_mock_session()
        client = ProfilingApiClient(tenant=FAKE_TENANT, session=session, settings=_settings())
        client.post_job_complete(FAKE_PAYLOAD)
        assert session.post.call_args[1]["headers"]["Content-Type"] == "application/json"

    def test_sends_full_payload(self, mock_fetch_gcp_token):
        session = self._make_mock_session()
        client = ProfilingApiClient(tenant=FAKE_TENANT, session=session, settings=_settings())
        client.post_job_complete(FAKE_PAYLOAD)
        assert session.post.call_args[1]["json"] == FAKE_PAYLOAD

    def test_raises_on_4xx_response(self, mock_fetch_gcp_token):
        err = requests.exceptions.HTTPError(response=Mock(status_code=403))
        session = self._make_mock_session(status_code=403, raise_error=err)
        client = ProfilingApiClient(tenant=FAKE_TENANT, session=session, settings=_settings())
        with pytest.raises(requests.exceptions.HTTPError):
            client.post_job_complete(FAKE_PAYLOAD)

    def test_raises_on_5xx_response(self, mock_fetch_gcp_token):
        err = requests.exceptions.HTTPError(response=Mock(status_code=500))
        session = self._make_mock_session(status_code=500, raise_error=err)
        client = ProfilingApiClient(tenant=FAKE_TENANT, session=session, settings=_settings())
        with pytest.raises(requests.exceptions.HTTPError):
            client.post_job_complete(FAKE_PAYLOAD)

    def test_session_has_retry_adapter_for_http(self):
        session = _build_session(retries=3)
        from requests.adapters import HTTPAdapter
        assert isinstance(session.get_adapter("http://example.com"), HTTPAdapter)
        assert session.get_adapter("http://example.com").max_retries.total == 3

    def test_retry_covers_transient_status_codes(self):
        adapter = _build_session(retries=3).get_adapter("http://example.com")
        for code in _RETRY_STATUSES:
            assert code in adapter.max_retries.status_forcelist

    def test_url_includes_port(self, mock_fetch_gcp_token):
        session = self._make_mock_session()
        client = ProfilingApiClient(tenant=FAKE_TENANT, session=session,
                                    settings=_settings(api_host="myapi.svc", api_port=9090))
        client.post_job_complete(FAKE_PAYLOAD)
        assert ":9090" in session.post.call_args[0][0]

    def test_id_token_audience_is_full_url(self):
        """_fetch_id_token debe recibir la URL completa del endpoint (igual que diagnosis)."""
        with patch("app.reporting.client._fetch_id_token", return_value=FAKE_TOKEN) as mock_fetch:
            session = self._make_mock_session()
            client = ProfilingApiClient(
                tenant=FAKE_TENANT, session=session,
                settings=_settings(
                    api_scheme="http",
                    api_host="blooquality-api.bloo.svc",
                    api_port=8080,
                    api_jobs_complete_path="/internal/jobs/complete",
                ),
            )
            client.post_job_complete(FAKE_PAYLOAD)
        audience_used = mock_fetch.call_args[0][0]
        assert audience_used == "http://blooquality-api.bloo.svc:8080/internal/jobs/complete"


# ─────────────────────────────────────────────────────────────────────────────
# TokenManager.job_cost_data — payload construction
# ─────────────────────────────────────────────────────────────────────────────

class TestTokenManagerJobCostData:
    def _build_payload(self, run_id=FAKE_RUN_ID, job_name=FAKE_JOB):
        with (
            patch.object(TokenManager, "_process_duration_seconds", return_value=99),
            patch.object(TokenManager, "_cpu_millicore_seconds",    return_value=652),
            patch.object(TokenManager, "_mem_bytes",                return_value=458_752 * 1024),
        ):
            return TokenManager.job_cost_data(job_name=job_name, run_id=run_id)

    def test_job_type_is_diagnosis(self):
        assert self._build_payload()["jobType"] == "REMEDIATION"

    def test_job_name_in_payload(self):
        assert self._build_payload(job_name=FAKE_JOB)["jobName"] == FAKE_JOB

    def test_run_id_included_in_payload(self):
        run_id = str(uuid.uuid4())
        assert self._build_payload(run_id=run_id)["runId"] == run_id

    def test_cost_data_keys_present(self):
        keys = self._build_payload()["costData"].keys()
        assert {"cpuMillicoreSeconds", "memMibSeconds", "durationSeconds"} <= set(keys)

    def test_duration_seconds_value(self):
        assert self._build_payload()["costData"]["durationSeconds"] == 99

    def test_cpu_millicore_seconds_value(self):
        assert self._build_payload()["costData"]["cpuMillicoreSeconds"] == 652

    def test_mem_mib_seconds_is_mib_times_duration(self):
        assert self._build_payload()["costData"]["memMibSeconds"] == 448 * 99

    def test_run_id_is_real_not_static(self):
        r1, r2 = str(uuid.uuid4()), str(uuid.uuid4())
        assert self._build_payload(run_id=r1)["runId"] != self._build_payload(run_id=r2)["runId"]

    def test_process_duration_seconds_returns_nonzero(self):
        """Regression: time.time() debe estar disponible — antes faltaba import time."""
        fake_proc = MagicMock()
        fake_proc.create_time.return_value = time.time() - 42
        psutil_mock = MagicMock()
        psutil_mock.Process.return_value = fake_proc
        with patch("app.remediation._psutil", psutil_mock):
            duration = TokenManager._process_duration_seconds()
        assert duration >= 40


# ─────────────────────────────────────────────────────────────────────────────
# report_job_complete — orchestrator
# ─────────────────────────────────────────────────────────────────────────────

class TestReportJobComplete:
    def _make_client(self, side_effect=None):
        client = Mock(spec=ProfilingApiClient)
        if side_effect:
            client.post_job_complete.side_effect = side_effect
        return client

    def test_post_called_on_success(self, mock_job_cost_data):
        client = self._make_client()
        report_job_complete(FAKE_JOB, FAKE_RUN_ID, FAKE_TENANT, client=client)
        client.post_job_complete.assert_called_once()

    def test_post_called_with_correct_payload(self, mock_job_cost_data):
        client = self._make_client()
        report_job_complete(FAKE_JOB, FAKE_RUN_ID, FAKE_TENANT, client=client)
        (payload,) = client.post_job_complete.call_args[0]
        assert payload == FAKE_PAYLOAD

    def test_run_id_in_dispatched_payload(self, mock_job_cost_data):
        client = self._make_client()
        report_job_complete(FAKE_JOB, FAKE_RUN_ID, FAKE_TENANT, client=client)
        (payload,) = client.post_job_complete.call_args[0]
        assert payload["runId"] == FAKE_RUN_ID

    def test_job_name_in_dispatched_payload(self, mock_job_cost_data):
        client = self._make_client()
        report_job_complete(FAKE_JOB, FAKE_RUN_ID, FAKE_TENANT, client=client)
        (payload,) = client.post_job_complete.call_args[0]
        assert payload["jobName"] == FAKE_JOB

    def test_does_not_raise_when_api_returns_5xx(self, mock_job_cost_data):
        client = self._make_client(
            side_effect=requests.exceptions.HTTPError(response=Mock(status_code=500))
        )
        report_job_complete(FAKE_JOB, FAKE_RUN_ID, FAKE_TENANT, client=client)

    def test_does_not_raise_when_network_error(self, mock_job_cost_data):
        client = self._make_client(
            side_effect=requests.exceptions.ConnectionError("refused")
        )
        report_job_complete(FAKE_JOB, FAKE_RUN_ID, FAKE_TENANT, client=client)

    def test_does_not_raise_when_client_raises_unexpectedly(self, mock_job_cost_data):
        client = self._make_client(side_effect=RuntimeError("unexpected"))
        report_job_complete(FAKE_JOB, FAKE_RUN_ID, FAKE_TENANT, client=client)

    def test_skipped_when_reporting_disabled(self, monkeypatch, mock_job_cost_data):
        monkeypatch.setenv("REPORTING_ENABLED", "false")
        import importlib
        import app.reporting.reporter as rep_mod
        importlib.reload(rep_mod)
        client = self._make_client()
        rep_mod.report_job_complete(FAKE_JOB, FAKE_RUN_ID, FAKE_TENANT, client=client)
        client.post_job_complete.assert_not_called()
        importlib.reload(rep_mod)


# ─────────────────────────────────────────────────────────────────────────────
# main.py integration — report invoked on success, skipped on failure
# ─────────────────────────────────────────────────────────────────────────────

import importlib


class TestMainIntegration:
    """Tests that report_job_complete is wired correctly in main().

    All Spark and network calls are mocked — no JVM required.
    """

    _SUCCESS_RESULT = {
        "status": "success",
        "source_table": "test.table",
        "total_records": 100,
        "records_needing_remediation": 10,
        "total_transformed": 10,
        "total_failed": 0,
        "success_rate": 100.0,
        "unique_records_transformed": 10,
        "versioned_table": None,
        "versioned_record_count": 0,
        "rules_breakdown": [],
        "multi_rule_records": [],
    }

    def _make_injector(self, tenant: str = FAKE_TENANT, num_sources: int = 1):
        """Return a mock Injector whose .get() resolves SparkService, CLIArgs, ConfigProvider, AppSettings."""
        from app.config.settings import AppSettings, CLIArgs
        from app.interfaces.config_provider import ConfigProvider
        from app.service.spark import SparkService

        mock_spark_session = MagicMock()
        mock_spark_session.sparkContext.applicationId = "spark-test-123"

        mock_spark_svc = MagicMock(spec=SparkService)
        mock_spark_svc.get_spark_session.return_value = mock_spark_session

        mock_args = MagicMock(spec=CLIArgs)
        mock_args.tenant = tenant
        mock_args.path = "/fake/config.json"
        mock_args.source_schema = "tenant_data"
        mock_args.target_schema = "bq_results"
        mock_args.sample_fraction = 1.0

        mock_sources = []
        for i in range(num_sources):
            src = MagicMock()
            src.id = i + 1
            src.sourceTable = f"test.table_{i}"
            mock_sources.append(src)

        mock_config = MagicMock()
        mock_config.sources = mock_sources
        mock_config.rules = []
        mock_config.imported = []

        mock_config_provider = MagicMock(spec=ConfigProvider)
        mock_config_provider.get_config.return_value = mock_config

        def _get(cls):
            if cls is SparkService:   return mock_spark_svc
            if cls is CLIArgs:        return mock_args
            if cls is ConfigProvider: return mock_config_provider
            # Constructed lazily (not at _make_injector() call time) so tests that
            # monkeypatch env vars (e.g. HOSTNAME) before calling main() see them —
            # pydantic-settings reads the environment at AppSettings() construction.
            if cls is AppSettings:    return AppSettings()
            return MagicMock()

        injector = MagicMock()
        injector.get.side_effect = _get
        return injector

    def test_report_called_after_successful_job(self):
        import main as main_module
        importlib.reload(main_module)

        with (
            patch("main.Injector") as mock_injector_cls,
            patch("main.DataRemediator") as mock_remediator_cls,
            patch("main.report_job_complete") as mock_report,
            patch("main._export_detailed_log_to_json"),
            patch("sys.exit"),
        ):
            mock_injector_cls.return_value = self._make_injector(tenant=FAKE_TENANT, num_sources=1)
            mock_remediator_cls.return_value.run_complete_remediation.return_value = self._SUCCESS_RESULT

            main_module.main()

        mock_report.assert_called_once()
        call_kwargs = mock_report.call_args
        tenant_in_report = call_kwargs.kwargs.get("tenant") or call_kwargs.args[2]
        assert tenant_in_report == FAKE_TENANT

    def test_job_name_uses_hostname_env_var(self, monkeypatch):
        """HOSTNAME set → job_name debe ser el valor de HOSTNAME."""
        import main as main_module
        importlib.reload(main_module)
        monkeypatch.setenv("HOSTNAME", "my-driver-pod")

        with (
            patch("main.Injector") as mock_injector_cls,
            patch("main.DataRemediator") as mock_remediator_cls,
            patch("main.report_job_complete") as mock_report,
            patch("main._export_detailed_log_to_json"),
            patch("sys.exit"),
        ):
            mock_injector_cls.return_value = self._make_injector(num_sources=1)
            mock_remediator_cls.return_value.run_complete_remediation.return_value = self._SUCCESS_RESULT
            main_module.main()

        job_name = mock_report.call_args.kwargs.get("job_name") or mock_report.call_args.args[0]
        assert job_name == "my-driver-pod"

    def test_job_name_uses_spark_app_id_when_hostname_not_set(self, monkeypatch):
        """Sin HOSTNAME → job_name debe ser sparkContext.applicationId."""
        import main as main_module
        importlib.reload(main_module)
        monkeypatch.delenv("HOSTNAME", raising=False)

        with (
            patch("main.Injector") as mock_injector_cls,
            patch("main.DataRemediator") as mock_remediator_cls,
            patch("main.report_job_complete") as mock_report,
            patch("main._export_detailed_log_to_json"),
            patch("sys.exit"),
        ):
            mock_injector_cls.return_value = self._make_injector(num_sources=1)
            mock_remediator_cls.return_value.run_complete_remediation.return_value = self._SUCCESS_RESULT
            main_module.main()

        job_name = mock_report.call_args.kwargs.get("job_name") or mock_report.call_args.args[0]
        assert job_name == "spark-test-123"

    def test_run_id_passed_to_report_matches_job_run_id(self):
        """El run_id que llega a report_job_complete es el generado en main()."""
        import main as main_module
        importlib.reload(main_module)

        fixed_uuid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        with (
            patch("main.Injector") as mock_injector_cls,
            patch("main.DataRemediator") as mock_remediator_cls,
            patch("main.report_job_complete") as mock_report,
            patch("main._export_detailed_log_to_json"),
            patch("main.uuid.uuid4", return_value=fixed_uuid),
            patch("sys.exit"),
        ):
            mock_injector_cls.return_value = self._make_injector(num_sources=1)
            mock_remediator_cls.return_value.run_complete_remediation.return_value = self._SUCCESS_RESULT
            main_module.main()

        run_id = mock_report.call_args.kwargs.get("run_id") or mock_report.call_args.args[1]
        assert run_id == fixed_uuid

    def test_report_not_called_when_source_fails(self):
        import main as main_module
        importlib.reload(main_module)

        with (
            patch("main.Injector") as mock_injector_cls,
            patch("main.DataRemediator") as mock_remediator_cls,
            patch("main.report_job_complete") as mock_report,
            patch("main._export_detailed_log_to_json"),
            patch("sys.exit"),
        ):
            mock_injector_cls.return_value = self._make_injector(tenant=FAKE_TENANT, num_sources=1)
            mock_remediator_cls.return_value.run_complete_remediation.side_effect = RuntimeError("source failed")

            main_module.main()

        mock_report.assert_not_called()
