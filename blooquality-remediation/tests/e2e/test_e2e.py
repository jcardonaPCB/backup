"""
End-to-end tests for the full remediation pipeline.

Source data (tenant_data.clientes_e2e):
    u1  juan@valid.com   → valid,        NOT in df_filtered
    u2  mariasinArroba   → no '@',       DIAGNOSTIC matches; COALESCE returns same → old == new
    u3  NULL             → NULL email,   DIAGNOSTIC matches; COALESCE → 'SIN DATO'  → actually changed
    u4  ana@valid.org    → valid,        NOT in df_filtered

Expected outcomes (after old==new fix in remediation.py):
    total_records               = 4
    records_needing_remediation = 2  (u2, u3)
    total_transformed           = 1  (u3 only – actual change)
    total_failed                = 1  (u2 – no actual change)
    success_rate (result dict)  = 25.0  (1/4 records)
"""

import pytest


pytestmark = pytest.mark.e2e


# ── Remediation result assertions ─────────────────────────────────────────────

def test_total_records(remediation_result):
    result, _ = remediation_result
    assert result["total_records"] == 4


def test_records_needing_remediation(remediation_result):
    result, _ = remediation_result
    assert result["records_needing_remediation"] == 2


def test_total_transformed_excludes_old_eq_new(remediation_result):
    """Only u3 (NULL→'SIN DATO') counts. u2 (no-op COALESCE) must NOT count."""
    result, _ = remediation_result
    assert result["total_transformed"] == 1


def test_total_failed_counts_no_op_remediations(remediation_result):
    """u2 went through a remediation rule but old==new → counted as failed."""
    result, _ = remediation_result
    assert result["total_failed"] == 1


def test_success_rate(remediation_result):
    result, _ = remediation_result
    assert result["success_rate"] == pytest.approx(25.0, abs=0.1)


def test_status_success(remediation_result):
    result, _ = remediation_result
    assert result["status"] == "success"


# ── r_control in database ─────────────────────────────────────────────────────

def test_r_control_row_written(remediation_result, db_engine):
    from sqlalchemy import text
    _, run_id = remediation_result
    with db_engine.connect() as conn:
        row = conn.execute(
            text("SELECT * FROM bq_results.r_control WHERE run_id = :rid"),
            {"rid": run_id},
        ).fetchone()
    assert row is not None
    assert row.total_records == 4
    assert row.records_needing_remediation == 2
    assert row.total_transformed == 1
    assert row.total_failed == 1


# ── remediation audit table ───────────────────────────────────────────────────

def test_remediation_audit_rows(remediation_result, db_engine):
    """Both u2 and u3 should have audit rows (one per field-rule combo)."""
    from sqlalchemy import text
    _, run_id = remediation_result
    with db_engine.connect() as conn:
        rows = conn.execute(
            text("SELECT original_pk, old_value, new_value FROM bq_results.remediation WHERE run_id = :rid ORDER BY original_pk"),
            {"rid": run_id},
        ).fetchall()

    pks = {r.original_pk for r in rows}
    assert "u2" in pks
    assert "u3" in pks
    assert "u1" not in pks
    assert "u4" not in pks


def test_pedro_remediation_correct_value(remediation_result, db_engine):
    from sqlalchemy import text
    _, run_id = remediation_result
    with db_engine.connect() as conn:
        row = conn.execute(
            text("""
                SELECT old_value, new_value FROM bq_results.remediation
                WHERE run_id = :rid AND original_pk = 'u3'
            """),
            {"rid": run_id},
        ).fetchone()
    assert row is not None
    assert row.old_value is None
    assert row.new_value == "SIN DATO"


def test_maria_old_equals_new(remediation_result, db_engine):
    """Confirms u2 is in the audit table with old==new (no-op COALESCE)."""
    from sqlalchemy import text
    _, run_id = remediation_result
    with db_engine.connect() as conn:
        row = conn.execute(
            text("""
                SELECT old_value, new_value FROM bq_results.remediation
                WHERE run_id = :rid AND original_pk = 'u2'
            """),
            {"rid": run_id},
        ).fetchone()
    assert row is not None
    assert row.old_value == row.new_value


# ── versioned table ───────────────────────────────────────────────────────────

def test_versioned_table_created(remediation_result):
    result, _ = remediation_result
    assert result["versioned_table"] is not None
    assert "clientes_e2e_fixed_v" in result["versioned_table"]


def test_versioned_table_has_all_records(remediation_result, db_engine):
    from sqlalchemy import text
    result, _ = remediation_result
    vt = result["versioned_table"]
    with db_engine.connect() as conn:
        count = conn.execute(text(f"SELECT COUNT(*) FROM {vt}")).scalar()
    assert count == 4


def test_versioned_table_pedro_remediated(remediation_result, db_engine):
    from sqlalchemy import text
    result, _ = remediation_result
    vt = result["versioned_table"]
    with db_engine.connect() as conn:
        row = conn.execute(
            text(f"SELECT email FROM {vt} WHERE id = 'u3'")
        ).fetchone()
    assert row is not None
    assert row.email == "SIN DATO"


def test_versioned_table_maria_unchanged(remediation_result, db_engine):
    from sqlalchemy import text
    result, _ = remediation_result
    vt = result["versioned_table"]
    with db_engine.connect() as conn:
        row = conn.execute(
            text(f"SELECT email FROM {vt} WHERE id = 'u2'")
        ).fetchone()
    assert row is not None
    assert row.email == "mariasinArroba"


# ── r_metrics_detail ──────────────────────────────────────────────────────────

def test_metrics_detail_written(remediation_result, db_engine):
    from sqlalchemy import text
    _, run_id = remediation_result
    with db_engine.connect() as conn:
        count = conn.execute(
            text("SELECT COUNT(*) FROM bq_results.r_metrics_detail WHERE run_id = :rid"),
            {"rid": run_id},
        ).scalar()
    assert count > 0
