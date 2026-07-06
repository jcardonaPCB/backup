"""
Tests para BACKLOG-01 (Correlaciones Pearson) y BACKLOG-02 (Entropía de Shannon).

Tres niveles:
  - Unitarios   : lógica pura sobre dicts/listas, sin Spark ni BD. Siempre corren.
  - Integración : Spark real sobre DataFrames locales. Skipeados si JVM no disponible.
  - E2E         : BD sandbox real (pytest.mark.e2e). Skipeados si BD no alcanzable.
"""

import uuid
from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from app.llm.prompt_builder import build_prompt, profiling_output_to_rows


# ─────────────────────────────────────────────────────────────────────────────
# Helpers E2E
# ─────────────────────────────────────────────────────────────────────────────

TARGET_SCHEMA = "bq_results"

_DB_KWARGS = dict(
    host="35.231.68.220",
    port=5432,
    database="sandbox",
    user="bc-back",
    password="hB3omSjrCd3yBTRJLl0Et7Zewqx3hgWViVOTJnnC54I=",
)


def _new_conn():
    import pg8000.native as pg8000
    return pg8000.Connection(**_DB_KWARGS)


def _db_reachable() -> bool:
    try:
        c = _new_conn()
        c.close()
        return True
    except Exception:
        return False


def _exec(sql: str, **params) -> None:
    """INSERT/UPDATE/DELETE — no devuelve filas."""
    conn = _new_conn()
    conn.run(sql, **params) if params else conn.run(sql)
    conn.close()


def _query(sql: str, **params) -> list[dict]:
    """SELECT — devuelve lista de dicts."""
    conn = _new_conn()
    rows = conn.run(sql, **params) if params else conn.run(sql)
    cols = [c["name"] for c in conn.columns]
    conn.close()
    return [dict(zip(cols, r)) for r in rows]


# ─────────────────────────────────────────────────────────────────────────────
# NIVEL 1 — Unitarios: profiling_output_to_rows con entropy_score
# ─────────────────────────────────────────────────────────────────────────────

class TestEntropyInProfilingOutputToRows:
    """profiling_output_to_rows propaga entropy_score correctamente."""

    def _make_output(self, entropy_val=None):
        return {
            "run_id": "test-run",
            "table_name": "t",
            "record_count": 10,
            "column_count": 1,
            "profiling_timestamp": "2026-01-01T00:00:00+00:00",
            "column_profiles": {
                "categoria": {
                    "column_name":              "categoria",
                    "data_type":                "string",
                    "null_count":               0,
                    "completeness":             1.0,
                    "approximate_num_distinct": 4,
                    "empty_count":              0,
                    "entropy_score":            entropy_val,
                }
            },
            "analysis_metrics": {
                "cuallee__is_complete__categoria": 1.0,
                "cuallee__is_unique__categoria":   0.4,
            },
        }

    def test_entropy_score_present_in_row(self):
        rows = profiling_output_to_rows(self._make_output(entropy_val=0.95))
        row = rows[0]
        assert "entropy_score" in row
        assert abs(row["entropy_score"] - 0.95) < 1e-9

    def test_entropy_score_none_propagates(self):
        rows = profiling_output_to_rows(self._make_output(entropy_val=None))
        assert rows[0]["entropy_score"] is None

    def test_entropy_score_zero_propagates(self):
        rows = profiling_output_to_rows(self._make_output(entropy_val=0.0))
        assert rows[0]["entropy_score"] == 0.0


# ─────────────────────────────────────────────────────────────────────────────
# NIVEL 1 — Unitarios: build_prompt con correlaciones
# ─────────────────────────────────────────────────────────────────────────────

class TestBuildPromptCorrelations:
    """Sección de correlaciones se inyecta (o no) correctamente en el prompt."""

    def test_section_present_when_correlations_provided(
        self, fake_profiling_rows, fake_field_metadata, banco_reglas_path
    ):
        correlations = [
            {"column_a": "monto_bruto", "column_b": "monto_final", "pearson_r": 0.9999, "abs_r": 0.9999},
            {"column_a": "edad",        "column_b": "antiguedad",  "pearson_r": -0.76, "abs_r": 0.76},
        ]
        _, user_msg = build_prompt(
            "test.ventas", fake_profiling_rows, fake_field_metadata,
            banco_reglas_path=banco_reglas_path, correlations=correlations,
        )
        assert "CORRELACIONES PEARSON" in user_msg
        assert "monto_bruto" in user_msg
        assert "monto_final" in user_msg
        assert "edad" in user_msg

    def test_section_absent_when_empty_list(
        self, fake_profiling_rows, fake_field_metadata, banco_reglas_path
    ):
        _, user_msg = build_prompt(
            "test.ventas", fake_profiling_rows, fake_field_metadata,
            banco_reglas_path=banco_reglas_path, correlations=[],
        )
        assert "CORRELACIONES PEARSON" not in user_msg

    def test_section_absent_when_not_passed(
        self, fake_profiling_rows, fake_field_metadata, banco_reglas_path
    ):
        _, user_msg = build_prompt(
            "test.ventas", fake_profiling_rows, fake_field_metadata,
            banco_reglas_path=banco_reglas_path,
        )
        assert "CORRELACIONES PEARSON" not in user_msg

    def test_negative_correlation_sign_shown(
        self, fake_profiling_rows, fake_field_metadata, banco_reglas_path
    ):
        correlations = [
            {"column_a": "a", "column_b": "b", "pearson_r": -0.88, "abs_r": 0.88},
        ]
        _, user_msg = build_prompt(
            "test.t", fake_profiling_rows, fake_field_metadata,
            banco_reglas_path=banco_reglas_path, correlations=correlations,
        )
        assert "-0.880" in user_msg

    def test_truncated_to_top_20(
        self, fake_profiling_rows, fake_field_metadata, banco_reglas_path
    ):
        """Más de 20 pares: solo los primeros 20 aparecen en el prompt."""
        correlations = [
            {"column_a": f"col_{i}", "column_b": f"col_{i+1}", "pearson_r": 0.9, "abs_r": 0.9}
            for i in range(25)
        ]
        _, user_msg = build_prompt(
            "test.t", fake_profiling_rows, fake_field_metadata,
            banco_reglas_path=banco_reglas_path, correlations=correlations,
        )
        assert "col_24" not in user_msg   # par #25 excluido
        assert "col_0"  in user_msg       # par #1 incluido

    def test_entropy_score_in_column_profile_entry(
        self, banco_reglas_path
    ):
        """entropy_score aparece en el JSON de perfiles cuando está presente."""
        profiling_rows = [
            {
                "column_name":        "estado",
                "data_type":          "string",
                "null_count":         0,
                "null_rate":          0.0,
                "distinct_count":     3,
                "min_value":          None,
                "max_value":          None,
                "mean":               None,
                "q1":                 None,
                "q3":                 None,
                "outlier_count":      None,
                "entropy_score":      0.87,
                "dama_completeness":  1.0,
                "dama_uniqueness":    0.3,
                "dama_validity":      1.0,
                "dama_timeliness":    None,
                "dama_reasonability": None,
                "dama_consistency":   None,
            }
        ]
        _, user_msg = build_prompt(
            "test.t", profiling_rows, {}, banco_reglas_path=banco_reglas_path,
        )
        assert "entropy_score" in user_msg
        assert "0.87" in user_msg


# ─────────────────────────────────────────────────────────────────────────────
# NIVEL 2 — Integración Spark: entropía de Shannon
# ─────────────────────────────────────────────────────────────────────────────

class TestShannonEntropyIntegration:
    """_compute_statistics calcula entropy_score correctamente (requiere Spark)."""

    @pytest.fixture
    def uniform_df(self, spark):
        """4 categorías × 5 filas → distribución uniforme → H_norm = 1.0"""
        from pyspark.sql.types import StringType, StructField, StructType
        schema = StructType([StructField("cat", StringType(), True)])
        data = [("A",)] * 5 + [("B",)] * 5 + [("C",)] * 5 + [("D",)] * 5
        return spark.createDataFrame(data, schema)

    @pytest.fixture
    def concentrated_df(self, spark):
        """9 'A' + 1 'B' → H_norm ≈ 0.469 (distribución concentrada)"""
        from pyspark.sql.types import StringType, StructField, StructType
        schema = StructType([StructField("status", StringType(), True)])
        data = [("A",)] * 9 + [("B",)]
        return spark.createDataFrame(data, schema)

    @pytest.fixture
    def single_value_df(self, spark):
        """Un solo valor → distinct_count=1 → condición 1 < N no cumplida → None"""
        from pyspark.sql.types import StringType, StructField, StructType
        schema = StructType([StructField("flag", StringType(), True)])
        data = [("X",)] * 10
        return spark.createDataFrame(data, schema)

    def test_uniform_distribution_entropy_is_one(
        self, spark, db_config, uniform_df, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        from app.profiling import ProductionDataProfiler
        profiler = ProductionDataProfiler(spark, db_config)
        results = profiler.run_profiling(uniform_df, "test.uniform")
        score = results["column_profiles"]["cat"]["entropy_score"]
        assert score is not None
        assert abs(score - 1.0) < 0.01

    def test_concentrated_distribution_entropy_low(
        self, spark, db_config, concentrated_df, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        from app.profiling import ProductionDataProfiler
        profiler = ProductionDataProfiler(spark, db_config)
        results = profiler.run_profiling(concentrated_df, "test.concentrated")
        score = results["column_profiles"]["status"]["entropy_score"]
        assert score is not None
        assert 0.3 < score < 0.6   # H_norm ≈ 0.469 para 90%/10%

    def test_single_value_entropy_is_none(
        self, spark, db_config, single_value_df, tmp_path, monkeypatch
    ):
        """distinct_count=1 → entropy_score=None (condición 1 < distinct_count falsa)."""
        monkeypatch.chdir(tmp_path)
        from app.profiling import ProductionDataProfiler
        profiler = ProductionDataProfiler(spark, db_config)
        results = profiler.run_profiling(single_value_df, "test.single")
        assert results["column_profiles"]["flag"]["entropy_score"] is None

    def test_entropy_key_present_in_all_columns(
        self, spark, db_config, sample_df, tmp_path, monkeypatch
    ):
        """Todos los perfiles incluyen la clave entropy_score (puede ser None)."""
        monkeypatch.chdir(tmp_path)
        from app.profiling import ProductionDataProfiler
        profiler = ProductionDataProfiler(spark, db_config)
        results = profiler.run_profiling(sample_df, "test.clientes")
        for col, profile in results["column_profiles"].items():
            assert "entropy_score" in profile, f"Falta entropy_score en columna '{col}'"

    def test_high_cardinality_entropy_is_none(
        self, spark, db_config, tmp_path, monkeypatch
    ):
        """distinct_count > 10_000 → entropy_score=None (umbral de cardinalidad)."""
        from pyspark.sql.types import IntegerType, StructField, StructType
        monkeypatch.chdir(tmp_path)
        schema = StructType([StructField("uid", IntegerType(), True)])
        data = [(i,) for i in range(10_001)]
        df = spark.createDataFrame(data, schema)
        from app.profiling import ProductionDataProfiler
        profiler = ProductionDataProfiler(spark, db_config)
        results = profiler.run_profiling(df, "test.highcard")
        assert results["column_profiles"]["uid"]["entropy_score"] is None

    def test_entropy_propagates_to_profiling_output_to_rows(
        self, spark, db_config, uniform_df, tmp_path, monkeypatch
    ):
        """profiling_output_to_rows preserva entropy_score desde column_profiles."""
        monkeypatch.chdir(tmp_path)
        from app.profiling import ProductionDataProfiler
        profiler = ProductionDataProfiler(spark, db_config)
        results = profiler.run_profiling(uniform_df, "test.uniform")
        rows = profiling_output_to_rows(results)
        cat_row = next(r for r in rows if r["column_name"] == "cat")
        assert "entropy_score" in cat_row
        assert cat_row["entropy_score"] is not None
        assert abs(cat_row["entropy_score"] - 1.0) < 0.01


# ─────────────────────────────────────────────────────────────────────────────
# NIVEL 2 — Integración Spark: correlaciones de Pearson
# ─────────────────────────────────────────────────────────────────────────────

class TestPearsonCorrelationsIntegration:
    """_compute_correlations detecta pares correctamente (requiere Spark)."""

    @pytest.fixture
    def correlated_df(self, spark):
        """b = 2·a → Pearson r = 1.0 exacto."""
        from pyspark.sql.types import DoubleType, StructField, StructType
        schema = StructType([
            StructField("a", DoubleType(), True),
            StructField("b", DoubleType(), True),
        ])
        data = [(float(i), float(2 * i)) for i in range(1, 11)]
        return spark.createDataFrame(data, schema)

    @pytest.fixture
    def anticorrelated_df(self, spark):
        """b = -a → Pearson r = -1.0 exacto."""
        from pyspark.sql.types import DoubleType, StructField, StructType
        schema = StructType([
            StructField("a", DoubleType(), True),
            StructField("b", DoubleType(), True),
        ])
        data = [(float(i), float(-i)) for i in range(1, 11)]
        return spark.createDataFrame(data, schema)

    @pytest.fixture
    def uncorrelated_df(self, spark):
        """Columnas sin correlación → |r| < 0.5 → no deben aparecer."""
        from pyspark.sql.types import DoubleType, StructField, StructType
        schema = StructType([
            StructField("x", DoubleType(), True),
            StructField("y", DoubleType(), True),
        ])
        data = [
            (1.0, 5.0), (2.0, 1.0), (3.0, 8.0), (4.0, 2.0), (5.0, 9.0),
            (6.0, 3.0), (7.0, 6.0), (8.0, 4.0), (9.0, 7.0), (10.0, 0.0),
        ]
        return spark.createDataFrame(data, schema)

    def test_perfect_positive_correlation(self, spark, db_config, correlated_df):
        from app.profiling import ProductionDataProfiler
        pairs = ProductionDataProfiler(spark, db_config)._compute_correlations(correlated_df)
        assert len(pairs) == 1
        assert pairs[0]["column_a"] == "a" and pairs[0]["column_b"] == "b"
        assert abs(pairs[0]["pearson_r"] - 1.0) < 0.001
        assert abs(pairs[0]["abs_r"]     - 1.0) < 0.001

    def test_perfect_negative_correlation(self, spark, db_config, anticorrelated_df):
        from app.profiling import ProductionDataProfiler
        pairs = ProductionDataProfiler(spark, db_config)._compute_correlations(anticorrelated_df)
        assert len(pairs) == 1
        assert pairs[0]["pearson_r"] < -0.99
        assert pairs[0]["abs_r"]     >  0.99

    def test_low_correlation_excluded(self, spark, db_config, uncorrelated_df):
        """Ningún par con |r| < 0.5 debe aparecer en el resultado."""
        from app.profiling import ProductionDataProfiler
        pairs = ProductionDataProfiler(spark, db_config)._compute_correlations(uncorrelated_df)
        for p in pairs:
            assert p["abs_r"] >= 0.5, f"Par {p['column_a']}↔{p['column_b']} tiene |r|={p['abs_r']:.3f} < 0.5"

    def test_no_numeric_columns_returns_empty(self, spark, db_config):
        from pyspark.sql.types import StringType, StructField, StructType
        from app.profiling import ProductionDataProfiler
        schema = StructType([StructField("nombre", StringType(), True)])
        df = spark.createDataFrame([("alice",), ("bob",)], schema)
        assert ProductionDataProfiler(spark, db_config)._compute_correlations(df) == []

    def test_single_numeric_column_returns_empty(self, spark, db_config):
        from pyspark.sql.types import DoubleType, StructField, StructType
        from app.profiling import ProductionDataProfiler
        schema = StructType([StructField("val", DoubleType(), True)])
        df = spark.createDataFrame([(float(i),) for i in range(5)], schema)
        assert ProductionDataProfiler(spark, db_config)._compute_correlations(df) == []

    def test_sorted_by_abs_r_descending(self, spark, db_config):
        """Pares ordenados de mayor a menor abs_r."""
        from pyspark.sql.types import DoubleType, StructField, StructType
        from app.profiling import ProductionDataProfiler
        schema = StructType([
            StructField("a", DoubleType(), True),
            StructField("b", DoubleType(), True),
            StructField("c", DoubleType(), True),
        ])
        # a↔b: correlación perfecta; a↔c y b↔c: moderada
        data = [(float(i), float(2 * i), float(i) + (i % 3)) for i in range(1, 11)]
        df = spark.createDataFrame(data, schema)
        pairs = ProductionDataProfiler(spark, db_config)._compute_correlations(df)
        abs_rs = [p["abs_r"] for p in pairs]
        assert abs_rs == sorted(abs_rs, reverse=True)

    def test_run_profiling_includes_correlation_pairs(
        self, spark, db_config, correlated_df, tmp_path, monkeypatch
    ):
        """run_profiling() devuelve correlation_pairs en el dict de resultados."""
        monkeypatch.chdir(tmp_path)
        from app.profiling import ProductionDataProfiler
        profiler = ProductionDataProfiler(spark, db_config)
        results = profiler.run_profiling(correlated_df, "test.corr")
        assert "correlation_pairs" in results
        assert isinstance(results["correlation_pairs"], list)
        assert len(results["correlation_pairs"]) >= 1

    def test_save_profiling_calls_save_profiling_correlation_results(
        self, spark, db_config, correlated_df, tmp_path, monkeypatch
    ):
        """save_profiling_results delega a _save_profiling_correlation_results con los pares."""
        monkeypatch.chdir(tmp_path)
        from app.profiling import ProductionDataProfiler
        profiler = ProductionDataProfiler(spark, db_config)
        results = profiler.run_profiling(correlated_df, "test.corr")

        with patch.object(profiler, "_save_p_control"), \
             patch.object(profiler, "_save_profiling_results"), \
             patch.object(profiler, "_save_profiling_correlation_results") as mock_corr:
            profiler.save_profiling_results(results)
            mock_corr.assert_called_once_with(
                results["run_id"],
                results["correlation_pairs"],
            )

    def test_no_correlations_empty_list_on_string_only_table(
        self, spark, db_config, tmp_path, monkeypatch
    ):
        """Tabla solo con strings → correlation_pairs = []."""
        from pyspark.sql.types import StringType, StructField, StructType
        monkeypatch.chdir(tmp_path)
        from app.profiling import ProductionDataProfiler
        schema = StructType([StructField("nombre", StringType(), True)])
        df = spark.createDataFrame([("x",), ("y",)], schema)
        profiler = ProductionDataProfiler(spark, db_config)
        results = profiler.run_profiling(df, "test.strings")
        assert results["correlation_pairs"] == []


# ─────────────────────────────────────────────────────────────────────────────
# NIVEL 3 — E2E: schema de BD y persistencia contra sandbox
# ─────────────────────────────────────────────────────────────────────────────

pytestmark_e2e = pytest.mark.e2e


@pytest.fixture(scope="module")
def db_conn_backlog():
    if not _db_reachable():
        pytest.skip("Sandbox DB not reachable")
    conn = _new_conn()
    yield conn
    try:
        conn.close()
    except Exception:
        pass


@pytest.fixture(scope="module")
def e2e_run_id(db_conn_backlog):
    """Inserta una fila en p_control y la elimina (cascade) al finalizar."""
    rid = f"e2e-backlog-{uuid.uuid4().hex[:8]}"
    db_conn_backlog.run(
        f"""
        INSERT INTO {TARGET_SCHEMA}.p_control
            (run_id, profiling_date, table_name, column_count, row_count, data_count)
        VALUES (:run_id, :ts, :tname, :cc, :rc, :dc)
        """,
        run_id=rid,
        ts=datetime.now(timezone.utc),
        tname="test.backlog_e2e",
        cc=3,
        rc=100,
        dc=300,
    )
    yield rid
    cleanup = _new_conn()
    cleanup.run(
        f"DELETE FROM {TARGET_SCHEMA}.p_control WHERE run_id = :run_id",
        run_id=rid,
    )
    cleanup.close()


@pytest.mark.e2e
class TestCorrelationResultsSchemaE2E:
    """Verifica que profiling_correlation_results existe con las columnas correctas."""

    def test_table_exists(self):
        rows = _query(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = :schema AND table_name = 'profiling_correlation_results'
            """,
            schema=TARGET_SCHEMA,
        )
        assert rows, "La tabla profiling_correlation_results no existe — ejecutar migración v1.3"

    def test_required_columns_present(self):
        rows = _query(
            """
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = :schema AND table_name = 'profiling_correlation_results'
            """,
            schema=TARGET_SCHEMA,
        )
        cols = {r["column_name"] for r in rows}
        assert {"run_id", "column_a", "column_b", "pearson_r", "abs_r"} <= cols

    def test_insert_and_read_correlation_pair(self, e2e_run_id):
        """Inserta un par de correlación y lo recupera correctamente."""
        _exec(
            f"""
            INSERT INTO {TARGET_SCHEMA}.profiling_correlation_results
                (run_id, column_a, column_b, pearson_r, abs_r)
            VALUES (:run_id, :ca, :cb, :r, :ar)
            """,
            run_id=e2e_run_id,
            ca="monto_bruto",
            cb="monto_final",
            r=0.9995,
            ar=0.9995,
        )
        rows = _query(
            f"""
            SELECT column_a, column_b, pearson_r, abs_r
            FROM {TARGET_SCHEMA}.profiling_correlation_results
            WHERE run_id = :run_id
            """,
            run_id=e2e_run_id,
        )
        assert len(rows) == 1
        row = rows[0]
        assert row["column_a"] == "monto_bruto"
        assert row["column_b"] == "monto_final"
        assert abs(row["pearson_r"] - 0.9995) < 1e-4
        assert abs(row["abs_r"]     - 0.9995) < 1e-4

    def test_cascade_delete_removes_correlation_rows(self):
        """La fila se elimina cuando se elimina el p_control padre (CASCADE)."""
        rid = f"e2e-cascade-{uuid.uuid4().hex[:8]}"
        conn = _new_conn()
        conn.run(
            f"""
            INSERT INTO {TARGET_SCHEMA}.p_control
                (run_id, profiling_date, table_name, column_count, row_count, data_count)
            VALUES (:run_id, :ts, :tname, :cc, :rc, :dc)
            """,
            run_id=rid,
            ts=datetime.now(timezone.utc),
            tname="test.cascade",
            cc=1, rc=10, dc=10,
        )
        conn.run(
            f"""
            INSERT INTO {TARGET_SCHEMA}.profiling_correlation_results
                (run_id, column_a, column_b, pearson_r, abs_r)
            VALUES (:run_id, :ca, :cb, :r, :ar)
            """,
            run_id=rid, ca="x", cb="y", r=0.8, ar=0.8,
        )
        conn.run(
            f"DELETE FROM {TARGET_SCHEMA}.p_control WHERE run_id = :run_id",
            run_id=rid,
        )
        conn.close()
        rows = _query(
            f"SELECT 1 FROM {TARGET_SCHEMA}.profiling_correlation_results WHERE run_id = :run_id",
            run_id=rid,
        )
        assert rows == [], "Las filas de profiling_correlation_results deben eliminarse en cascada"


@pytest.mark.e2e
class TestEntropyScoreSchemaE2E:
    """Verifica que entropy_score existe en profiling_results."""

    def test_entropy_score_column_exists(self):
        rows = _query(
            """
            SELECT column_name, data_type FROM information_schema.columns
            WHERE table_schema = :schema
              AND table_name   = 'profiling_results'
              AND column_name  = 'entropy_score'
            """,
            schema=TARGET_SCHEMA,
        )
        assert rows, "La columna entropy_score no existe en profiling_results — ejecutar migración v1.2"
        assert rows[0]["data_type"] in ("double precision", "numeric", "float8")

    def test_entropy_score_insert_and_read(self, e2e_run_id):
        """Inserta una fila con entropy_score y la recupera."""
        _exec(
            f"""
            INSERT INTO {TARGET_SCHEMA}.profiling_results
                (run_id, column_name, data_type, null_count, distinct_count, entropy_score)
            VALUES (:run_id, :col, :dtype, :nc, :dc, :ent)
            """,
            run_id=e2e_run_id,
            col="categoria",
            dtype="string",
            nc=0,
            dc=4,
            ent=0.87654,
        )
        rows = _query(
            f"""
            SELECT entropy_score FROM {TARGET_SCHEMA}.profiling_results
            WHERE run_id = :run_id AND column_name = :col
            """,
            run_id=e2e_run_id,
            col="categoria",
        )
        assert len(rows) == 1
        assert abs(rows[0]["entropy_score"] - 0.87654) < 1e-4

    def test_entropy_score_accepts_null(self, e2e_run_id):
        """entropy_score puede ser NULL (columnas con distinct_count > 10.000)."""
        _exec(
            f"""
            INSERT INTO {TARGET_SCHEMA}.profiling_results
                (run_id, column_name, data_type, null_count, distinct_count, entropy_score)
            VALUES (:run_id, :col, :dtype, :nc, :dc, NULL)
            """,
            run_id=e2e_run_id,
            col="uid",
            dtype="bigint",
            nc=0,
            dc=50000,
        )
        rows = _query(
            f"""
            SELECT entropy_score FROM {TARGET_SCHEMA}.profiling_results
            WHERE run_id = :run_id AND column_name = :col
            """,
            run_id=e2e_run_id,
            col="uid",
        )
        assert rows[0]["entropy_score"] is None
