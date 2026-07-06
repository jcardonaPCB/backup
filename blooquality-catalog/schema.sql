-- ============================================================
-- blooquality-catalog — DDL completo
-- Ejecutar como superusuario o con permisos en bq_catalog
-- ============================================================

-- Snapshots de columnas por tabla/schema (con versionado)
CREATE TABLE IF NOT EXISTS bq_catalog.field_snapshots (
    id               SERIAL    PRIMARY KEY,
    table_name       TEXT      NOT NULL,
    column_name      TEXT      NOT NULL,
    data_type        TEXT,
    snapshot_date    TIMESTAMP DEFAULT NOW(),
    schema_name      TEXT      NOT NULL,
    snapshot_version INT       NOT NULL DEFAULT 1
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_field_snapshot
ON bq_catalog.field_snapshots (schema_name, table_name, column_name, snapshot_version);

CREATE INDEX IF NOT EXISTS idx_field_snapshots_lookup
ON bq_catalog.field_snapshots (schema_name, table_name, snapshot_version);

-- ============================================================
-- Historial de cambios detectados por field_tracking
-- tracking_run_id agrupa todos los cambios de una ejecucion
-- ============================================================
CREATE TABLE IF NOT EXISTS bq_catalog.catalog_changes (
    id              SERIAL    PRIMARY KEY,
    table_name      TEXT      NOT NULL,
    column_name     TEXT      NOT NULL,
    old_type        TEXT,
    new_type        TEXT,
    change_type     TEXT,
    detected_at     TIMESTAMP DEFAULT NOW(),
    schema_name     TEXT,
    tracking_run_id UUID
);

CREATE INDEX IF NOT EXISTS idx_catalog_changes_table_column
ON bq_catalog.catalog_changes (table_name, column_name);

CREATE INDEX IF NOT EXISTS idx_catalog_changes_run
ON bq_catalog.catalog_changes (tracking_run_id);

-- ============================================================
-- Registro de tablas importadas desde fuentes externas
-- Estado: IMPORTED (recien copiada) | VIEWED (revisada)
-- ============================================================
CREATE TABLE IF NOT EXISTS bq_catalog.table_registry (
    id              SERIAL    PRIMARY KEY,
    source_engine   TEXT      NOT NULL,
    source_host     TEXT,
    source_database TEXT      NOT NULL,
    source_schema   TEXT,
    source_table    TEXT      NOT NULL,
    target_table    TEXT      NOT NULL,
    status          TEXT      NOT NULL DEFAULT 'IMPORTED',
    row_count       BIGINT,
    imported_at     TIMESTAMP DEFAULT NOW(),
    last_viewed_at  TIMESTAMP,
    notes           TEXT,
    CONSTRAINT uq_table_registry_source
        UNIQUE (source_engine, source_database, source_schema, source_table)
);

CREATE INDEX IF NOT EXISTS idx_table_registry_status
ON bq_catalog.table_registry (status);

CREATE INDEX IF NOT EXISTS idx_table_registry_target
ON bq_catalog.table_registry (target_table);

-- ============================================================
-- Metadatos de conexiones activas (sin credenciales)
-- Las credenciales se almacenan en GCP Secret Manager
-- Secret name: catalog-conn-{connection_id}
-- ============================================================
CREATE TABLE IF NOT EXISTS bq_catalog.connections (
    connection_id UUID      PRIMARY KEY DEFAULT gen_random_uuid(),
    engine_type   TEXT      NOT NULL,
    host          TEXT,
    database      TEXT      NOT NULL,
    schema_name   TEXT,
    created_at    TIMESTAMP DEFAULT NOW(),
    expires_at    TIMESTAMP DEFAULT NOW() + INTERVAL '4 hours'
);

CREATE INDEX IF NOT EXISTS idx_connections_expires
ON bq_catalog.connections (expires_at);

-- ============================================================
-- Jobs de importacion asincrona
-- Estados: pending -> running -> done | failed
-- ============================================================
CREATE TABLE IF NOT EXISTS bq_catalog.import_jobs (
    job_id        UUID      PRIMARY KEY DEFAULT gen_random_uuid(),
    connection_id UUID,
    schema_name   TEXT,
    source_table  TEXT      NOT NULL,
    target_table  TEXT      NOT NULL,
    if_exists     TEXT      NOT NULL DEFAULT 'skip',
    status        TEXT      NOT NULL DEFAULT 'pending',
    row_count     BIGINT,
    error_msg     TEXT,
    created_at    TIMESTAMP DEFAULT NOW(),
    started_at    TIMESTAMP,
    finished_at   TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_import_jobs_status
ON bq_catalog.import_jobs (status);

CREATE INDEX IF NOT EXISTS idx_import_jobs_connection
ON bq_catalog.import_jobs (connection_id);

-- ============================================================
-- MIGRATION v2: multi-tenancy — idempotente (IF NOT EXISTS)
-- Ejecutar antes de desplegar la versión con tenant_id
-- ============================================================

ALTER TABLE bq_catalog.connections
    ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
CREATE INDEX IF NOT EXISTS idx_connections_tenant ON bq_catalog.connections (tenant_id);

ALTER TABLE bq_catalog.import_jobs
    ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
CREATE INDEX IF NOT EXISTS idx_import_jobs_tenant ON bq_catalog.import_jobs (tenant_id);

ALTER TABLE bq_catalog.table_registry
    ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
CREATE INDEX IF NOT EXISTS idx_table_registry_tenant ON bq_catalog.table_registry (tenant_id);

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'uq_table_registry_source'
          AND conrelid = 'bq_catalog.table_registry'::regclass
    ) THEN
        ALTER TABLE bq_catalog.table_registry DROP CONSTRAINT uq_table_registry_source;
    END IF;
END $$;
ALTER TABLE bq_catalog.table_registry
    ADD CONSTRAINT uq_table_registry_source
        UNIQUE (tenant_id, source_engine, source_database, source_schema, source_table);

ALTER TABLE bq_catalog.field_snapshots
    ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
CREATE INDEX IF NOT EXISTS idx_field_snapshots_tenant ON bq_catalog.field_snapshots (tenant_id);

ALTER TABLE bq_catalog.catalog_changes
    ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
CREATE INDEX IF NOT EXISTS idx_catalog_changes_tenant ON bq_catalog.catalog_changes (tenant_id);
