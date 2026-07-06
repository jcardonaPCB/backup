"""Tests unitarios para IngestionService.

Cubre:
- create_import_job: politica skip con tabla existente → _skipped: True
- create_import_job: tabla nueva → crea job, lanza thread, retorna job_id + pending
- create_import_job: politica overwrite → no hace skip aunque exista tabla
- job_status: job existente → retorna dict, job no encontrado → retorna None
- get_registry: retorna lista de entradas
- update_status: tabla existente → True, no encontrada → False
- _normalize: serializa bytes a hex, preserva None

No requiere fuentes externas ni threads reales.
"""
import pytest
import pandas as pd
from datetime import datetime
from unittest.mock import MagicMock, patch, call

from app.services.ingestion_service import IngestionService
from app.dto.connection_models import ConnectionConfig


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


def make_engine_mock():
    conn = MagicMock()
    conn.__enter__ = MagicMock(return_value=conn)
    conn.__exit__ = MagicMock(return_value=False)
    engine = MagicMock()
    engine.connect.return_value = conn
    engine.begin.return_value = conn
    return engine, conn


@pytest.fixture
def svc():
    s = IngestionService(catalog_schema="bq_catalog", data_schema="tenant_data")
    s._jobs = MagicMock()
    return s


# ---------------------------------------------------------------------------
# create_import_job — politica skip
# ---------------------------------------------------------------------------

class TestCreateImportJobSkip:

    def test_skip_con_registro_existente_retorna_skipped(self, svc):
        engine, conn = make_engine_mock()
        existing = {"target_table": "orders_imp", "status": "IMPORTED", "row_count": 100, "imported_at": None}

        with patch.object(svc, "_check_registry", return_value=existing):
            result = svc.create_import_job(engine, make_pg_config(), "public", "orders", "orders_imp", "skip")

        assert result["_skipped"] is True
        assert result["registry"] == existing
        svc._jobs.create.assert_not_called()

    def test_skip_sin_registro_crea_job(self, svc):
        engine, conn = make_engine_mock()
        svc._jobs.create.return_value = "new-job-id"

        with patch.object(svc, "_check_registry", return_value=None), \
             patch("app.services.ingestion_service.threading.Thread") as mock_thread:
            mock_thread.return_value = MagicMock()
            result = svc.create_import_job(engine, make_pg_config(), "public", "orders", "orders_imp", "skip")

        assert result["job_id"] == "new-job-id"
        assert result["status"] == "pending"
        svc._jobs.create.assert_called_once()

    def test_overwrite_con_registro_existente_crea_job_igualmente(self, svc):
        engine, conn = make_engine_mock()
        existing = {"target_table": "orders_imp", "status": "IMPORTED", "row_count": 100, "imported_at": None}
        svc._jobs.create.return_value = "job-overwrite-id"

        with patch.object(svc, "_check_registry", return_value=existing), \
             patch("app.services.ingestion_service.threading.Thread") as mock_thread:
            mock_thread.return_value = MagicMock()
            result = svc.create_import_job(engine, make_pg_config(), "public", "orders", "orders_imp", "overwrite")

        assert "_skipped" not in result
        assert result["job_id"] == "job-overwrite-id"


# ---------------------------------------------------------------------------
# create_import_job — lanzamiento de thread
# ---------------------------------------------------------------------------

class TestCreateImportJobThread:

    def test_lanza_thread_daemon(self, svc):
        engine, conn = make_engine_mock()
        svc._jobs.create.return_value = "job-thread-id"

        with patch.object(svc, "_check_registry", return_value=None), \
             patch("app.services.ingestion_service.threading.Thread") as mock_thread:
            mock_instance = MagicMock()
            mock_thread.return_value = mock_instance

            svc.create_import_job(engine, make_pg_config(), "public", "t", "t_copy", "skip")

        mock_thread.assert_called_once()
        _, kwargs = mock_thread.call_args
        assert kwargs.get("daemon") is True
        mock_instance.start.assert_called_once()

    def test_retorna_202_payload(self, svc):
        engine, conn = make_engine_mock()
        svc._jobs.create.return_value = "job-xyz"

        with patch.object(svc, "_check_registry", return_value=None), \
             patch("app.services.ingestion_service.threading.Thread") as mock_thread:
            mock_thread.return_value = MagicMock()
            result = svc.create_import_job(engine, make_pg_config(), "public", "t", "t_copy", "skip")

        assert result == {"job_id": "job-xyz", "status": "pending"}


# ---------------------------------------------------------------------------
# job_status
# ---------------------------------------------------------------------------

class TestJobStatus:

    def test_job_existente_retorna_dict(self, svc):
        engine, conn = make_engine_mock()
        expected = {"job_id": "job-abc", "status": "done", "row_count": 250}
        svc._jobs.get.return_value = expected

        result = svc.job_status(engine, "job-abc")

        assert result == expected
        svc._jobs.get.assert_called_once_with(conn, "job-abc", "default")

    def test_job_no_encontrado_retorna_none(self, svc):
        engine, conn = make_engine_mock()
        svc._jobs.get.return_value = None

        result = svc.job_status(engine, "nonexistent")

        assert result is None

    def test_job_en_estado_running(self, svc):
        engine, conn = make_engine_mock()
        svc._jobs.get.return_value = {"job_id": "j", "status": "running", "row_count": None}

        result = svc.job_status(engine, "j")
        assert result["status"] == "running"


# ---------------------------------------------------------------------------
# get_registry
# ---------------------------------------------------------------------------

class TestGetRegistry:

    def test_retorna_lista_vacia_sin_entradas(self, svc):
        engine, conn = make_engine_mock()
        mock_result = MagicMock()
        mock_result.keys.return_value = [
            "id", "source_engine", "source_host", "source_database",
            "source_schema", "source_table", "target_table", "status",
            "row_count", "imported_at", "last_viewed_at", "notes",
        ]
        mock_result.fetchall.return_value = []
        conn.execute.return_value = mock_result

        result = svc.get_registry(engine)
        assert result == []

    def test_retorna_entradas_como_lista_de_dicts(self, svc):
        engine, conn = make_engine_mock()
        cols = [
            "id", "source_engine", "source_host", "source_database",
            "source_schema", "source_table", "target_table", "status",
            "row_count", "imported_at", "last_viewed_at", "notes",
        ]
        row_data = (1, "postgresql", "localhost", "mydb", "public", "orders", "orders_imp",
                    "IMPORTED", 100, None, None, None)
        mock_result = MagicMock()
        mock_result.keys.return_value = cols
        mock_row = MagicMock()
        for i, col in enumerate(cols):
            setattr(mock_row, col, row_data[i])
        mock_row.__iter__ = MagicMock(return_value=iter(row_data))

        # Use fetchall returning tuples
        mock_result.fetchall.return_value = [row_data]
        conn.execute.return_value = mock_result

        result = svc.get_registry(engine)
        assert len(result) == 1
        assert result[0]["target_table"] == "orders_imp"
        assert result[0]["status"] == "IMPORTED"

    def test_fechas_se_convierten_a_isoformat(self, svc):
        engine, conn = make_engine_mock()
        cols = [
            "id", "source_engine", "source_host", "source_database",
            "source_schema", "source_table", "target_table", "status",
            "row_count", "imported_at", "last_viewed_at", "notes",
        ]
        dt = datetime(2024, 6, 15, 10, 30, 0)
        row_data = (1, "postgresql", "h", "db", "s", "t", "t_copy", "IMPORTED", 50, dt, None, None)
        mock_result = MagicMock()
        mock_result.keys.return_value = cols
        mock_result.fetchall.return_value = [row_data]
        conn.execute.return_value = mock_result

        result = svc.get_registry(engine)
        assert result[0]["imported_at"] == dt.isoformat()


# ---------------------------------------------------------------------------
# update_status
# ---------------------------------------------------------------------------

class TestUpdateStatus:

    def test_tabla_existente_retorna_true(self, svc):
        engine, conn = make_engine_mock()
        mock_result = MagicMock()
        mock_result.rowcount = 1
        conn.execute.return_value = mock_result

        result = svc.update_status(engine, "orders_copy", "VIEWED")
        assert result is True

    def test_tabla_no_encontrada_retorna_false(self, svc):
        engine, conn = make_engine_mock()
        mock_result = MagicMock()
        mock_result.rowcount = 0
        conn.execute.return_value = mock_result

        result = svc.update_status(engine, "nonexistent_table", "IMPORTED")
        assert result is False

    def test_status_viewed_actualiza_last_viewed_at(self, svc):
        engine, conn = make_engine_mock()
        mock_result = MagicMock()
        mock_result.rowcount = 1
        conn.execute.return_value = mock_result

        svc.update_status(engine, "my_table", "VIEWED")
        sql = str(conn.execute.call_args[0][0])
        assert "last_viewed_at" in sql

    def test_status_imported_actualiza_imported_at(self, svc):
        engine, conn = make_engine_mock()
        mock_result = MagicMock()
        mock_result.rowcount = 1
        conn.execute.return_value = mock_result

        svc.update_status(engine, "my_table", "IMPORTED")
        sql = str(conn.execute.call_args[0][0])
        assert "imported_at" in sql


# ---------------------------------------------------------------------------
# _normalize
# ---------------------------------------------------------------------------

class TestNormalize:

    def test_bytes_convertido_a_hex(self, svc):
        df = pd.DataFrame({"data": [b"\x00\xff", b"\xab\xcd"]})
        result = svc._normalize(df)
        assert result["data"].iloc[0] == "00ff"
        assert result["data"].iloc[1] == "abcd"

    def test_none_preservado(self, svc):
        df = pd.DataFrame({"col": [None, "value"]})
        result = svc._normalize(df)
        # pandas may store None as NaN in object columns; both represent missing data
        assert result["col"].iloc[0] is None or pd.isna(result["col"].iloc[0])

    def test_strings_preservados(self, svc):
        df = pd.DataFrame({"name": ["Alice", "Bob"]})
        result = svc._normalize(df)
        assert list(result["name"]) == ["Alice", "Bob"]
