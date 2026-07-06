"""
E2E test fixtures.

Requires Docker (testcontainers) and Java 17+ compatible with PySpark 4.
Run with: uv run pytest -m e2e -v
"""

import os
import subprocess
import pytest
from unittest.mock import Mock
from sqlalchemy import create_engine, text
from testcontainers.postgres import PostgresContainer


def _java_major_version() -> int:
    r = subprocess.run(["java", "-version"], capture_output=True, text=True)
    try:
        return int(r.stderr.split('"')[1].split(".")[0])
    except (IndexError, ValueError):
        return 0


_JAVA_VERSION = _java_major_version()

# Hadoop 3.4.1 (bundled in PySpark 4.0) calls Subject.getSubject() which was
# *removed* (not just deprecated) in Java 24 via JEP 486.
# The production Docker image uses Java 21 where it still works.
# Tests are auto-skipped on Java 24+ — run them in CI (Java 21) or locally with Java 17.
_NEEDS_SKIP = _JAVA_VERSION >= 24
_SKIP_REASON = (
    f"E2E Spark tests require Java < 24 (found Java {_JAVA_VERSION}). "
    "Hadoop 3.4.1 calls Subject.getSubject() removed in JEP 486. "
    "Run with Java 17 or 21 (matching the production Docker image)."
)

from app.config.database_config import DatabaseConfig
from app.config.settings import CLIArgs, AppSettings
from app.interfaces.database_config_provider import DatabaseConfigProvider
from app.dto.app_dto import AppConfig


# ── Test rules config ──────────────────────────────────────────────────────────
# Rule 10 DIAGNOSTIC: detects NULL or values without '@' (bad emails)
# Rule 11 REMEDIATION: COALESCE replaces NULL with 'SIN DATO', leaves non-null unchanged
# This combination is intentional: it validates that records where old==new
# (e.g. 'mariasinArroba' → COALESCE → 'mariasinArroba') are NOT counted as transformed.
RULES_CONFIG = {
    "rules": [
        {
            "id": 10,
            "expression": "_FIELD_ IS NULL OR _FIELD_ NOT LIKE '%@%'",
            "type": "DIAGNOSTIC",
            "applicationType": "FIELD",
        },
        {
            "id": 11,
            "expression": "COALESCE(_FIELD_, 'SIN DATO')",
            "type": "REMEDIATION",
            "applicationType": "FIELD",
        },
    ],
    "sources": [
        {
            "id": 1,
            "sourceTable": "tenant_data.clientes_e2e",
            "primaryKey": "id",
            "fields": [
                {
                    "name": "email",
                    "internalType": "string",
                    "rules": [10, 11],
                    "importedRules": [],
                }
            ],
            "rules": [],
        }
    ],
    "imported": [],
}

# ── DDL ────────────────────────────────────────────────────────────────────────
_DDL = """
CREATE SCHEMA IF NOT EXISTS tenant_data;
CREATE TABLE IF NOT EXISTS tenant_data.clientes_e2e (
    id    TEXT PRIMARY KEY,
    nombre TEXT,
    email  TEXT
);
INSERT INTO tenant_data.clientes_e2e VALUES
    ('u1', 'Juan',  'juan@valid.com'),
    ('u2', 'Maria', 'mariasinArroba'),
    ('u3', 'Pedro', NULL),
    ('u4', 'Ana',   'ana@valid.org');

CREATE SCHEMA IF NOT EXISTS bq_results;
CREATE TABLE IF NOT EXISTS bq_results.r_control (
    run_id                    TEXT PRIMARY KEY NOT NULL,
    timestamp                 TIMESTAMP NOT NULL DEFAULT NOW(),
    source_table              TEXT NOT NULL,
    versioned_table           TEXT,
    total_records             INT  NOT NULL,
    records_needing_remediation INT NOT NULL,
    total_transformed         INT  NOT NULL,
    total_failed              INT  NOT NULL,
    success_rate              DECIMAL(5,2),
    missing_values_count      INT,
    missing_values_percent    DECIMAL(5,2),
    duplicate_count           INT,
    duplicate_percent         DECIMAL(5,2),
    numeric_stats             TEXT,
    sample_fraction           DECIMAL(3,2) DEFAULT 1.0,
    execution_time_seconds    INT
);
CREATE TABLE IF NOT EXISTS bq_results.remediation (
    id          SERIAL PRIMARY KEY NOT NULL,
    run_id      TEXT REFERENCES bq_results.r_control(run_id),
    rule_id     TEXT NOT NULL,
    column_name TEXT NOT NULL,
    source      TEXT NOT NULL,
    original_pk TEXT NOT NULL,
    old_value   TEXT,
    new_value   TEXT
);
CREATE TABLE IF NOT EXISTS bq_results.r_metrics_detail (
    id                 SERIAL PRIMARY KEY NOT NULL,
    run_id             TEXT REFERENCES bq_results.r_control(run_id),
    metric_type        TEXT NOT NULL,
    dimension_value    TEXT NOT NULL,
    total_records      INT,
    total_success      INT,
    total_failed       INT,
    success_rate       DECIMAL(5,2),
    additional_metrics TEXT,
    UNIQUE(run_id, metric_type, dimension_value)
);

CREATE SCHEMA IF NOT EXISTS bq_versioned_tables;
"""


# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def pg():
    with PostgresContainer("postgres:15") as container:
        yield container


@pytest.fixture(scope="session")
def db_engine(pg):
    engine = create_engine(pg.get_connection_url())
    yield engine
    engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def setup_db(db_engine):
    with db_engine.connect() as conn:
        for stmt in _DDL.strip().split(";"):
            stmt = stmt.strip()
            if stmt:
                conn.execute(text(stmt))
        conn.commit()


@pytest.fixture(scope="session")
def spark(pg):
    """Pre-create SparkSession so SparkService.getOrCreate() reuses it.
    Loading only the PostgreSQL driver avoids downloading the Cloud SQL connector."""
    if _NEEDS_SKIP:
        pytest.skip(_SKIP_REASON)

    from pyspark.sql import SparkSession

    session = (
        SparkSession.builder
        .master("local[2]")
        .appName("e2e_remediation_test")
        .config("spark.jars.packages", "org.postgresql:postgresql:42.7.7")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    yield session
    session.stop()


@pytest.fixture(scope="session")
def spark_service(spark, pg):
    """SparkService wired to the testcontainer PostgreSQL."""
    from app.service.spark import SparkService

    db_config = DatabaseConfig.model_validate({
        "host": pg.get_container_host_ip(),
        "port": int(pg.get_exposed_port(5432)),
        "name": "test",
        "user": "test",
        "pass": "test",
        "ssl_mode": "disable",
    })

    mock_provider = Mock(spec=DatabaseConfigProvider)
    mock_provider.get_db_config.return_value = db_config

    cli = CLIArgs(path="rules.json", tenant="test")
    settings = AppSettings(etcd_host="localhost")

    service = SparkService(
        db_config_provider=mock_provider,
        cli=cli,
        settings=settings,
    )
    yield service


@pytest.fixture(scope="session")
def app_config():
    return AppConfig.model_validate(RULES_CONFIG)


@pytest.fixture(scope="session")
def remediation_result(spark_service, app_config):
    """Run a full remediation and return the result dict + run_id."""
    import uuid
    from app.remediation import DataRemediator

    run_id = str(uuid.uuid4())
    remediator = DataRemediator(
        spark_service=spark_service,
        config=app_config,
        tenant_id="test",
        source_schema="tenant_data",
    )

    result = remediator.run_complete_remediation(
        source_id=1,
        run_id=run_id,
        sample_fraction=1.0,
        calculate_metrics=True,
        target_schema="bq_results",
    )
    return result, run_id
