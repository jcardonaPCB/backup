"""
Fixtures compartidos para toda la suite de tests de Blooquality Profiling.

SparkSession con scope="session" — una sola instancia para todos los tests,
igual que en producción donde profiling y autodiagnosis corren en la misma sesión.
"""

import os
import sys

# etcd3==0.12.0 uses legacy protobuf descriptor APIs incompatible with protobuf >=4.x.
# Must be set before any import of etcd3 (or grpc/soda packages that pull protobuf).
os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

import pytest

from app.config.database_config import DatabaseConfig


# Spark 3.5 requires --add-opens on Java 17+; Java 21+ removed the Security
# Manager API entirely, so getSubject() throws UnsupportedOperationException.
# Setting JAVA_TOOL_OPTIONS before any JVM is spawned is the only reliable fix
# that works across Java 17/21/25 without patching Spark or Hadoop.
_SPARK_JAVA_OPTS = " ".join([
    "--add-opens=java.base/java.lang=ALL-UNNAMED",
    "--add-opens=java.base/java.lang.invoke=ALL-UNNAMED",
    "--add-opens=java.base/java.lang.reflect=ALL-UNNAMED",
    "--add-opens=java.base/java.io=ALL-UNNAMED",
    "--add-opens=java.base/java.net=ALL-UNNAMED",
    "--add-opens=java.base/java.nio=ALL-UNNAMED",
    "--add-opens=java.base/java.util=ALL-UNNAMED",
    "--add-opens=java.base/java.util.concurrent=ALL-UNNAMED",
    "--add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED",
    "--add-opens=java.base/sun.nio.ch=ALL-UNNAMED",
    "--add-opens=java.base/sun.nio.cs=ALL-UNNAMED",
    "--add-opens=java.base/sun.security.action=ALL-UNNAMED",
    "--add-opens=java.base/sun.util.calendar=ALL-UNNAMED",
    "--add-exports=java.security.jgss/sun.security.krb5=ALL-UNNAMED",
    # Java 21+ removed Subject.getSubject(AccessControlContext); this flag restores it.
    "-Djdk.security.auth.subject.useTL=true",
])
os.environ.setdefault("JAVA_TOOL_OPTIONS", _SPARK_JAVA_OPTS)


# ─────────────────────────────────────────────────────────────────────────────
# SparkSession — scope session: una sola instancia para toda la suite
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def spark():
    """
    Sesión Spark local compartida por todos los tests.
    local[1] + sin JDBC driver = sin dependencias externas.
    """
    from pyspark.sql import SparkSession

    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")

    _extra_jvm = " ".join([
        "-Dhadoop.security.authentication=simple",
        "-Dhadoop.security.X-Google-Id-Token=false",
        _SPARK_JAVA_OPTS,
    ])

    try:
        session = (
            SparkSession.builder
            .master("local[1]")
            .appName("blooquality-tests")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.extraJavaOptions", _extra_jvm)
            .config("spark.executor.extraJavaOptions", _extra_jvm)
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "2")
            .config("spark.sql.adaptive.enabled", "false")   # off para tests determinísticos
            .getOrCreate()
        )
    except Exception as e:
        if "getSubject is not supported" in str(e):
            pytest.skip(
                "PySpark 3.5 / Hadoop 3.3 incompatible with Java 21+ "
                "(JEP 486 removed Subject.getSubject). Use Java 17 to run Spark tests."
            )
        raise
    session.sparkContext.setLogLevel("ERROR")
    yield session
    session.stop()


# ─────────────────────────────────────────────────────────────────────────────
# DatabaseConfig ficticia (sin credenciales reales)
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def db_config() -> DatabaseConfig:
    # `password` usa alias="pass" (palabra reservada) → usar model_validate con dict
    return DatabaseConfig.model_validate({
        "host": "localhost",
        "port": 5432,
        "user": "test_user",
        "pass": "test_pass",
        "name": "test_db",
    })


# ─────────────────────────────────────────────────────────────────────────────
# DataFrames de prueba
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_df(spark):
    """
    DataFrame representativo con 4 tipos de columnas:
      - id          (bigint)   → unicidad + completitud
      - email       (string)   → validez formato
      - score       (double)   → numérico con outlier intencionado
      - created_at  (timestamp)→ timeliness
    """
    from datetime import datetime, timezone

    from pyspark.sql.types import (
        DoubleType,
        LongType,
        StringType,
        StructField,
        StructType,
        TimestampType,
    )

    schema = StructType([
        StructField("id",         LongType(),      True),
        StructField("email",      StringType(),    True),
        StructField("score",      DoubleType(),    True),
        StructField("created_at", TimestampType(), True),
    ])

    now = datetime(2026, 1, 15, 10, 0, 0, tzinfo=timezone.utc).replace(tzinfo=None)
    data = [
        (1,  "alice@example.com",  95.0, now),
        (2,  "bob@example.com",    87.5, now),
        (3,  "carol@example.com",  92.0, now),
        (4,  "dave@example.com",   88.0, now),
        (5,  "eve@example.com",    91.0, now),
        (6,  "frank@example.com",  89.0, now),
        (7,  "grace@example.com",  93.0, now),
        (8,  "hank@example.com",   85.0, now),
        (9,  "iris@example.com",   90.0, now),
        (10, None,                 999.0, now),  # null email + outlier score
    ]
    return spark.createDataFrame(data, schema)


@pytest.fixture
def sample_df_with_nulls(spark):
    """DataFrame con alta tasa de nulos en email para pruebas de completitud."""
    from pyspark.sql.types import (
        LongType,
        StringType,
        StructField,
        StructType,
    )

    schema = StructType([
        StructField("id",    LongType(),   True),
        StructField("email", StringType(), True),
    ])
    data = [(i, f"u{i}@x.com" if i % 3 != 0 else None) for i in range(1, 16)]
    return spark.createDataFrame(data, schema)


# ─────────────────────────────────────────────────────────────────────────────
# Ruta a banco_reglas.json (raíz del proyecto)
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def banco_reglas_path(tmp_path_factory):
    """
    Devuelve la ruta ABSOLUTA al banco_reglas.json en la raíz del proyecto.
    Si no existe, crea un banco mínimo en tmp para que los tests no fallen.
    Ruta absoluta para sobrevivir monkeypatch.chdir() en otros tests.
    """
    import json
    from pathlib import Path

    # Ruta absoluta: raíz del proyecto = carpeta padre de este conftest
    real_path = Path(__file__).parent.parent / "banco_reglas.json"
    if real_path.exists():
        return str(real_path.resolve())

    # Banco mínimo de fallback para CI sin el archivo real
    tmp = tmp_path_factory.mktemp("rules") / "banco_reglas.json"
    minimal = {
        "rules": [
            {
                "id": "1",
                "name": "Validar correo",
                "description": "Valida formato de email",
                "expression": "lower(trim(_FIELD_)) RLIKE '^[a-z0-9._%+-]+@[a-z0-9.-]+\\.[a-z]{2,}$'",
                "dimension": "VALIDITY",
                "type": "DIAGNOSIS",
                "status": "ACTIVE",
            },
            {
                "id": "2",
                "name": "El campo no debe estar nulo",
                "description": "Completitud básica",
                "expression": "_FIELD_ IS NOT NULL AND TRIM(CAST(_FIELD_ AS STRING)) != ''",
                "dimension": "COMPLETENESS",
                "type": "DIAGNOSIS",
                "status": "ACTIVE",
            },
        ]
    }
    tmp.write_text(json.dumps(minimal, ensure_ascii=False), encoding="utf-8")
    return str(tmp)


# ─────────────────────────────────────────────────────────────────────────────
# Profiling rows de prueba (formato de bq_results.profiling_results + null_rate)
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def fake_profiling_rows():
    """
    Filas de profiling pre-construidas en el formato que espera build_prompt().
    Simulan la salida de fetch_profiling_results() en analyze.py.
    """
    return [
        {
            "column_name":        "id",
            "data_type":          "bigint",
            "null_count":         0,
            "null_rate":          0.0,
            "distinct_count":     100,
            "min_value":          "1",
            "max_value":          "100",
            "mean":               50.0,
            "q1":                 25.0,
            "q3":                 75.0,
            "outlier_count":      0,
            "dama_completeness":  1.0,
            "dama_uniqueness":    1.0,
            "dama_validity":      1.0,
            "dama_timeliness":    None,
            "dama_reasonability": 1.0,
            "dama_consistency":   None,
        },
        {
            "column_name":        "email",
            "data_type":          "string",
            "null_count":         5,
            "null_rate":          0.05,
            "distinct_count":     95,
            "min_value":          None,
            "max_value":          None,
            "mean":               None,
            "q1":                 None,
            "q3":                 None,
            "outlier_count":      None,
            "dama_completeness":  0.95,
            "dama_uniqueness":    1.0,
            "dama_validity":      0.68,   # bajo → debe disparar sugerencias de validez
            "dama_timeliness":    None,
            "dama_reasonability": None,
            "dama_consistency":   None,
        },
    ]


@pytest.fixture
def fake_field_metadata():
    """Metadata de bq_internal.source_field para los tests de prompt."""
    return {
        "id": {
            "semanticType": "IDENTIFIER",
            "cardinality":  1.0,
            "samples":      ["1", "2", "3"],
        },
        "email": {
            "semanticType": "EMAIL",
            "cardinality":  0.95,
            "samples":      ["alice@example.com", "bob@example.com"],
        },
    }
