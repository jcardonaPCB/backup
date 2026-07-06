"""Google Service Account authentication — id_token generation and validation.

Supports:
  - GKE Workload Identity (metadata server) — zero config in GKE pods.
  - Local JSON key via GOOGLE_APPLICATION_CREDENTIALS for development.

Both paths use google.oauth2.id_token.fetch_id_token, which selects the
right credential source automatically (ADC order).
"""

import logging
import os
from dataclasses import dataclass

import requests as http_requests
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token as google_id_token

log = logging.getLogger(__name__)

_TOKENINFO_URL      = "https://oauth2.googleapis.com/tokeninfo"
_VALIDATE_TIMEOUT_S = int(os.getenv("TOKEN_VALIDATE_TIMEOUT_S", "5"))


@dataclass(frozen=True)
class TokenInfo:
    email: str
    audience: str
    expiry: int


class GoogleSAAuth:
    """Fetches and validates a Google id_token for a target audience."""

    def __init__(self, audience: str) -> None:
        self.audience = audience

    def get_id_token(self) -> str:
        """Return a signed id_token using Application Default Credentials.

        On GKE with Workload Identity the metadata server is used.
        Locally, set GOOGLE_APPLICATION_CREDENTIALS to a SA JSON key file.
        """
        request = GoogleRequest()
        token = google_id_token.fetch_id_token(request, self.audience)
        log.debug("id_token obtenido  audience=%s", self.audience)
        return token

    def validate_token(self, token: str) -> TokenInfo:
        """Validate *token* against Google tokeninfo; raise on any failure."""
        resp = http_requests.get(
            _TOKENINFO_URL,
            params={"id_token": token},
            timeout=_VALIDATE_TIMEOUT_S,
        )
        resp.raise_for_status()
        data = resp.json()
        if "error_description" in data:
            raise ValueError(f"Token inválido: {data['error_description']}")
        info = TokenInfo(
            email=data.get("email", ""),
            audience=data.get("aud", ""),
            expiry=int(data.get("exp", 0)),
        )
        log.debug("Token válido  email=%s  aud=%s", info.email, info.audience)
        return info
