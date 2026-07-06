CREATE OR REPLACE FUNCTION validate_data_quality_rules(
    p_source_name VARCHAR,
    p_validation_date DATE
)
RETURNS TABLE (
    rule_id VARCHAR,
    rule_name VARCHAR,
    app_count BIGINT,
    manual_count BIGINT,
    difference BIGINT,
    match_status VARCHAR
) AS $$
DECLARE
    v_schema VARCHAR := 'tenant_data';
    v_app_count BIGINT;
    v_manual_count BIGINT;
    v_is_banca BOOLEAN;
    v_is_proveedor BOOLEAN;
	v_is_proveedor_contrato BOOLEAN;
    v_is_inventarios BOOLEAN;
BEGIN
    -- Determinar si es tabla de clientes o proveedores
    v_is_banca := p_source_name LIKE '%_laft_auditoria';
    v_is_proveedor := p_source_name LIKE '%proveedor';
	v_is_proveedor_contrato := p_source_name LIKE '%contrato';
	v_is_inventarios := p_source_name LIKE '%inventario_total';

    CREATE TEMP TABLE IF NOT EXISTS temp_qa_results (
        rule_id VARCHAR(10),
        rule_name VARCHAR(255),
        app_count BIGINT,
        manual_count BIGINT,
        difference BIGINT,
        match_status VARCHAR(20)
    );
    TRUNCATE TABLE temp_qa_results;

	-- ========================================================================
	-- REGLA 77: VALIDACION NULOS
	-- ========================================================================
	SELECT SUM(failed_count) INTO v_app_count
	FROM bq_results.diagnosis dia
	JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
	WHERE dia.source = p_source_name
	  AND dia.rule_id = '77'
	  AND DATE(dc.timestamp) = p_validation_date;      
	
	EXECUTE format('
	    SELECT COUNT(*) 
	    FROM %I.%I t
	    WHERE EXISTS (
	        SELECT 1 
	        FROM jsonb_each_text(to_jsonb(t)) AS e(key, value)
	        WHERE value IS NULL OR TRIM(value) = ''''
	    )
	', v_schema, p_source_name) INTO v_manual_count;

	INSERT INTO temp_qa_results VALUES (
	    '77', 
	    'Validación de nulos y vacíos',
	    v_app_count, 
	    v_manual_count, 
	    ABS(v_app_count - v_manual_count),
	    CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
	);

	--========================================================================
    -- REGLA 82: Consistencia en valor entrada (INVENTARIOS)
    -- ========================================================================
    IF v_is_inventarios THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '82'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE tipo_movimiento = ''ENTRADA''  
              AND cantidad <= 0
        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '82', 'Consistencia en valor entrada',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;
	--========================================================================
    -- REGLA 83: Consistencia en valor salida (INVENTARIOS)
    -- ========================================================================
    IF v_is_inventarios THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '83'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE tipo_movimiento = ''SALIDA''  
              AND stock_resultante < 0
        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '83', 'Consistencia en valor salida',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;
	--========================================================================
    -- REGLA 81: Validacion cantidad (INVENTARIOS)
    -- ========================================================================
    IF v_is_inventarios THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '81'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE cantidad <= 0 
              OR cantidad > 5000
        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '81', 'Validacion cantidad',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;

	--	========================================================================
    -- REGLA 80: Validacion categoria (INVENTARIOS)
    -- ========================================================================
    IF v_is_inventarios THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '80'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE categoria IS NOT NULL AND categoria NOT IN (''Equipos de Cómputo'', ''Papelería'', ''Aseo'', ''Mobiliario'', ''Herramientas'', ''Seguridad'', ''Cafetería'')
        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '80', 'Validacion categoria',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;
	--	========================================================================
    -- REGLA 79: Validacion nombre (INVENTARIOS)
    -- ========================================================================
    IF v_is_inventarios THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '79'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE nombre_producto IS NULL OR TRIM(nombre_producto) IN ('''', ''N/A'', ''???'', ''SIN NOMBRE'')
        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '79', 'Validacion categoria',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;
	--	========================================================================
    -- REGLA 78: Validacion formato codigo (INVENTARIOS)
    -- ========================================================================
    IF v_is_inventarios THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '78'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE NOT (TRIM(codigo_unico) ~ ''^[A-Z]{2,6}-[0-9]{3,6}$'')
        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '78', 'Validacion formato codigo',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;
	--	========================================================================
    -- REGLA 53: Validacion fecha futura (INVENTARIOS/)
    -- ========================================================================
    IF v_is_inventarios THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '53'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE fecha IS NOT NULL AND CAST(fecha AS DATE) > CURRENT_DATE

        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '53', 'Validacion fecha futura',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;
	--	========================================================================
    -- REGLA 53: Validacion fecha futura (PROVEEDORES)
    -- ========================================================================
    IF v_is_proveedor THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '53'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE fecha_registro IS NOT NULL AND CAST(fecha_registro AS DATE) > CURRENT_DATE

        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '53', 'Validacion fecha futura',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;
	--	========================================================================
    -- REGLA 75: Validacion telefono fijo  (PROVEEDORES)
    -- ========================================================================
    IF v_is_proveedor THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '75'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE pais=''Colombia'' AND telefono ~ ''^\\+5760'' AND NOT(LOWER(ciudad) ~ ''bogota|medellin|cali|barranquilla'' AND telefono ~ ''^\\+5760(1|4|2|5)[0-9]{7}$'')

        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '75', 'Validacion telefono fijo',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;

	--	========================================================================
    -- REGLA 74: Validacion telefono movil (PROVEEDORES)
    -- ========================================================================
    IF v_is_proveedor THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '74'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE pais = ''Colombia'' AND telefono IS NOT NULL AND TRIM(telefono) ~ ''^\\+57'' AND NOT (regexp_replace(telefono,''[^0-9+]'','''') ~ ''^\\+573[0-9]{9}$'')

        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '74', 'Validacion telefono fijo',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;

	--	========================================================================
    -- REGLA 73: Validacion valor positivo(PROVEEDORES)
    -- ========================================================================
    IF v_is_proveedor_contrato THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '73'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE valor_contrato <= 0

        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '73', 'Validacion valor positivo',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;

	--	========================================================================
    -- REGLA 72: Validacion fecha fin(PROVEEDORES)
    -- ========================================================================
    IF v_is_proveedor_contrato THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '72'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE fecha_fin < fecha_inicio

        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '72', 'Validacion fecha fin',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;
	--	========================================================================
    -- REGLA 71: Validacion fecha fin y estado (PROVEEDORES)
    -- ========================================================================
    IF v_is_proveedor_contrato THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '71'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE estado_contrato = ''VIGENTE'' AND fecha_fin < CURRENT_DATE

        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '71', 'Validacion fecha fin y estado',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;
	--	========================================================================
    -- REGLA 70: Validacion correo (PROVEEDORES)
    -- ========================================================================
    IF v_is_proveedor THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '70'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I
            WHERE email IS NOT NULL AND NOT (TRIM(LOWER(email)) ~ ''^[a-z0-9](?:[a-z0-9._]*[a-z0-9_])?@[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\\.[a-z]{2,})+$'')

        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '70', 'Validacion correo',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;

	--	========================================================================
    -- REGLA 69: DOS TABALS
    -- ========================================================================
    IF v_is_proveedor THEN
        SELECT failed_count INTO v_app_count
		FROM bq_results.diagnosis dia
		JOIN bq_results.d_control dc ON dia.run_id = dc.run_id  
		WHERE dia.source = p_source_name
	  		AND dia.rule_id = '69'
	  		AND DATE(dc.timestamp) = p_validation_date;
        
        EXECUTE format('
            SELECT COUNT(*) 
            FROM %I.%I AS P
            WHERE P.id IS NOT NULL
				AND CAST(P.id AS TEXT) NOT IN (
    			SELECT CAST(C.proveedor_id AS TEXT)
    			FROM tenant_data.contrato AS C)

        ', v_schema, p_source_name) INTO v_manual_count;
        
        INSERT INTO temp_qa_results VALUES (
            '69', 'Dos columnas',
            v_app_count, v_manual_count, ABS(v_app_count - v_manual_count),
            CASE WHEN v_app_count = v_manual_count THEN 'MATCH' ELSE 'MISMATCH' END
        );
    END IF;



    -- Retornar solo las reglas que tienen datos
    RETURN QUERY 
    SELECT 
        t.rule_id,
        t.rule_name,
        t.app_count,
        t.manual_count,
        t.difference,
        t.match_status
    FROM temp_qa_results t
    --WHERE t.app_count > 0 OR t.manual_count > 0
    ORDER BY t.rule_id;
    
    DROP TABLE IF EXISTS temp_qa_results;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- FUNCIÓN AUXILIAR: Validar todas las tablas
-- ============================================================================
CREATE OR REPLACE FUNCTION validate_all_tables(p_validation_date DATE)
RETURNS TABLE (
    source_table VARCHAR,
    rule_id VARCHAR,
    rule_name VARCHAR,
    app_count BIGINT,
    manual_count BIGINT,
    difference BIGINT,
    match_status VARCHAR
) AS $$
DECLARE
    v_tables TEXT[] := ARRAY[
        'banca_operaciones_laft_auditoria',
		'contrato',
		'inventario_total',
		'proveedor'
    ];
    v_table TEXT;
BEGIN
    CREATE TEMP TABLE IF NOT EXISTS temp_all_results (
        source_table VARCHAR(100),
        rule_id VARCHAR(10),
        rule_name VARCHAR(255),
        app_count BIGINT,
        manual_count BIGINT,
        difference BIGINT,
        match_status VARCHAR(20)
    );
    TRUNCATE TABLE temp_all_results;
    
    FOREACH v_table IN ARRAY v_tables
    LOOP
        INSERT INTO temp_all_results (source_table, rule_id, rule_name, app_count, manual_count, difference, match_status)
        SELECT v_table, vdr.* 
        FROM validate_data_quality_rules(v_table, p_validation_date) vdr;
    END LOOP;
    
    RETURN QUERY 
    SELECT 
        t.source_table,
        t.rule_id,
        t.rule_name,
        t.app_count,
        t.manual_count,
        t.difference,
        t.match_status
    FROM temp_all_results t
    ORDER BY t.source_table, t.rule_id;
    
    DROP TABLE IF EXISTS temp_all_results;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- EJEMPLOS DE USO
-- ============================================================================

-- Validar una tabla específica
--SELECT * FROM validate_data_quality_rules('proveedor', '2026-03-11');

  

-- Validar todas las tablas
 SELECT * FROM validate_all_tables('2026-03-12');

-- Ver solo diferencias
-- SELECT * FROM validate_all_tables('2025-12-22') WHERE match_status = 'MISMATCH';

-- Resumen
-- SELECT 
--     COUNT(*) as total_validaciones,
--     COUNT(*) FILTER (WHERE match_status = 'MATCH') as coincidencias,
--     COUNT(*) FILTER (WHERE match_status = 'MISMATCH') as diferencias,
--     ROUND(COUNT(*) FILTER (WHERE match_status = 'MATCH')::NUMERIC / COUNT(*) * 100, 2) as porcentaje_match
-- FROM validate_all_tables('2025-12-22');