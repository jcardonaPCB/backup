"""Tests unitarios para JobsRepository.

Cubre:
- ensure_table: ejecuta DDL sin error
- create: inserta fila y retorna job_id como string
- set_running: actualiza status a 'running'
- set_done: actualiza status a 'done' con row_count
- set_failed: actualiza status a 'failed' con error_msg (truncado a 2000 chars)
- get: retorna dict con campos o None si no existe

No requiere DB real — usa mocks de SQLAlchemy.
"""
import pytest
from unittest.mock import MagicMock, call

from app.repositories.jobs_repo import JobsRepository
from tests.conftest import make_mock_result


@pytest.fixture
def repo():
    return JobsRepository(catalog_schema="bq_catalog")


def make_conn():
    conn = MagicMock()
    conn.__enter__ = MagicMock(return_value=conn)
    conn.__exit__ = MagicMock(return_value=False)
    return conn


# ---------------------------------------------------------------------------
# ensure_table
# ---------------------------------------------------------------------------

class TestEnsureTable:

    def test_ejecuta_create_table_if_not_exists(self, repo):
        conn = make_conn()
        repo.ensure_table(conn)
        conn.execute.assert_called_once()
        sql = str(conn.execute.call_args[0][0])
        assert "import_jobs" in sql.lower()
        assert "create table" in sql.lower()


# ---------------------------------------------------------------------------
# create
# ---------------------------------------------------------------------------

class TestCreate:

    def test_retorna_job_id_como_string(self, repo):
        conn = make_conn()
        mock_result = MagicMock()
        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, i: "job-uuid-abc-123"
        mock_result.fetchone.return_value = mock_row
        conn.execute.return_value = mock_result

        job_id = repo.create(conn, None, "public", "orders", "orders_imp", "skip")

        assert job_id == "job-uuid-abc-123"
        assert isinstance(job_id, str)

    def test_pasa_parametros_correctos(self, repo):
        conn = make_conn()
        mock_result = MagicMock()
        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, i: "id-xyz"
        mock_result.fetchone.return_value = mock_row
        conn.execute.return_value = mock_result

        repo.create(conn, "conn-456", "sales", "invoices", "invoices_imported", "overwrite")

        params = conn.execute.call_args[0][1]
        assert params["cid"] == "conn-456"
        assert params["schema"] == "sales"
        assert params["src"] == "invoices"
        assert params["tgt"] == "invoices_imported"
        assert params["ife"] == "overwrite"

    def test_connection_id_puede_ser_none(self, repo):
        conn = make_conn()
        mock_result = MagicMock()
        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, i: "new-job-id"
        mock_result.fetchone.return_value = mock_row
        conn.execute.return_value = mock_result

        job_id = repo.create(conn, None, "public", "t", "t_copy", "skip")
        params = conn.execute.call_args[0][1]
        assert params["cid"] is None
        assert job_id == "new-job-id"


# ---------------------------------------------------------------------------
# set_running
# ---------------------------------------------------------------------------

class TestSetRunning:

    def test_actualiza_status_a_running(self, repo):
        conn = make_conn()
        repo.set_running(conn, "job-123")
        conn.execute.assert_called_once()
        sql = str(conn.execute.call_args[0][0])
        assert "running" in sql.lower()

    def test_pasa_job_id_correcto(self, repo):
        conn = make_conn()
        repo.set_running(conn, "my-job-uuid")
        params = conn.execute.call_args[0][1]
        assert params["j"] == "my-job-uuid"


# ---------------------------------------------------------------------------
# set_done
# ---------------------------------------------------------------------------

class TestSetDone:

    def test_actualiza_status_a_done_con_row_count(self, repo):
        conn = make_conn()
        repo.set_done(conn, "job-123", 1500)
        sql = str(conn.execute.call_args[0][0])
        assert "done" in sql.lower()
        params = conn.execute.call_args[0][1]
        assert params["r"] == 1500
        assert params["j"] == "job-123"

    def test_row_count_cero(self, repo):
        conn = make_conn()
        repo.set_done(conn, "job-456", 0)
        params = conn.execute.call_args[0][1]
        assert params["r"] == 0


# ---------------------------------------------------------------------------
# set_failed
# ---------------------------------------------------------------------------

class TestSetFailed:

    def test_actualiza_status_a_failed_con_mensaje(self, repo):
        conn = make_conn()
        repo.set_failed(conn, "job-999", "Connection timeout")
        sql = str(conn.execute.call_args[0][0])
        assert "failed" in sql.lower()
        params = conn.execute.call_args[0][1]
        assert params["e"] == "Connection timeout"
        assert params["j"] == "job-999"

    def test_mensaje_de_error_largo_se_trunca_a_2000(self, repo):
        conn = make_conn()
        long_msg = "x" * 5000
        repo.set_failed(conn, "job-123", long_msg)
        params = conn.execute.call_args[0][1]
        assert len(params["e"]) == 2000


# ---------------------------------------------------------------------------
# get
# ---------------------------------------------------------------------------

class TestGet:

    # Plain tuples matching the _COLS order in jobs_repo.py
    # job_id, connection_id, schema_name, source_table, target_table,
    # if_exists, status, row_count, error_msg, created_at, started_at, finished_at

    def _mock_fetchone(self, conn, row_tuple):
        mock_result = MagicMock()
        mock_result.fetchone.return_value = row_tuple
        conn.execute.return_value = mock_result

    def test_retorna_dict_con_campos(self, repo):
        conn = make_conn()
        row = ("job-abc", "conn-xyz", "public", "orders", "orders_imp",
               "skip", "done", "default", 100, None, None, None, None)
        self._mock_fetchone(conn, row)

        result = repo.get(conn, "job-abc")

        assert result is not None
        assert result["job_id"] == "job-abc"
        assert result["status"] == "done"
        assert result["row_count"] == 100

    def test_retorna_none_si_no_existe(self, repo):
        conn = make_conn()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = None
        conn.execute.return_value = mock_result

        result = repo.get(conn, "nonexistent-job")

        assert result is None

    def test_job_id_siempre_es_string(self, repo):
        conn = make_conn()
        row = ("job-123", None, "public", "t", "t_copy",
               "overwrite", "running", None, None, None, None, None)
        self._mock_fetchone(conn, row)

        result = repo.get(conn, "job-123")
        assert isinstance(result["job_id"], str)

    def test_pasa_job_id_como_parametro(self, repo):
        conn = make_conn()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = None
        conn.execute.return_value = mock_result

        repo.get(conn, "my-job-uuid")
        params = conn.execute.call_args[0][1]
        assert params["j"] == "my-job-uuid"
