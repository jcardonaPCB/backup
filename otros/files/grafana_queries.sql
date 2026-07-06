-- =============================================================================
-- fase2/grafana/grafana_queries.sql
-- =============================================================================
-- Queries listas para usar en Grafana con datasource PostgreSQL.
-- Cada bloque = un panel. Copiar la query al editor de Grafana.
--
-- Datasource: PostgreSQL apuntando a la instancia Cloud SQL.
-- Variables de Grafana recomendadas:
--   $tenant_id  → SELECT id FROM tenants WHERE is_active = TRUE
--   $period     → selector de mes (YYYY-MM-01)
-- =============================================================================


-- ──────────────────────────────────────────────────────────────
-- PANEL 1: Saldo actual por tenant (tabla o stat)
-- Tipo sugerido: Table o Stat
-- ──────────────────────────────────────────────────────────────
SELECT
    tenant_name,
    tokens_allocated,
    tokens_consumed,
    tokens_remaining,
    pct_consumed       AS "% consumido",
    period_month
FROM current_tenant_balance
ORDER BY pct_consumed DESC;


-- ──────────────────────────────────────────────────────────────
-- PANEL 2: Consumo de tokens en el tiempo (serie temporal)
-- Tipo sugerido: Time series
-- Variable: $tenant_id (multi-value)
-- ──────────────────────────────────────────────────────────────
SELECT
    DATE_TRUNC('day', created_at)     AS time,
    tenant_id,
    SUM(tokens * -1)                  AS tokens_consumed
FROM token_transactions
WHERE type = 'debit_job'
  AND tenant_id = ANY(STRING_TO_ARRAY('$tenant_id', ','))
  AND created_at >= $__timeFrom()
  AND created_at <= $__timeTo()
GROUP BY 1, 2
ORDER BY 1;


-- ──────────────────────────────────────────────────────────────
-- PANEL 3: Top jobs por consumo de tokens (tabla)
-- Tipo sugerido: Table
-- Variable: $tenant_id, $period
-- ──────────────────────────────────────────────────────────────
SELECT
    created_at::DATE                  AS fecha,
    tenant_name,
    job_name,
    job_type,
    ROUND(duration_sec / 60.0, 1)    AS duracion_min,
    ROUND(cpu_total_s::NUMERIC, 1)    AS cpu_s,
    ROUND(mem_total_gb_s::NUMERIC, 2) AS mem_gb_s,
    ROUND(opex_usd::NUMERIC, 6)       AS opex_usd,
    ROUND(tokens_consumed::NUMERIC, 2) AS tokens
FROM job_cost_summary
WHERE tenant_id = ANY(STRING_TO_ARRAY('$tenant_id', ','))
  AND period_month = '$period'::DATE
ORDER BY tokens DESC
LIMIT 50;


-- ──────────────────────────────────────────────────────────────
-- PANEL 4: OPEX real vs tokens cobrados por mes (barras)
-- Tipo sugerido: Bar chart
-- ──────────────────────────────────────────────────────────────
SELECT
    period_month,
    tenant_id,
    ROUND(opex_usd::NUMERIC, 4)         AS opex_real_usd,
    ROUND(tokens_consumed::NUMERIC, 2)  AS tokens_consumidos,
    ROUND(opex_usd::NUMERIC, 4)
        / NULLIF(tokens_consumed, 0)    AS costo_por_token_usd
FROM tenant_monthly_balance
WHERE tenant_id = ANY(STRING_TO_ARRAY('$tenant_id', ','))
ORDER BY period_month;


-- ──────────────────────────────────────────────────────────────
-- PANEL 5: Distribución de consumo por tipo de job (pie/donut)
-- Tipo sugerido: Pie chart
-- Variable: $tenant_id, $period
-- ──────────────────────────────────────────────────────────────
SELECT
    job_type,
    COUNT(*)                            AS n_jobs,
    ROUND(SUM(tokens_consumed)::NUMERIC, 2) AS tokens_total,
    ROUND(SUM(opex_usd)::NUMERIC, 6)    AS opex_total_usd
FROM job_cost_summary
WHERE tenant_id = ANY(STRING_TO_ARRAY('$tenant_id', ','))
  AND period_month = '$period'::DATE
GROUP BY job_type
ORDER BY tokens_total DESC;


-- ──────────────────────────────────────────────────────────────
-- PANEL 6: Alerta — tenants con >80% de cuota consumida
-- Tipo sugerido: Table con color condicional
-- Umbral en Grafana: rojo si pct_consumed > 80
-- ──────────────────────────────────────────────────────────────
SELECT
    tenant_name,
    tokens_allocated,
    tokens_consumed,
    tokens_remaining,
    pct_consumed,
    CASE
        WHEN pct_consumed >= 100 THEN 'AGOTADO'
        WHEN pct_consumed >= 80  THEN 'CRITICO'
        WHEN pct_consumed >= 50  THEN 'MEDIO'
        ELSE 'OK'
    END AS estado
FROM current_tenant_balance
WHERE pct_consumed >= 50
ORDER BY pct_consumed DESC;


-- ──────────────────────────────────────────────────────────────
-- PANEL 7: Historial de transacciones de un tenant (tabla)
-- Tipo sugerido: Table
-- Variable: $tenant_id (single)
-- ──────────────────────────────────────────────────────────────
SELECT
    created_at,
    type,
    ROUND(tokens::NUMERIC, 4)          AS tokens,
    ROUND(usd_equivalent::NUMERIC, 6)  AS opex_usd,
    job_type,
    job_name,
    note
FROM token_transactions
WHERE tenant_id = '$tenant_id'
  AND created_at >= $__timeFrom()
  AND created_at <= $__timeTo()
ORDER BY created_at DESC
LIMIT 200;


-- ──────────────────────────────────────────────────────────────
-- PANEL 8: Jobs huérfanos (sin tenant_id) — auditoría interna
-- Datasource: GCS CSV via plugin Infinity o tabla en PG si se carga
-- Alternativa: query directa si se carga orphan_jobs.csv a una tabla
-- ──────────────────────────────────────────────────────────────
-- Si cargas el CSV de huérfanos a PostgreSQL:
-- CREATE TABLE orphan_jobs (
--     detected_at TIMESTAMPTZ, pod_name TEXT, selector TEXT,
--     phase TEXT, end_time TIMESTAMPTZ
-- );
-- COPY orphan_jobs FROM '/tmp/orphan_jobs.csv' CSV HEADER;
--
SELECT
    detected_at::DATE AS fecha,
    COUNT(*)          AS n_pods_huerfanos,
    STRING_AGG(pod_name, ', ' ORDER BY pod_name) AS pods
FROM orphan_jobs
WHERE detected_at >= $__timeFrom()
  AND detected_at <= $__timeTo()
GROUP BY 1
ORDER BY 1;
