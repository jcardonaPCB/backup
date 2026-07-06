-- =============================================================================
-- ESQUEMA TABLA UNIFICADA - 50 millones de registros, 30 columnas
-- Fuentes: users_data, cards_data, transactions_data, gastos, ingresos_OVCF
--
-- PARTE 1 : Crear tabla con todos los campos VARCHAR (carga inicial del CSV)
-- PARTE 2 : ALTER TABLE para tipos de datos apropiados
-- PARTE 3 : Índices recomendados para rendimiento en consultas
-- =============================================================================

-- =============================================================================
-- PARTE 1: CREATE TABLE (todo VARCHAR para carga inicial desde CSV)
-- =============================================================================

CREATE TABLE IF NOT EXISTS tabla_unificada (
    id                          VARCHAR(255),   -- 01: ID origen (entero, UUID o secuencial)
    fuente_tabla                VARCHAR(50),    -- 02: nombre tabla origen
    periodo                     VARCHAR(20),    -- 03: período (YYYY, MM/YYYY, YYYYMMDD, YYYY-MM)
    fecha_detalle               VARCHAR(30),    -- 04: timestamp o fecha completa
    codigo_entidad              VARCHAR(100),   -- 05: código numérico de entidad/cliente
    nombre_entidad              VARCHAR(500),   -- 06: nombre, dirección o municipio
    region                      VARCHAR(150),   -- 07: estado, departamento, ámbito
    codigo_cuenta               VARCHAR(100),   -- 08: MCC, cuenta jerárquica, tipo tarjeta
    nombre_cuenta               VARCHAR(500),   -- 09: descripción cuenta / marca tarjeta
    tipo_transaccion            VARCHAR(100),   -- 10: modalidad, género, ámbito código
    subtipo_transaccion         VARCHAR(200),   -- 11: error, chip, vigencia, destinación
    monto_1                     VARCHAR(50),    -- 12: pago, monto transacción, recaudo_vac_cs
    monto_2                     VARCHAR(50),    -- 13: obligaciones, ingreso anual, recaudo_van_cs
    monto_3                     VARCHAR(50),    -- 14: compromisos, deuda total, recaudo_vac_ss
    monto_4                     VARCHAR(50),    -- 15: recaudo_van_ss
    codigo_sector               VARCHAR(100),   -- 16: código sectorial / merchant_id
    nombre_sector               VARCHAR(500),   -- 17: nombre sectorial / clasificación
    codigo_programa             VARCHAR(100),   -- 18: código programático / tipo norma
    nombre_programa             VARCHAR(500),   -- 19: nombre programático / descripción norma
    cod_fuentes_financiacion    VARCHAR(200),   -- 20: código fuente de financiación
    nom_fuentes_financiacion    VARCHAR(500),   -- 21: nombre fuente de financiación
    ciudad                      VARCHAR(200),   -- 22: ciudad comercio / municipio
    codigo_postal               VARCHAR(20),    -- 23: ZIP code
    latitud                     VARCHAR(30),    -- 24: coordenada latitud
    longitud                    VARCHAR(30),    -- 25: coordenada longitud
    indicador_1                 VARCHAR(10),    -- 26: YES/NO/No (dark_web, destinación esp.)
    atributo_1                  VARCHAR(255),   -- 27: número tarjeta, bpin, número norma
    atributo_2                  VARCHAR(100),   -- 28: credit_score, cvv, cod_cpc
    atributo_3                  VARCHAR(200),   -- 29: edad, num_cards, nom_cpc
    atributo_4                  VARCHAR(200)    -- 30: num_credit_cards, año_pin, cod_sector
);

-- Carga desde CSV (PostgreSQL COPY):
-- COPY tabla_unificada
-- FROM '/ruta/absoluta/tabla_unificada_50M.csv'
-- DELIMITER ','
-- CSV HEADER
-- NULL 'None';

-- =============================================================================
-- PARTE 2: ALTER TABLE — cambiar tipos a los más apropiados
-- Nota: cada columna usa NULLIF para manejar strings vacíos y 'None' como NULL.
--       Los montos usan regexp_replace para quitar símbolos monetarios ($, ,).
-- =============================================================================

-- 04: fecha_detalle → TIMESTAMP (solo transactions tiene fechas completas)
ALTER TABLE tabla_unificada
    ALTER COLUMN fecha_detalle
    TYPE TIMESTAMP USING
        CASE
            WHEN NULLIF(TRIM(fecha_detalle), '') IS NULL
              OR TRIM(fecha_detalle) = 'None' THEN NULL
            ELSE fecha_detalle::TIMESTAMP
        END;

-- 05: codigo_entidad → BIGINT (IDs numéricos de clientes, entidades y comercios)
ALTER TABLE tabla_unificada
    ALTER COLUMN codigo_entidad
    TYPE BIGINT USING
        NULLIF(REGEXP_REPLACE(TRIM(codigo_entidad), '[^0-9]', '', 'g'), '')::BIGINT;

-- 12: monto_1 → NUMERIC(22,4)
ALTER TABLE tabla_unificada
    ALTER COLUMN monto_1
    TYPE NUMERIC(22,4) USING
        NULLIF(
            REGEXP_REPLACE(TRIM(monto_1), '[$, ]', '', 'g'),
        '')::NUMERIC;

-- 13: monto_2 → NUMERIC(22,4)
ALTER TABLE tabla_unificada
    ALTER COLUMN monto_2
    TYPE NUMERIC(22,4) USING
        NULLIF(
            REGEXP_REPLACE(TRIM(monto_2), '[$, ]', '', 'g'),
        '')::NUMERIC;

-- 14: monto_3 → NUMERIC(22,4)
ALTER TABLE tabla_unificada
    ALTER COLUMN monto_3
    TYPE NUMERIC(22,4) USING
        NULLIF(
            REGEXP_REPLACE(TRIM(monto_3), '[$, ]', '', 'g'),
        '')::NUMERIC;

-- 15: monto_4 → NUMERIC(22,4)
ALTER TABLE tabla_unificada
    ALTER COLUMN monto_4
    TYPE NUMERIC(22,4) USING
        NULLIF(
            REGEXP_REPLACE(TRIM(monto_4), '[$, ]', '', 'g'),
        '')::NUMERIC;

-- 23: codigo_postal → INTEGER (ZIP codes US; se trunca el decimal que viene de float)
ALTER TABLE tabla_unificada
    ALTER COLUMN codigo_postal
    TYPE INTEGER USING
        NULLIF(
            SPLIT_PART(REGEXP_REPLACE(TRIM(codigo_postal), '[^0-9.]', '', 'g'), '.', 1),
        '')::INTEGER;

-- 24: latitud → DOUBLE PRECISION
ALTER TABLE tabla_unificada
    ALTER COLUMN latitud
    TYPE DOUBLE PRECISION USING
        CASE
            WHEN NULLIF(TRIM(latitud), '') IS NULL
              OR TRIM(latitud) = 'None' THEN NULL
            ELSE latitud::DOUBLE PRECISION
        END;

-- 25: longitud → DOUBLE PRECISION
ALTER TABLE tabla_unificada
    ALTER COLUMN longitud
    TYPE DOUBLE PRECISION USING
        CASE
            WHEN NULLIF(TRIM(longitud), '') IS NULL
              OR TRIM(longitud) = 'None' THEN NULL
            ELSE longitud::DOUBLE PRECISION
        END;

-- 28: atributo_2 → BIGINT
--     Fuentes: credit_score (int), cvv (int 3 dígitos), cod_cpc (puede ser string)
--     Se intenta convertir; valores no numéricos quedan NULL
ALTER TABLE tabla_unificada
    ALTER COLUMN atributo_2
    TYPE BIGINT USING
        NULLIF(
            REGEXP_REPLACE(TRIM(atributo_2), '[^0-9]', '', 'g'),
        '')::BIGINT;

-- 29: atributo_3 → INTEGER
--     Fuentes: current_age (int), num_cards_issued (int), nom_cpc (texto → NULL)
ALTER TABLE tabla_unificada
    ALTER COLUMN atributo_3
    TYPE INTEGER USING
        CASE
            WHEN TRIM(atributo_3) ~ '^[0-9]+$' THEN atributo_3::INTEGER
            ELSE NULL
        END;

-- 30: atributo_4 → INTEGER
--     Fuentes: num_credit_cards (int), year_pin_last_changed (int), cod_sector (puede no ser int)
ALTER TABLE tabla_unificada
    ALTER COLUMN atributo_4
    TYPE INTEGER USING
        CASE
            WHEN TRIM(atributo_4) ~ '^[0-9]+$' THEN atributo_4::INTEGER
            ELSE NULL
        END;

-- Normalizar indicador_1 a BOOLEAN (YES/No/NO → true/false)
ALTER TABLE tabla_unificada
    ALTER COLUMN indicador_1
    TYPE BOOLEAN USING
        CASE
            WHEN UPPER(TRIM(indicador_1)) IN ('YES', 'SI', 'TRUE', '1') THEN TRUE
            WHEN UPPER(TRIM(indicador_1)) IN ('NO',  'FALSE', '0')      THEN FALSE
            ELSE NULL
        END;

-- =============================================================================
-- PARTE 3: Índices recomendados (crear DESPUÉS de cargar los 50M registros)
-- =============================================================================

-- Índice por fuente (esencial para filtros por tabla de origen)
CREATE INDEX idx_unif_fuente        ON tabla_unificada (fuente_tabla);

-- Índice por entidad (joins y filtros por municipio/cliente)
CREATE INDEX idx_unif_entidad       ON tabla_unificada (codigo_entidad);

-- Índice por período (consultas temporales)
CREATE INDEX idx_unif_periodo       ON tabla_unificada (periodo);

-- Índice por fecha para transacciones
CREATE INDEX idx_unif_fecha         ON tabla_unificada (fecha_detalle)
    WHERE fecha_detalle IS NOT NULL;

-- Índice por monto_1 (filtros de rangos monetarios)
CREATE INDEX idx_unif_monto1        ON tabla_unificada (monto_1)
    WHERE monto_1 IS NOT NULL;

-- Índice de texto sobre nombre_entidad (búsquedas por nombre)
CREATE INDEX idx_unif_nombre_gin    ON tabla_unificada
    USING gin (to_tsvector('simple', COALESCE(nombre_entidad, '')));

-- =============================================================================
-- Consultas de validación post-carga
-- =============================================================================

-- Verificar cantidad total de filas
SELECT COUNT(*) AS total_filas FROM tabla_unificada;
-- Esperado: 50,000,000

-- Distribución por fuente
SELECT fuente_tabla, COUNT(*) AS filas
FROM tabla_unificada
GROUP BY fuente_tabla
ORDER BY filas DESC;

-- Verificar tipos de datos resultantes
SELECT column_name, data_type, character_maximum_length
FROM information_schema.columns
WHERE table_name = 'tabla_unificada'
ORDER BY ordinal_position;

-- Resumen de nulos por columna monetaria
SELECT
    COUNT(*) FILTER (WHERE monto_1 IS NULL) AS nulos_monto_1,
    COUNT(*) FILTER (WHERE monto_2 IS NULL) AS nulos_monto_2,
    COUNT(*) FILTER (WHERE monto_3 IS NULL) AS nulos_monto_3,
    COUNT(*) FILTER (WHERE monto_4 IS NULL) AS nulos_monto_4
FROM tabla_unificada;
