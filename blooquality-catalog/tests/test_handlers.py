"""Tests del handler HTTP y del Dispatcher central.

Cubre:
- Autenticacion: API Key valida/invalida/ausente, deshabilitada
- Dispatcher: operation_type invalido/ausente → 400
- Dispatcher: routing a cada capa (conexion/exploracion/metadata/ingesta)
- Dispatcher: connection_id expirado → 410
- Dispatcher: import skip → 409, import ok → 202
- Seguridad: excepciones no expuestas al cliente
- Payload vacio → 400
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


def call_handler(json_body: dict, api_key: str = None, settings: Settings = None):
    """Calls blooquality_catalog directly with a Flask test request context."""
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
        with app.test_request_context(
            "/",
            method="POST",
            json=json_body,
            headers={"X-API-Key": api_key} if api_key else {},
        ):
            from flask import request
            result = blooquality_catalog(request)

    if isinstance(result, tuple):
        return result[0], result[1]
    return result, 200


def make_dispatcher(api_key=""):
    """Creates a Dispatcher instance with all services mocked."""
    settings = make_settings(api_key=api_key)
    with patch("app.api.dispatcher.get_settings", return_value=settings), \
         patch("app.api.dispatcher.SecretManagerClient"):
        from app.api.dispatcher import Dispatcher
        d = Dispatcher(MagicMock())

    d._conn = MagicMock()
    d._explore = MagicMock()
    d._meta = MagicMock()
    d._ingest = MagicMock()
    return d


# ---------------------------------------------------------------------------
# Tests de Autenticacion
# ---------------------------------------------------------------------------

class TestAutenticacion:

    def test_api_key_valida_permite_acceso(self):
        settings = make_settings(api_key="my-secret")
        response, status = call_handler(
            {"operation_type": "get_registry"},
            api_key="my-secret",
            settings=settings,
        )
        assert status not in (401, 403)

    def test_api_key_invalida_retorna_403(self):
        settings = make_settings(api_key="my-secret")
        response, status = call_handler(
            {"operation_type": "get_registry"},
            api_key="wrong-key",
            settings=settings,
        )
        assert status == 403
        assert response["status"] == "error"
        assert "API Key" in response["message"]

    def test_sin_api_key_header_retorna_401(self):
        settings = make_settings(api_key="my-secret")
        response, status = call_handler(
            {"operation_type": "get_registry"},
            api_key=None,
            settings=settings,
        )
        assert status == 401
        assert response["status"] == "error"

    def test_sin_api_key_configurada_permite_acceso_dev(self):
        """api_key vacio desactiva la autenticacion (modo dev)."""
        settings = make_settings(api_key="")
        response, status = call_handler(
            {"operation_type": "get_registry"},
            api_key=None,
            settings=settings,
        )
        assert status not in (401, 403)

    def test_error_auth_no_expone_detalles_internos(self):
        settings = make_settings(api_key="secret")
        response, status = call_handler(
            {"operation_type": "get_registry"},
            api_key="wrong",
            settings=settings,
        )
        assert status == 403
        message = response.get("message", "")
        assert "Traceback" not in message
        assert "Exception" not in message


# ---------------------------------------------------------------------------
# Tests de payload vacio / invalido
# ---------------------------------------------------------------------------

class TestPayloadInvalido:

    def test_cuerpo_vacio_retorna_400(self):
        settings = make_settings(api_key="")
        with patch("main.get_settings", return_value=settings), \
             patch("main._build_engine"):
            from main import blooquality_catalog
            app = Flask(__name__)
            with app.test_request_context("/", method="POST", data="not-json",
                                          content_type="text/plain"):
                from flask import request
                result = blooquality_catalog(request)
        response, status = (result[0], result[1]) if isinstance(result, tuple) else (result, 200)
        assert status == 400

    def test_error_build_engine_retorna_500(self):
        settings = make_settings(api_key="")
        with patch("main.get_settings", return_value=settings), \
             patch("main._build_engine", side_effect=RuntimeError("bad connection")):
            from main import blooquality_catalog
            app = Flask(__name__)
            with app.test_request_context("/", method="POST",
                                          json={"operation_type": "get_registry"}):
                from flask import request
                result = blooquality_catalog(request)
        response, status = (result[0], result[1]) if isinstance(result, tuple) else (result, 200)
        assert status == 500
        assert response["status"] == "error"
        assert "bad connection" not in response.get("message", "")


# ---------------------------------------------------------------------------
# Tests del Dispatcher — routing y validacion
# ---------------------------------------------------------------------------

class TestDispatcherRouting:

    def test_falta_operation_type_retorna_400(self):
        d = make_dispatcher()
        resp, status = d.dispatch({})
        assert status == 400
        assert "operation_type" in resp["message"]

    def test_operation_type_invalido_retorna_400(self):
        d = make_dispatcher()
        resp, status = d.dispatch({"operation_type": "nonexistent_op"})
        assert status == 400
        assert resp["status"] == "error"

    def test_operation_type_vacio_retorna_400(self):
        d = make_dispatcher()
        resp, status = d.dispatch({"operation_type": ""})
        assert status == 400

    def test_respuesta_siempre_tiene_status(self):
        d = make_dispatcher()
        resp, _ = d.dispatch({})
        assert "status" in resp

    def test_respuesta_error_tiene_message(self):
        d = make_dispatcher()
        resp, status = d.dispatch({"operation_type": "bad_op"})
        assert "message" in resp


# ---------------------------------------------------------------------------
# Tests del Dispatcher — capa de conexion
# ---------------------------------------------------------------------------

class TestDispatcherConexion:

    def test_connect_retorna_201(self):
        d = make_dispatcher()
        d._conn.connect.return_value = {
            "connection_id": "abc-123",
            "engine_type": "postgresql",
            "database": "mydb",
            "expires_at": "2030-01-01T00:00:00",
        }
        payload = {
            "operation_type": "connect",
            "source": {
                "engine_type": "postgresql",
                "host": "localhost",
                "database": "mydb",
                "username": "user",
                "password": "pass",
            },
        }
        resp, status = d.dispatch(payload)
        assert status == 201
        assert resp["connection_id"] == "abc-123"
        d._conn.connect.assert_called_once()

    def test_connect_source_invalido_retorna_422(self):
        d = make_dispatcher()
        payload = {
            "operation_type": "connect",
            "source": {"engine_type": "unknown_engine", "database": "x"},
        }
        resp, status = d.dispatch(payload)
        assert status == 422
        assert resp["status"] == "error"

    def test_disconnect_connection_activa(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()
        resp, status = d.dispatch({"operation_type": "disconnect", "connection_id": "abc"})
        assert status == 200
        d._conn.disconnect.assert_called_once()

    def test_disconnect_connection_expirada_retorna_410(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = None
        resp, status = d.dispatch({"operation_type": "disconnect", "connection_id": "old-id"})
        assert status == 410


# ---------------------------------------------------------------------------
# Tests del Dispatcher — capa de exploracion
# ---------------------------------------------------------------------------

class TestDispatcherExploracion:

    def test_list_schemas_retorna_200(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()
        d._explore.list_schemas.return_value = ["public", "sales"]
        resp, status = d.dispatch({"operation_type": "list_schemas", "connection_id": "abc"})
        assert status == 200
        assert resp["schemas"] == ["public", "sales"]
        assert resp["total"] == 2
        d._explore.list_schemas.assert_called_once()

    def test_list_schemas_connection_expirada_retorna_410(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = None
        resp, status = d.dispatch({"operation_type": "list_schemas", "connection_id": "expired"})
        assert status == 410
        assert resp["status"] == "error"

    def test_list_tables_retorna_200(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()
        d._explore.list_tables.return_value = ["orders", "users"]
        resp, status = d.dispatch({
            "operation_type": "list_tables",
            "connection_id": "abc",
            "schema_name": "public",
        })
        assert status == 200
        assert resp["tables"] == ["orders", "users"]

    def test_list_tables_schema_invalido_retorna_422(self):
        d = make_dispatcher()
        resp, status = d.dispatch({
            "operation_type": "list_tables",
            "connection_id": "abc",
            "schema_name": "bad-schema",
        })
        assert status == 422

    def test_preview_retorna_200(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()
        d._explore.preview.return_value = {"columns": ["id"], "rows": [{"id": 1}], "row_count": 1}
        resp, status = d.dispatch({
            "operation_type": "preview",
            "connection_id": "abc",
            "schema_name": "public",
            "table_name": "users",
        })
        assert status == 200
        assert resp["row_count"] == 1

    def test_full_scan_retorna_200(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()
        d._explore.full_scan.return_value = {"columns": ["id"], "rows": [], "row_count": 0}
        resp, status = d.dispatch({
            "operation_type": "full_scan",
            "connection_id": "abc",
            "schema_name": "public",
            "table_name": "big_table",
        })
        assert status == 200


# ---------------------------------------------------------------------------
# Tests del Dispatcher — capa de ingesta
# ---------------------------------------------------------------------------

class TestDispatcherIngesta:

    def test_import_retorna_202_con_job_id(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()
        d._ingest.create_import_job.return_value = {"job_id": "job-abc-123", "status": "pending"}
        resp, status = d.dispatch({
            "operation_type": "import",
            "connection_id": "abc",
            "schema_name": "public",
            "source_table": "orders",
        })
        assert status == 202
        assert resp["job_id"] == "job-abc-123"
        # status in the body reflects the job state (pending), HTTP status code is 202
        assert resp["status"] == "pending"

    def test_import_skip_policy_retorna_409(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()
        d._ingest.create_import_job.return_value = {
            "_skipped": True,
            "registry": {"target_table": "orders_imp", "status": "IMPORTED"},
        }
        resp, status = d.dispatch({
            "operation_type": "import",
            "connection_id": "abc",
            "schema_name": "public",
            "source_table": "orders",
            "if_exists": "skip",
        })
        assert status == 409
        assert resp["status"] == "skipped"
        assert "registry" in resp

    def test_job_status_job_existente_retorna_200(self):
        d = make_dispatcher()
        d._ingest.job_status.return_value = {
            "job_id": "job-123",
            "status": "done",
            "row_count": 500,
        }
        resp, status = d.dispatch({"operation_type": "job_status", "job_id": "job-123"})
        assert status == 200
        assert resp["job"]["status"] == "done"

    def test_job_status_no_encontrado_retorna_404(self):
        d = make_dispatcher()
        d._ingest.job_status.return_value = None
        resp, status = d.dispatch({"operation_type": "job_status", "job_id": "nonexistent"})
        assert status == 404

    def test_get_registry_retorna_200(self):
        d = make_dispatcher()
        d._ingest.get_registry.return_value = [{"target_table": "t1"}, {"target_table": "t2"}]
        resp, status = d.dispatch({"operation_type": "get_registry"})
        assert status == 200
        assert resp["total"] == 2
        assert len(resp["registry"]) == 2

    def test_update_status_tabla_existente_retorna_200(self):
        d = make_dispatcher()
        d._ingest.update_status.return_value = True
        resp, status = d.dispatch({
            "operation_type": "update_status",
            "target_table": "orders_copy",
            "status": "VIEWED",
        })
        assert status == 200

    def test_update_status_tabla_no_encontrada_retorna_404(self):
        d = make_dispatcher()
        d._ingest.update_status.return_value = False
        resp, status = d.dispatch({
            "operation_type": "update_status",
            "target_table": "nonexistent",
            "status": "IMPORTED",
        })
        assert status == 404

    def test_update_status_invalido_retorna_422(self):
        d = make_dispatcher()
        resp, status = d.dispatch({
            "operation_type": "update_status",
            "target_table": "orders_copy",
            "status": "DELETED",
        })
        assert status == 422

    def test_import_schema_invalido_retorna_422(self):
        d = make_dispatcher()
        resp, status = d.dispatch({
            "operation_type": "import",
            "connection_id": "abc",
            "schema_name": "bad schema",
            "source_table": "orders",
        })
        assert status == 422

    def test_dispatcher_captura_excepcion_interna(self):
        d = make_dispatcher()
        d._conn.resolve.return_value = make_pg_config()
        d._ingest.get_registry.side_effect = RuntimeError("unexpected DB error")
        resp, status = d.dispatch({"operation_type": "get_registry"})
        assert status == 500
        assert resp["status"] == "error"
        assert "unexpected DB error" not in resp.get("message", "")
