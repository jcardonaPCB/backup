"""Wrapper de GCP Secret Manager para credenciales de conexiones externas.

Cada conexion activa tiene un secret con nombre 'catalog-conn-{connection_id}'
que almacena las credenciales como JSON. El secret se elimina en disconnect
o cuando expira el TTL (via cleanup periodico).

IAM requerido en la service account de Cloud Run:
    roles/secretmanager.admin
    (o roles/secretmanager.secretAccessor + secretVersionManager + secretDeleter)
"""
import json
from typing import Optional

from app.utils.logger import get_logger

logger = get_logger(__name__)


class SecretManagerClient:

    def __init__(self, project_id: str) -> None:
        self.project_id = project_id
        self._client = None

    @property
    def _sm(self):
        if self._client is None:
            from google.cloud import secretmanager
            self._client = secretmanager.SecretManagerServiceClient()
        return self._client

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def store(self, connection_id: str, credentials: dict) -> None:
        """Crea un secret nuevo con las credenciales JSON."""
        secret_id = self._secret_id(connection_id)
        parent = f"projects/{self.project_id}"

        self._sm.create_secret(
            request={
                "parent": parent,
                "secret_id": secret_id,
                "secret": {"replication": {"automatic": {}}},
            }
        )
        self._sm.add_secret_version(
            request={
                "parent": f"{parent}/secrets/{secret_id}",
                "payload": {"data": json.dumps(credentials).encode()},
            }
        )
        logger.info(f"Secret almacenado: {secret_id}")

    def retrieve(self, connection_id: str) -> Optional[dict]:
        """Retorna las credenciales del secret o None si no existe."""
        name = f"projects/{self.project_id}/secrets/{self._secret_id(connection_id)}/versions/latest"
        try:
            resp = self._sm.access_secret_version(request={"name": name})
            return json.loads(resp.payload.data.decode())
        except Exception as exc:
            logger.warning(f"No se pudo leer secret para {connection_id}: {exc}")
            return None

    def delete(self, connection_id: str) -> None:
        """Elimina el secret y todas sus versiones."""
        name = f"projects/{self.project_id}/secrets/{self._secret_id(connection_id)}"
        try:
            self._sm.delete_secret(request={"name": name})
            logger.info(f"Secret eliminado: {self._secret_id(connection_id)}")
        except Exception as exc:
            logger.warning(f"No se pudo eliminar secret para {connection_id}: {exc}")

    # ------------------------------------------------------------------
    # Helper
    # ------------------------------------------------------------------

    @staticmethod
    def _secret_id(connection_id: str) -> str:
        return f"catalog-conn-{connection_id}"
