"""Tests unitarios: autenticación y guardia de conexión previos al import.

Cubre la cadena de seguridad que debe completarse antes de ejecutar un import:
  1. Autenticación HTTP (X-API-Key) — rechazada antes de tocar la DB
  2. Guardia de connection_id — el import sólo corre con conexión activa
  3. Flujo completo connect → import / disconnect → import bloqueado
  4. Headers CORS en todas las respuestas (incluyendo errores de auth)
"""
import pytest
from unittest.mock import MagicMock, patch

from flask import Flask

from settings import Settings
from app.dto.connection_models import ConnectionConfig


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_settings(api_key="secret-key", **kwargs):
    return Settings(
        environment="test",
        api_key=api_key,
        catalog_schema="bq_catalog",
        data_schema="tenant_data",
        gcp_project_id="test-project",
        **kwargs,
    )


def make_pg_config():
    return ConnectionConfig(
        engine_type="postgresql",
        host="localhost",
        database="mydb",
        username="user",
        password="pass",
    )


def call_handler(json_body, api_key=None, settings=None, method="POST"):
    """Invoca blooquality_catalog con un request Flask sintético.

    Retorna (body, status_code, headers).
    """
    if settings is None:
        settings = make_settings()

    with patch("main.get_settings", return_value=settings), \
         patch("app.api.dispatcher.get_settings", return_value=settings), \
         patch("app.api.dispatcher.SecretManagerClient"), \
         patch("main._build_engine") as mock_build_engine:

        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_engine.connect.return_value = mock_conn
        mock_engine.begin.return_value = mock_conn
        mock_build_engine.return_value = mock_engine

        from main import blooquality_catalog
        app = Flask(__name__)
        req_kwargs = {"method": method}
        if method == "POST" and json_body is not None:
            req_kwargs["json"] = json_body
        if api_key:
            req_kwargs["headers"] = {"X-API-Key": api_key}

        with app.test_request_context("/", **req_kwargs):
            from flask import request
            result = blooquality_catalog(request)

    if isinstance(result, tuple) and len(result) == 3:
        return result[0], result[1], result[2]
    if isinstance(result, tuple):
        return result[0], result[1], {}
    return result, 200, {}


def make_dispatcher():
    """Dispatcher con todos los servicios internos mockeados."""
    settings = make_settings(api_key="")
    with patch("app.api.dispatcher.get_settings", return_value=settings), \
         patch("app.api.dispatcher.SecretManagerClient"):
        from app.api.dispatcher import Dispatcher
        d = Dispatcher(MagicMock())
    d._conn = MagicMock()
    d._explore = MagicMock()
    d._meta = MagicMock()
    d._ingest = MagicMock()
    return d


_IMPORT_PAYLOAD = {
    "operation_type": "import",
    "connection_id": "conn-abc",
    "schema_name": "public",
    "source_table": "orders",
}


# ---------------------------------------------------------------------------
# CORS: todas las respuestas incluyen los headers (incluso errores de auth)
# ---------------------------------------------------------------------------

class TestCORSHeaders:

    def test_options_preflight_retorna_204_sin_autenticar(self):
        """OPTIONS no debe pasar por la guardia de API Key."""
        settings = make_settings(api_key="secret")
        body, status, headers = call_handler(None, settings=settings, method="OPTIONS")
        assert status == 204

    def test_options_retorna_allow_methods(self):
        body, status, headers = call_handler(None, method="OPTIONS")
        assert "Access-Control-Allow-Methods" in headers

    def test_respuesta_exitosa_incluye_allow_origin(self):
        settings = make_settings(api_key="")
        body, status, headers = call_handler({"operation_type": "get_registry"}, settings=settings)
        assert headers.get("Access-Control-Allow-Origin") == "*"

    def test_error_401_incluye_cors_headers(self):
        settings = make_settings(api_key="secret")
        body, status, headers = call_handler(_IMPORT_PAYLOAD, api_key=None, settings=settings)
        assert status == 401
        assert "Access-Control-Allow-Origin" in headers

    def test_error_403_incluye_cors_headers(self):
        settings = make_settings(api_key="secret")
        body, status, headers = call_handler(_IMPORT_PAYLOAD, api_key="wrong", settings=settings)
        assert status == 403
        assert "Access-Control-Allow-Origin" in headers

    def test_error_400_payload_vacio_incluye_cors_headers(self):
        settings = make_settings(api_key="")
        with patch("main.get_settings", return_value=settings), \
             patch("main._build_engine"):
            from main import blooquality_catalog
            app = Flask(__name__)
            with app.test_request_context("/", method="POST", data="not-json",
                                          content_type="text/plain"):
                from flask import request
                result = blooquality_catalog(request)
        assert isinstance(result, tuple) and len(result) == 3
        assert result[1] == 400
        assert "Access-Control-Allow-Origin" in result[2]


# ---------------------------------------------------------------------------
# Auth guard: bloqueado antes de cualquier lógica de conexión o import
# ---------------------------------------------------------------------------

class TestAuthGuardAntesDeImport:

    def test_import_sin_api_key_retorna_401(self):
        settings = make_settings(api_key="secret")
        body, status, _ = call_handler(_IMPORT_PAYLOAD, api_key=None, settings=settings)
        assert status == 401
        assert body["status"] == "error"

    def test_import_con_api_key_incorrecta_retorna_403(self):
        settings = make_settings(api_key="secret")
        body, status, _ = call_handler(_IMPORT_PAYLOAD, api_key="wrong-key", settings=settings)
        assert status == 403
        assert body["status"] == "error"

    def test_import_auth_error_no_expone_detalles_internos(self):
        """El mensaje de error no debe filtrar stack traces ni la API key real."""
        settings = make_settings(api_key="secret")
        body, status, _ = call_handler(_IMPORT_PAYLOAD, api_key="wrong", settings=settings)
        assert status == 403
        msg = body.get("message", "")
        assert "Traceback" not in msg
        assert "Exception" not in msg
        assert "secret" not in msg.lower()

    def test_connect_sin_api_key_retorna_401(self):
        settings = make_settings(api_key="secret")
        payload = {
            "operation_type": "connect",
            "source": {"engine_type": "postgresql", "host": "h",
                       "database": "db", "username": "u", "password": "p"},
        }
        body, status, _ = call_handler(payload, api_key=None, settings=settings)
        assert status == 401

    def test_connect_con_api_key_incorrecta_retorna_403(self):
        settings = make_settings(api_key="secret")
        payload = {
            "operation_type": "connect",
            "source": {"engine_type": "postgresql", "host": "h",
                       "database": "db", "username": "u", "password": "p"},
        }
        body, status, _ = call_handler(payload, api_key="bad", settings=settings)
        assert status == 403

    def test_auth_deshabilitada_permite_operaciones_al_dispatcher(self):
        """api_key='' desactiva la guardia — las operaciones llegan al dispatcher."""
        settings = make_settings(api_key="")
        body, status, _ = call_handler(_IMPORT_PAYLOAD, api_key=None, settings=settings)
        assert status not in (401, 403)


# ---------------------------------------------------------------------------
# Connection guard: import requiere connection_id activo
# ---------------------------------------------------------------------------

class TestConnectionGuardAntesDeImport:

    def test_import_sin_connection_id_retorna_422(self):
        d = make_dispatcher()
        resp, status = d.dispatch({
            "operation_type": "import",
            "schema_name": "public",
            "source_table": "orders",
        })
        assert status == 422
        assert resp["status"] == "error"

    def test_import_con_connection_id_expirado_retorna_410(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = None
        resp, status = d.dispatch({
            "operation_type": "import",
            "connection_id": "expired-id",
            "schema_name": "public",
            "source_table": "orders",
        })
        assert status == 410
        assert "expired-id" in resp["message"]

    def test_import_nunca_llama_ingest_si_connection_expirada(self):
        """create_import_job no debe ejecutarse cuando la conexión no existe."""
        d = make_dispatcher()
        d._conn.resolve.return_value = None
        d.dispatch({
            "operation_type": "import",
            "connection_id": "ghost-id",
            "schema_name": "public",
            "source_table": "orders",
        })
        d._ingest.create_import_job.assert_not_called()

    def test_import_con_connection_activa_llama_ingest(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()
        d._ingest.create_import_job.return_value = {"job_id": "job-1", "status": "pending"}
        resp, status = d.dispatch({
            "operation_type": "import",
            "connection_id": "valid-id",
            "schema_name": "public",
            "source_table": "orders",
        })
        assert status == 202
        d._conn.resolve.assert_called_once_with(d._engine, "valid-id", "default")
        d._ingest.create_import_job.assert_called_once()

    def test_pydantic_valida_antes_de_resolver_conexion(self):
        """La validación del payload ocurre antes de consultar el connection_id."""
        d = make_dispatcher()
        resp, status = d.dispatch({
            "operation_type": "import",
            "connection_id": "abc",
            "schema_name": "invalid schema!",
            "source_table": "orders",
        })
        assert status == 422
        d._conn.resolve.assert_not_called()

    def test_connection_error_retorna_500_con_mensaje(self):
        """ConnectionError es retornada al cliente — es un error controlado del servicio."""
        d = make_dispatcher()
        d._conn.resolve.side_effect = ConnectionError("DB unreachable")
        resp, status = d.dispatch({
            "operation_type": "import",
            "connection_id": "abc",
            "schema_name": "public",
            "source_table": "orders",
        })
        assert status == 500
        assert resp["status"] == "error"
        assert "DB unreachable" in resp.get("message", "")

    def test_excepcion_generica_retorna_500_sin_filtrar_detalles(self):
        """RuntimeError y similares son capturados y su mensaje NO se expone."""
        d = make_dispatcher()
        d._conn.resolve.side_effect = RuntimeError("internal detail")
        resp, status = d.dispatch({
            "operation_type": "import",
            "connection_id": "abc",
            "schema_name": "public",
            "source_table": "orders",
        })
        assert status == 500
        assert "internal detail" not in resp.get("message", "")


# ---------------------------------------------------------------------------
# Flujo connect → import / disconnect → import bloqueado
# ---------------------------------------------------------------------------

class TestConnectThenImportFlow:

    def test_connect_exitoso_retorna_connection_id_usable_en_import(self):
        d = make_dispatcher()
        connection_id = "conn-abc-123"
        d._conn.connect.return_value = {
            "connection_id": connection_id,
            "engine_type": "postgresql",
            "database": "mydb",
            "expires_at": "2030-01-01T00:00:00",
        }

        conn_resp, conn_status = d.dispatch({
            "operation_type": "connect",
            "source": {"engine_type": "postgresql", "host": "localhost",
                       "database": "mydb", "username": "user", "password": "pass"},
        })
        assert conn_status == 201
        returned_id = conn_resp["connection_id"]

        d._conn.resolve.return_value = make_pg_config()
        d._ingest.create_import_job.return_value = {"job_id": "job-xyz", "status": "pending"}
        imp_resp, imp_status = d.dispatch({
            "operation_type": "import",
            "connection_id": returned_id,
            "schema_name": "public",
            "source_table": "orders",
        })
        assert imp_status == 202
        assert imp_resp["job_id"] == "job-xyz"
        d._conn.resolve.assert_called_with(d._engine, connection_id, "default")

    def test_connect_falla_ping_bloquea_import(self):
        """Si connect falla con ConnectionError, no hay connection_id válido."""
        d = make_dispatcher()
        d._conn.connect.side_effect = ConnectionError("Cannot reach host")

        conn_resp, conn_status = d.dispatch({
            "operation_type": "connect",
            "source": {"engine_type": "postgresql", "host": "unreachable",
                       "database": "mydb", "username": "user", "password": "pass"},
        })
        assert conn_status == 500

        d._conn.resolve.return_value = None
        imp_resp, imp_status = d.dispatch({
            "operation_type": "import",
            "connection_id": "nonexistent",
            "schema_name": "public",
            "source_table": "orders",
        })
        assert imp_status == 410
        d._ingest.create_import_job.assert_not_called()

    def test_disconnect_invalida_conexion_para_import(self):
        """Después de disconnect, import con ese connection_id retorna 410."""
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()

        d.dispatch({"operation_type": "disconnect", "connection_id": "my-conn"})
        d._conn.disconnect.assert_called_once()

        d._conn.resolve.return_value = None
        imp_resp, imp_status = d.dispatch({
            "operation_type": "import",
            "connection_id": "my-conn",
            "schema_name": "public",
            "source_table": "orders",
        })
        assert imp_status == 410
        d._ingest.create_import_job.assert_not_called()

    def test_import_retorna_job_id_y_status_pending(self):
        """El HTTP 202 lleva job_id y status='pending' en el body."""
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()
        d._ingest.create_import_job.return_value = {"job_id": "j-1", "status": "pending"}
        resp, status = d.dispatch({
            "operation_type": "import",
            "connection_id": "valid",
            "schema_name": "public",
            "source_table": "t",
        })
        assert status == 202
        assert resp["job_id"] == "j-1"
        assert resp["status"] == "pending"

    def test_import_tabla_ya_importada_retorna_409_sin_sobreescribir(self):
        """if_exists='skip' retorna 409 sin re-ejecutar el job."""
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()
        d._ingest.create_import_job.return_value = {
            "_skipped": True,
            "registry": {"target_table": "orders_imp", "status": "IMPORTED"},
        }
        resp, status = d.dispatch({
            "operation_type": "import",
            "connection_id": "valid",
            "schema_name": "public",
            "source_table": "orders",
            "if_exists": "skip",
        })
        assert status == 409
        assert resp["status"] == "skipped"
        assert "registry" in resp
