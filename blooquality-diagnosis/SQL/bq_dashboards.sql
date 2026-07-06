-- bq_dashboards.sql
-- Pre-requisito: SQL/audited table_1.sql debe ejecutarse antes
-- (bq_audited_tables.* deben existir con la estructura correcta)
--
-- Auto-actualización: SIN triggers.
-- bq_dashboards.refresh_all(run_id) es llamada explícitamente
-- desde el pipeline Python al finalizar execute_diagnosis().

CREATE SCHEMA IF NOT EXISTS bq_dashboards;

-- =============================================
-- PASO 1: LIMPIAR OBJETOS EXISTENTES
-- =============================================
DROP FUNCTION IF EXISTS bq_dashboards.refresh_all(uuid) CASCADE;
DROP FUNCTION IF EXISTS bq_dashboards.refresh_all() CASCADE;
DROP FUNCTION IF EXISTS bq_dashboards.refresh_proveedores_consolidado() CASCADE;
DROP FUNCTION IF EXISTS bq_dashboards.refresh_clientes_consolidado() CASCADE;
DROP TABLE IF EXISTS bq_dashboards.datos_proveedores_audited_consolidado;
DROP TABLE IF EXISTS bq_dashboards.datos_clientes_audited_consolidado;


-- =============================================
-- PASO 2: CREAR TABLAS CONSOLIDADAS
-- Estructura heredada de bq_audited_tables.caq_*
-- (incluye: source_name, filial, nombre_regla,
--  columna_con_hallazgo, hallazgo, run_id,
--  failure_type, estado_conformidad)
-- =============================================

CREATE TABLE bq_dashboards.datos_clientes_audited_consolidado
    (LIKE bq_audited_tables.caq_datos_clientes_audited);

CREATE INDEX idx_clientes_id           ON bq_dashboards.datos_clientes_audited_consolidado(id);
CREATE INDEX idx_clientes_subsidiary   ON bq_dashboards.datos_clientes_audited_consolidado(subsidiary_id);
CREATE INDEX idx_clientes_conformidad  ON bq_dashboards.datos_clientes_audited_consolidado(estado_conformidad);
CREATE INDEX idx_clientes_source       ON bq_dashboards.datos_clientes_audited_consolidado(source_name);
CREATE INDEX idx_clientes_filial       ON bq_dashboards.datos_clientes_audited_consolidado(filial);
CREATE INDEX idx_clientes_run_id       ON bq_dashboards.datos_clientes_audited_consolidado(run_id);
CREATE INDEX idx_clientes_failure_type ON bq_dashboards.datos_clientes_audited_consolidado(failure_type);

COMMENT ON TABLE bq_dashboards.datos_clientes_audited_consolidado IS
'Tabla consolidada de clientes con auditoría de calidad de datos.
Incluye registros de las 4 subsidiarias: CAQ, LAM, NVT, PRI.
Dimensiones DAMA en failure_type: Completeness | Validity | Consistency | Accuracy.
Actualizada sin triggers — bq_dashboards.refresh_all() es invocada explícitamente
por el pipeline Python al finalizar cada diagnóstico.';


CREATE TABLE bq_dashboards.datos_proveedores_audited_consolidado
    (LIKE bq_audited_tables.caq_datos_proveedores_audited);

CREATE INDEX idx_proveedores_id           ON bq_dashboards.datos_proveedores_audited_consolidado(id);
CREATE INDEX idx_proveedores_subsidiary   ON bq_dashboards.datos_proveedores_audited_consolidado(subsidiary_id);
CREATE INDEX idx_proveedores_conformidad  ON bq_dashboards.datos_proveedores_audited_consolidado(estado_conformidad);
CREATE INDEX idx_proveedores_source       ON bq_dashboards.datos_proveedores_audited_consolidado(source_name);
CREATE INDEX idx_proveedores_filial       ON bq_dashboards.datos_proveedores_audited_consolidado(filial);
CREATE INDEX idx_proveedores_run_id       ON bq_dashboards.datos_proveedores_audited_consolidado(run_id);
CREATE INDEX idx_proveedores_failure_type ON bq_dashboards.datos_proveedores_audited_consolidado(failure_type);

COMMENT ON TABLE bq_dashboards.datos_proveedores_audited_consolidado IS
'Tabla consolidada de proveedores con auditoría de calidad de datos.
Incluye registros de las 4 subsidiarias: CAQ, LAM, NVT, PRI.
Dimensiones DAMA en failure_type: Completeness | Validity | Consistency | Accuracy.
Actualizada sin triggers — bq_dashboards.refresh_all() es invocada explícitamente
por el pipeline Python al finalizar cada diagnóstico.';


-- =============================================
-- PASO 3: FUNCIÓN DE REFRESH (sin triggers)
--
-- Llamada desde execute_diagnosis() en Python:
--   spark_service.execute_pg_statement(
--       f"SELECT bq_dashboards.refresh_all('{run_id}'::uuid)"
--   )
--
-- También puede llamarse manualmente:
--   SELECT bq_dashboards.refresh_all();           -- usa run más reciente (no relevante, hace UNION completo)
--   SELECT bq_dashboards.refresh_all('uuid'::uuid);
--
-- La consolidación es siempre COMPLETA (TRUNCATE + INSERT)
-- porque bq_audited_tables.* son sobreescritas por Spark en cada run.
-- p_run_id se acepta por compatibilidad de firma pero no filtra.
-- =============================================

CREATE OR REPLACE FUNCTION bq_dashboards.refresh_all(p_run_id uuid DEFAULT NULL)
RETURNS void
LANGUAGE plpgsql AS $$
DECLARE
    v_sql  text;
    v_parts text[];
    v_tbl  text;
BEGIN
    -- Consolidate clientes: discover existing subsidiary tables dynamically
    SELECT array_agg('SELECT * FROM bq_audited_tables.' || table_name ORDER BY table_name)
      INTO v_parts
      FROM information_schema.tables
     WHERE table_schema = 'bq_audited_tables'
       AND table_name LIKE '%_datos_clientes_audited';

    IF v_parts IS NULL OR cardinality(v_parts) = 0 THEN
        RAISE NOTICE 'refresh_all: no clientes subsidiary tables found in bq_audited_tables, skipping';
    ELSE
        TRUNCATE TABLE bq_dashboards.datos_clientes_audited_consolidado;
        v_sql := 'INSERT INTO bq_dashboards.datos_clientes_audited_consolidado ' ||
                 array_to_string(v_parts, ' UNION ALL ');
        EXECUTE v_sql;
        RAISE NOTICE 'refresh_all: clientes consolidated from % table(s)', cardinality(v_parts);
    END IF;

    -- Consolidate proveedores: discover existing subsidiary tables dynamically
    SELECT array_agg('SELECT * FROM bq_audited_tables.' || table_name ORDER BY table_name)
      INTO v_parts
      FROM information_schema.tables
     WHERE table_schema = 'bq_audited_tables'
       AND table_name LIKE '%_datos_proveedores_audited';

    IF v_parts IS NULL OR cardinality(v_parts) = 0 THEN
        RAISE NOTICE 'refresh_all: no proveedores subsidiary tables found in bq_audited_tables, skipping';
    ELSE
        TRUNCATE TABLE bq_dashboards.datos_proveedores_audited_consolidado;
        v_sql := 'INSERT INTO bq_dashboards.datos_proveedores_audited_consolidado ' ||
                 array_to_string(v_parts, ' UNION ALL ');
        EXECUTE v_sql;
        RAISE NOTICE 'refresh_all: proveedores consolidated from % table(s)', cardinality(v_parts);
    END IF;

    RAISE NOTICE 'bq_dashboards.refresh_all: done (run_id: %)', p_run_id;
END;
$$;

COMMENT ON FUNCTION bq_dashboards.refresh_all(uuid) IS
'Refreshes bq_dashboards consolidated tables by reading from bq_audited_tables.*.
Discovers subsidiary tables dynamically via information_schema — works for any tenant regardless of how many subsidiaries exist.
Called explicitly from the Python pipeline (execute_diagnosis) after Spark writes bq_audited_tables.
No triggers. p_run_id accepted for API compatibility; consolidation is always full.';


-- =============================================
-- PASO 4: POPULATE INICIAL
-- =============================================
SELECT bq_dashboards.refresh_all();
