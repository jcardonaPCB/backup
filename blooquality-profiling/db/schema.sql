-- =============================================================================
-- Blooquality Profiling — Esquema de Tablas de Resultados
-- DAMA-DMBOK2 Chapter 13 aligned
--
-- Uso: reemplazar {schema} por el schema de destino (ej: public, profiling, etc.)
--      psql -v schema=profiling -f schema.sql
--      o ejecutar directamente con el schema deseado.
--
-- Tablas:
--   p_control         — Una fila por ejecución de profiling
--   profiling_results — Una fila por columna por ejecución
--
-- JOIN: profiling_results.run_id = p_control.run_id
-- =============================================================================

-- -----------------------------------------------------------------------------
-- p_control: Control y trazabilidad por ejecución
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS {schema}.p_control (

    -- Identificación
    run_id               VARCHAR          NOT NULL,  -- UUID único generado al inicio de cada run
    profiling_date       TIMESTAMPTZ      NOT NULL,  -- Fecha y hora de ejecución (UTC)
    table_name           VARCHAR          NOT NULL,  -- Tabla fuente evaluada (formato schema.tabla)

    -- Métricas de ejecución
    profiling_time       DOUBLE PRECISION,           -- Duración total de la ejecución en segundos
    spark_app_id         VARCHAR,                    -- Application ID de Spark (trazabilidad de cluster)

    -- Métricas de volumen (DAMA: scope of evaluation)
    column_count         INTEGER,                    -- Número de columnas evaluadas en la tabla
    row_count            BIGINT,                     -- Número de registros evaluados (o tamaño de muestra)
    data_count           BIGINT,                     -- Total de celdas evaluadas = row_count × column_count

    -- Resumen SodaCore (reglas de negocio YAML)
    soda_checks_passed   INTEGER,                    -- Checks SodaCore que aprobaron (resultado = pass)
    soda_checks_total    INTEGER,                    -- Total de checks SodaCore ejecutados en este run

    -- Calidad global calculada al finalizar el run
    general_quality      DOUBLE PRECISION,           -- Promedio ponderado de dimensiones DAMA del run completo

    CONSTRAINT pk_p_control PRIMARY KEY (run_id)
);

COMMENT ON TABLE {schema}.p_control IS
    'Registro de control por ejecución de profiling. Una fila = un run completo sobre una tabla.
     Llave de join con profiling_results: run_id.';

COMMENT ON COLUMN {schema}.p_control.run_id IS
    'UUID v4 generado al inicio de run_profiling(). Identifica unívocamente cada ejecución.
     Es la llave primaria y llave de join con profiling_results.';
COMMENT ON COLUMN {schema}.p_control.profiling_date IS
    'Timestamp UTC del momento en que se guardaron los resultados. Permite tracking histórico.';
COMMENT ON COLUMN {schema}.p_control.table_name IS
    'Nombre completo de la tabla evaluada en formato schema.tabla (ej: public.orders).';
COMMENT ON COLUMN {schema}.p_control.profiling_time IS
    'Duración total de la ejecución de profiling en segundos (desde run_profiling() hasta save).';
COMMENT ON COLUMN {schema}.p_control.spark_app_id IS
    'Spark Application ID para correlacionar con los logs del cluster y el Spark UI.';
COMMENT ON COLUMN {schema}.p_control.column_count IS
    'Número de columnas de la tabla que fueron evaluadas en este run.';
COMMENT ON COLUMN {schema}.p_control.row_count IS
    'Número de registros evaluados. Si se usó sampling, es el tamaño de la muestra, no el total.';
COMMENT ON COLUMN {schema}.p_control.data_count IS
    'Total de celdas evaluadas = row_count × column_count. Métrica de volumen de evaluación DAMA.';
COMMENT ON COLUMN {schema}.p_control.soda_checks_passed IS
    'Número de checks SodaCore (reglas YAML) que pasaron. SodaCore cubre: Consistency e Integrity.';
COMMENT ON COLUMN {schema}.p_control.soda_checks_total IS
    'Total de checks SodaCore ejecutados. 0 si no existe YAML para la tabla (usa fallback row_count).';


-- -----------------------------------------------------------------------------
-- profiling_results: Resultados por columna — estadísticos + dimensiones DAMA
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS {schema}.profiling_results (

    -- ── Identificación ────────────────────────────────────────────────────────
    run_id               VARCHAR          NOT NULL,  -- FK → p_control.run_id
    column_name          VARCHAR          NOT NULL,  -- Nombre de la columna evaluada
    data_type            VARCHAR,                    -- Tipo Spark: string, int, bigint, double, float, timestamp, date...

    -- ── Estadísticos descriptivos ─────────────────────────────────────────────
    -- Soportan la evaluación manual de la dimensión Reasonability DAMA.
    -- Los valores NULL indican que la métrica no aplica al tipo de columna.

    null_count           BIGINT,          -- Número de valores NULL en la columna
    distinct_count       BIGINT,          -- Número de valores distintos (excluyendo NULL)

    -- Rango de valores (numérico y fecha solamente; NULL para strings)
    min_value            VARCHAR,         -- Valor mínimo como string. Numérico: valor real. Fecha: ISO string. String: NULL.
    max_value            VARCHAR,         -- Valor máximo como string. Numérico: valor real. Fecha: ISO string. String: NULL.

    -- Estadísticos de distribución (solo columnas numéricas)
    mean                 DOUBLE PRECISION, -- Media aritmética de los valores no-nulos
    std_deviation        DOUBLE PRECISION, -- Desviación estándar poblacional
    sum                  DOUBLE PRECISION, -- Suma de todos los valores no-nulos

    -- Percentiles (solo columnas numéricas) — soportan detección de outliers y sesgo
    q1                   DOUBLE PRECISION, -- Percentil 25 (primer cuartil, P25)
    median               DOUBLE PRECISION, -- Mediana (P50, segundo cuartil)
    q3                   DOUBLE PRECISION, -- Percentil 75 (tercer cuartil, P75)
    iqr                  DOUBLE PRECISION, -- Rango intercuartil = Q3 − Q1

    -- Calidad numérica (solo float y double)
    nan_count            BIGINT,          -- Conteo de NaN (Not a Number). Distinto de NULL: NaN = resultado inválido (0/0, inf-inf).

    -- Métricas de longitud (solo columnas string)
    min_length           BIGINT,          -- Longitud mínima en caracteres de los valores no-nulos
    max_length           BIGINT,          -- Longitud máxima en caracteres de los valores no-nulos

    -- Outliers (solo columnas numéricas)
    outlier_count        BIGINT,          -- Valores fuera del rango Tukey: [Q1 − 1.5×IQR,  Q3 + 1.5×IQR]

    -- Validez numérica (solo columnas numéricas)
    positive_ratio       DOUBLE PRECISION, -- Ratio de valores >= 0. Útil para IDs, edades, montos. NULL para no-numéricos.

    -- Validez de strings — detección avanzada de ausencia semántica (solo columnas string)
    legit_count          BIGINT,          -- Strings con al menos un carácter no-whitespace tras trim (captura " ", "\t", etc.)
    nulllike_count       BIGINT,          -- Strings que representan ausencia aunque no sean NULL: "NULL","N/A","NONE","-","ND"…
    legit_ratio          DOUBLE PRECISION, -- legit_count / non_null. Reemplaza dama_validity para strings (más preciso que empty_count).

    -- Regularidad temporal (solo columnas date/timestamp)
    weekday_ratio        DOUBLE PRECISION, -- Ratio de fechas que caen en día hábil Lun–Vie. NULL para no-fechas.

    -- Distribución de valores — Uniqueness refinada (columnas con distinct_count ≤ 10.000)
    entropy_score        DOUBLE PRECISION, -- Entropía de Shannon normalizada H∈[0,1]. 0=concentración máxima, 1=distribución uniforme. NULL si distinct_count>10.000 o =1.

    -- ── Dimensiones DAMA-DMBOK2 Chapter 13 ───────────────────────────────────
    -- Ratio 0.0–1.0 (1.0 = calidad perfecta en esa dimensión).
    -- NULL indica que la dimensión no es medible automáticamente para ese tipo de columna.

    dama_completeness    DOUBLE PRECISION, -- Completeness: proporción de valores no-nulos. Aplica a TODAS las columnas.
    dama_uniqueness      DOUBLE PRECISION, -- Uniqueness: distinct_count / non_null_count. Aplica a TODAS las columnas.
    dama_validity        DOUBLE PRECISION, -- Validity: strings=legit_ratio; float=1−nan_rate; int/date/bool=1.0; NULL si tipo no aplica.
    dama_timeliness      DOUBLE PRECISION, -- Timeliness: % de valores con antigüedad < TIMEDELTA_HOURS (default 48h). Solo date/timestamp.
    dama_reasonability   DOUBLE PRECISION, -- Reasonability: 1 − outlier_rate (método Tukey IQR). Solo numéricos y fechas con IQR > 0.
    dama_consistency     DOUBLE PRECISION, -- Consistency: strings=proporción con patrón estructural dominante; numéricos/fechas=via SodaCore YAML.

    CONSTRAINT pk_profiling_results PRIMARY KEY (run_id, column_name),
    CONSTRAINT fk_profiling_results_run
        FOREIGN KEY (run_id) REFERENCES {schema}.p_control(run_id) ON DELETE CASCADE
);

COMMENT ON TABLE {schema}.profiling_results IS
    'Resultados de profiling por columna. Una fila = una columna evaluada en un run.
     DAMA-DMBOK2 Chapter 13: cubre 5 dimensiones automáticamente (Completeness, Uniqueness,
     Validity, Timeliness, Reasonability). Consistency e Integrity via SodaCore YAML.
     JOIN con p_control: profiling_results.run_id = p_control.run_id.';

-- Estadísticos
COMMENT ON COLUMN {schema}.profiling_results.run_id IS
    'FK hacia p_control.run_id. Identifica a qué ejecución pertenece esta fila.';
COMMENT ON COLUMN {schema}.profiling_results.null_count IS
    'Conteo absoluto de valores NULL. Complementa dama_completeness (null_count / row_count = null_rate).';
COMMENT ON COLUMN {schema}.profiling_results.distinct_count IS
    'Valores únicos en la columna (sin contar NULLs). Base del cálculo de Uniqueness.';
COMMENT ON COLUMN {schema}.profiling_results.nan_count IS
    'Solo float/double. NaN (Not a Number) es distinto de NULL: representa un cálculo inválido
     (ej: 0.0/0.0, sqrt(-1)). Su presencia indica corrupción en el proceso que generó los datos.';
COMMENT ON COLUMN {schema}.profiling_results.outlier_count IS
    'Outliers por el método de Tukey (IQR). Un valor es outlier si cae fuera de
     [Q1 − 1.5×IQR, Q3 + 1.5×IQR]. Base del cálculo de dama_reasonability.';
COMMENT ON COLUMN {schema}.profiling_results.min_value IS
    'Valor mínimo como texto. Para numéricos: valor numérico real. Para fechas: ISO 8601.
     NULL para columnas string (usar min_length en su lugar).';
COMMENT ON COLUMN {schema}.profiling_results.iqr IS
    'Rango Intercuartil = Q3 − Q1. Mide la dispersión del 50% central de los datos.
     IQR ≈ 0 indica baja variabilidad; IQR muy alto sugiere alta dispersión o outliers.';

-- Dimensiones DAMA
COMMENT ON COLUMN {schema}.profiling_results.dama_completeness IS
    'DAMA Completeness (Chapter 13): proporción de valores no-nulos = (row_count − null_count) / row_count.
     1.0 = ningún NULL; 0.0 = todo NULL. Fuente: Cuallee is_complete() pass_rate.';
COMMENT ON COLUMN {schema}.profiling_results.dama_uniqueness IS
    'DAMA Uniqueness (Chapter 13): proporción de registros sin duplicados.
     1.0 = todos los valores son únicos; 0.0 = todos duplicados. Fuente: Cuallee is_unique() pass_rate.';
COMMENT ON COLUMN {schema}.profiling_results.dama_validity IS
    'DAMA Validity (Chapter 13): conformidad con el dominio de valores esperado.
     - string: % de valores con longitud ≥ 1 (no vacíos). Fuente: Cuallee has_min_length(1).
     - float/double: 1.0 − (nan_count / non_null_count). NaN = valor inválido.
     - int/bigint/date/timestamp: siempre 1.0 (Spark enforces tipo en carga).';
COMMENT ON COLUMN {schema}.profiling_results.dama_timeliness IS
    'DAMA Timeliness (Chapter 13): proporción de valores con antigüedad < 48h (umbral configurable).
     Solo aplica a columnas date y timestamp. NULL para otros tipos.
     Fuente: Cuallee is_fresh(timedelta(hours=48)) pass_rate.
     Nota: el umbral de 48h es un default; definir umbrales específicos en checks/{schema}_{tabla}.yml.';
COMMENT ON COLUMN {schema}.profiling_results.dama_reasonability IS
    'DAMA Reasonability (Chapter 13): grado en que los valores siguen una distribución esperada.
     Calculado como 1.0 − (outlier_count / non_null_count) usando cercas de Tukey.
     1.0 = sin outliers; valores bajos indican distribución anómala o datos corruptos.
     Solo aplica a columnas numéricas. NULL para string/date.';
COMMENT ON COLUMN {schema}.profiling_results.dama_consistency IS
    'DAMA Consistency (Chapter 13): conformidad con reglas de negocio y relaciones cross-columna.
     NULL por defecto — requiere configuración manual en checks/{schema}_{tabla}.yml (SodaCore YAML).
     Ejemplos de reglas: "si status=closed entonces close_date IS NOT NULL",
     "values in (customer_id) must exist in customers (id)".';

-- Índice para búsquedas por run (join frecuente)
CREATE INDEX IF NOT EXISTS idx_profiling_results_run
    ON {schema}.profiling_results (run_id);


-- -----------------------------------------------------------------------------
-- autodiagnosis_results: Análisis LLM + sugerencias de reglas por ejecución
-- Generado por analyze.py (llama-cpp-python) post-profiling
-- Una fila por ejecución de análisis IA (puede haber varios por run_id si se re-analiza)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS {schema}.autodiagnosis_results (

    id                   BIGSERIAL        PRIMARY KEY,

    -- Trazabilidad
    run_id               VARCHAR          NOT NULL,   -- FK → p_control.run_id
    source_id            BIGINT           NOT NULL,   -- ID de bq_internal.source_field.source_id
    analysis_date        TIMESTAMPTZ      NOT NULL DEFAULT NOW(),
    model_used           VARCHAR,                     -- Nombre/path del modelo GGUF utilizado

    -- ── Salida estructurada del LLM ───────────────────────────────────────────
    -- rule_suggestions: cada regla sugerida vive como fila en autodiagnosis_details
    -- findings: cada hallazgo vive como fila en autodiagnosis_findings
    suggested_sodacl     TEXT,            -- YAML SodaCL listo para usar en checks/{schema}_{tabla}.yml
    overall_summary      TEXT,            -- Resumen narrativo del análisis de calidad

    -- ── Regla principal identificada ─────────────────────────────────────────
    rule_name            TEXT,            -- Nombre corto de la regla principal sugerida por el LLM
    rule_description     TEXT,            -- Descripción narrativa de la regla principal

    -- ── Métricas de volumen ───────────────────────────────────────────────────
    column_count         INTEGER,                    -- Número de columnas evaluadas en la tabla
    row_count            BIGINT,                     -- Número de registros evaluados (o tamaño de muestra)
    data_count           BIGINT,                     -- Total de celdas evaluadas = row_count × column_count

    -- ── Metadata de ejecución del modelo ─────────────────────────────────────
    prompt_tokens        INTEGER,         -- Tokens del prompt enviado al modelo
    completion_tokens    INTEGER,         -- Tokens generados por el modelo
    analysis_duration    DOUBLE PRECISION,-- Duración total del análisis LLM en segundos

    -- ── Trazabilidad de fuente ────────────────────────────────────────────────
    source_name          TEXT,            -- Nombre completo de la fuente (ej: tenant_data.clientes_cuentas.cuit)

    CONSTRAINT fk_autodiagnosis_ejecucion
        FOREIGN KEY (run_id) REFERENCES {schema}.p_control(run_id) ON DELETE CASCADE
);

COMMENT ON TABLE {schema}.autodiagnosis_results IS
    'Resultados del análisis inteligente (LLM) post-profiling. Una fila = un análisis IA sobre un run.
     El LLM lee profiling_results + source_field.metadata y genera:
     - rule_name / rule_description: identificación directa de la regla principal
     - suggested_sodacl: YAML listo para copiar a checks/{schema}_{tabla}.yml
     - overall_summary: resumen narrativo del análisis completo
     Las sugerencias de reglas (1-N por run) viven en autodiagnosis_details.
     Los hallazgos (1-N por run) viven en autodiagnosis_findings.
     JOIN con p_control: autodiagnosis_results.run_id = p_control.run_id.';

COMMENT ON COLUMN {schema}.autodiagnosis_results.run_id IS
    'FK hacia p_control.run_id. Identifica a qué ejecución de profiling pertenece este análisis.';
COMMENT ON COLUMN {schema}.autodiagnosis_results.source_id IS
    'ID de bq_internal.source_field que identifica la fuente de datos analizada.';
COMMENT ON COLUMN {schema}.autodiagnosis_results.model_used IS
    'Nombre del modelo GGUF utilizado (ej: Qwen2.5-3B-Instruct-Q4_K_M.gguf).
     Permite rastrear qué versión del modelo generó cada análisis.';
COMMENT ON COLUMN {schema}.autodiagnosis_results.rule_name IS
    'Nombre corto y descriptivo asignado por el LLM a la regla principal o al conjunto de reglas del análisis.
     Si no existe una regla previa, el modelo genera un nombre apropiado basado en los hallazgos
     (ej: "Validacion_Nulos_Criticos", "Check_Rango_Fecha_Pedido"). Permite búsqueda y filtrado directo.';
COMMENT ON COLUMN {schema}.autodiagnosis_results.rule_description IS
    'Descripción narrativa de la regla o conjunto de reglas sugeridas: qué columnas cubre,
     qué dimensión DAMA valida, y por qué es relevante para la calidad del dataset.';
COMMENT ON COLUMN {schema}.autodiagnosis_results.suggested_sodacl IS
    'YAML SodaCL completo generado por el LLM. Puede copiarse directamente a
     checks/{schema}_{tabla}.yml para activar los checks en la siguiente ejecución de profiling.';
COMMENT ON COLUMN {schema}.autodiagnosis_results.overall_summary IS
    'Resumen narrativo general del análisis de calidad del dataset completo.';

-- Índice para búsquedas por fuente (consulta frecuente desde la API)
CREATE INDEX IF NOT EXISTS idx_autodiagnosis_fuente
    ON {schema}.autodiagnosis_results (source_id);

-- Índice para búsquedas por ejecución
CREATE INDEX IF NOT EXISTS idx_autodiagnosis_ejecucion
    ON {schema}.autodiagnosis_results (run_id);


-- -----------------------------------------------------------------------------
-- autodiagnosis_details: Una fila por sugerencia de regla del LLM
-- Explota rule_suggestions de autodiagnosis_results en filas individuales,
-- enriquecidas con failed_count y muestras de valores fallidos.
--
-- Columnas NO incluidas por ser obtenibles via JOIN:
--   source_name  → p_control.table_name  (JOIN run_id)
--   row_count    → p_control.row_count   (JOIN run_id)
--   analysis_date → autodiagnosis_results.analysis_date (JOIN run_id)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS {schema}.autodiagnosis_details (

    id                  BIGSERIAL        PRIMARY KEY,

    -- ── Trazabilidad ──────────────────────────────────────────────────────────
    run_id              VARCHAR          NOT NULL,   -- FK → p_control.run_id
    source_id           BIGINT,                      -- ID de bq_internal.source_field.source_id

    -- ── Identificación de la regla ────────────────────────────────────────────
    column_name         VARCHAR,                     -- Columna evaluada ("__table__" para reglas de tabla completa)
    rule_name           VARCHAR,                     -- Nombre de la regla asignado por el LLM
    rule_id             TEXT             NOT NULL,   -- Slug derivado de check_expression (primeros 80 chars sin espacios)
    dimension           VARCHAR,                     -- Dimensión DAMA: COMPLETENESS | UNIQUENESS | VALIDITY | TIMELINESS | REASONABILITY | CONSISTENCY | INTEGRITY
    severity            VARCHAR,                     -- Severidad: HIGH | MEDIUM | LOW
    outcome             TEXT             NOT NULL DEFAULT 'AI_DETECTED',  -- Resultado del análisis
    failure_type        VARCHAR,                     -- Tipo de falla mapeado desde dimension (ej: "Completeness", "Accuracy")

    -- ── Métrica de falla ──────────────────────────────────────────────────────
    -- failed_value: las muestras de valores fallidos viven en autodiagnosis_failed_samples
    failed_count        BIGINT           NOT NULL DEFAULT 0,   -- Número absoluto de registros que fallan la regla
    failed_percent      DOUBLE PRECISION NOT NULL DEFAULT 0.0, -- Porcentaje de registros fallidos = failed_count / p_control.row_count * 100

    -- ── Detalle de la regla ───────────────────────────────────────────────────
    check_expression    TEXT,                        -- Expresión SodaCL lista para usar (ej: "- missing_count(col) = 0")
    rationale           TEXT,                        -- Justificación del LLM para esta regla
    ai_summary          TEXT,                        -- Hallazgo del LLM para esta columna específica
    ai_confidence       VARCHAR,                     -- Confianza del LLM: "high" | "medium" | "low"

    -- ── Trazabilidad de fuente ────────────────────────────────────────────────
    source_name         TEXT,                        -- Nombre completo de la fuente evaluada

    CONSTRAINT fk_autodiagnosis_details_run
        FOREIGN KEY (run_id) REFERENCES {schema}.p_control(run_id) ON DELETE CASCADE
);

COMMENT ON TABLE {schema}.autodiagnosis_details IS
    'Detalle por regla del análisis LLM. Una fila = una sugerencia de regla generada por el LLM.
     Enriquece cada regla con failed_count derivado de profiling stats.
     Las muestras de valores fallidos viven en autodiagnosis_failed_samples (JOIN detail_id).
     JOIN con p_control via run_id para obtener: table_name, row_count, profiling_date.
     JOIN con autodiagnosis_results via run_id para el contexto completo del análisis.';

COMMENT ON COLUMN {schema}.autodiagnosis_details.column_name IS
    'Columna de la tabla fuente a la que aplica esta regla. "__table__" indica regla de nivel tabla (ej: integridad referencial).';
COMMENT ON COLUMN {schema}.autodiagnosis_details.rule_id IS
    'Slug único de la regla derivado de los primeros 80 caracteres del check_expression, sin espacios ni saltos de línea.';
COMMENT ON COLUMN {schema}.autodiagnosis_details.dimension IS
    'Dimensión DAMA-DMBOK2 que evalúa esta regla. Valores: COMPLETENESS, UNIQUENESS, VALIDITY, TIMELINESS, REASONABILITY, CONSISTENCY, INTEGRITY.';
COMMENT ON COLUMN {schema}.autodiagnosis_details.failed_count IS
    'Número absoluto de registros que no satisfacen la regla, calculado a partir de las estadísticas de profiling_results
     o mediante consulta directa a la tabla fuente (para COMPLETENESS, REASONABILITY, VALIDITY).';
COMMENT ON COLUMN {schema}.autodiagnosis_details.failed_percent IS
    'Porcentaje de registros fallidos = (failed_count / p_control.row_count) × 100. Facilita comparación entre tablas de distinto volumen.';
COMMENT ON COLUMN {schema}.autodiagnosis_details.check_expression IS
    'Expresión SodaCL generada por el LLM, lista para copiar a checks/{schema}_{tabla}.yml.';
COMMENT ON COLUMN {schema}.autodiagnosis_details.ai_confidence IS
    'Confianza del LLM en la relevancia de esta regla, mapeada desde severity: HIGH→"high", MEDIUM→"medium", LOW→"low".';

-- Índice principal: filtrado por run + columna (join frecuente)
CREATE INDEX IF NOT EXISTS idx_autodiagnosis_details_run
    ON {schema}.autodiagnosis_details (run_id);

-- Índice para filtrado por fuente sin pasar por autodiagnosis_results
CREATE INDEX IF NOT EXISTS idx_autodiagnosis_details_source
    ON {schema}.autodiagnosis_details (source_id);

-- Índice para filtrado por severidad (dashboards de priorización)
CREATE INDEX IF NOT EXISTS idx_autodiagnosis_details_severity
    ON {schema}.autodiagnosis_details (severity);


-- -----------------------------------------------------------------------------
-- autodiagnosis_findings: Hallazgos del LLM — una fila por hallazgo por ejecución
-- Explota findings de la respuesta LLM en filas individuales.
-- Separado de autodiagnosis_results para evitar JSONB y permitir filtrado directo.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS {schema}.autodiagnosis_findings (

    id           BIGSERIAL        PRIMARY KEY,

    -- ── Trazabilidad ──────────────────────────────────────────────────────────
    run_id       VARCHAR          NOT NULL,   -- FK → p_control.run_id
    source_id    BIGINT,                      -- ID de bq_internal.source_field.source_id

    -- ── Identificación del hallazgo ───────────────────────────────────────────
    column_name  VARCHAR,                     -- Columna afectada ("__table__" para hallazgos de tabla completa)
    severity     VARCHAR,                     -- HIGH | MEDIUM | LOW

    -- ── Contenido del hallazgo ────────────────────────────────────────────────
    finding      TEXT,                        -- Descripción del problema de calidad detectado (en español)
    recommendation TEXT,                      -- Recomendación accionable para remediar el problema (en español)

    -- ── Trazabilidad de fuente ────────────────────────────────────────────────
    source_name  TEXT,                        -- Nombre completo de la fuente evaluada

    CONSTRAINT fk_autodiagnosis_findings_run
        FOREIGN KEY (run_id) REFERENCES {schema}.p_control(run_id) ON DELETE CASCADE
);

COMMENT ON TABLE {schema}.autodiagnosis_findings IS
    'Hallazgos del LLM por columna. Una fila = un hallazgo de autodiagnosis_results (antes findings JSONB).
     Permite filtrado directo por columna, severidad o run sin parsear JSONB.
     JOIN con p_control: autodiagnosis_findings.run_id = p_control.run_id.';

COMMENT ON COLUMN {schema}.autodiagnosis_findings.column_name IS
    'Columna de la tabla fuente a la que aplica este hallazgo. "__table__" indica hallazgo a nivel tabla.';
COMMENT ON COLUMN {schema}.autodiagnosis_findings.severity IS
    'Severidad del hallazgo: HIGH | MEDIUM | LOW. Igual escala que autodiagnosis_details.severity.';
COMMENT ON COLUMN {schema}.autodiagnosis_findings.finding IS
    'Descripción concisa del problema de calidad detectado, en español. Generado por el LLM.';
COMMENT ON COLUMN {schema}.autodiagnosis_findings.recommendation IS
    'Recomendación accionable para remediar o monitorear el problema, en español. Incluye CTA Blooquality.';

CREATE INDEX IF NOT EXISTS idx_autodiagnosis_findings_run
    ON {schema}.autodiagnosis_findings (run_id);

CREATE INDEX IF NOT EXISTS idx_autodiagnosis_findings_source
    ON {schema}.autodiagnosis_findings (source_id);

CREATE INDEX IF NOT EXISTS idx_autodiagnosis_findings_severity
    ON {schema}.autodiagnosis_findings (severity);


-- -----------------------------------------------------------------------------
-- autodiagnosis_failed_samples: Muestras de valores fallidos por regla
-- Explota failed_value de autodiagnosis_details en filas individuales.
-- Máximo 10 muestras por regla (hereda el límite de _fetch_failed_samples).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS {schema}.autodiagnosis_failed_samples (

    id           BIGSERIAL        PRIMARY KEY,

    -- ── Trazabilidad ──────────────────────────────────────────────────────────
    detail_id    BIGINT           NOT NULL,   -- FK → autodiagnosis_details.id
    run_id       VARCHAR          NOT NULL,   -- FK → p_control.run_id (desnormalizado para joins rápidos)

    -- ── Muestra ───────────────────────────────────────────────────────────────
    sample_value TEXT,                        -- Valor fallido como texto (ej: "NULL ×5", "123.4", "valor(×3)")

    CONSTRAINT fk_failed_samples_detail
        FOREIGN KEY (detail_id) REFERENCES {schema}.autodiagnosis_details(id) ON DELETE CASCADE
);

COMMENT ON TABLE {schema}.autodiagnosis_failed_samples IS
    'Muestras de valores fallidos por regla sugerida. Una fila = un valor de muestra (antes failed_value JSONB).
     Máximo 10 filas por detail_id. Formato del sample_value varía según dimensión:
     COMPLETENESS → "NULL ×N"; UNIQUENESS → "valor(×N)"; REASONABILITY → valor numérico; VALIDITY → cadena vacía/whitespace.
     JOIN con autodiagnosis_details: autodiagnosis_failed_samples.detail_id = autodiagnosis_details.id.';

COMMENT ON COLUMN {schema}.autodiagnosis_failed_samples.detail_id IS
    'FK hacia autodiagnosis_details.id. Identifica a qué regla pertenecen estas muestras.';
COMMENT ON COLUMN {schema}.autodiagnosis_failed_samples.sample_value IS
    'Representación textual del valor fallido. Para COMPLETENESS indica solo el conteo (no hay valor real).';

CREATE INDEX IF NOT EXISTS idx_failed_samples_detail
    ON {schema}.autodiagnosis_failed_samples (detail_id);

CREATE INDEX IF NOT EXISTS idx_failed_samples_run
    ON {schema}.autodiagnosis_failed_samples (run_id);


-- -----------------------------------------------------------------------------
-- profiling_correlation_results: Correlaciones de Pearson entre pares de columnas numéricas
-- Solo pares con |r| >= 0.5. Una fila por par por ejecución.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS {schema}.profiling_correlation_results (
    run_id          VARCHAR          NOT NULL,  -- FK → p_control.run_id
    column_a        VARCHAR          NOT NULL,  -- Primera columna del par
    column_b        VARCHAR          NOT NULL,  -- Segunda columna del par
    pearson_r       DOUBLE PRECISION,           -- Coeficiente de correlación de Pearson (-1 a 1)
    abs_r           DOUBLE PRECISION,           -- ABS(pearson_r) — para ordenar por intensidad

    CONSTRAINT pk_correlation PRIMARY KEY (run_id, column_a, column_b),
    CONSTRAINT fk_correlation FOREIGN KEY (run_id)
        REFERENCES {schema}.p_control(run_id) ON DELETE CASCADE
);

COMMENT ON TABLE {schema}.profiling_correlation_results IS
    'Correlaciones de Pearson entre pares de columnas numéricas. Una fila = un par (|r| ≥ 0.5).
     Solo se persisten correlaciones significativas para evitar ruido.
     JOIN con p_control: profiling_correlation_results.run_id = p_control.run_id.';

COMMENT ON COLUMN {schema}.profiling_correlation_results.pearson_r IS
    'Coeficiente de Pearson r ∈ [-1, 1]. Positivo = correlación directa, negativo = inversa.
     |r| ≥ 0.9: correlación muy fuerte (posibles columnas redundantes).
     |r| ≥ 0.7: correlación fuerte. |r| ≥ 0.5: correlación moderada (umbral mínimo persistido).';

COMMENT ON COLUMN {schema}.profiling_correlation_results.abs_r IS
    'Valor absoluto de pearson_r. Permite ordenar por intensidad sin considerar signo.';

CREATE INDEX IF NOT EXISTS idx_correlation_run
    ON {schema}.profiling_correlation_results (run_id);

CREATE INDEX IF NOT EXISTS idx_correlation_abs_r
    ON {schema}.profiling_correlation_results (run_id, abs_r DESC);


-- =============================================================================
-- MIGRACIONES — ejecutar solo en tablas existentes (no en deployments nuevos)
-- =============================================================================

-- v1.1 — Métricas de validez avanzada (is_legit, is_positive, is_on_weekday)
-- Ejecutar si profiling_results ya existe y no tiene estas columnas:
--
-- ALTER TABLE {schema}.profiling_results
--     ADD COLUMN IF NOT EXISTS positive_ratio  DOUBLE PRECISION,
--     ADD COLUMN IF NOT EXISTS legit_count     BIGINT,
--     ADD COLUMN IF NOT EXISTS nulllike_count  BIGINT,
--     ADD COLUMN IF NOT EXISTS legit_ratio     DOUBLE PRECISION,
--     ADD COLUMN IF NOT EXISTS weekday_ratio   DOUBLE PRECISION;

-- v1.2 — Entropía de Shannon por columna (BACKLOG-02)
-- Ejecutar si profiling_results ya existe y no tiene esta columna:
--
-- ALTER TABLE {schema}.profiling_results
--     ADD COLUMN IF NOT EXISTS entropy_score DOUBLE PRECISION;

-- v1.3 — Correlaciones inter-columna (BACKLOG-01)
-- Nueva tabla — ejecutar en deployments existentes:
--
-- CREATE TABLE IF NOT EXISTS {schema}.profiling_correlation_results (
--     run_id      VARCHAR          NOT NULL,
--     column_a    VARCHAR          NOT NULL,
--     column_b    VARCHAR          NOT NULL,
--     pearson_r   DOUBLE PRECISION,
--     abs_r       DOUBLE PRECISION,
--     CONSTRAINT pk_correlation PRIMARY KEY (run_id, column_a, column_b),
--     CONSTRAINT fk_correlation FOREIGN KEY (run_id)
--         REFERENCES {schema}.p_control(run_id) ON DELETE CASCADE
-- );
-- CREATE INDEX IF NOT EXISTS idx_correlation_run  ON {schema}.profiling_correlation_results (run_id);
-- CREATE INDEX IF NOT EXISTS idx_correlation_abs_r ON {schema}.profiling_correlation_results (run_id, abs_r DESC);

-- v1.4 — Normalización de JSONB: findings y failed_value como tablas propias
-- Ejecutar en deployments existentes que ya tienen autodiagnosis_results y autodiagnosis_details:
--
-- PASO 1: crear nuevas tablas (idempotente — usa IF NOT EXISTS)
-- (incluidas en el CREATE TABLE IF NOT EXISTS del schema completo arriba)
--
-- PASO 2: migrar datos existentes
--
-- -- Migrar findings → autodiagnosis_findings
-- INSERT INTO {schema}.autodiagnosis_findings (run_id, source_id, column_name, severity, finding, recommendation, source_name)
-- SELECT
--     r.run_id,
--     r.source_id,autodiagnosis_details
--     f->>'column'         AS column_name,
--     f->>'severity'       AS severity,
--     f->>'finding'        AS finding,
--     f->>'recommendation' AS recommendation,
--     r.source_name
-- FROM {schema}.autodiagnosis_results r
-- CROSS JOIN LATERAL jsonb_array_elements(r.findings) AS f
-- WHERE r.findings IS NOT NULL AND jsonb_typeof(r.findings) = 'array';
--
-- -- Migrar failed_value → autodiagnosis_failed_samples
-- INSERT INTO {schema}.autodiagnosis_failed_samples (detail_id, run_id, sample_value)
-- SELECT
--     d.id,
--     d.run_id,
--     v.value #>> '{}'   AS sample_value
-- FROM {schema}.autodiagnosis_details d
-- CROSS JOIN LATERAL jsonb_array_elements(d.failed_value) AS v
-- WHERE d.failed_value IS NOT NULL AND jsonb_typeof(d.failed_value) = 'array';
--
-- PASO 3: eliminar columnas JSONB (solo después de verificar la migración)
--
-- ALTER TABLE {schema}.autodiagnosis_results
--     DROP COLUMN IF EXISTS rule_suggestions,
--     DROP COLUMN IF EXISTS findings;
--
-- ALTER TABLE {schema}.autodiagnosis_details
--     DROP COLUMN IF EXISTS failed_value;

