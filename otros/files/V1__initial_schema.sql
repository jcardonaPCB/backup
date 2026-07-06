-- =============================================================================
-- V1__initial_schema.sql
-- Schema completo para la plataforma de tokens de Spark.
-- Aplicar con Flyway, Alembic, o directamente con psql.
--
-- Orden de ejecución: este archivo es el único migration inicial.
-- Los siguientes cambios irán en V2__, V3__, etc.
-- =============================================================================

-- ─────────────────────────────────────────────────────────────
-- EXTENSION
-- ─────────────────────────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS "pgcrypto";  -- para gen_random_uuid()


-- ─────────────────────────────────────────────────────────────
-- TENANTS
-- Registro de todos los tenants del sistema.
-- ─────────────────────────────────────────────────────────────
CREATE TABLE tenants (
    id          TEXT        PRIMARY KEY,          -- slug legible: "acme-corp"
    name        TEXT        NOT NULL,
    email       TEXT        NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_active   BOOLEAN     NOT NULL DEFAULT TRUE,
    metadata    JSONB                DEFAULT '{}'  -- datos adicionales libres
);

COMMENT ON TABLE tenants IS 'Registro de tenants del sistema de tokens.';
COMMENT ON COLUMN tenants.id IS 'Slug único del tenant, igual al label token-platform/tenant-id en K8s.';


-- ─────────────────────────────────────────────────────────────
-- PLANS
-- Planes de suscripción disponibles.
-- ─────────────────────────────────────────────────────────────
CREATE TABLE plans (
    id                  TEXT        PRIMARY KEY,
    name                TEXT        NOT NULL,
    tokens_per_month    INTEGER     NOT NULL CHECK (tokens_per_month > 0),
    price_usd_per_month NUMERIC(10,4) NOT NULL CHECK (price_usd_per_month >= 0),
    overage_policy      TEXT        NOT NULL DEFAULT 'block'
                            CHECK (overage_policy IN ('block', 'grace_24h', 'charge')),
    overage_token_price NUMERIC(10,6),          -- precio por token extra si policy='charge'
    is_active           BOOLEAN     NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON COLUMN plans.overage_policy IS
    'block: el job no arranca. grace_24h: 24h de gracia. charge: cobra tokens extra.';

-- Planes base (ajustar según modelo comercial)
INSERT INTO plans (id, name, tokens_per_month, price_usd_per_month, overage_policy) VALUES
    ('free',       'Free',       200,  0.00,   'block'),
    ('starter',    'Starter',    800,  29.00,  'block'),
    ('premium',    'Premium',    2000, 79.00,  'grace_24h'),
    ('enterprise', 'Enterprise', 9999, 299.00, 'charge');


-- ─────────────────────────────────────────────────────────────
-- SUBSCRIPTIONS
-- Suscripción activa de cada tenant a un plan.
-- Un tenant tiene como máximo una suscripción activa a la vez.
-- ─────────────────────────────────────────────────────────────
CREATE TABLE subscriptions (
    id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id   TEXT        NOT NULL REFERENCES tenants(id),
    plan_id     TEXT        NOT NULL REFERENCES plans(id),
    starts_at   TIMESTAMPTZ NOT NULL,
    ends_at     TIMESTAMPTZ,                -- NULL = sin vencimiento (enterprise)
    status      TEXT        NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'cancelled', 'expired', 'suspended')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX idx_subscriptions_active_tenant
    ON subscriptions (tenant_id)
    WHERE status = 'active';

COMMENT ON TABLE subscriptions IS 'Suscripción activa de cada tenant. Máximo 1 activa por tenant.';


-- ─────────────────────────────────────────────────────────────
-- TOKEN TRANSACTIONS (ledger append-only)
-- Cada fila es un evento inmutable: débito o crédito de tokens.
-- NUNCA se hace UPDATE ni DELETE en esta tabla.
-- El saldo actual = SUM(tokens) agrupado por tenant+mes.
-- ─────────────────────────────────────────────────────────────
CREATE TABLE token_transactions (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       TEXT        NOT NULL REFERENCES tenants(id),
    type            TEXT        NOT NULL
                        CHECK (type IN (
                            'debit_job',        -- consumo real de un job completado
                            'debit_reserved',   -- reserva pre-job (ajuste posterior)
                            'credit_monthly',   -- crédito mensual del plan
                            'credit_manual',    -- crédito manual (soporte / error)
                            'debit_overage',    -- tokens extra sobre la cuota
                            'adjustment'        -- corrección de un debit_job erróneo
                        )),
    -- Para débitos: negativo. Para créditos: positivo.
    tokens          NUMERIC(12,4) NOT NULL,
    usd_equivalent  NUMERIC(12,8),              -- OPEX real en USD (solo para debit_job)
    -- Referencia al job de Spark (nullable para créditos mensuales)
    job_selector    TEXT,                        -- spark-app-selector
    job_type        TEXT,
    job_name        TEXT,
    -- Metadatos del job (desnormalizados para queries rápidas en Grafana)
    driver_pod      TEXT,
    duration_sec    NUMERIC(10,1),
    cpu_total_s     NUMERIC(12,4),
    mem_total_gb_s  NUMERIC(12,4),
    -- Contexto
    period_month    DATE        NOT NULL,        -- primer día del mes de consumo
    subscription_id UUID        REFERENCES subscriptions(id),
    token_value_usd NUMERIC(10,6) NOT NULL,     -- valor de token en el momento del cargo
    note            TEXT,                        -- explicación para credit_manual / adjustment
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Índices para Grafana y el token engine
CREATE INDEX idx_tt_tenant_period  ON token_transactions (tenant_id, period_month);
CREATE INDEX idx_tt_type           ON token_transactions (type);
CREATE INDEX idx_tt_job_selector   ON token_transactions (job_selector) WHERE job_selector IS NOT NULL;
CREATE INDEX idx_tt_created_at     ON token_transactions (created_at);

COMMENT ON TABLE token_transactions IS
    'Ledger append-only de tokens. Nunca UPDATE ni DELETE. Saldo = SUM(tokens).';
COMMENT ON COLUMN token_transactions.tokens IS
    'Positivo = crédito (ingresa tokens). Negativo = débito (consume tokens).';


-- ─────────────────────────────────────────────────────────────
-- TENANT BALANCES (vista materializada para performance)
-- Saldo por tenant y mes. Se refresca en cada escritura del ledger.
-- Grafana consulta esta vista, no la tabla raw de transacciones.
-- ─────────────────────────────────────────────────────────────
CREATE MATERIALIZED VIEW tenant_monthly_balance AS
SELECT
    tenant_id,
    period_month,
    SUM(tokens) FILTER (WHERE tokens > 0)    AS tokens_credited,
    SUM(tokens) FILTER (WHERE tokens < 0) * -1 AS tokens_consumed,
    SUM(tokens)                               AS tokens_balance,
    SUM(usd_equivalent) FILTER (WHERE type = 'debit_job') AS opex_usd,
    COUNT(*) FILTER (WHERE type = 'debit_job')             AS n_jobs
FROM token_transactions
GROUP BY tenant_id, period_month;

CREATE UNIQUE INDEX idx_tmb_tenant_period ON tenant_monthly_balance (tenant_id, period_month);

COMMENT ON MATERIALIZED VIEW tenant_monthly_balance IS
    'Vista materializada: saldo de tokens por tenant y mes. Refrescar con REFRESH MATERIALIZED VIEW CONCURRENTLY.';


-- ─────────────────────────────────────────────────────────────
-- JOB COST SUMMARY (vista para Grafana — detalle por job)
-- ─────────────────────────────────────────────────────────────
CREATE VIEW job_cost_summary AS
SELECT
    tt.created_at,
    tt.tenant_id,
    t.name                  AS tenant_name,
    tt.job_selector,
    tt.job_type,
    tt.job_name,
    tt.duration_sec,
    tt.cpu_total_s,
    tt.mem_total_gb_s,
    tt.usd_equivalent       AS opex_usd,
    tt.tokens * -1          AS tokens_consumed,  -- positivo para mostrar en UI
    tt.token_value_usd,
    tt.period_month
FROM token_transactions tt
JOIN tenants t ON t.id = tt.tenant_id
WHERE tt.type = 'debit_job'
ORDER BY tt.created_at DESC;

COMMENT ON VIEW job_cost_summary IS 'Vista para Grafana: detalle de costo por job con nombre del tenant.';


-- ─────────────────────────────────────────────────────────────
-- FUNCIÓN: refresh_balances()
-- Llamada por el token engine después de cada escritura en el ledger.
-- ─────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION refresh_balances()
RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY tenant_monthly_balance;
END;
$$;
