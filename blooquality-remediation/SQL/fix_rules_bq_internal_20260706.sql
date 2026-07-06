-- ============================================================================
-- Auditoría de reglas bq_internal.rule (demo_bq2) — 2026-07-06
-- Metodología: cada expresión se probó empíricamente vía Spark SQL real
-- (spark.sql, no pushdown a Postgres) contra una muestra de las tablas reales
-- en tenant_data, sustituyendo _FIELD_ por el nombre real de columna — el
-- mismo mecanismo que usa DataRemediator._build_predicate() en producción.
--
-- Cobertura: 611 pares (regla, campo) sobre 205 reglas FieldRule distintas
-- (de las 229 activas totales — ver nota sobre 18 reglas huérfanas al final).
-- Resultado: 597 PASS, 14 FAIL reales → 8 corregidas aquí + 4 reclasificadas
-- como "función inexistente" (mismo problema que las 5 PythonFunRule) + 1
-- error de mapeo tabla/campo (no es un problema de expresión) + 1 duplicado
-- de mapeo ya cubierto arriba.
-- ============================================================================


-- ----------------------------------------------------------------------------
-- SECCIÓN 1 — Correcciones de sintaxis / tipos en reglas FieldRule (8 reglas)
-- ----------------------------------------------------------------------------

-- id 8 — 1M_CHK_ORDER_DOW_RANGE (tabla_inventarios_1m.order_dow)
-- Error: "CAST _FIELD_ BETWEEN 0 AND 5" — CAST sin paréntesis ni tipo destino,
-- error de sintaxis Spark SQL (PARSE_SYNTAX_ERROR at or near 'BETWEEN').
-- order_dow es character varying con valores tipo '3.0' → TRY_CAST AS DOUBLE
-- (no INT/BIGINT, que fallaría en valores decimales-como-string).
UPDATE bq_internal.rule
SET expression = 'TRY_CAST(_FIELD_ AS DOUBLE) BETWEEN 0 AND 5'
WHERE id = 8;

-- id 9 — 1M_CHK_GROSS_MARGIN_CONSISTENCY (tabla_inventarios_1m.gross_margin_pct)
-- Error: aritmética (unit_price_usd - unit_cost_usd) sobre columnas STRING
-- sin CAST (DATATYPE_MISMATCH.BINARY_OP_WRONG_TYPE). Todas character varying.
UPDATE bq_internal.rule
SET expression = 'ABS(CAST(_FIELD_ AS DOUBLE) - (((CAST(unit_price_usd AS DOUBLE) - CAST(unit_cost_usd AS DOUBLE)) / CAST(unit_price_usd AS DOUBLE)) * 100)) < 0.05'
WHERE id = 9;

-- id 10 — 1M_CHK_STOCK_VALUE_MATH (tabla_inventarios_1m.stock_value_usd)
-- Error: (on_hand_quantity * unit_cost_usd) sobre STRING sin CAST.
UPDATE bq_internal.rule
SET expression = 'ABS(CAST(_FIELD_ AS DOUBLE) - (CAST(on_hand_quantity AS DOUBLE) * CAST(unit_cost_usd AS DOUBLE))) < 0.01'
WHERE id = 10;

-- id 15 — 1M_CHK_DAYS_SINCE_PRIOR_MAX (tabla_inventarios_1m.days_since_prior_order)
-- Error: BETWEEN sin CAST infiere BIGINT por los literales 0/180; falla con
-- valores '8.0' (CAST_INVALID_INPUT). TRY_CAST AS DOUBLE tolera el formato.
UPDATE bq_internal.rule
SET expression = '_FIELD_ IS NULL OR TRY_CAST(_FIELD_ AS DOUBLE) BETWEEN 0 AND 180'
WHERE id = 15;

-- id 23 — 1M_CHK_PRODUCT_REORDER_RATE_MATH (tabla_inventarios_1m.product_reorder_rate)
-- Error: división (product_reorder_count / product_total_transactions) y la
-- comparación "> 0" sobre columnas STRING sin CAST.
UPDATE bq_internal.rule
SET expression = 'CAST(product_total_transactions AS DOUBLE) > 0 AND ABS(CAST(_FIELD_ AS DOUBLE) - (CAST(product_reorder_count AS DOUBLE) / CAST(product_total_transactions AS DOUBLE))) < 0.01'
WHERE id = 23;

-- id 148 — 50M_fld_attribute_high_cardinality_leak (datos_financieros_y_seguros_salud_50m.atributo_1)
-- Error: usa el placeholder _TABLE_ (sintaxis de regla a nivel de tabla), que
-- NO se sustituye para reglas FieldRule (solo _FIELD_ se reemplaza) — Spark
-- intenta resolver "_TABLE_" como nombre de tabla literal y falla
-- (TABLE_OR_VIEW_NOT_FOUND). Reescrita como ventana sobre toda la muestra sin
-- necesitar auto-referencia a la tabla. Nota: COUNT(DISTINCT ...) OVER () no
-- es soportado por Spark (DISTINCT_WINDOW_FUNCTION_UNSUPPORTED) — se usa
-- SIZE(COLLECT_SET(...)) OVER () en su lugar, semánticamente equivalente.
UPDATE bq_internal.rule
SET expression = 'SIZE(COLLECT_SET(_FIELD_) OVER ()) <= 1000'
WHERE id = 148;

-- id 162 — RECAUDO_FISCAL_2K_2M_RECALC_TOTAL_RECAUDO (recaudo_fiscal_2m/r2000.total_recaudo)
-- Error: suma (recaudo_vac_ss + recaudo_vac_cs + recaudo_van_ss + recaudo_van_cs)
-- sobre columnas STRING sin CAST, en dos lugares del CASE (comparación y
-- resultado). Se castea cada sumando a BIGINT, igual que ya hace el lado
-- izquierdo de la comparación original.
UPDATE bq_internal.rule
SET expression = 'CASE WHEN recaudo_vac_ss IS NULL OR recaudo_vac_cs IS NULL OR recaudo_van_ss IS NULL OR recaudo_van_cs IS NULL THEN _FIELD_ WHEN ABS(CAST(regexp_replace(regexp_replace(COALESCE(CAST(_FIELD_ AS STRING), ''0''), ''[$]'', ''''), ''\.'', '''') AS BIGINT) - (CAST(recaudo_vac_ss AS BIGINT) + CAST(recaudo_vac_cs AS BIGINT) + CAST(recaudo_van_ss AS BIGINT) + CAST(recaudo_van_cs AS BIGINT))) > 0 THEN CAST(CAST(recaudo_vac_ss AS BIGINT) + CAST(recaudo_vac_cs AS BIGINT) + CAST(recaudo_van_ss AS BIGINT) + CAST(recaudo_van_cs AS BIGINT) AS STRING) ELSE _FIELD_ END'
WHERE id = 162;

-- id 202 — SABER_11_10K_10M_COMPLETE_PUNT_GLOBAL (tabla_saber11_resultados_10m/r10000.punt_global)
-- Error: suma de 5 columnas de puntaje (todas STRING) sin CAST. El resultado
-- se castea de vuelta a STRING para ser consistente con las demás ramas del
-- CASE (que retornan _FIELD_, un valor STRING).
UPDATE bq_internal.rule
SET expression = 'CASE WHEN _FIELD_ IS NOT NULL THEN _FIELD_ WHEN punt_ingles IS NULL OR punt_matematicas IS NULL OR punt_sociales_ciudadanas IS NULL OR punt_c_naturales IS NULL OR punt_lectura_critica IS NULL THEN _FIELD_ ELSE CAST(CAST(punt_ingles AS DOUBLE) + CAST(punt_matematicas AS DOUBLE) + CAST(punt_sociales_ciudadanas AS DOUBLE) + CAST(punt_c_naturales AS DOUBLE) + CAST(punt_lectura_critica AS DOUBLE) AS STRING) END'
WHERE id = 202;


-- ----------------------------------------------------------------------------
-- SECCIÓN 2 — Reglas que llaman funciones Python inexistentes (9 reglas)
-- ----------------------------------------------------------------------------
-- Ninguna de estas funciones existe en app/services/custom_functions.py. Para
-- las 5 PythonFunRule (52-56), el dispatcher real (app/remediation.py:556,
-- execute_python_fun_rules) SOLO reconoce el string exacto "check_field_duplicates"
-- (sin paréntesis/argumentos) — cualquier otro valor cae en un warning
-- silencioso, no ejecuta nada. Las ids 57/58/59 tienen el mismo problema de
-- fondo (función inexistente) pero están tipificadas como FieldRule con una
-- sintaxis de llamada a función + argumento entre corchetes que ni siquiera
-- es SQL válido (PARSE_SYNTAX_ERROR / UNRESOLVED_ROUTINE al probarlas). Se
-- desactivan las 9 con la misma lógica: no se puede "corregir" la sintaxis de
-- algo que no tiene implementación real — se requiere decisión de producto
-- (implementar la función o eliminar la regla) antes de reactivarlas.

UPDATE bq_internal.rule
SET status = 'INACTIVE',
    description = COALESCE(description || ' | ', '') || 'AUTO: desactivada 2026-07-06 — expresión llama a check_composite_key_duplicates(_FIELD_), que no existe en app/services/custom_functions.py. El dispatcher real solo reconoce "check_field_duplicates" (sin argumentos). Requiere implementar la función o reescribir la regla antes de reactivar.'
WHERE id = 52;

UPDATE bq_internal.rule
SET status = 'INACTIVE',
    description = COALESCE(description || ' | ', '') || 'AUTO: desactivada 2026-07-06 — expresión llama a check_spark_data_skew_dept(_FIELD_,0.40), que no existe en app/services/custom_functions.py. Requiere implementar la función antes de reactivar.'
WHERE id = 53;

UPDATE bq_internal.rule
SET status = 'INACTIVE',
    description = COALESCE(description || ' | ', '') || 'AUTO: desactivada 2026-07-06 — expresión llama a detect_excessive_nulls_pyspark(_FIELD_,0.95), que no existe en app/services/custom_functions.py. Requiere implementar la función antes de reactivar.'
WHERE id = 54;

UPDATE bq_internal.rule
SET status = 'INACTIVE',
    description = COALESCE(description || ' | ', '') || 'AUTO: desactivada 2026-07-06 — expresión llama a check_file_partition_balance(_FIELD_,3.0), que no existe en app/services/custom_functions.py. Requiere implementar la función antes de reactivar.'
WHERE id = 55;

UPDATE bq_internal.rule
SET status = 'INACTIVE',
    description = COALESCE(description || ' | ', '') || 'AUTO: desactivada 2026-07-06 — expresión llama a check_anomalous_big_record_size(_FIELD_,500), que no existe en app/services/custom_functions.py. Requiere implementar la función antes de reactivar.'
WHERE id = 56;

-- ids 57, 58, 59: tipificadas FieldRule pero con sintaxis de llamada a función
-- (no son SQL/Spark SQL válido — PARSE_SYNTAX_ERROR por el "[...]" al final,
-- o UNRESOLVED_ROUTINE). Mismo tratamiento que 52-56.
UPDATE bq_internal.rule
SET status = 'INACTIVE',
    description = COALESCE(description || ' | ', '') || 'AUTO: desactivada 2026-07-06 — expresión validate_xyz_classification(_FIELD_,[product_demand_variability]) no es Spark SQL válido (la sintaxis [..] no existe) y la función no está implementada. Mismo problema que las PythonFunRule 52-56 aunque esta regla está tipificada FieldRule. Requiere implementar la función o reescribir como SQL antes de reactivar.'
WHERE id = 57;

UPDATE bq_internal.rule
SET status = 'INACTIVE',
    description = COALESCE(description || ' | ', '') || 'AUTO: desactivada 2026-07-06 — expresión detect_anomalous_demand_velocity(_FIELD_) no resuelve como función/rutina en Spark SQL (UNRESOLVED_ROUTINE). Requiere implementar la función o reescribir como SQL antes de reactivar.'
WHERE id = 58;

UPDATE bq_internal.rule
SET status = 'INACTIVE',
    description = COALESCE(description || ' | ', '') || 'AUTO: desactivada 2026-07-06 — expresión detect_cross_channel_anomalies(_FIELD_,[product_new_buyer_rate]) no es Spark SQL válido (la sintaxis [..] no existe) y la función no está implementada. Requiere implementar la función o reescribir como SQL antes de reactivar.'
WHERE id = 59;


-- ============================================================================
-- HALLAZGOS ADICIONALES — fuera del alcance de "corregir expresión", requieren
-- decisión/acción separada. NO incluidos como UPDATE de bq_internal.rule.expression.
-- ============================================================================

-- 1) Regla 163 (RECAUDO_FISCAL_2K_2M_ALIGN_NOM_TIPO_NORMA): la expresión en sí
--    es correcta (PASS contra recaudo_fiscal_2m.nom_tipo_norma). El fallo era
--    por un mapeo erróneo en bq_internal.field_rule_source_field que también
--    la asocia a tabla_construccion_r5000.award_id_piid (tabla de datos de
--    contratación federal EE.UU., sin ninguna columna cod_tipo_norma). Fix
--    real es eliminar esa asociación cruzada, no tocar la expresión:
--
--    DELETE FROM bq_internal.field_rule_source_field
--    WHERE rules_id = 163 AND source_fields_id = 349;

-- 2) SourceRule (ids 1, 6, 28): fuera de alcance por decisión explícita del
--    usuario en esta sesión — no se tocan.

-- 3) 18 reglas FieldRule activas sin ninguna fila en field_rule_source_field
--    (nunca se ejecutan porque no aplican a ningún campo real): id 38 y los
--    ids 235-251 (bloque completo "SECOP_CONTRATOS_10M_*", aparentemente una
--    fuente nueva cuyo wiring de campos nunca se completó). No se puede
--    "corregir la sintaxis" de una regla sin poder probarla contra datos
--    reales — requiere que alguien complete su asociación a source_field
--    antes de poder auditar su expresión.

-- 4) Inconsistencia de modelo de datos: bq_internal.field_rule (discriminador
--    de subtipo, solo columna id) tiene 231 filas, pero solo 229 reglas están
--    tipificadas application_type='FieldRule' en bq_internal.rule. Las 2
--    diferencias son id=52 (application_type='PythonFunRule', activa — ya
--    desactivada arriba) e id=6 (application_type='SourceRule', ya
--    soft-deleted). No requiere acción adicional, pero indica que el
--    discriminador de subtipo puede desincronizarse de application_type.
