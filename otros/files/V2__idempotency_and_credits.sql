-- =============================================================================
-- V2__idempotency_and_credits.sql
-- ─────────────────────────────────────────────────────────────────────────────
-- 1. Índice único en job_selector para garantizar idempotencia del ledger.
-- 2. Función para emitir créditos mensuales (llamada por Cloud Scheduler).
-- 3. Vista de saldo actual por tenant (sin filtrar por mes).
-- =============================================================================


-- ─────────────────────────────────────────────────────────────
-- 1. Idempotencia: un selector = una fila de tipo debit_job
-- ─────────────────────────────────────────────────────────────
CREATE UNIQUE INDEX idx_tt_unique_debit_job
    ON token_transactions (job_selector)
    WHERE type = 'debit_job' AND job_selector IS NOT NULL;

COMMENT ON INDEX idx_tt_unique_debit_job IS
    'Garantiza que el mismo job (por selector) no se cobra dos veces.';


-- ─────────────────────────────────────────────────────────────
-- 2. Función: emit_monthly_credits()
-- Emite créditos para todos los tenants con suscripción activa.
-- Idempotente: si el crédito del mes ya existe, no lo duplica.
-- Llamar el día 1 de cada mes via Cloud Scheduler.
-- ─────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION emit_monthly_credits(p_month DATE DEFAULT DATE_TRUNC('month', NOW())::DATE)
RETURNS TABLE(tenant_id TEXT, tokens_credited INTEGER, plan_id TEXT)
LANGUAGE plpgsql AS $$
DECLARE
    rec RECORD;
BEGIN
    FOR rec IN
        SELECT
            s.id            AS subscription_id,
            s.tenant_id,
            s.plan_id,
            p.tokens_per_month
        FROM subscriptions s
        JOIN plans p ON p.id = s.plan_id
        WHERE s.status = 'active'
          AND p.is_active = TRUE
    LOOP
        -- Insertar solo si no existe ya el crédito de este mes
        INSERT INTO token_transactions (
            tenant_id, type, tokens, period_month,
            subscription_id, token_value_usd, note
        )
        SELECT
            rec.tenant_id,
            'credit_monthly',
            rec.tokens_per_month,
            p_month,
            rec.subscription_id,
            0,  -- los créditos no tienen valor USD
            'Crédito mensual automático — plan ' || rec.plan_id
        WHERE NOT EXISTS (
            SELECT 1 FROM token_transactions
            WHERE tenant_id = rec.tenant_id
              AND type       = 'credit_monthly'
              AND period_month = p_month
        );

        tenant_id      := rec.tenant_id;
        tokens_credited := rec.tokens_per_month;
        plan_id        := rec.plan_id;
        RETURN NEXT;
    END LOOP;

    -- Refrescar saldos después de emitir créditos
    PERFORM refresh_balances();
END;
$$;

COMMENT ON FUNCTION emit_monthly_credits IS
    'Emite créditos mensuales para todos los tenants activos. Idempotente.';


-- ─────────────────────────────────────────────────────────────
-- 3. Vista: current_tenant_balance
-- Saldo TOTAL acumulado del mes en curso por tenant.
-- Grafana panel "saldo disponible hoy".
-- ─────────────────────────────────────────────────────────────
CREATE VIEW current_tenant_balance AS
WITH current_month AS (
    SELECT DATE_TRUNC('month', NOW())::DATE AS period
),
credits AS (
    SELECT tenant_id, SUM(tokens) AS total_credited
    FROM token_transactions
    WHERE type = 'credit_monthly'
      AND period_month = (SELECT period FROM current_month)
    GROUP BY tenant_id
),
debits AS (
    SELECT tenant_id, SUM(tokens) * -1 AS total_consumed
    FROM token_transactions
    WHERE tokens < 0
      AND period_month = (SELECT period FROM current_month)
    GROUP BY tenant_id
)
SELECT
    t.id                                                AS tenant_id,
    t.name                                              AS tenant_name,
    COALESCE(c.total_credited, 0)                       AS tokens_allocated,
    COALESCE(d.total_consumed, 0)                       AS tokens_consumed,
    COALESCE(c.total_credited, 0) - COALESCE(d.total_consumed, 0) AS tokens_remaining,
    CASE
        WHEN COALESCE(c.total_credited, 0) = 0 THEN 0
        ELSE ROUND(
            COALESCE(d.total_consumed, 0)::NUMERIC
            / COALESCE(c.total_credited, 0)::NUMERIC * 100,
            1
        )
    END                                                 AS pct_consumed,
    (SELECT period FROM current_month)                  AS period_month
FROM tenants t
LEFT JOIN credits c ON c.tenant_id = t.id
LEFT JOIN debits  d ON d.tenant_id = t.id
WHERE t.is_active = TRUE;

COMMENT ON VIEW current_tenant_balance IS
    'Saldo del mes en curso por tenant. Consulta directa para Grafana.';
