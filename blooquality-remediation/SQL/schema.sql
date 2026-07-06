-- 1. Tabla de control EXTENDIDA con métricas agregadas
CREATE TABLE IF NOT EXISTS bq_results.r_control(
  run_id UUID PRIMARY KEY NOT NULL,
  timestamp TIMESTAMP NOT NULL DEFAULT NOW(),
  source_table TEXT NOT NULL,
  versioned_table TEXT,
  enriched_table TEXT,          -- tabla enriquecida versionada (AI_ENRICHMENT)
  total_records INT NOT NULL,
  records_needing_remediation INT NOT NULL,
  total_transformed INT NOT NULL,
  total_failed INT NOT NULL,
  success_rate DECIMAL(5,2),
  missing_values_count INT,
  missing_values_percent DECIMAL(5,2),
  duplicate_count INT,
  duplicate_percent DECIMAL(5,2),
  numeric_stats JSONB,          -- Estadísticas de columnas numéricas
  sample_fraction DECIMAL(3,2) DEFAULT 1.0,
  execution_time_seconds INT
);

-- Columna enriched_table para instancias existentes (idempotente)
ALTER TABLE bq_results.r_control
  ADD COLUMN IF NOT EXISTS enriched_table TEXT;

-- Índices para r_control
CREATE INDEX IF NOT EXISTS idx_r_control_timestamp ON bq_results.r_control(timestamp);
CREATE INDEX IF NOT EXISTS idx_r_control_source ON bq_results.r_control(source_table);


-- 2. Tabla de remediación 
CREATE TABLE IF NOT EXISTS bq_results.remediation(
  id SERIAL PRIMARY KEY NOT NULL,
  run_id UUID REFERENCES bq_results.r_control(run_id),
  rule_id TEXT NOT NULL,
  column_name TEXT NOT NULL,
  source TEXT NOT NULL,
  original_pk TEXT NOT NULL,
  old_value TEXT,
  new_value TEXT
);

-- Índices para remediation
CREATE INDEX IF NOT EXISTS idx_remediation_run_id ON bq_results.remediation(run_id);
CREATE INDEX IF NOT EXISTS idx_remediation_rule_id ON bq_results.remediation(rule_id);
CREATE INDEX IF NOT EXISTS idx_remediation_column ON bq_results.remediation(column_name);
CREATE INDEX IF NOT EXISTS idx_remediation_source ON bq_results.remediation(source);


-- 3. Tabla de enriquecimiento AI
CREATE TABLE IF NOT EXISTS bq_results.valores_enrichment(
  id SERIAL PRIMARY KEY NOT NULL,
  run_id UUID REFERENCES bq_results.r_control(run_id),
  source_table TEXT NOT NULL,   -- tabla origen, e.g. "proveedor"
  source_field TEXT NOT NULL,   -- campo analizado, e.g. "actividad_economica"
  target_column TEXT NOT NULL,  -- nueva columna creada, e.g. "codigo_ciiu"
  original_value TEXT,          -- valor original del campo fuente
  enriched_value TEXT,          -- valor derivado por el modelo
  rule_id TEXT NOT NULL,
  model_name TEXT
);

-- Índices para valores_enrichment
CREATE INDEX IF NOT EXISTS idx_enrichment_run_id    ON bq_results.valores_enrichment(run_id);
CREATE INDEX IF NOT EXISTS idx_enrichment_source    ON bq_results.valores_enrichment(source_table);
CREATE INDEX IF NOT EXISTS idx_enrichment_target    ON bq_results.valores_enrichment(target_column);
CREATE INDEX IF NOT EXISTS idx_enrichment_rule      ON bq_results.valores_enrichment(rule_id);


-- 4. Tabla de métricas detalladas
CREATE TABLE IF NOT EXISTS bq_results.r_metrics_detail(
  id SERIAL PRIMARY KEY NOT NULL,
  run_id UUID REFERENCES bq_results.r_control(run_id),
  metric_type TEXT NOT NULL,  -- 'by_rule', 'by_column', 'by_source', 'distribution'
  dimension_value TEXT NOT NULL,  -- El valor de la dimensión (rule_id, column_name, source, etc)
  total_records INT,
  total_success INT,
  total_failed INT,
  success_rate DECIMAL(5,2),
  additional_metrics JSONB,
  UNIQUE(run_id, metric_type, dimension_value)
);

-- Índices para r_metrics_detail
CREATE INDEX IF NOT EXISTS idx_metrics_run_id ON bq_results.r_metrics_detail(run_id);
CREATE INDEX IF NOT EXISTS idx_metrics_type ON bq_results.r_metrics_detail(metric_type);
CREATE INDEX IF NOT EXISTS idx_metrics_dimension ON bq_results.r_metrics_detail(dimension_value);


-- ============================================================
-- VISTAS ÚTILES PARA CONSULTAS
-- ============================================================

-- Vista: Métricas por regla
CREATE OR REPLACE VIEW bq_results.v_metrics_by_rule AS
SELECT 
  run_id,
  dimension_value as rule_id,
  total_records,
  total_success,
  total_failed,
  success_rate,
  additional_metrics
FROM bq_results.r_metrics_detail
WHERE metric_type = 'by_rule';

-- Vista: Métricas por columna
CREATE OR REPLACE VIEW bq_results.v_metrics_by_column AS
SELECT 
  run_id,
  dimension_value as column_name,
  total_records,
  total_success,
  total_failed,
  success_rate,
  additional_metrics->>'rules_applied' as rules_applied
FROM bq_results.r_metrics_detail
WHERE metric_type = 'by_column';

-- Vista: Métricas por fuente
CREATE OR REPLACE VIEW bq_results.v_metrics_by_source AS
SELECT 
  run_id,
  dimension_value as source_table,
  total_records,
  total_success,
  total_failed,
  success_rate
FROM bq_results.r_metrics_detail
WHERE metric_type = 'by_source';

-- Vista: Resumen completo de remediación
CREATE OR REPLACE VIEW bq_results.v_remediation_summary AS
SELECT 
  c.run_id,
  c.timestamp,
  c.source_table,
  c.total_records,
  c.records_needing_remediation,
  c.total_transformed,
  c.total_failed,
  c.success_rate,
  c.missing_values_percent,
  c.duplicate_percent,
  c.sample_fraction,
  c.execution_time_seconds,
  COUNT(DISTINCT r.rule_id) as rules_applied,
  COUNT(DISTINCT r.column_name) as columns_affected
FROM bq_results.r_control c
LEFT JOIN bq_results.remediation r ON c.run_id = r.run_id
GROUP BY c.run_id, c.timestamp, c.source_table, c.total_records, 
         c.records_needing_remediation, c.total_transformed, c.total_failed,
         c.success_rate, c.missing_values_percent, c.duplicate_percent,
         c.sample_fraction, c.execution_time_seconds;


-- Vista: Resumen de enriquecimientos por run
CREATE OR REPLACE VIEW bq_results.v_enrichment_summary AS
SELECT
  c.run_id,
  c.timestamp,
  c.source_table,
  c.enriched_table,
  e.source_field,
  e.target_column,
  e.rule_id,
  e.model_name,
  COUNT(*)                          AS total_values_mapped,
  COUNT(DISTINCT e.original_value)  AS distinct_source_values
FROM bq_results.r_control c
JOIN bq_results.valores_enrichment e ON c.run_id = e.run_id
GROUP BY c.run_id, c.timestamp, c.source_table, c.enriched_table,
         e.source_field, e.target_column, e.rule_id, e.model_name;


-- ============================================================
-- EJEMPLOS DE CONSULTAS ÚTILES
-- ============================================================

-- Consulta 1: Resumen de último run
-- SELECT * FROM bq_results.v_remediation_summary 
-- ORDER BY timestamp DESC LIMIT 1;

-- Consulta 2: Reglas con menor tasa de éxito
-- SELECT * FROM bq_results.v_metrics_by_rule 
-- WHERE run_id = 'xxx-xxx-xxx'
-- ORDER BY success_rate ASC;

-- Consulta 3: Columnas más problemáticas
-- SELECT * FROM bq_results.v_metrics_by_column 
-- WHERE run_id = 'xxx-xxx-xxx'
-- ORDER BY total_failed DESC;

-- Consulta 4: Histórico de remediación por fuente
-- SELECT source_table, timestamp, success_rate, total_transformed
-- FROM bq_results.r_control
-- WHERE source_table = 'schema.table'
-- ORDER BY timestamp DESC;

-- Consulta 5: Detalle de transformaciones fallidas
-- SELECT r.*, c.source_table, c.timestamp
-- FROM bq_results.remediation r
-- JOIN bq_results.r_control c ON r.run_id = c.run_id
-- WHERE r.new_value IS NULL
-- ORDER BY c.timestamp DESC
-- LIMIT 100;