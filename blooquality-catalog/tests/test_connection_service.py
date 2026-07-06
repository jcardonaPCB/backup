"""Tests unitarios para ConnectionService.

Cubre:
- connect: ping exitoso → guarda en Secret Manager → inserta en BD → retorna connection_id
- connect: ping fallido → lanza ConnectionError
- connect: sin Secret Manager configurado → no llama store
- disconnect: elimina secret y borra fila de BD
- disconnect: sin Secret Manager → no llama delete
- resolve: connection_id activo → retorna ConnectionConfig
- resolve: connection_id expirado/no encontrado → retorna None
- resolve: sin Secret Manager → retorna None
- resolve: secret no encontrado → retorna None

No requiere DB real ni GCP — mockea engine, SecretManagerClient y _ping.
"""
import pytest
from unittest.mock import MagicMock, patch, call

from app.services.connection_service import ConnectionService
from app.dto.connection_models import ConnectionConfig
from app.utils.secret_manager import SecretManagerClient


def make_pg_config(**kwargs):
    defaults = {
        "engine_type": "postgresql",
        "host": "localhost",
        "database": "mydb",
        "username": "user",
        "password": "pass",
    }
    defaults.update(kwargs)
    return ConnectionConfig(**defaults)


def make_mock_engine():
    conn = MagicMock()
    conn.__enter__ = MagicMock(return_value=conn)
    conn.__exit__ = MagicMock(return_value=False)
    engine = MagicMock()
    engine.connect.return_value = conn
    engine.begin.return_value = conn
    return engine, conn


@pytest.fixture
def mock_secrets():
    return MagicMock(spec=SecretManagerClient)


@pytest.fixture
def service(mock_secrets):
    return ConnectionService(catalog_schema="bq_catalog", secret_client=mock_secrets)


@pytest.fixture
def service_no_secrets():
    return ConnectionService(catalog_schema="bq_catalog", secret_client=None)


# ---------------------------------------------------------------------------
# connect
# ---------------------------------------------------------------------------

class TestConnect:

    def test_ping_exitoso_retorna_connection_metadata(self, service, mock_secrets):
        engine, conn = make_mock_engine()
        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, i: ("conn-uuid-123" if i == 0 else None)
        mock_result = MagicMock()
        mock_result.fetchone.return_value = mock_row
        conn.execute.return_value = mock_result

        config = make_pg_config()
        with patch.object(service, "_ping"):
            result = service.connect(engine, config)

        assert "connection_id" in result
        assert result["engine_type"] == "postgresql"
        assert result["database"] == "mydb"

    def test_almacena_credenciales_en_secret_manager(self, service, mock_secrets):
        engine, conn = make_mock_engine()
        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, i: ("conn-uuid-123" if i == 0 else None)
        mock_result = MagicMock()
        mock_result.fetchone.return_value = mock_row
        conn.execute.return_value = mock_result

        config = make_pg_config()
        with patch.object(service, "_ping"):
            service.connect(engine, config)

        mock_secrets.store.assert_called_once()
        call_args = mock_secrets.store.call_args
        creds = call_args[0][1]
        assert creds["engine_type"] == "postgresql"
        assert creds["database"] == "mydb"

    def test_ping_falla_lanza_connection_error(self, service):
        engine, _ = make_mock_engine()
        config = make_pg_config()
        with patch.object(service, "_ping", side_effect=ConnectionError("No se pudo conectar")):
            with pytest.raises(ConnectionError, match="No se pudo conectar"):
                service.connect(engine, config)

    def test_sin_secret_manager_no_llama_store(self, service_no_secrets):
        engine, conn = make_mock_engine()
        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, i: ("conn-uuid" if i == 0 else None)
        mock_result = MagicMock()
        mock_result.fetchone.return_value = mock_row
        conn.execute.return_value = mock_result

        config = make_pg_config()
        with patch.object(service_no_secrets, "_ping"):
            result = service_no_secrets.connect(engine, config)

        assert "connection_id" in result

    def test_connect_inserta_en_bd(self, service):
        engine, conn = make_mock_engine()
        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, i: ("conn-uuid" if i == 0 else None)
        mock_result = MagicMock()
        mock_result.fetchone.return_value = mock_row
        conn.execute.return_value = mock_result

        config = make_pg_config()
        with patch.object(service, "_ping"):
            service.connect(engine, config)

        # Execute llamado al menos para DDL, cleanup y INSERT
        assert conn.execute.call_count >= 3


# ---------------------------------------------------------------------------
# disconnect
# ---------------------------------------------------------------------------

class TestDisconnect:

    def test_elimina_secret_y_borra_fila(self, service, mock_secrets):
        engine, conn = make_mock_engine()
        service.disconnect(engine, "conn-uuid-123")

        mock_secrets.delete.assert_called_once_with("conn-uuid-123")
        conn.execute.assert_called_once()
        sql = str(conn.execute.call_args[0][0])
        assert "delete" in sql.lower()

    def test_pasa_connection_id_correcto_a_bd(self, service):
        engine, conn = make_mock_engine()
        service.disconnect(engine, "my-conn-id")
        params = conn.execute.call_args[0][1]
        assert params["cid"] == "my-conn-id"

    def test_sin_secret_manager_no_falla(self, service_no_secrets):
        engine, conn = make_mock_engine()
        service_no_secrets.disconnect(engine, "conn-xyz")
        conn.execute.assert_called_once()


# ---------------------------------------------------------------------------
# resolve
# ---------------------------------------------------------------------------

class TestResolve:

    def test_connection_activa_retorna_config(self, service, mock_secrets):
        engine, conn = make_mock_engine()
        mock_row = MagicMock()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = mock_row
        conn.execute.return_value = mock_result

        mock_secrets.retrieve.return_value = {
            "engine_type": "postgresql",
            "host": "db.host.com",
            "database": "mydb",
            "username": "user",
            "password": "pass",
            "schema_name": "",
            "service_name": "",
            "port": None,
        }

        result = service.resolve(engine, "active-conn-id")

        assert result is not None
        assert isinstance(result, ConnectionConfig)
        assert result.engine_type == "postgresql"
        mock_secrets.retrieve.assert_called_once_with("active-conn-id")

    def test_connection_expirada_retorna_none(self, service):
        engine, conn = make_mock_engine()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = None
        conn.execute.return_value = mock_result

        result = service.resolve(engine, "expired-conn-id")

        assert result is None

    def test_sin_secret_manager_retorna_none(self, service_no_secrets):
        engine, conn = make_mock_engine()
        mock_row = MagicMock()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = mock_row
        conn.execute.return_value = mock_result

        result = service_no_secrets.resolve(engine, "conn-id")

        assert result is None

    def test_secret_no_encontrado_retorna_none(self, service, mock_secrets):
        engine, conn = make_mock_engine()
        mock_row = MagicMock()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = mock_row
        conn.execute.return_value = mock_result

        mock_secrets.retrieve.return_value = None

        result = service.resolve(engine, "conn-id")

        assert result is None

    def test_query_filtra_por_ttl(self, service):
        engine, conn = make_mock_engine()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = None
        conn.execute.return_value = mock_result

        service.resolve(engine, "some-conn-id")

        sql = str(conn.execute.call_args[0][0])
        assert "expires_at" in sql.lower()
        assert "now" in sql.lower()


# ---------------------------------------------------------------------------
# _ping
# ---------------------------------------------------------------------------

class TestPing:

    def test_ping_postgresql_exitoso(self):
        service = ConnectionService()
        config = make_pg_config()
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_engine.connect.return_value = mock_conn

        with patch("app.services.connection_service.build_external_engine", return_value=mock_engine):
            service._ping(config)

        mock_conn.execute.assert_called_once()

    def test_ping_falla_lanza_connection_error(self):
        service = ConnectionService()
        config = make_pg_config()
        with patch("app.services.connection_service.build_external_engine",
                   side_effect=Exception("Connection refused")):
            with pytest.raises(ConnectionError, match="No se pudo conectar"):
                service._ping(config)
