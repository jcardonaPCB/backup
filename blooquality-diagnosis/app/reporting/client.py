"""HTTP client for the blooquality profiling reporting API.

Configuration is read from AppSettings (pydantic-settings), which maps
the following environment variables:
    API_SCHEME               http | https          (default: http)
    API_HOST                 K8s service FQDN      (default: blooquality-api.bloo.svc)
    API_JOBS_COMPLETE_PATH   endpoint path         (default: /internal/jobs/complete)
    API_TIMEOUT_S            per-request timeout   (default: 10)
    API_RETRIES              max retry attempts    (default: 3)
"""

import logging
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from app.config.settings import AppSettings

log = logging.getLogger(__name__)

_RETRY_STATUSES = {429, 500, 502, 503, 504}

_METADATA_IDENTITY_URL = (
    "http://metadata.google.internal/computeMetadata/v1"
    "/instance/service-accounts/default/identity"
)


def _fetch_id_token(audience: str) -> str:
    resp = requests.get(
        _METADATA_IDENTITY_URL,
        params={"audience": audience, "format": "full"},
        headers={"Metadata-Flavor": "Google"},
        timeout=5,
    )
    resp.raise_for_status()
    return resp.text.strip()


def _build_session(retries: int) -> requests.Session:
    retry = Retry(
        total=retries,
        backoff_factor=0.5,
        status_forcelist=_RETRY_STATUSES,
        allowed_methods={"POST"},
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session = requests.Session()
    session.mount("http://",  adapter)
    session.mount("https://", adapter)
    return session


class ProfilingApiClient:
    """Thread-safe HTTP client with connection pooling and retry logic."""

    def __init__(
        self,
        tenant: str,
        session: requests.Session | None = None,
        settings: AppSettings | None = None,
    ) -> None:
        cfg = settings or AppSettings()
        self._tenant    = tenant
        self._timeout   = cfg.api_timeout_s
        self._skip_auth = cfg.api_skip_auth
        self._session   = session or _build_session(cfg.api_retries)
        self._url = f"{cfg.api_scheme}://{cfg.api_host}:{cfg.api_port}{cfg.api_jobs_complete_path}"

    def post_job_complete(self, payload: dict[str, Any]) -> None:
        """POST *payload* to the reporting endpoint.

        In GKE fetches a Bearer token from the GCP metadata server.
        Set API_SKIP_AUTH=true to bypass auth in local dev.
        """
        if self._skip_auth:
            headers = {
                "X-Bloo-Tenant": self._tenant,
                "Content-Type":  "application/json",
            }
            log.debug("Auth omitida (API_SKIP_AUTH=true)")
        else:
            id_token = _fetch_id_token(self._url)
            log.info("id_token obtenido: %s...%s (len=%d)",
                     id_token[:20], id_token[-10:], len(id_token))
            headers = {
                "X-Bloo-Tenant":     self._tenant,
                "X-Google-Id-Token": f"Bearer {id_token}",
                "Content-Type":      "application/json",
            }
        log.info(
            "POST %s  jobName=%s  runId=%s  tenant=%s",
            self._url, payload.get("jobName"), payload.get("runId"), self._tenant,
        )
        resp = self._session.post(
            self._url,
            json=payload,
            headers=headers,
            timeout=self._timeout,
        )
        resp.raise_for_status()
        log.info("Reporting API respondió  status=%d", resp.status_code)
