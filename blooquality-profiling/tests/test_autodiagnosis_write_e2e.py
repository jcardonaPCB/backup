"""
E2E tests for analyze.py write path against the sandbox DB.

Verifies that save_result() and save_details() correctly persist all fields
introduced in the autodiagnosis schema (source_name, rule_name, rule_description,
column_count, row_count, data_count) plus the core autodiagnosis_details columns.

Requires a live connection to the sandbox PostgreSQL DB.
Run with:  pytest tests/test_autodiagnosis_write_e2e.py -v -m e2e
Skip in CI:  pytest ... -m "not e2e"
"""

import uuid
from datetime import datetime, timezone

import pg8000.native as pg8000
import pytest

TARGET_SCHEMA = "bq_results"

_DB_KWARGS = dict(
    host="35.231.68.220",
    port=5432,
    database="sandbox",
    user="bc-back",
    password="hB3omSjrCd3yBTRJLl0Et7Zewqx3hgWViVOTJnnC54I=",
)


def _new_conn() -> pg8000.Connection:
    return pg8000.Connection(**_DB_KWARGS)


def _db_reachable() -> bool:
    try:
        c = _new_conn()
        c.close()
        return True
    except Exception:
        return False


def _query(sql: str, params: tuple = ()) -> list[dict]:
    """Run a SELECT on a fresh connection and return list of dicts."""
    conn = _new_conn()
    rows = conn.run(sql, *params) if params else conn.run(sql)
    cols = [c["name"] for c in conn.columns]
    conn.close()
    return [dict(zip(cols, r)) for r in rows]


pytestmark = pytest.mark.e2e

# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def db_conn():
    """pg8000 connection used by save_result / save_details (production path)."""
    if not _db_reachable():
        pytest.skip("Sandbox DB not reachable")
    conn = _new_conn()
    yield conn
    # pg8000.native is autocommit — no explicit close needed, but clean up
    try:
        conn.close()
    except Exception:
        pass


@pytest.fixture(scope="module")
def run_id(db_conn):
    """
    Inserts a p_control row for the test run and removes it (cascade) on teardown.
    Returns the run_id string.
    """
    rid = f"e2e-test-{uuid.uuid4().hex[:8]}"
    db_conn.run(
        f"""
        INSERT INTO {TARGET_SCHEMA}.p_control
            (run_id, profiling_date, table_name, column_count, row_count, data_count)
        VALUES (:run_id, :ts, :tname, :cc, :rc, :dc)
        """,
        run_id=rid,
        ts=datetime.now(timezone.utc),
        tname="tenant_data.prueba1_e2e",
        cc=5,
        rc=100,
        dc=500,
    )
    yield rid
    # Cascade deletes autodiagnosis_results + autodiagnosis_details
    cleanup = _new_conn()
    cleanup.run(
        f"DELETE FROM {TARGET_SCHEMA}.p_control WHERE run_id = :run_id",
        run_id=rid,
    )
    cleanup.close()


@pytest.fixture(scope="module")
def fake_analysis():
    """Simulates the dict returned by run_inference() for a realistic LLM output."""
    return {
        "rule_suggestions": [
            {
                "column": "name",
                "rule_name": "Validacion_Nombre_No_Vacio",
                "dimension": "VALIDITY",
                "check_expression": "- missing_count(name) = 0",
                "rationale": "El campo nombre no debe estar vacío.",
                "severity": "HIGH",
            },
            {
                "column": "founded",
                "rule_name": "Rango_Anio_Fundacion",
                "dimension": "REASONABILITY",
                "check_expression": "founded >= 1900",
                "rationale": "Año de fundación debe ser razonable.",
                "severity": "MEDIUM",
            },
        ],
        "findings": [
            {
                "column": "name",
                "severity": "HIGH",
                "finding": "Alta tasa de nulos en nombre.",
                "recommendation": "Limpiar registros sin nombre.",
            },
            {
                "column": "founded",
                "severity": "MEDIUM",
                "finding": "3 valores fuera de rango.",
                "recommendation": "Revisar año de fundación.",
            },
        ],
        "suggested_sodacl": (
            "checks for tenant_data.prueba1_e2e:\n"
            "  - missing_count(name) = 0\n"
            "  - founded >= 1900"
        ),
        "overall_summary": "Dataset con calidad aceptable. Se detectaron 2 problemas menores.",
        "rule_name": "Validacion_Nombre_No_Vacio",
        "rule_description": (
            "El campo name no debe contener valores nulos. "
            "Dimensión VALIDITY sobre columna name."
        ),
        "nombre_regla": "Validacion_Nombre_No_Vacio",
        "descripcion_regla": "Campo nombre no puede ser nulo.",
        "model_used": "test-e2e-mock",
        "prompt_tokens": 512,
        "completion_tokens": 128,
        "analysis_duration": 1.23,
    }


@pytest.fixture(scope="module")
def fake_profiling_rows():
    return [
        {
            "column_name": "name",
            "data_type": "string",
            "null_count": 5,
            "null_rate": 0.05,
            "distinct_count": 95,
            "dama_validity": 0.95,
            "q1": None, "q3": None, "outlier_count": None,
            "min_value": None, "max_value": None,
        },
        {
            "column_name": "founded",
            "data_type": "int",
            "null_count": 0,
            "null_rate": 0.0,
            "distinct_count": 80,
            "dama_validity": 1.0,
            "q1": 1950.0, "q3": 2010.0, "outlier_count": 3,
            "min_value": "1800", "max_value": "2024",
        },
    ]


@pytest.fixture(scope="module")
def written_rows(db_conn, run_id, fake_analysis, fake_profiling_rows):
    """
    Calls save_result() and save_details() once for the whole module,
    then queries the DB and returns (result_row, detail_rows) for assertions.
    """
    from analyze import save_result, save_findings, save_details

    save_result(
        db_conn, run_id, source_id=999,
        analysis=fake_analysis,
        column_count=5, row_count=100, data_count=500,
    )
    save_findings(
        db_conn, run_id, source_id=999,
        analysis=fake_analysis,
        table_name="tenant_data.prueba1_e2e",
    )
    save_details(
        db_conn, run_id, source_id=999,
        table_name="tenant_data.prueba1_e2e",
        analysis=fake_analysis,
        profiling_rows=fake_profiling_rows,
        row_count=100,
    )

    verify = _new_conn()

    raw_result = verify.run(
        f"""
        SELECT source_name, rule_name, rule_description,
               column_count, row_count, data_count,
               model_used, prompt_tokens, completion_tokens, analysis_duration,
               suggested_sodacl, overall_summary
        FROM {TARGET_SCHEMA}.autodiagnosis_results
        WHERE run_id = :run_id
        """,
        run_id=run_id,
    )
    result_cols = [c["name"] for c in verify.columns]
    result_row = dict(zip(result_cols, raw_result[0]))

    raw_details = verify.run(
        f"""
        SELECT column_name, rule_name, source_name, dimension, severity,
               failed_count, failed_percent, outcome, ai_confidence,
               check_expression, rationale
        FROM {TARGET_SCHEMA}.autodiagnosis_details
        WHERE run_id = :run_id
        ORDER BY id
        """,
        run_id=run_id,
    )
    detail_cols = [c["name"] for c in verify.columns]
    detail_rows = [dict(zip(detail_cols, r)) for r in raw_details]

    verify.close()
    return result_row, detail_rows


# ─────────────────────────────────────────────────────────────────────────────
# autodiagnosis_results — nuevos campos
# ─────────────────────────────────────────────────────────────────────────────

class TestAutodiagnosisResultsNewFields:

    def test_source_name_is_written(self, written_rows):
        result, _ = written_rows
        assert result["source_name"] == "tenant_data.prueba1_e2e"

    def test_rule_name_is_written(self, written_rows):
        result, _ = written_rows
        assert result["rule_name"] == "Validacion_Nombre_No_Vacio"

    def test_rule_description_is_written(self, written_rows):
        result, _ = written_rows
        assert result["rule_description"] is not None
        assert "VALIDITY" in result["rule_description"]

    def test_column_count_is_written(self, written_rows):
        result, _ = written_rows
        assert result["column_count"] == 5

    def test_row_count_is_written(self, written_rows):
        result, _ = written_rows
        assert result["row_count"] == 100

    def test_data_count_is_written(self, written_rows):
        result, _ = written_rows
        assert result["data_count"] == 500

    def test_model_metadata_is_written(self, written_rows):
        result, _ = written_rows
        assert result["model_used"] == "test-e2e-mock"
        assert result["prompt_tokens"] == 512
        assert result["completion_tokens"] == 128
        assert result["analysis_duration"] == pytest.approx(1.23)

    def test_rule_suggestions_written_to_details(self, written_rows, run_id):
        # rule_suggestions are now rows in autodiagnosis_details, not JSONB in autodiagnosis_results
        _, detail_rows = written_rows
        assert len(detail_rows) == 2
        assert detail_rows[0]["column_name"] == "name"

    def test_findings_written_to_findings_table(self, written_rows, run_id):
        # findings are now rows in autodiagnosis_findings, not JSONB in autodiagnosis_results
        conn = _new_conn()
        raw = conn.run(
            f"SELECT column_name, severity FROM {TARGET_SCHEMA}.autodiagnosis_findings"
            f" WHERE run_id = :run_id ORDER BY id",
            run_id=run_id,
        )
        cols = [c["name"] for c in conn.columns]
        conn.close()
        rows = [dict(zip(cols, r)) for r in raw]
        assert len(rows) == 2
        assert rows[0]["column_name"] == "name"
        assert rows[0]["severity"] == "HIGH"

    def test_suggested_sodacl_is_written(self, written_rows):
        result, _ = written_rows
        assert "missing_count(name)" in result["suggested_sodacl"]

    def test_overall_summary_is_written(self, written_rows):
        result, _ = written_rows
        assert result["overall_summary"] != ""


# ─────────────────────────────────────────────────────────────────────────────
# autodiagnosis_details — source_name + campos base
# ─────────────────────────────────────────────────────────────────────────────

class TestAutodiagnosisDetailsNewFields:

    def test_two_detail_rows_inserted(self, written_rows):
        _, details = written_rows
        assert len(details) == 2

    def test_source_name_is_written_in_details(self, written_rows):
        _, details = written_rows
        for row in details:
            assert row["source_name"] == "tenant_data.prueba1_e2e"

    def test_rule_name_is_written_in_details(self, written_rows):
        _, details = written_rows
        names = {r["rule_name"] for r in details}
        assert "Validacion_Nombre_No_Vacio" in names

    def test_outcome_is_ai_detected(self, written_rows):
        _, details = written_rows
        for row in details:
            assert row["outcome"] == "AI_DETECTED"

    def test_severity_and_confidence_match(self, written_rows):
        _, details = written_rows
        by_col = {r["column_name"]: r for r in details}
        assert by_col["name"]["severity"] == "HIGH"
        assert by_col["name"]["ai_confidence"] == "high"
        assert by_col["founded"]["severity"] == "MEDIUM"
        assert by_col["founded"]["ai_confidence"] == "medium"

    def test_failed_count_is_non_negative(self, written_rows):
        _, details = written_rows
        for row in details:
            assert row["failed_count"] >= 0

    def test_failed_percent_in_valid_range(self, written_rows):
        _, details = written_rows
        for row in details:
            assert 0.0 <= row["failed_percent"] <= 100.0

    def test_check_expression_is_written(self, written_rows):
        _, details = written_rows
        by_col = {r["column_name"]: r for r in details}
        assert "missing_count" in by_col["name"]["check_expression"]
        assert "1900" in by_col["founded"]["check_expression"]

    def test_dimension_matches_suggestion(self, written_rows):
        _, details = written_rows
        by_col = {r["column_name"]: r for r in details}
        assert by_col["name"]["dimension"] == "VALIDITY"
        assert by_col["founded"]["dimension"] == "REASONABILITY"
