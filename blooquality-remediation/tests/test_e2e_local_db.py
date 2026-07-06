"""
E2E test for the full remediation flow against the local sandford PostgreSQL instance.

What this tests (against a real Spark session + real DB, no mocks):
  - SparkService.read_table_single_scan reads the source table via JDBC.
  - DataRemediator.apply_diagnostic_rules filters 2 NULL-email rows out of 5.
  - DataRemediator.apply_remediation_rules produces an audit trail.
  - TableVersionManager.upsert_remediated_table writes corrected rows to
    bq_versioned_tables.e2e_customers_fixed.
  - r_control and remediation audit rows are written to bq_results.

Fixtures create and teardown all DB objects.
GCS calls fail gracefully (non-fatal by design).
"""

import os
import uuid

import psycopg2
import pytest

from app.config.settings import AppSettings

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")
os.environ.setdefault("JAVA_HOME", "/usr/lib/jvm/java-21-openjdk")   # Spark 4 requires Java 17/21
os.environ.setdefault("diagnosis_failed_records_bucket", "gs://non-existent-e2e-test-bucket-local")
os.environ["OUTPUT_BUCKET"] = ""   # skip GCS upload in main

# ---------------------------------------------------------------------------
# Connection constants
# ---------------------------------------------------------------------------

_DSN = dict(
    host="127.0.0.1",
    port=5432,
    dbname="sandford",
    user="postgres",
    password="sandford2026",
)

_SOURCE_SCHEMA   = "sandford"
_TARGET_SCHEMA   = "bq_results"
_VERSIONED_SCHEMA = "bq_versioned_tables"
_TABLE = "e2e_customers"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pg_conn():
    conn = psycopg2.connect(**_DSN)
    conn.autocommit = True
    return conn


def _exec(conn, sql):
    with conn.cursor() as cur:
        cur.execute(sql)


def _fetchall(conn, sql, params=()):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


# ---------------------------------------------------------------------------
# Module-scoped fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def db_conn():
    """Open a single psycopg2 connection for the whole module."""
    conn = _pg_conn()
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def db_setup(db_conn):
    """
    Create all schemas, tables, and seed data required by the e2e test.
    Tears down the test-specific objects after the module completes.
    """
    conn = db_conn

    # ── source schema + test table (TEXT PK avoids UUID↔string JDBC coercion) ──
    _exec(conn, f"CREATE SCHEMA IF NOT EXISTS {_SOURCE_SCHEMA}")
    _exec(conn, f"DROP TABLE IF EXISTS {_SOURCE_SCHEMA}.{_TABLE} CASCADE")
    _exec(conn, f"""
        CREATE TABLE {_SOURCE_SCHEMA}.{_TABLE} (
            id    TEXT NOT NULL PRIMARY KEY,
            name  TEXT NOT NULL,
            email TEXT
        )
    """)
    _exec(conn, f"""
        INSERT INTO {_SOURCE_SCHEMA}.{_TABLE} (id, name, email) VALUES
        (gen_random_uuid()::TEXT, 'Alice',  'alice@example.com'),
        (gen_random_uuid()::TEXT, 'Bob',    'bob@example.com'),
        (gen_random_uuid()::TEXT, 'Carol',  'carol@example.com'),
        (gen_random_uuid()::TEXT, 'Dirty1', NULL),
        (gen_random_uuid()::TEXT, 'Dirty2', NULL)
    """)

    # ── bq_results schema + output tables ──
    _exec(conn, f"CREATE SCHEMA IF NOT EXISTS {_TARGET_SCHEMA}")
    _exec(conn, f"""
        CREATE TABLE IF NOT EXISTS {_TARGET_SCHEMA}.r_control (
            run_id                      UUID PRIMARY KEY NOT NULL,
            timestamp                   TIMESTAMP NOT NULL DEFAULT NOW(),
            source_table                TEXT NOT NULL,
            versioned_table             TEXT,
            enriched_table              TEXT,
            total_records               INT NOT NULL,
            records_needing_remediation INT NOT NULL,
            total_transformed           INT NOT NULL,
            total_failed                INT NOT NULL,
            success_rate                DECIMAL(5,2),
            missing_values_count        INT,
            missing_values_percent      DECIMAL(5,2),
            duplicate_count             INT,
            duplicate_percent           DECIMAL(5,2),
            numeric_stats               JSONB,
            sample_fraction             DECIMAL(3,2) DEFAULT 1.0,
            execution_time_seconds      INT
        )
    """)
    _exec(conn, f"""
        CREATE TABLE IF NOT EXISTS {_TARGET_SCHEMA}.remediation (
            id          SERIAL PRIMARY KEY NOT NULL,
            run_id      UUID REFERENCES {_TARGET_SCHEMA}.r_control(run_id),
            rule_id     TEXT NOT NULL,
            column_name TEXT NOT NULL,
            source      TEXT NOT NULL,
            original_pk TEXT NOT NULL,
            old_value   TEXT,
            new_value   TEXT
        )
    """)
    _exec(conn, f"""
        CREATE TABLE IF NOT EXISTS {_TARGET_SCHEMA}.r_metrics_detail (
            id                 SERIAL PRIMARY KEY NOT NULL,
            run_id             UUID REFERENCES {_TARGET_SCHEMA}.r_control(run_id),
            metric_type        TEXT NOT NULL,
            dimension_value    TEXT NOT NULL,
            total_records      INT,
            total_success      INT,
            total_failed       INT,
            success_rate       DECIMAL(5,2),
            additional_metrics JSONB,
            UNIQUE(run_id, metric_type, dimension_value)
        )
    """)

    # ── bq_versioned_tables schema + canonical _fixed table ──
    _exec(conn, f"CREATE SCHEMA IF NOT EXISTS {_VERSIONED_SCHEMA}")
    _exec(conn, f"DROP TABLE IF EXISTS {_VERSIONED_SCHEMA}.{_TABLE}_fixed CASCADE")
    _exec(conn, f"""
        CREATE TABLE {_VERSIONED_SCHEMA}.{_TABLE}_fixed (
            id                     TEXT PRIMARY KEY,
            name                   TEXT,
            email                  TEXT,
            _remediation_run_id    TEXT,
            _remediation_timestamp TIMESTAMP
        )
    """)

    yield conn

    # ── Teardown ──
    _exec(conn, f"DROP TABLE IF EXISTS {_VERSIONED_SCHEMA}.{_TABLE}_fixed_staging CASCADE")
    _exec(conn, f"DROP TABLE IF EXISTS {_VERSIONED_SCHEMA}.{_TABLE}_fixed CASCADE")
    _exec(conn, f"DROP TABLE IF EXISTS {_SOURCE_SCHEMA}.{_TABLE} CASCADE")
    # Leave bq_results intact — shared across runs like production.


@pytest.fixture(scope="module")
def spark_svc(db_setup):
    """
    Build a real SparkService connected to local sandford PostgreSQL.
    Uses a stub DatabaseConfigProvider that returns hardcoded local credentials
    so no etcd connection is needed.
    """
    from app.config.database_config import DatabaseConfig
    from app.config.settings import CLIArgs
    from app.interfaces.database_config_provider import DatabaseConfigProvider
    from app.service.spark import SparkService

    class _LocalDbProvider(DatabaseConfigProvider):
        def get_db_config(self, tenant: str) -> DatabaseConfig:
            return DatabaseConfig.model_validate({
                "host": "127.0.0.1",
                "port": 5432,
                "name": "sandford",
                "user": "postgres",
                "pass": "sandford2026",
                "ssl_mode": "disable",
            })

    cli = CLIArgs(path="local-e2e", tenant="sandford")
    settings = AppSettings()   # DB_IAM_USER defaults to None; etcd settings not used

    svc = SparkService(
        db_config_provider=_LocalDbProvider(),
        cli=cli,
        settings=settings,
    )
    yield svc
    svc.stop()


# ---------------------------------------------------------------------------
# Minimal AppConfig: one DIAGNOSTIC + one REMEDIATION rule on email
# ---------------------------------------------------------------------------

def _make_config():
    from app.dto.app_dto import AppConfig, Rule, Source
    from app.dto.app_dto import Field as DtoField

    return AppConfig(
        rules=[
            Rule(
                id=1,
                expression="_FIELD_ IS NULL",
                type="DIAGNOSTIC",
                applicationType="FIELD",
            ),
            Rule(
                id=2,
                expression="'sin-email'",
                type="REMEDIATION",
                applicationType="FIELD",
            ),
        ],
        sources=[
            Source(
                id=1,
                sourceTable=_TABLE,
                primaryKey="id",
                fields=[
                    DtoField(name="email", internalType="string", rules=[1, 2]),
                ],
            )
        ],
        imported=[],
    )


# ---------------------------------------------------------------------------
# E2E test
# ---------------------------------------------------------------------------

@pytest.mark.e2e
class TestE2ERemediation:
    """Full remediation flow against local PostgreSQL (no mocks)."""

    def test_full_remediation_flow(self, db_conn, db_setup, spark_svc):
        """
        Runs run_complete_remediation against sandford.e2e_customers (5 rows, 2 NULL emails).
        Asserts that:
          - The result dict reports 2 diagnosed, 2 transformed.
          - r_control has exactly 1 row for this run_id.
          - remediation audit has 2 rows with new_value = 'sin-email'.
          - bq_versioned_tables.e2e_customers_fixed has 2 upserted rows.
        """
        from app.remediation import DataRemediator

        run_id = str(uuid.uuid4())
        config = _make_config()

        remediator = DataRemediator(
            spark_service=spark_svc,
            config=config,
            settings=AppSettings(),
            tenant_id="sandford",
            source_schema=_SOURCE_SCHEMA,
        )

        result = remediator.run_complete_remediation(
            source_id=1,
            run_id=run_id,
            sample_fraction=1.0,
            calculate_metrics=True,
            target_schema=_TARGET_SCHEMA,
        )

        # ── Result dict ─────────────────────────────────────────────────────
        assert result["status"] == "success", f"Unexpected status: {result}"
        assert result["total_records"] == 5
        assert result["records_needing_remediation"] == 2
        assert result["total_transformed"] == 2
        assert result["total_failed"] == 0
        # success_rate = transformed / total_records * 100 = 2/5*100 = 40.0
        assert result["success_rate"] == pytest.approx(40.0)

        conn = db_conn

        # ── r_control written with correct counts ────────────────────────────
        rows = _fetchall(
            conn,
            f"""
            SELECT records_needing_remediation, total_transformed, total_failed
            FROM   {_TARGET_SCHEMA}.r_control
            WHERE  run_id = %s
            """,
            (run_id,),
        )
        assert len(rows) == 1, "Expected exactly 1 r_control row for this run_id"
        assert rows[0][0] == 2   # records_needing_remediation
        assert rows[0][1] == 2   # total_transformed
        assert rows[0][2] == 0   # total_failed

        # ── remediation audit: 2 rows, one per dirty record ──────────────────
        audit_rows = _fetchall(
            conn,
            f"""
            SELECT column_name, new_value
            FROM   {_TARGET_SCHEMA}.remediation
            WHERE  run_id = %s
            ORDER BY original_pk
            """,
            (run_id,),
        )
        assert len(audit_rows) == 2, "Expected 2 remediation audit rows (one per NULL-email row)"
        for col, new_val in audit_rows:
            assert col == "email"
            assert new_val == "sin-email"

        # ── bq_versioned_tables.e2e_customers_fixed: 2 upserted rows ─────────
        fixed_rows = _fetchall(
            conn,
            f"""
            SELECT email
            FROM   {_VERSIONED_SCHEMA}.{_TABLE}_fixed
            WHERE  _remediation_run_id = %s
            """,
            (run_id,),
        )
        assert len(fixed_rows) == 2, "Expected 2 rows in the canonical _fixed table for this run"
        for (email,) in fixed_rows:
            assert email == "sin-email"
