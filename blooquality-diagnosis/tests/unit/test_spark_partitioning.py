import math
from unittest.mock import patch, MagicMock
import pytest
from app.services.spark import SparkService


def _stub(partition_rows: int = 500_000, max_partitions: int = 16, dsn=None) -> SparkService:
    """Build a SparkService with only the partition-related attrs — no Spark started."""
    svc = object.__new__(SparkService)
    svc._partition_rows = partition_rows
    svc._max_partitions = max_partitions
    svc._psycopg2_dsn = dsn
    return svc


def _mock_conn(fetchone_side_effects: list):
    cursor = MagicMock()
    cursor.fetchone.side_effect = fetchone_side_effects
    cursor.__enter__ = lambda s: cursor
    cursor.__exit__ = MagicMock(return_value=False)

    conn = MagicMock()
    conn.cursor.return_value = cursor
    return conn, cursor


# ── Cloud SQL IAM mode ──────────────────────────────────────────────────────

def test_returns_none_when_no_psycopg2_dsn():
    svc = _stub(dsn=None)
    assert svc._query_partition_bounds("tenant_data.users") is None


# ── No integer/bigint column found ─────────────────────────────────────────

def test_returns_none_when_no_integer_column():
    conn, _ = _mock_conn([None])  # information_schema returns no row
    svc = _stub(dsn={"host": "localhost"})
    with patch("psycopg2.connect", return_value=conn):
        assert svc._query_partition_bounds("tenant_data.users") is None


# ── Empty table ─────────────────────────────────────────────────────────────

def test_returns_none_when_table_is_empty():
    conn, _ = _mock_conn([("id",), (None, None, 0)])
    svc = _stub(dsn={"host": "localhost"})
    with patch("psycopg2.connect", return_value=conn):
        assert svc._query_partition_bounds("tenant_data.users") is None


# ── Small table: num_parts == 1 → None ─────────────────────────────────────

def test_returns_none_for_small_table():
    conn, _ = _mock_conn([("id",), (1, 100_000, 100_000)])  # 100k < 500k partition_rows
    svc = _stub(partition_rows=500_000, dsn={"host": "localhost"})
    with patch("psycopg2.connect", return_value=conn):
        assert svc._query_partition_bounds("tenant_data.users") is None


# ── Normal large table ──────────────────────────────────────────────────────

def test_returns_valid_bounds_for_large_table():
    conn, _ = _mock_conn([("id",), (1, 5_000_000, 5_000_000)])
    svc = _stub(partition_rows=500_000, max_partitions=16, dsn={"host": "localhost"})
    with patch("psycopg2.connect", return_value=conn):
        result = svc._query_partition_bounds("tenant_data.users")

    assert result is not None
    assert result["partition_column"] == "id"
    assert result["lower_bound"] == 1
    assert result["upper_bound"] == 5_000_001   # max + 1
    assert result["num_partitions"] == 10        # ceil(5_000_000 / 500_000)


# ── Cap at max_partitions ───────────────────────────────────────────────────

def test_caps_partitions_at_max():
    conn, _ = _mock_conn([("id",), (1, 50_000_000, 50_000_000)])  # ceil=100 > cap=16
    svc = _stub(partition_rows=500_000, max_partitions=16, dsn={"host": "localhost"})
    with patch("psycopg2.connect", return_value=conn):
        result = svc._query_partition_bounds("tenant_data.users")

    assert result["num_partitions"] == 16


# ── psycopg2 exception → safe fallback ─────────────────────────────────────

def test_returns_none_on_psycopg2_exception():
    svc = _stub(dsn={"host": "localhost"})
    with patch("psycopg2.connect", side_effect=Exception("connection refused")):
        with patch("app.services.spark.logger") as mock_logger:
            result = svc._query_partition_bounds("tenant_data.users")

    assert result is None
    mock_logger.warning.assert_called_once()
    assert "Auto-partition bounds query failed" in mock_logger.warning.call_args[0][0]


# ── Schema.table parsing ────────────────────────────────────────────────────

def test_passes_correct_schema_and_table_to_query():
    conn, cursor = _mock_conn([("id",), (1, 1_000_000, 1_000_000)])
    svc = _stub(partition_rows=500_000, dsn={"host": "localhost"})
    with patch("psycopg2.connect", return_value=conn):
        svc._query_partition_bounds("myschema.mytable")

    first_call_params = cursor.execute.call_args_list[0][0][1]
    assert first_call_params == ("myschema", "mytable")


def test_defaults_to_public_schema_when_no_dot():
    conn, cursor = _mock_conn([("id",), (1, 1_000_000, 1_000_000)])
    svc = _stub(partition_rows=500_000, dsn={"host": "localhost"})
    with patch("psycopg2.connect", return_value=conn):
        svc._query_partition_bounds("mytable")

    first_call_params = cursor.execute.call_args_list[0][0][1]
    assert first_call_params == ("public", "mytable")


# ── upper_bound is max + 1 ──────────────────────────────────────────────────

def test_upper_bound_is_exclusive():
    conn, _ = _mock_conn([("id",), (100, 999_999, 2_000_000)])
    svc = _stub(partition_rows=500_000, max_partitions=16, dsn={"host": "localhost"})
    with patch("psycopg2.connect", return_value=conn):
        result = svc._query_partition_bounds("s.t")

    assert result["lower_bound"] == 100
    assert result["upper_bound"] == 1_000_000   # 999_999 + 1
