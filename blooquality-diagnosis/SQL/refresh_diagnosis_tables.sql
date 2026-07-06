-- ============================================================
-- FUNCIÓN: do_refresh_diagnosis_all (reemplazo mejorado)
-- Refresca manualmente las 3 tablas de diagnóstico:
--   - diagnosis_failures_count
--   - diagnosis_general_metrics
--   - diagnosis_non_compliant_samples
--
-- USO:
--   SELECT * FROM bq_dashboards.do_refresh_diagnosis_all('caq');
--   SELECT * FROM bq_dashboards.do_refresh_diagnosis_all('');  -- todas
-- ============================================================

-- Necesario borrar primero porque cambia el tipo de retorno (void → TABLE)
DROP FUNCTION IF EXISTS bq_dashboards.do_refresh_diagnosis_all(TEXT);

CREATE FUNCTION bq_dashboards.do_refresh_diagnosis_all(
    p_source_prefix TEXT DEFAULT ''
)
RETURNS TABLE (
    tabla            TEXT,
    filas_borradas   BIGINT,
    filas_insertadas BIGINT,
    duracion_ms      NUMERIC,
    estado           TEXT
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_start    TIMESTAMPTZ;
    v_deleted  BIGINT;
    v_inserted BIGINT;
    v_prefix   TEXT;
BEGIN
    v_prefix := CASE
        WHEN p_source_prefix = '' THEN '%'
        ELSE p_source_prefix || '%'
    END;

    -- --------------------------------------------------------
    -- 1. diagnosis_failures_count
    -- Columnas reales de la tabla:
    --   "Nombre fuente", "Nombre tabla", subsidiary_id, "Filial",
    --   run_id, table_name, column_name, "Nombre de la columna",
    --   row_count, "Nombre regla", rule_dimension, timestamp,
    --   findings_count, findings_rate_percent
    -- --------------------------------------------------------
    v_start := clock_timestamp();

    DELETE FROM bq_dashboards.diagnosis_failures_count dfc
    WHERE dfc.run_id IN (
        SELECT d.run_id
        FROM bq_results.diagnosis d
        JOIN bq_internal.source s ON s.source_table = d.source
        WHERE s.name LIKE v_prefix
    );
    GET DIAGNOSTICS v_deleted = ROW_COUNT;

    INSERT INTO bq_dashboards.diagnosis_failures_count (
        "Nombre fuente",
        "Nombre tabla",
        subsidiary_id,
        "Filial",
        run_id,
        table_name,
        column_name,
        "Nombre de la columna",
        row_count,
        "Nombre regla",
        rule_dimension,
        "timestamp",
        findings_count,
        findings_rate_percent
    )
    SELECT
        s.name                                              AS "Nombre fuente",
        s.source_table                                      AS "Nombre tabla",
        s.subsidiary_id,
        su.name                                             AS "Filial",
        d.run_id,
        d.source                                            AS table_name,
        d.column_name                                       AS column_name,
        d.column_name                                       AS "Nombre de la columna",
        d.row_count,
        r.name                                              AS "Nombre regla",
        r.dimension                                         AS rule_dimension,
        dc.timestamp,
        (COALESCE(d.failed_count,  0)
         + COALESCE(d.invalid_count, 0)
         + COALESCE(d.warning_count, 0))                    AS findings_count,
        CASE
            WHEN COALESCE(d.row_count, 0) = 0 THEN 0.0
            ELSE ROUND(
                (COALESCE(d.failed_count,  0)
                 + COALESCE(d.invalid_count, 0)
                 + COALESCE(d.warning_count, 0))::NUMERIC / d.row_count,
                4
            )
        END                                                 AS findings_rate_percent
    FROM bq_results.diagnosis AS d
    LEFT JOIN bq_internal.rule     AS r  ON r.id           = d.rule_id
    LEFT JOIN bq_results.d_control AS dc ON dc.run_id      = d.run_id
    JOIN  bq_internal.source       AS s  ON s.source_table = d.source
    JOIN  bq_internal.subsidiary   AS su ON su.id          = s.subsidiary_id
    WHERE r.type = 'DIAGNOSIS'
      AND s.name LIKE v_prefix
    ORDER BY findings_count DESC;
    GET DIAGNOSTICS v_inserted = ROW_COUNT;

    RETURN QUERY SELECT
        'diagnosis_failures_count'::TEXT,
        v_deleted,
        v_inserted,
        ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - v_start)) * 1000, 2),
        'OK'::TEXT;

    -- --------------------------------------------------------
    -- 2. diagnosis_general_metrics
    -- Columnas reales de la tabla:
    --   "Nombre fuente", "Nombre tabla", subsidiary_id, "Filial",
    --   id_rules_configured, timestamp, scan_results, has_failures,
    --   total_checks, total_failed, rule_id, "Nombre de la columna",
    --   source, passed_count, failed_count, row_count, "Nombre regla",
    --   rule_type, dimension, total_non_conformant, failed_rate,
    --   non_conformant_rate, severity_level
    -- --------------------------------------------------------
    v_start := clock_timestamp();

    DELETE FROM bq_dashboards.diagnosis_general_metrics dgm
    WHERE dgm."Nombre tabla" IN (
        SELECT s.source_table
        FROM bq_internal.source s
        WHERE s.name LIKE v_prefix
    );
    GET DIAGNOSTICS v_deleted = ROW_COUNT;

    INSERT INTO bq_dashboards.diagnosis_general_metrics (
        "Nombre fuente",
        "Nombre tabla",
        subsidiary_id,
        "Filial",
        "timestamp",
        scan_results,
        has_failures,
        total_checks,
        total_failed,
        rule_id,
        "Nombre de la columna",
        source,
        passed_count,
        failed_count,
        row_count,
        "Nombre regla",
        rule_type,
        dimension,
        total_non_conformant,
        failed_rate,
        non_conformant_rate,
        severity_level
    )
    SELECT
        s.name                              AS "Nombre fuente",
        s.source_table                      AS "Nombre tabla",
        s.subsidiary_id,
        su.name                             AS "Filial",
        dc.timestamp,
        dc.scan_results,
        dc.has_failures,
        dc.total_checks,
        dc.total_failed,
        d.rule_id,
        d.column_name                       AS "Nombre de la columna",
        d.source,
        d.passed_count,
        d.failed_count,
        d.row_count,
        r.name                              AS "Nombre regla",
        r.type                              AS rule_type,
        r.dimension,
        (COALESCE(d.failed_count,  0)
         + COALESCE(d.invalid_count, 0)
         + COALESCE(d.warning_count, 0))    AS total_non_conformant,
        CASE
            WHEN COALESCE(d.row_count, 0) = 0 THEN 0.0
            ELSE COALESCE(d.failed_count, 0)::NUMERIC / d.row_count
        END                                 AS failed_rate,
        CASE
            WHEN COALESCE(d.row_count, 0) = 0 THEN 0.0
            ELSE (COALESCE(d.failed_count,  0)
                + COALESCE(d.invalid_count, 0)
                + COALESCE(d.warning_count, 0))::NUMERIC / d.row_count
        END                                 AS non_conformant_rate,
        CASE
            WHEN COALESCE(d.row_count, 0) = 0 THEN 'Ninguno'
            WHEN (COALESCE(d.failed_count, 0)::NUMERIC * 100.0 / d.row_count) >= 50
                THEN 'Alto'
            WHEN (COALESCE(d.failed_count, 0)::NUMERIC * 100.0 / d.row_count)
                 BETWEEN 10 AND 49.99
                THEN 'Medio'
            WHEN (COALESCE(d.failed_count, 0)::NUMERIC * 100.0 / d.row_count) > 0
             AND (COALESCE(d.failed_count, 0)::NUMERIC * 100.0 / d.row_count) < 10
                THEN 'Bajo'
            ELSE 'Ninguno'
        END                                 AS severity_level
    FROM bq_results.d_control AS dc
    LEFT JOIN bq_results.diagnosis AS d   ON dc.run_id      = d.run_id
    LEFT JOIN bq_internal.rule     AS r   ON d.rule_id      = r.id
    JOIN  bq_internal.source       AS s   ON s.source_table = d.source
    JOIN  bq_internal.subsidiary   AS su  ON su.id          = s.subsidiary_id
    WHERE s.name LIKE v_prefix;
    GET DIAGNOSTICS v_inserted = ROW_COUNT;

    RETURN QUERY SELECT
        'diagnosis_general_metrics'::TEXT,
        v_deleted,
        v_inserted,
        ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - v_start)) * 1000, 2),
        'OK'::TEXT;

    -- --------------------------------------------------------
    -- 3. diagnosis_non_compliant_samples
    -- Columnas reales de la tabla:
    --   source_name, created_at, record_identifier, rule_id,
    --   duplicates_count, non_compliant_value, column_name, run_id,
    --   "Nombre regla", "Nombre fuente", "Nombre tabla",
    --   subsidiary_id, "Filial"
    -- --------------------------------------------------------
    v_start := clock_timestamp();

    DELETE FROM bq_dashboards.diagnosis_non_compliant_samples dncs
    WHERE dncs.run_id IN (
        SELECT ncs.run_id
        FROM bq_results.non_compliant_samples ncs
        JOIN bq_internal.source s ON s.source_table = ncs.source_name
        WHERE s.name LIKE v_prefix
    );
    GET DIAGNOSTICS v_deleted = ROW_COUNT;

    INSERT INTO bq_dashboards.diagnosis_non_compliant_samples (
        run_id,
        source_name,
        column_name,
        rule_id,
        record_identifier,
        non_compliant_value,
        duplicates_count,
        created_at,
        "Nombre regla",
        subsidiary_id,
        "Filial",
        "Nombre fuente",
        "Nombre tabla"
    )
    SELECT
        ncs.run_id,
        ncs.source_name,
        ncs.column_name,
        ncs.rule_id,
        ncs.record_identifier,
        ncs.non_compliant_value,
        ncs.duplicates_count,
        ncs.created_at,
        r.name                  AS "Nombre regla",
        s.subsidiary_id,
        su.name                 AS "Filial",
        s.name                  AS "Nombre fuente",
        s.source_table          AS "Nombre tabla"
    FROM bq_results.non_compliant_samples AS ncs
    LEFT JOIN bq_internal.rule       AS r  ON r.id           = ncs.rule_id::BIGINT
    JOIN  bq_internal.source         AS s  ON s.source_table = ncs.source_name
    JOIN  bq_internal.subsidiary     AS su ON su.id          = s.subsidiary_id
    WHERE s.name LIKE v_prefix;
    GET DIAGNOSTICS v_inserted = ROW_COUNT;

    RETURN QUERY SELECT
        'diagnosis_non_compliant_samples'::TEXT,
        v_deleted,
        v_inserted,
        ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - v_start)) * 1000, 2),
        'OK'::TEXT;

END;
$$;

ALTER FUNCTION bq_dashboards.do_refresh_diagnosis_all(TEXT) OWNER TO postgres;
GRANT EXECUTE ON FUNCTION bq_dashboards.do_refresh_diagnosis_all(TEXT) TO "bloospark@blooprod.iam";

-- ============================================================
-- EJEMPLOS DE USO
-- ============================================================
-- Refrescar fuentes con prefijo 'caq':
--   SELECT * FROM bq_dashboards.do_refresh_diagnosis_all('caq');
--
-- Refrescar fuentes con prefijo 'lam':
--   SELECT * FROM bq_dashboards.do_refresh_diagnosis_all('lam');
--
-- Refrescar TODAS las fuentes:
--   SELECT * FROM bq_dashboards.do_refresh_diagnosis_all('');
--   SELECT * FROM bq_dashboards.do_refresh_diagnosis_all();