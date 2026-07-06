"""Ciclo de vida de conexiones a fuentes externas.

Responsabilidades:
  connect    — valida ping, guarda creds en Secret Manager, registra metadatos en BD
  disconnect — elimina secret y borra registro
  resolve    — verifica TTL y recupera ConnectionConfig desde Secret Manager
"""
import sqlalchemy
from sqlalchemy import text

from app.dto.connection_models import ConnectionConfig
from app.services.connector import build_external_engine, build_mongodb_client
from app.utils.logger import get_logger
from app.utils.secret_manager import SecretManagerClient

logger = get_logger(__name__)

_DDL = """
CREATE TABLE IF NOT EXISTS {schema}.connections (
    connection_id UUID      PRIMARY KEY DEFAULT gen_random_uuid(),
    engine_type   TEXT      NOT NULL,
    host          TEXT,
    database      TEXT      NOT NULL,
    schema_name   TEXT,
    tenant_id     TEXT      NOT NULL DEFAULT 'default',
    created_at    TIMESTAMP DEFAULT NOW(),
    expires_at    TIMESTAMP DEFAULT NOW() + INTERVAL '4 hours'
)
"""


class ConnectionService:

    def __init__(
        self,
        catalog_schema: str = "bq_catalog",
        secret_client: SecretManagerClient = None,
    ) -> None:
        self.s = catalog_schema
        self._secrets = secret_client

    # ------------------------------------------------------------------
    # connect
    # ------------------------------------------------------------------

    def connect(self, engine: sqlalchemy.engine.Engine, config: ConnectionConfig, tenant_id: str = "default") -> dict:
        """Validates connection, stores credentials, returns connection metadata."""
        self._ping(config)

        with engine.begin() as conn:
            conn.execute(text(_DDL.format(schema=self.s)))
            conn.execute(text(f"DELETE FROM {self.s}.connections WHERE expires_at < NOW()"))

            result = conn.execute(
                text(
                    f"INSERT INTO {self.s}.connections (engine_type, host, database, schema_name, tenant_id) "
                    f"VALUES (:engine, :host, :db, :schema, :tid) "
                    f"RETURNING connection_id, expires_at"
                ),
                {
                    "engine": config.engine_type,
                    "host": config.host or None,
                    "db": config.database,
                    "schema": config.schema_name or None,
                    "tid": tenant_id,
                },
            )
            row = result.fetchone()
            connection_id = str(row[0])
            expires_at = row[1].isoformat() if row[1] else None

        if self._secrets:
            self._secrets.store(connection_id, config.model_dump())

        logger.info(f"Conexion creada: {connection_id} → {config.engine_type}://{config.host}/{config.database}")
        return {
            "connection_id": connection_id,
            "engine_type": config.engine_type,
            "database": config.database,
            "expires_at": expires_at,
        }

    # ------------------------------------------------------------------
    # disconnect
    # ------------------------------------------------------------------

    def disconnect(self, engine: sqlalchemy.engine.Engine, connection_id: str, tenant_id: str = "default") -> None:
        """Deletes Secret Manager secret and connection metadata."""
        if self._secrets:
            self._secrets.delete(connection_id)

        with engine.begin() as conn:
            conn.execute(
                text(f"DELETE FROM {self.s}.connections WHERE connection_id=:cid AND tenant_id=:tid"),
                {"cid": connection_id, "tid": tenant_id},
            )
        logger.info(f"Conexion eliminada: {connection_id}")

    # ------------------------------------------------------------------
    # resolve
    # ------------------------------------------------------------------

    def resolve(self, engine: sqlalchemy.engine.Engine, connection_id: str, tenant_id: str = "default"):
        """Returns ConnectionConfig for an active connection, or None if expired/missing."""
        with engine.connect() as conn:
            result = conn.execute(
                text(
                    f"SELECT connection_id FROM {self.s}.connections "
                    f"WHERE connection_id=:cid AND tenant_id=:tid AND expires_at > NOW()"
                ),
                {"cid": connection_id, "tid": tenant_id},
            )
            if not result.fetchone():
                return None

        if not self._secrets:
            return None

        creds = self._secrets.retrieve(connection_id)
        if not creds:
            return None

        return ConnectionConfig(**creds)

    # ------------------------------------------------------------------
    # Internal: ping
    # ------------------------------------------------------------------

    def _ping(self, config: ConnectionConfig) -> None:
        """Raises ConnectionError if the source cannot be reached."""
        try:
            if config.engine_type == "mongodb":
                client = build_mongodb_client(config)
                client.admin.command("ping")
                client.close()
            else:
                ext = build_external_engine(config)
                with ext.connect() as conn:
                    conn.execute(sqlalchemy.text("SELECT 1"))
        except Exception as exc:
            raise ConnectionError(f"No se pudo conectar a la fuente: {exc}") from exc
