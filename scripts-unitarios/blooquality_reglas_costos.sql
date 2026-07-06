-- ============================================================
-- BLOOQUALITY: Reglas de Diagnóstico y Remediación
-- Tablas productivas: prueba_prod_costos
-- Generado: 2026-05-25
-- Autor: Arquitecto de Calidad de Datos (Claude Sonnet 4.6)
-- ============================================================

BEGIN;

-- ============================================================
-- 1. FUENTES DE DATOS
-- ============================================================

CREATE TEMP TABLE IF NOT EXISTS _bq_sources (
  local_id  INTEGER,
  slug      TEXT,
  vol       TEXT,
  db_id     TEXT
);

INSERT INTO _bq_sources(local_id, slug, vol) VALUES (1, 'datos_financieros_y_seguros_salud_50m', '50M');
INSERT INTO _bq_sources(local_id, slug, vol) VALUES (2, 'ovcf_gastos_15m', '15M');
INSERT INTO _bq_sources(local_id, slug, vol) VALUES (3, 'recaudo_fiscal_2m', '2M');
INSERT INTO _bq_sources(local_id, slug, vol) VALUES (4, 'tabla_construccion_5m', '5M');
INSERT INTO _bq_sources(local_id, slug, vol) VALUES (5, 'tabla_inventarios_1m', '1M');
INSERT INTO _bq_sources(local_id, slug, vol) VALUES (6, 'tabla_reporte_creditos_100m', '100M');
INSERT INTO _bq_sources(local_id, slug, vol) VALUES (7, 'tabla_saber11_resultados_10m', '10M');
INSERT INTO _bq_sources(local_id, slug, vol) VALUES (8, 'tabla_secop_contratos_20m', '20M');

-- Insertar fuentes en tabla source si no existen
DO $$
DECLARE
  src_max BIGINT;
  i       RECORD;
BEGIN
  SELECT COALESCE(MAX(CAST(id AS BIGINT)), 0) INTO src_max FROM source;
  FOR i IN SELECT * FROM _bq_sources LOOP
    IF NOT EXISTS (SELECT 1 FROM source WHERE name = i.slug) THEN
      src_max := src_max + 1;
      INSERT INTO source(id, name, description, status, created_at, updated_at, deleted)
      VALUES(src_max::TEXT, i.slug,
             'Tabla productiva ' || i.vol || ' - ' || i.slug,
             'ACTIVE', NOW(), NOW(), false);
    END IF;
    UPDATE _bq_sources SET db_id = (SELECT id FROM source WHERE name = i.slug)
    WHERE local_id = i.local_id;
  END LOOP;
END $$;

-- ============================================================
-- 2. CAMPOS DE CADA FUENTE
-- ============================================================

CREATE TEMP TABLE IF NOT EXISTS _bq_fields (
  local_id   SERIAL PRIMARY KEY,
  source_slug TEXT,
  field_name  TEXT,
  db_id       TEXT
);

INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'id');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'fuente_tabla');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'periodo');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'fecha_detalle');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'codigo_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'nombre_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'region');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'codigo_cuenta');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'nombre_cuenta');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'tipo_transaccion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'subtipo_transaccion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'monto_1');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'monto_2');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'monto_3');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'monto_4');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'codigo_sector');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'nombre_sector');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'codigo_programa');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'nombre_programa');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'cod_fuentes_financiacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'nom_fuentes_financiacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'ciudad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'codigo_postal');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'latitud');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'longitud');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'indicador_1');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'atributo_1');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'atributo_2');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'atributo_3');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('datos_financieros_y_seguros_salud_50m', 'atributo_4');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'id');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'periodo');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'pagos');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'obligaciones');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nombre_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nombre_cuenta');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nom_vigencia_del_gasto');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nom_terceros');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nom_situacion_de_fondos');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nom_sectorial');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nom_sector');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nom_seccion_presupuestal');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nom_programatico_mga');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nom_politica_publica');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nom_fuentes_financiacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'nom_cpc');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'cuenta');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'compromisos');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'codigo_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'cod_vigencia_del_gasto');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'cod_terceros');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'cod_situacion_de_fondos');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'cod_sectorial');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'cod_sector');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'cod_seccion_presupuestal');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'cod_programatico_mga');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'cod_politica_publica');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'cod_fuentes_financiacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'cod_cpc');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'bpin');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'ambito_nombre');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('ovcf_gastos_15m', 'ambito_codigo');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'periodo');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'codigo_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'nombre_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'cuenta');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'nombre_cuenta');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'ambito_codigo');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'ambito_nombre');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'aplica_destinacion_especifica');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'numero_norma');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'recaudo_vac_ss');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'recaudo_vac_cs');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'recaudo_van_ss');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'recaudo_van_cs');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'cod_cpc');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'nom_cpc');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'cod_detalle_sectorial');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'nom_detalle_sectorial');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'cod_fuentes_financiacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'nom_fuentes_financiacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'cod_tipo_norma_destinacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'nom_tipo_norma_destinacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'cod_tipo_norma');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'nom_tipo_norma');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'numero_fecha_norma');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'fecha_norma');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'cod_terceros');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'nom_terceros');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'cod_politica_publica');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'nom_politica_publica');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'total_recaudo');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('recaudo_fiscal_2m', 'id');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'unique_award_key');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'award_id_piid');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'modification_number');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'transaction_number');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'action_date');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'action_date_fiscal_year');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'period_of_performance_start_date');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'period_of_performance_current_end_date');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'period_of_performance_potential_end_date');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'federal_action_obligation');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'base_exercised_options_value');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'base_and_all_options_value');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'total_obligated_amount');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'award_type');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'contract_award_type');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'type_of_contract_pricing');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'naics_code');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'naics_description');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'product_or_service_code');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'product_or_service_code_description');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'extent_competed');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'set_aside_code');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'set_aside_description');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'number_of_offers_received');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'solicitation_procedures');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'multi_year_contract');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'consolidated_contract');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'construction_wage_rate_requirements');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'labor_standards');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'awarding_agency_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'awarding_sub_agency_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'awarding_office_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'funding_agency_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'funding_sub_agency_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'recipient_uei');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'recipient_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'recipient_parent_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'recipient_country_code');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'recipient_state_code');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'recipient_city_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'recipient_zip_4_code');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'recipient_congressional_district');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'primary_place_of_performance_state_code');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'primary_place_of_performance_city_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'primary_place_of_performance_county_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'primary_place_of_performance_zip_4');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'primary_place_of_performance_congressional_district');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'award_description');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'contract_duration_days');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_construccion_5m', 'award_size_tier');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'record_id');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'order_id');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'user_id');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_id');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'aisle_id');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'aisle_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'department_id');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'department_name');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'order_number');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'order_dow');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'order_hour_of_day');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'days_since_prior_order');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'add_to_cart_order');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'reordered');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'eval_set');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_total_transactions');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_reorder_count');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_reorder_rate');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_avg_cart_position');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_new_buyer_rate');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_abc_class');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_xyz_class');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_demand_velocity');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_demand_variability');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'product_basket_affinity_rank');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'user_total_orders');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'user_unique_products');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'user_reorder_rate');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'user_avg_days_between_orders');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'user_avg_basket_size');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'aisle_total_products');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'aisle_total_transactions');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'aisle_reorder_rate');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'dept_total_products');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'dept_total_transactions');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'dept_reorder_rate');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'unit_cost_usd');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'unit_price_usd');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'gross_margin_pct');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'on_hand_quantity');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'on_order_quantity');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'safety_stock_qty');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'min_stock_qty');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'max_stock_qty');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'days_in_stock');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'stock_value_usd');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'demand_coverage_days');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'stockout_risk_flag');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_inventarios_1m', 'overstock_flag');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'tipo_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'nombre_tipo_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'codigo_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'nombre_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'fecha_corte');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'tipo_de_persona');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'sexo');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'tama_o_de_empresa');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'tipo_de_cr_dito');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'tipo_de_garant_a');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'producto_de_cr_dito');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'plazo_de_cr_dito');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'tasa_efectiva_promedio');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'margen_adicional_a_la');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'montos_desembolsados');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'numero_de_creditos');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'grupo_etnico');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'antiguedad_de_la_empresa');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'tipo_de_tasa');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'rango_monto_desembolsado');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'clase_deudor');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'codigo_ciiu');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_reporte_creditos_100m', 'codigo_municipio');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'periodo');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_tipodocumento');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_consecutivo');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_area_ubicacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_bilingue');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_calendario');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_caracter');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_cod_dane_establecimiento');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_cod_dane_sede');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_cod_depto_ubicacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_cod_mcpio_ubicacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_codigo_icfes');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_depto_ubicacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_genero');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_jornada');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_mcpio_ubicacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_naturaleza');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_nombre_establecimiento');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_nombre_sede');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'cole_sede_principal');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_cod_depto_presentacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_cod_mcpio_presentacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_cod_reside_depto');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_cod_reside_mcpio');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_depto_presentacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_depto_reside');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_estadoinvestigacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_estudiante');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_fechanacimiento');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_genero');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_mcpio_presentacion');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_mcpio_reside');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_nacionalidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_pais_reside');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'estu_privado_libertad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'fami_cuartoshogar');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'fami_educacionmadrenivel');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'fami_educacionpadrenivel');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'fami_estratovivienda');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'fami_personashogar');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'fami_tieneautomovil');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'fami_tienecomputador');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'fami_tieneinternet');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'fami_tienelavadora');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'desemp_ingles');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'punt_ingles');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'punt_matematicas');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'punt_sociales_ciudadanas');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'punt_c_naturales');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'punt_lectura_critica');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_saber11_resultados_10m', 'punt_global');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'nivel_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'codigo_entidad_en_secop');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'nombre_de_la_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'nit_de_la_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'departamento_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'municipio_entidad');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'estado_del_proceso');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'modalidad_de_contraci_n');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'objeto_a_contratar');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'objeto_del_proceso');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'tipo_de_contrato');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'fecha_de_firma_del_contrato');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'fecha_inicio_ejecuci_n');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'fecha_fin_ejecuci_n');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'numero_del_contrato');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'numero_de_proceso');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'valor_contrato');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'nom_raz_social_contratista');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'url_contrato');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'origen');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'tipo_documento_proveedor');
INSERT INTO _bq_fields(source_slug, field_name) VALUES ('tabla_secop_contratos_20m', 'documento_proveedor');

DO $$
DECLARE
  sf_max  BIGINT;
  i       RECORD;
  src_id  TEXT;
BEGIN
  SELECT COALESCE(MAX(CAST(id AS BIGINT)), 0) INTO sf_max FROM source_field;
  FOR i IN SELECT * FROM _bq_fields LOOP
    SELECT id INTO src_id FROM source WHERE name = i.source_slug;
    IF src_id IS NOT NULL AND NOT EXISTS (
      SELECT 1 FROM source_field WHERE source_id = src_id AND name = i.field_name
    ) THEN
      sf_max := sf_max + 1;
      INSERT INTO source_field(id, source_id, name, created_at, updated_at, deleted)
      VALUES(sf_max::TEXT, src_id, i.field_name, NOW(), NOW(), false);
    END IF;
    UPDATE _bq_fields SET db_id = (
      SELECT sf.id FROM source_field sf
      JOIN source s ON s.id = sf.source_id
      WHERE s.name = i.source_slug AND sf.name = i.field_name
    ) WHERE local_id = i.local_id;
  END LOOP;
END $$;

-- ============================================================
-- 3. REGLAS (rule, field_rule, source_rule, python_fun_rule)
-- ============================================================

CREATE TEMP TABLE IF NOT EXISTS _bq_rules (
  local_id      SERIAL PRIMARY KEY,
  source_slug   TEXT,
  rule_name     TEXT,
  description   TEXT,
  expression    TEXT,
  dimension     TEXT,
  rule_type     TEXT,
  app_type      TEXT,
  target_fields TEXT[],
  diag_local_id INTEGER,
  rule_db_id    TEXT,
  sub_db_id     TEXT,
  diag_db_id    TEXT
);

INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Completitud ID Financiero | DIAG', 'El campo id no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['id'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Unicidad ID Financiero | DIAG', 'El id debe ser único en la fuente', 'COUNT(*) OVER (PARTITION BY _FIELD_) > 1', 'UNIQUENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['id'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Completitud Codigo Entidad | DIAG', 'codigo_entidad no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['codigo_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Formato Numerico Codigo Entidad | DIAG', 'codigo_entidad debe contener solo dígitos', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]+$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['codigo_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Completitud Nombre Entidad | DIAG', 'nombre_entidad no debe ser nulo ni vacío', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Tipografia Nombre Entidad | DIAG', 'nombre_entidad debe estar en mayúsculas', '_FIELD_ IS NOT NULL AND TRIM(_FIELD_) != '''' AND _FIELD_ != UPPER(_FIELD_)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Completitud Tipo Transaccion | DIAG', 'tipo_transaccion no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['tipo_transaccion'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Completitud Periodo | DIAG', 'periodo no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['periodo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Año Valido Periodo | DIAG', 'periodo debe ser un año >= 1900 y <= 2030', '_FIELD_ < 1900 OR _FIELD_ > 2030', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['periodo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Formato Monetario Monto1 | DIAG', 'monto_1 contiene prefijo $ inválido para numérico', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) RLIKE ''^\$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['monto_1'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Formato Monetario Monto2 | DIAG', 'monto_2 contiene prefijo $ inválido', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) RLIKE ''^\$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['monto_2'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Formato Monetario Monto3 | DIAG', 'monto_3 contiene prefijo $ inválido', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) RLIKE ''^\$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['monto_3'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Rango Latitud Valida | DIAG', 'latitud debe estar entre -90 y 90', '_FIELD_ IS NOT NULL AND (CAST(_FIELD_ AS DOUBLE) < -90 OR CAST(_FIELD_ AS DOUBLE) > 90)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['latitud'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Rango Longitud Valida | DIAG', 'longitud debe estar entre -180 y 180', '_FIELD_ IS NOT NULL AND (CAST(_FIELD_ AS DOUBLE) < -180 OR CAST(_FIELD_ AS DOUBLE) > 180)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['longitud'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Completitud Region | DIAG', 'region tiene 100% de valores nulos', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'SourceRule', ARRAY['region'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Completitud Codigo Cuenta | DIAG', 'codigo_cuenta tiene alta tasa de nulos', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'SourceRule', ARRAY['codigo_cuenta'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Completitud Fecha Detalle | DIAG', 'fecha_detalle tiene 100% de valores nulos', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'SourceRule', ARRAY['fecha_detalle'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Remediacion Monto Monetario | REM', 'Elimina prefijo $ de campos monto para conversión numérica', 'CASE WHEN _FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) RLIKE ''^\$'' THEN CAST(REGEXP_REPLACE(CAST(_FIELD_ AS STRING), ''[\$,]'', '''') AS DOUBLE) ELSE CAST(_FIELD_ AS DOUBLE) END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['monto_1','monto_2','monto_3'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Remediacion Nulos Nombre Entidad | REM', 'Reemplaza nulos y vacíos en nombre_entidad por N/A', 'CASE WHEN _FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = '''' THEN ''N/A'' ELSE CAST(_FIELD_ AS STRING) END', 'COMPLETENESS', 'REMEDIATION', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Remediacion Tipografia Nombre | REM', 'Convierte nombre_entidad a mayúsculas', 'UPPER(CAST(_FIELD_ AS STRING))', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Valor Monto Positivo | DIAG', 'Los montos no deben ser negativos', 'REGEXP_REPLACE(CAST(_FIELD_ AS STRING), ''[\$,]'', '''') IS NOT NULL AND CAST(REGEXP_REPLACE(CAST(_FIELD_ AS STRING), ''[\$,]'', '''') AS DOUBLE) < 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['monto_1','monto_2','monto_3'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Completitud Latitud | DIAG', 'latitud no debe ser nula', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['latitud'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Completitud Longitud | DIAG', 'longitud no debe ser nula', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['longitud'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Lista Negra Tipo Transaccion | DIAG', 'tipo_transaccion no debe contener valores genéricos', '_FIELD_ IN (''NA'', ''N/A'', ''NO APLICA'', ''NINGUNO'', ''NULL'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['tipo_transaccion'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Longitud Nombre Entidad | DIAG', 'nombre_entidad debe tener al menos 3 caracteres', 'LENGTH(TRIM(CAST(_FIELD_ AS STRING))) < 3', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Remediacion Latitud Invalida | REM', 'Anula latitudes fuera de rango geográfico', 'CASE WHEN _FIELD_ IS NULL OR CAST(_FIELD_ AS DOUBLE) < -90 OR CAST(_FIELD_ AS DOUBLE) > 90 THEN NULL ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['latitud'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Rango Atributo3 | DIAG', 'atributo_3 debe estar en rango razonable 0-120', '_FIELD_ < 0 OR _FIELD_ > 120', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['atributo_3'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Fuente Numerica Atributo2 | DIAG', 'atributo_2 debe ser numérico', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]+$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['atributo_2'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Completitud Fuentes Financiacion | DIAG', 'cod_fuentes_financiacion no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['cod_fuentes_financiacion'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Python Consistencia Montos Financieros | DIAG', 'Valida que monto_3 sea >= monto_1 (monto acumulado)', 'check_monto_consistency', 'CONSISTENCY', 'DIAGNOSIS', 'PythonRule', ARRAY['monto_1','monto_3'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Python Scoring Completitud Financiero | DIAG', 'Calcula score de completitud ponderado para la fuente', 'score_completeness_weighted', 'COMPLETENESS', 'DIAGNOSIS', 'PythonRule', ARRAY['id','codigo_entidad','nombre_entidad','tipo_transaccion','monto_1','monto_2','monto_3'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('datos_financieros_y_seguros_salud_50m', '50M - Remediacion Periodo Invalido | REM', 'Anula periodos fuera del rango histórico válido', 'CASE WHEN _FIELD_ < 1900 OR _FIELD_ > 2030 THEN NULL ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['periodo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - UUID Formato ID | DIAG', 'El campo id debe tener formato UUID v4', '_FIELD_ IS NULL OR _FIELD_ NOT RLIKE ''^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['id'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Completitud Periodo | DIAG', 'periodo no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['periodo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Periodo Formato YYYYMMDD | DIAG', 'periodo debe tener formato YYYYMMDD de 8 dígitos', '_FIELD_ IS NOT NULL AND (CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]{8}$'' OR _FIELD_ < 20000101 OR _FIELD_ > 20301231)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['periodo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Completitud Nombre Entidad | DIAG', 'nombre_entidad no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Completitud Codigo Entidad | DIAG', 'codigo_entidad no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['codigo_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Fuente Numerica Codigo Entidad | DIAG', 'codigo_entidad debe ser numérico', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]+$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['codigo_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Completitud Nombre Cuenta | DIAG', 'nombre_cuenta no debe ser nulo ni vacío', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_cuenta'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Monto Pagos No Negativo | DIAG', 'pagos no puede ser negativo', '_FIELD_ < 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['pagos'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Monto Obligaciones No Negativo | DIAG', 'obligaciones no puede ser negativo', '_FIELD_ < 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['obligaciones'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Pagos Menores Obligaciones | DIAG', 'pagos no debe superar obligaciones en más del 5%', '_FIELD_ > obligaciones * 1.05', 'CONSISTENCY', 'DIAGNOSIS', 'FieldRule', ARRAY['pagos'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Completitud Cuenta Jerarquica | DIAG', 'cuenta no debe ser nula', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['cuenta'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Formato Cuenta Jerarquica | DIAG', 'cuenta debe seguir patrón numérico jerárquico con puntos', '_FIELD_ IS NOT NULL AND _FIELD_ NOT RLIKE ''^[0-9]+(\.[0-9]+)*$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cuenta'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Lista Negra Nom Sectorial | DIAG', 'nom_sectorial no debe contener solo NO APLICA', '_FIELD_ = ''NO APLICA''', 'VALIDITY', 'DIAGNOSIS', 'SourceRule', ARRAY['nom_sectorial'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Completitud Compromisos | DIAG', 'compromisos no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['compromisos'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Compromisos No Negativo | DIAG', 'compromisos no puede ser negativo', '_FIELD_ IS NOT NULL AND _FIELD_ < 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['compromisos'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Unicidad ID Gasto | DIAG', 'El id debe ser único en la fuente', 'COUNT(*) OVER (PARTITION BY _FIELD_) > 1', 'UNIQUENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['id'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Completitud Cod Vigencia | DIAG', 'cod_vigencia_del_gasto no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['cod_vigencia_del_gasto'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Formato Ambito Codigo CPC | DIAG', 'ambito_codigo debe tener formato A seguido de 3 dígitos', '_FIELD_ IS NOT NULL AND _FIELD_ NOT RLIKE ''^A[0-9]{3}$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['ambito_codigo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Tipografia Nombre Entidad Gasto | DIAG', 'nombre_entidad debe estar en mayúsculas en gastos', '_FIELD_ IS NOT NULL AND TRIM(_FIELD_) != '''' AND _FIELD_ != UPPER(_FIELD_)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Completitud Fuentes Financiacion | DIAG', 'nom_fuentes_financiacion no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['nom_fuentes_financiacion'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Completitud Seccion Presupuestal | DIAG', 'nom_seccion_presupuestal tiene alta tasa de nulos', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'SourceRule', ARRAY['nom_seccion_presupuestal'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Longitud Campo Cuenta | DIAG', 'cuenta debe tener al menos 3 caracteres', 'LENGTH(TRIM(CAST(_FIELD_ AS STRING))) < 3', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cuenta'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Remediacion Compromisos Nulos | REM', 'Imputa nulos de compromisos con 0', 'CASE WHEN _FIELD_ IS NULL THEN 0 ELSE _FIELD_ END', 'COMPLETENESS', 'REMEDIATION', 'FieldRule', ARRAY['compromisos'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Remediacion Tipografia Nombre Gasto | REM', 'Convierte nombre_entidad a mayúsculas', 'UPPER(CAST(_FIELD_ AS STRING))', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Remediacion NO APLICA Sectorial | REM', 'Reemplaza NO APLICA por NULL en nom_sectorial', 'CASE WHEN TRIM(CAST(_FIELD_ AS STRING)) = ''NO APLICA'' THEN NULL ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['nom_sectorial'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Remediacion UUID Formato | REM', 'Normaliza id a minúsculas si es UUID', 'LOWER(TRIM(CAST(_FIELD_ AS STRING)))', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['id'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Rango Periodo Valido Gasto | DIAG', 'periodo debe estar entre 20000101 y 20301231', '_FIELD_ < 20000101 OR _FIELD_ > 20301231', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['periodo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Completitud Bpin | DIAG', 'bpin no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['bpin'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Python Drift Montos Gasto | DIAG', 'Detecta drift estadístico en pagos respecto a media histórica', 'detect_statistical_drift', 'CONSISTENCY', 'DIAGNOSIS', 'PythonRule', ARRAY['pagos','obligaciones','compromisos'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('ovcf_gastos_15m', '15M - Python Scoring Completitud Gasto | DIAG', 'Score de completitud ponderado para tabla de gastos', 'score_completeness_weighted', 'COMPLETENESS', 'DIAGNOSIS', 'PythonRule', ARRAY['id','codigo_entidad','nombre_entidad','cuenta','compromisos','pagos'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - UUID Formato ID Fiscal | DIAG', 'El campo id debe tener formato UUID v4', '_FIELD_ IS NULL OR _FIELD_ NOT RLIKE ''^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['id'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Completitud Periodo Fiscal | DIAG', 'periodo no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['periodo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Periodo Formato YYYYMMDD Fiscal | DIAG', 'periodo debe tener formato YYYYMMDD', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]{8}$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['periodo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Completitud Codigo Entidad Fiscal | DIAG', 'codigo_entidad no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['codigo_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Completitud Nombre Entidad Fiscal | DIAG', 'nombre_entidad no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Unicidad ID Recaudo | DIAG', 'El id debe ser único', 'COUNT(*) OVER (PARTITION BY _FIELD_) > 1', 'UNIQUENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['id'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Recaudo VAC SS No Negativo | DIAG', 'recaudo_vac_ss no debe ser negativo', '_FIELD_ < 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['recaudo_vac_ss'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Recaudo VAC CS No Negativo | DIAG', 'recaudo_vac_cs no debe ser negativo', '_FIELD_ < 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['recaudo_vac_cs'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Formato Total Recaudo | DIAG', 'total_recaudo usa separadores no estándar ($, .)', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) RLIKE ''^\$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['total_recaudo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Completitud Cuenta Fiscal | DIAG', 'cuenta no debe ser nula', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['cuenta'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Formato Cuenta Jerarquica Fiscal | DIAG', 'cuenta debe seguir patrón jerárquico con puntos', '_FIELD_ IS NOT NULL AND _FIELD_ NOT RLIKE ''^[0-9]+(\.[0-9]+)*$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cuenta'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Completitud Ambito Codigo Fiscal | DIAG', 'ambito_codigo no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['ambito_codigo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Lista Negra Tipo Norma | DIAG', 'cod_tipo_norma no debe tener solo NO APLICA sin contexto', '_FIELD_ IN (''NA'',''N/A'',''NINGUNO'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cod_tipo_norma'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Completitud Fuentes Financiacion Fiscal | DIAG', 'cod_fuentes_financiacion no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['cod_fuentes_financiacion'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Fecha Norma Default 1900 | DIAG', 'fecha_norma con valor 1900-01-01 indica dato no informado', 'YEAR(_FIELD_) = 1900', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['fecha_norma'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Aplica Destinacion Valida | DIAG', 'aplica_destinacion_especifica solo acepta SI o NO', '_FIELD_ IS NOT NULL AND UPPER(TRIM(CAST(_FIELD_ AS STRING))) NOT IN (''SI'',''NO'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['aplica_destinacion_especifica'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Rango Periodo Fiscal | DIAG', 'periodo debe estar entre 20000101 y 20301231', '_FIELD_ < 20000101 OR _FIELD_ > 20301231', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['periodo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Completitud Nombre Cuenta Fiscal | DIAG', 'nombre_cuenta no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_cuenta'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Tipografia Nombre Entidad Fiscal | DIAG', 'nombre_entidad debe estar en mayúsculas', '_FIELD_ IS NOT NULL AND TRIM(_FIELD_) != '''' AND _FIELD_ != UPPER(_FIELD_)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Remediacion Total Recaudo | REM', 'Elimina prefijo $ y separadores de miles de total_recaudo', 'CASE WHEN CAST(_FIELD_ AS STRING) RLIKE ''^\$'' THEN CAST(REGEXP_REPLACE(CAST(_FIELD_ AS STRING), ''[\$.]'', '''') AS BIGINT) ELSE CAST(_FIELD_ AS BIGINT) END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['total_recaudo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Remediacion Nulos Nombre Entidad Fiscal | REM', 'Reemplaza nulos y vacíos por N/A', 'CASE WHEN _FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = '''' THEN ''N/A'' ELSE CAST(_FIELD_ AS STRING) END', 'COMPLETENESS', 'REMEDIATION', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Completitud Nom Terceros Fiscal | DIAG', 'nom_terceros no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['nom_terceros'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Lista Negra Politica Publica | DIAG', 'nom_politica_publica con valor NO APLICA masivo', '_FIELD_ IN (''NO APLICA'',''NA'',''N/A'')', 'VALIDITY', 'DIAGNOSIS', 'SourceRule', ARRAY['nom_politica_publica'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Remediacion Fecha Norma Default | REM', 'Reemplaza fecha_norma 1900-01-01 por NULL', 'CASE WHEN YEAR(_FIELD_) = 1900 THEN NULL ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['fecha_norma'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Fuente Numerica Codigo Entidad Fiscal | DIAG', 'codigo_entidad debe ser numérico', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]+$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['codigo_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Longitud Cuenta Fiscal | DIAG', 'cuenta debe tener al menos 4 caracteres', 'LENGTH(TRIM(CAST(_FIELD_ AS STRING))) < 4', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cuenta'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Remediacion Aplica Destinacion | REM', 'Normaliza aplica_destinacion_especifica a SI/NO', 'CASE WHEN UPPER(TRIM(CAST(_FIELD_ AS STRING))) IN (''S'',''SI'',''YES'',''1'',''TRUE'') THEN ''SI'' WHEN UPPER(TRIM(CAST(_FIELD_ AS STRING))) IN (''N'',''NO'',''NOT'',''0'',''FALSE'') THEN ''NO'' ELSE ''NO'' END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['aplica_destinacion_especifica'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Completitud Ambito Nombre Fiscal | DIAG', 'ambito_nombre no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['ambito_nombre'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Python Consistencia Recaudos | DIAG', 'Valida que total_recaudo = recaudo_vac_ss + recaudo_vac_cs + recaudo_van_ss + recaudo_van_cs', 'check_recaudo_consistency', 'CONSISTENCY', 'DIAGNOSIS', 'PythonRule', ARRAY['total_recaudo','recaudo_vac_ss','recaudo_vac_cs','recaudo_van_ss','recaudo_van_cs'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('recaudo_fiscal_2m', '2M - Python Drift Fiscal Periodo | DIAG', 'Detecta variación anómala de recaudo entre periodos', 'detect_temporal_drift', 'CONSISTENCY', 'DIAGNOSIS', 'PythonRule', ARRAY['recaudo_vac_ss','recaudo_vac_cs','periodo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud Fecha Inicio Contrato | DIAG', 'period_of_performance_start_date no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['period_of_performance_start_date'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud Fecha Fin Contrato | DIAG', 'period_of_performance_current_end_date no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['period_of_performance_current_end_date'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Fecha Inicio Anterior Fecha Fin | DIAG', 'Fecha inicio debe ser <= fecha fin', '_FIELD_ > period_of_performance_current_end_date', 'CONSISTENCY', 'DIAGNOSIS', 'FieldRule', ARRAY['period_of_performance_start_date'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Fecha Fin Anterior Fecha Potencial | DIAG', 'Fecha fin actual debe ser <= fecha fin potencial', '_FIELD_ > period_of_performance_potential_end_date', 'CONSISTENCY', 'DIAGNOSIS', 'FieldRule', ARRAY['period_of_performance_current_end_date'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Monto Obligado No Negativo | DIAG', 'total_obligated_amount no debe ser negativo', '_FIELD_ IS NOT NULL AND _FIELD_ < 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['total_obligated_amount'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud Tipo Award | DIAG', 'award_type no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['award_type'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Tipo Award Valido | DIAG', 'award_type debe estar en lista de valores conocidos', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''DO'',''BPA'',''C'',''PO'',''IDC'',''GR'',''AG'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['award_type'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Formato Codigo NAICS | DIAG', 'naics_code debe ser numérico de 6 dígitos', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]{6}$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['naics_code'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud NAICS Descripcion | DIAG', 'naics_description no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['naics_description'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud Nombre Receptor | DIAG', 'recipient_name no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['recipient_name'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud Pais Receptor | DIAG', 'recipient_country_code no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['recipient_country_code'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Codigo Pais ISO Receptor | DIAG', 'recipient_country_code debe ser código ISO 3166-1 alfa-3', '_FIELD_ IS NOT NULL AND _FIELD_ NOT RLIKE ''^[A-Z]{3}$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['recipient_country_code'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Tipo Pricing Valido | DIAG', 'type_of_contract_pricing debe ser valor conocido', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''FIRM FIXED PRICE'',''COST PLUS FIXED FEE'',''TIME AND MATERIALS'',''LABOR HOUR'',''COST NO FEE'',''FIXED PRICE WITH ECONOMIC PRICE ADJUSTMENT'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['type_of_contract_pricing'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud Agencia Otorgante | DIAG', 'awarding_agency_name no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['awarding_agency_name'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Duracion Contrato Positiva | DIAG', 'contract_duration_days debe ser > 0', '_FIELD_ IS NOT NULL AND _FIELD_ <= 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['contract_duration_days'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud UEI Receptor | DIAG', 'recipient_uei no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['recipient_uei'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Longitud UEI Receptor | DIAG', 'recipient_uei debe tener entre 9 y 12 caracteres', '_FIELD_ IS NOT NULL AND (LENGTH(TRIM(_FIELD_)) < 9 OR LENGTH(TRIM(_FIELD_)) > 12)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['recipient_uei'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud Modalidad Competencia | DIAG', 'extent_competed no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['extent_competed'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Numero Ofertas Positivo | DIAG', 'number_of_offers_received debe ser >= 1', '_FIELD_ IS NOT NULL AND _FIELD_ < 1', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['number_of_offers_received'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud Ciudad Receptor | DIAG', 'recipient_city_name no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['recipient_city_name'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Fecha Inicio No Futura | DIAG', 'period_of_performance_start_date no debe ser futura más de 5 años', '_FIELD_ > CURRENT_TIMESTAMP + INTERVAL 5 YEARS', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['period_of_performance_start_date'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud Estado Receptor | DIAG', 'recipient_state_code no debe ser nulo para contratos USA', 'recipient_country_code = ''USA'' AND (_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = '''')', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['recipient_state_code'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Remediacion Monto Obligado Negativo | REM', 'Reemplaza montos negativos por NULL', 'CASE WHEN _FIELD_ IS NOT NULL AND _FIELD_ < 0 THEN NULL ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['total_obligated_amount'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Remediacion Pais Receptor Default | REM', 'Normaliza código de país a mayúsculas', 'UPPER(TRIM(CAST(_FIELD_ AS STRING)))', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['recipient_country_code'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Remediacion Nombre Receptor | REM', 'Convierte nombre receptor a mayúsculas', 'UPPER(TRIM(CAST(_FIELD_ AS STRING)))', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['recipient_name'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Remediacion Award Type Mayuscula | REM', 'Normaliza award_type a mayúsculas', 'UPPER(TRIM(CAST(_FIELD_ AS STRING)))', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['award_type'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud Descripcion Servicio | DIAG', 'product_or_service_code_description no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['product_or_service_code_description'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Completitud Codigo Servicio | DIAG', 'product_or_service_code no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['product_or_service_code'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Python Duracion vs Fechas Construccion | DIAG', 'Valida que contract_duration_days coincida con la diferencia real entre fechas', 'check_duration_vs_dates', 'CONSISTENCY', 'DIAGNOSIS', 'PythonRule', ARRAY['period_of_performance_start_date','period_of_performance_current_end_date','contract_duration_days'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_construccion_5m', '5M - Python Outlier Monto Obligado | DIAG', 'Detecta outliers estadísticos en total_obligated_amount', 'detect_outlier_zscore', 'VALIDITY', 'DIAGNOSIS', 'PythonRule', ARRAY['total_obligated_amount','naics_code'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Completitud Record ID | DIAG', 'record_id no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['record_id'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Unicidad Record ID | DIAG', 'record_id debe ser único en la tabla', 'COUNT(*) OVER (PARTITION BY _FIELD_) > 1', 'UNIQUENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['record_id'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Completitud Product ID | DIAG', 'product_id no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['product_id'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Completitud Product Name | DIAG', 'product_name no debe ser nulo ni vacío', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['product_name'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Rango Order DOW | DIAG', 'order_dow debe estar entre 0 y 6 (días de la semana)', '_FIELD_ < 0 OR _FIELD_ > 6', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['order_dow'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Rango Order Hour | DIAG', 'order_hour_of_day debe estar entre 0 y 23', '_FIELD_ < 0 OR _FIELD_ > 23', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['order_hour_of_day'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Reordered Binario | DIAG', 'reordered debe ser 0 o 1', '_FIELD_ NOT IN (0, 1)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['reordered'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Clasificacion ABC Valida | DIAG', 'product_abc_class debe ser A, B o C', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''A'',''B'',''C'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['product_abc_class'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Clasificacion XYZ Valida | DIAG', 'product_xyz_class debe ser X, Y o Z', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''X'',''Y'',''Z'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['product_xyz_class'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Margen Bruto Rango | DIAG', 'gross_margin_pct debe estar entre 0 y 100', '_FIELD_ < 0 OR _FIELD_ > 100', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['gross_margin_pct'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Stock Minimo Positivo | DIAG', 'min_stock_qty debe ser >= 0', '_FIELD_ < 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['min_stock_qty'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Safety Stock Positivo | DIAG', 'safety_stock_qty debe ser >= 0', '_FIELD_ < 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['safety_stock_qty'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - On Hand Quantity Positivo | DIAG', 'on_hand_quantity debe ser >= 0', '_FIELD_ < 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['on_hand_quantity'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Eval Set Valido | DIAG', 'eval_set debe ser prior, train o test', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''prior'',''train'',''test'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['eval_set'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Stockout Flag Binario | DIAG', 'stockout_risk_flag debe ser 0 o 1', '_FIELD_ NOT IN (0,1)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['stockout_risk_flag'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Overstock Flag Binario | DIAG', 'overstock_flag debe ser 0 o 1', '_FIELD_ NOT IN (0,1)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['overstock_flag'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Completitud Department Name | DIAG', 'department_name no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['department_name'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Completitud Aisle Name | DIAG', 'aisle_name no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['aisle_name'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Dias Stock Positivo | DIAG', 'days_in_stock debe ser > 0', '_FIELD_ IS NOT NULL AND _FIELD_ <= 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['days_in_stock'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Formato Unit Cost USD | DIAG', 'unit_cost_usd debe ser numérico con hasta 2 decimales', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]+(\.[0-9]{1,2})?$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['unit_cost_usd'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Formato Unit Price USD | DIAG', 'unit_price_usd debe ser numérico con hasta 2 decimales', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]+(\.[0-9]{1,2})?$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['unit_price_usd'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Precio Mayor que Costo | DIAG', 'unit_price_usd debe ser > unit_cost_usd', 'CAST(_FIELD_ AS DOUBLE) <= CAST(unit_cost_usd AS DOUBLE)', 'CONSISTENCY', 'DIAGNOSIS', 'FieldRule', ARRAY['unit_price_usd'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Completitud Days Prior Order | DIAG', 'days_since_prior_order no debe ser nulo en recompras', 'reordered = 1 AND _FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['days_since_prior_order'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Rango Days Prior Order | DIAG', 'days_since_prior_order debe ser entre 0 y 365', '_FIELD_ IS NOT NULL AND (_FIELD_ < 0 OR _FIELD_ > 365)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['days_since_prior_order'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Remediacion Eval Set Invalido | REM', 'Normaliza eval_set inválido a NULL', 'CASE WHEN _FIELD_ NOT IN (''prior'',''train'',''test'') THEN NULL ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['eval_set'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Remediacion ABC Invalido | REM', 'Normaliza product_abc_class inválido a NULL', 'CASE WHEN _FIELD_ IS NULL OR _FIELD_ NOT IN (''A'',''B'',''C'') THEN NULL ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['product_abc_class'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Remediacion Stock Minimo Negativo | REM', 'Reemplaza min_stock_qty negativo por 0', 'CASE WHEN _FIELD_ < 0 THEN 0 ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['min_stock_qty'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Max Stock Mayor que Min Stock | DIAG', 'max_stock_qty debe ser >= min_stock_qty', '_FIELD_ < min_stock_qty', 'CONSISTENCY', 'DIAGNOSIS', 'FieldRule', ARRAY['max_stock_qty'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Python Consistencia Stock Inventario | DIAG', 'Valida relaciones entre safety_stock, min_stock, max_stock y on_hand', 'check_stock_consistency', 'CONSISTENCY', 'DIAGNOSIS', 'PythonRule', ARRAY['on_hand_quantity','safety_stock_qty','min_stock_qty','max_stock_qty'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_inventarios_1m', '1M - Python Scoring Inventario ABC | DIAG', 'Valida coherencia entre clasificación ABC y métricas de demanda', 'score_abc_vs_demand', 'CONSISTENCY', 'DIAGNOSIS', 'PythonRule', ARRAY['product_abc_class','product_demand_velocity','product_total_transactions'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Tipo Entidad | DIAG', 'tipo_entidad no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['tipo_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Codigo Entidad Credito | DIAG', 'codigo_entidad no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['codigo_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Nombre Entidad Credito | DIAG', 'nombre_entidad no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Fecha Corte | DIAG', 'fecha_corte no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['fecha_corte'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Formato Fecha Corte ISO | DIAG', 'fecha_corte debe tener formato ISO 8601', '_FIELD_ IS NOT NULL AND _FIELD_ NOT RLIKE ''^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['fecha_corte'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Fecha Corte No Futura | DIAG', 'fecha_corte no debe ser una fecha futura', 'TO_DATE(SUBSTRING(_FIELD_,1,10),''yyyy-MM-dd'') > CURRENT_DATE', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['fecha_corte'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Tipo Persona | DIAG', 'tipo_de_persona no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['tipo_de_persona'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Valores Tipo Persona Validos | DIAG', 'tipo_de_persona debe ser Natural o Jurídica', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''Natural'',''Jurídica'',''Juridica'',''NATURAL'',''JURIDICA'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['tipo_de_persona'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Sexo | DIAG', 'sexo no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['sexo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Valores Sexo Validos | DIAG', 'sexo debe ser Masculino o Femenino', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''Masculino'',''Femenino'',''M'',''F'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['sexo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Tipo Credito | DIAG', 'tipo_de_cr_dito no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['tipo_de_cr_dito'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Montos Desembolsados | DIAG', 'montos_desembolsados no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['montos_desembolsados'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Monto Desembolsado Positivo | DIAG', 'montos_desembolsados debe ser > 0', '_FIELD_ IS NOT NULL AND _FIELD_ <= 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['montos_desembolsados'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Numero Creditos Positivo | DIAG', 'numero_de_creditos debe ser >= 1', '_FIELD_ IS NOT NULL AND _FIELD_ < 1', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['numero_de_creditos'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Tasa Efectiva Rango | DIAG', 'tasa_efectiva_promedio debe estar entre 0 y 100', 'CAST(_FIELD_ AS DOUBLE) < 0 OR CAST(_FIELD_ AS DOUBLE) > 100', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['tasa_efectiva_promedio'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Formato Tasa Efectiva Numerica | DIAG', 'tasa_efectiva_promedio debe ser numérico con decimales', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]+(\.[0-9]+)?$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['tasa_efectiva_promedio'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Garantia Credito | DIAG', 'tipo_de_garant_a no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['tipo_de_garant_a'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Producto Credito | DIAG', 'producto_de_cr_dito no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['producto_de_cr_dito'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Plazo Credito | DIAG', 'plazo_de_cr_dito no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['plazo_de_cr_dito'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Tamanio Empresa | DIAG', 'tama_o_de_empresa no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['tama_o_de_empresa'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Margen Adicional No Negativo | DIAG', 'margen_adicional_a_la no debe ser negativo', '_FIELD_ IS NOT NULL AND _FIELD_ < 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['margen_adicional_a_la'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Tipografia Nombre Entidad Credito | DIAG', 'nombre_entidad debe estar en mayúsculas', '_FIELD_ IS NOT NULL AND TRIM(_FIELD_) != '''' AND _FIELD_ != UPPER(_FIELD_)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Longitud Nombre Entidad Credito | DIAG', 'nombre_entidad debe tener al menos 3 caracteres', 'LENGTH(TRIM(CAST(_FIELD_ AS STRING))) < 3', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Remediacion Sexo Default | REM', 'Normaliza sexo a valores estándar', 'CASE WHEN UPPER(TRIM(CAST(_FIELD_ AS STRING))) IN (''M'',''MASCULINO'',''MALE'') THEN ''Masculino'' WHEN UPPER(TRIM(CAST(_FIELD_ AS STRING))) IN (''F'',''FEMENINO'',''FEMALE'') THEN ''Femenino'' ELSE ''N/A'' END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['sexo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Remediacion Tipo Persona | REM', 'Normaliza tipo_de_persona a valores estándar', 'CASE WHEN UPPER(TRIM(CAST(_FIELD_ AS STRING))) IN (''NATURAL'',''N'') THEN ''Natural'' WHEN UPPER(TRIM(CAST(_FIELD_ AS STRING))) IN (''JURIDICA'',''JURÍDICA'',''J'') THEN ''Jurídica'' ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['tipo_de_persona'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Remediacion Montos Desembolsados Nulos | REM', 'Imputa montos_desembolsados nulos con 0', 'CASE WHEN _FIELD_ IS NULL THEN 0 ELSE _FIELD_ END', 'COMPLETENESS', 'REMEDIATION', 'FieldRule', ARRAY['montos_desembolsados'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Remediacion Fecha Corte Formato | REM', 'Normaliza fecha_corte truncando a YYYY-MM-DD', 'SUBSTRING(_FIELD_,1,10)', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['fecha_corte'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Completitud Grupo Etnico | DIAG', 'grupo_etnico tiene 100% de nulos - verificar fuente', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'SourceRule', ARRAY['grupo_etnico'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Python Scoring Riesgo Credito | DIAG', 'Calcula score de riesgo crediticio multivariable', 'score_credit_risk', 'CONSISTENCY', 'DIAGNOSIS', 'PythonRule', ARRAY['tipo_de_cr_dito','tipo_de_garant_a','tasa_efectiva_promedio','montos_desembolsados','numero_de_creditos'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_reporte_creditos_100m', '100M - Python Outlier Tasa Efectiva | DIAG', 'Detecta tasas efectivas estadísticamente atípicas por tipo de crédito', 'detect_outlier_by_group', 'VALIDITY', 'DIAGNOSIS', 'PythonRule', ARRAY['tasa_efectiva_promedio','tipo_de_cr_dito'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Completitud Periodo Saber11 | DIAG', 'periodo no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['periodo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Tipo Documento Valido Saber11 | DIAG', 'estu_tipodocumento debe estar en lista válida', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''TI'',''CC'',''CE'',''CR'',''PA'',''RC'',''MS'',''AS'',''CD'',''SC'',''TE'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['estu_tipodocumento'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Completitud Consecutivo | DIAG', 'estu_consecutivo no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['estu_consecutivo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Formato Consecutivo Saber11 | DIAG', 'estu_consecutivo debe seguir patrón SB11YYYYNNNNNNNN', '_FIELD_ IS NOT NULL AND _FIELD_ NOT RLIKE ''^SB11[0-9]{12,}$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['estu_consecutivo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Area Ubicacion Valida | DIAG', 'cole_area_ubicacion debe ser RURAL o URBANO', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''RURAL'',''URBANO'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cole_area_ubicacion'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Bilingue Valido | DIAG', 'cole_bilingue debe ser S o N', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''S'',''N'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cole_bilingue'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Calendario Valido | DIAG', 'cole_calendario debe ser A o B', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''A'',''B'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cole_calendario'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Fecha Nacimiento No Futura | DIAG', 'estu_fechanacimiento no debe ser futura', '_FIELD_ > CURRENT_TIMESTAMP', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['estu_fechanacimiento'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Fecha Nacimiento Posterior 1900 | DIAG', 'estu_fechanacimiento debe ser posterior a 1900-01-01', '_FIELD_ < TIMESTAMP ''1900-01-01 00:00:00''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['estu_fechanacimiento'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Genero Valido Saber11 | DIAG', 'estu_genero debe ser M o F', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''M'',''F'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['estu_genero'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Completitud Puntaje Matematicas | DIAG', 'punt_matematicas no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['punt_matematicas'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Rango Puntaje Matematicas | DIAG', 'punt_matematicas debe estar entre 0 y 100', '_FIELD_ IS NOT NULL AND (_FIELD_ < 0 OR _FIELD_ > 100)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['punt_matematicas'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Rango Puntaje Ingles | DIAG', 'punt_ingles debe estar entre 0 y 100', '_FIELD_ IS NOT NULL AND (_FIELD_ < 0 OR _FIELD_ > 100)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['punt_ingles'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Rango Puntaje Global | DIAG', 'punt_global debe estar entre 0 y 500', '_FIELD_ IS NOT NULL AND (_FIELD_ < 0 OR _FIELD_ > 500)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['punt_global'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Desempeno Ingles Valido | DIAG', 'desemp_ingles debe estar en niveles MCER válidos', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''A-'',''A1'',''A2'',''B1'',''B2'',''C1'',''C+'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['desemp_ingles'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Completitud Nombre Establecimiento | DIAG', 'cole_nombre_establecimiento no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['cole_nombre_establecimiento'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Genero Colegio Valido | DIAG', 'cole_genero debe ser MIXTO, MASCULINO o FEMENINO', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''MIXTO'',''MASCULINO'',''FEMENINO'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cole_genero'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Estado Investigacion Valido | DIAG', 'estu_estadoinvestigacion debe ser PUBLICAR o INVALIDO', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''PUBLICAR'',''INVALIDO'',''EN PROCESO'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['estu_estadoinvestigacion'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Privado Libertad Binario | DIAG', 'estu_privado_libertad debe ser S o N', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''S'',''N'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['estu_privado_libertad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Estrato Vivienda Valido | DIAG', 'fami_estratovivienda debe ser Estrato 1 a 6 o Sin Estrato', '_FIELD_ IS NOT NULL AND _FIELD_ NOT RLIKE ''^(Estrato [1-6]|Sin Estrato)$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['fami_estratovivienda'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Completitud Puntaje Global | DIAG', 'punt_global no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['punt_global'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Codigo DANE Establecimiento Valido | DIAG', 'cole_cod_dane_establecimiento debe ser numérico de 12 dígitos', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]{12}$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cole_cod_dane_establecimiento'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Naturaleza Colegio Valida | DIAG', 'cole_naturaleza debe ser OFICIAL o NO OFICIAL', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''OFICIAL'',''NO OFICIAL'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cole_naturaleza'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Remediacion Genero Saber11 | REM', 'Normaliza estu_genero a M/F', 'CASE WHEN UPPER(TRIM(CAST(_FIELD_ AS STRING))) IN (''MASCULINO'',''MALE'',''HOMBRE'',''H'') THEN ''M'' WHEN UPPER(TRIM(CAST(_FIELD_ AS STRING))) IN (''FEMENINO'',''FEMALE'',''MUJER'',''F'') THEN ''F'' ELSE NULL END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['estu_genero'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Remediacion Puntaje Invalido | REM', 'Anula puntajes fuera de rango', 'CASE WHEN _FIELD_ < 0 OR _FIELD_ > 100 THEN NULL ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['punt_matematicas','punt_ingles'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Remediacion Fecha Nacimiento Default | REM', 'Reemplaza fechas < 1900 por NULL', 'CASE WHEN _FIELD_ < TIMESTAMP ''1900-01-01 00:00:00'' THEN NULL ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['estu_fechanacimiento'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Unicidad Consecutivo Saber11 | DIAG', 'estu_consecutivo debe ser único por periodo', 'COUNT(*) OVER (PARTITION BY _FIELD_, periodo) > 1', 'UNIQUENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['estu_consecutivo'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Sede Principal Valida | DIAG', 'cole_sede_principal debe ser S o N', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''S'',''N'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['cole_sede_principal'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Python Scoring Educativo | DIAG', 'Calcula score de calidad educativa por establecimiento', 'score_educational_quality', 'CONSISTENCY', 'DIAGNOSIS', 'PythonRule', ARRAY['punt_global','punt_matematicas','punt_ingles','punt_lectura_critica','cole_naturaleza'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_saber11_resultados_10m', '10M - Python Outlier Puntaje Global | DIAG', 'Detecta outliers en punt_global por municipio', 'detect_outlier_by_group', 'VALIDITY', 'DIAGNOSIS', 'PythonRule', ARRAY['punt_global','cole_cod_mcpio_ubicacion'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Completitud Nivel Entidad | DIAG', 'nivel_entidad no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['nivel_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Nivel Entidad Valido | DIAG', 'nivel_entidad debe ser NACIONAL, DEPARTAMENTAL o MUNICIPAL', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''NACIONAL'',''DEPARTAMENTAL'',''MUNICIPAL'',''DISTRITAL'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['nivel_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Completitud Codigo Entidad SECOP | DIAG', 'codigo_entidad_en_secop no debe ser nulo', '_FIELD_ IS NULL', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['codigo_entidad_en_secop'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Completitud Nombre Entidad SECOP | DIAG', 'nombre_de_la_entidad no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_de_la_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Formato NIT Entidad SECOP | DIAG', 'nit_de_la_entidad debe ser numérico de 9-11 dígitos', '_FIELD_ IS NOT NULL AND CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]{9,11}$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['nit_de_la_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Completitud Estado Proceso | DIAG', 'estado_del_proceso no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['estado_del_proceso'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Estado Proceso Valido | DIAG', 'estado_del_proceso debe estar en lista de estados válidos', '_FIELD_ IS NOT NULL AND _FIELD_ NOT IN (''Liquidado'',''Celebrado'',''En Ejecucion'',''Terminado'',''Cancelado'',''Suspendido'')', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['estado_del_proceso'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Completitud Modalidad Contratacion | DIAG', 'modalidad_de_contraci_n no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['modalidad_de_contraci_n'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Completitud Objeto Contrato | DIAG', 'objeto_a_contratar no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['objeto_a_contratar'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Longitud Objeto Contrato | DIAG', 'objeto_a_contratar debe tener al menos 10 caracteres', 'LENGTH(TRIM(CAST(_FIELD_ AS STRING))) < 10', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['objeto_a_contratar'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Completitud Tipo Contrato | DIAG', 'tipo_de_contrato no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['tipo_de_contrato'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Completitud Fecha Firma | DIAG', 'fecha_de_firma_del_contrato no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['fecha_de_firma_del_contrato'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Formato Fecha Firma ISO | DIAG', 'fecha_de_firma_del_contrato debe tener formato ISO 8601', '_FIELD_ IS NOT NULL AND _FIELD_ NOT RLIKE ''^[0-9]{4}-[0-9]{2}-[0-9]{2}T''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['fecha_de_firma_del_contrato'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Fecha Inicio Posterior Firma | DIAG', 'fecha_inicio_ejecuci_n debe ser >= fecha_de_firma_del_contrato', 'SUBSTRING(_FIELD_,1,10) < SUBSTRING(fecha_de_firma_del_contrato,1,10)', 'CONSISTENCY', 'DIAGNOSIS', 'FieldRule', ARRAY['fecha_inicio_ejecuci_n'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Fecha Fin Posterior Inicio | DIAG', 'fecha_fin_ejecuci_n debe ser >= fecha_inicio_ejecuci_n', 'SUBSTRING(_FIELD_,1,10) < SUBSTRING(fecha_inicio_ejecuci_n,1,10)', 'CONSISTENCY', 'DIAGNOSIS', 'FieldRule', ARRAY['fecha_fin_ejecuci_n'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Valor Contrato Positivo | DIAG', 'valor_contrato debe ser > 0', '_FIELD_ IS NOT NULL AND _FIELD_ <= 0', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['valor_contrato'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Rango Valor Contrato | DIAG', 'valor_contrato debe estar en rango razonable (> 0 y <= 100 billones)', '_FIELD_ > 100000000000000', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['valor_contrato'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Completitud Contratista | DIAG', 'nom_raz_social_contratista no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['nom_raz_social_contratista'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Completitud URL Contrato | DIAG', 'url_contrato no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['url_contrato'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Formato URL HTTPS | DIAG', 'url_contrato debe iniciar con https://', '_FIELD_ IS NOT NULL AND _FIELD_ NOT RLIKE ''^https?://''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['url_contrato'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Formato Documento Proveedor NIT | DIAG', 'documento_proveedor debe ser numérico o NIT con guión', 'CAST(_FIELD_ AS STRING) NOT RLIKE ''^[0-9]{6,12}(-[0-9])?$''', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['documento_proveedor'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Completitud Numero Proceso | DIAG', 'numero_de_proceso no debe ser nulo', '_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''''', 'COMPLETENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['numero_de_proceso'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Unicidad Numero Proceso SECOP | DIAG', 'numero_de_proceso debe ser único en la fuente', 'COUNT(*) OVER (PARTITION BY _FIELD_) > 1', 'UNIQUENESS', 'DIAGNOSIS', 'FieldRule', ARRAY['numero_de_proceso'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Tipografia Nombre Entidad SECOP | DIAG', 'nombre_de_la_entidad debe estar en mayúsculas', '_FIELD_ IS NOT NULL AND TRIM(_FIELD_) != '''' AND _FIELD_ != UPPER(_FIELD_)', 'VALIDITY', 'DIAGNOSIS', 'FieldRule', ARRAY['nombre_de_la_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Remediacion Valor Contrato Negativo | REM', 'Reemplaza valor_contrato negativo por NULL', 'CASE WHEN _FIELD_ IS NOT NULL AND _FIELD_ <= 0 THEN NULL ELSE _FIELD_ END', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['valor_contrato'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Remediacion NIT Entidad SECOP | REM', 'Elimina caracteres no numéricos del NIT', 'REGEXP_REPLACE(CAST(_FIELD_ AS STRING), ''[^0-9]'', '''')', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['nit_de_la_entidad'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Remediacion Tipografia Contratista | REM', 'Convierte nombre_contratista a mayúsculas', 'UPPER(TRIM(CAST(_FIELD_ AS STRING)))', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['nom_raz_social_contratista'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Remediacion Fecha Firma Formato | REM', 'Normaliza fecha_de_firma a YYYY-MM-DD', 'SUBSTRING(_FIELD_,1,10)', 'VALIDITY', 'REMEDIATION', 'FieldRule', ARRAY['fecha_de_firma_del_contrato'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Python Scoring Contrato SECOP | DIAG', 'Calcula score de calidad del contrato SECOP', 'score_contract_quality', 'CONSISTENCY', 'DIAGNOSIS', 'PythonRule', ARRAY['valor_contrato','estado_del_proceso','fecha_de_firma_del_contrato','fecha_inicio_ejecuci_n','fecha_fin_ejecuci_n','nom_raz_social_contratista'], NULL);
INSERT INTO _bq_rules(source_slug, rule_name, description, expression, dimension, rule_type, app_type, target_fields, diag_local_id)
VALUES('tabla_secop_contratos_20m', '20M - Python Outlier Valor Contrato | DIAG', 'Detecta valores de contrato estadísticamente atípicos por modalidad', 'detect_outlier_by_group', 'VALIDITY', 'DIAGNOSIS', 'PythonRule', ARRAY['valor_contrato','modalidad_de_contraci_n'], NULL);

-- Insertar en tabla rule
DO $$
DECLARE
  r_max  BIGINT;
  i      RECORD;
BEGIN
  SELECT COALESCE(MAX(CAST(id AS BIGINT)), 0) INTO r_max FROM rule;
  FOR i IN SELECT * FROM _bq_rules ORDER BY local_id LOOP
    IF NOT EXISTS (SELECT 1 FROM rule WHERE name = i.rule_name) THEN
      r_max := r_max + 1;
      INSERT INTO rule(
        id, created_at, updated_at, deleted_at, deleted,
        name, description, expression, dimension, type, status,
        application_type, subsidiary_id, rule_type_id, model,
        context_columns, diagnosis_rule_id, excel_rule_id
      ) VALUES (
        r_max::TEXT, NOW(), NOW(), NULL, false,
        i.rule_name, i.description, i.expression, i.dimension, i.rule_type, 'ACTIVE',
        i.app_type, '', '', '', '', NULL, NULL
      );
    END IF;
    UPDATE _bq_rules SET rule_db_id = (SELECT id FROM rule WHERE name = i.rule_name)
    WHERE local_id = i.local_id;
  END LOOP;
END $$;

-- ============================================================
-- 4. SUBTIPOS DE REGLA
-- ============================================================

DO $$
DECLARE
  fr_max  BIGINT;
  sr_max  BIGINT;
  pr_max  BIGINT;
  i       RECORD;
BEGIN
  SELECT COALESCE(MAX(CAST(id AS BIGINT)), 0) INTO fr_max FROM field_rule;
  SELECT COALESCE(MAX(CAST(id AS BIGINT)), 0) INTO sr_max FROM source_rule;
  SELECT COALESCE(MAX(CAST(id AS BIGINT)), 0) INTO pr_max FROM python_fun_rule;

  FOR i IN SELECT * FROM _bq_rules ORDER BY local_id LOOP
    IF i.rule_db_id IS NULL THEN CONTINUE; END IF;

    IF i.app_type = 'FieldRule' THEN
      IF NOT EXISTS (SELECT 1 FROM field_rule WHERE rule_id = i.rule_db_id) THEN
        fr_max := fr_max + 1;
        INSERT INTO field_rule(id, rule_id, created_at, updated_at, deleted)
        VALUES(fr_max::TEXT, i.rule_db_id, NOW(), NOW(), false);
      END IF;
      UPDATE _bq_rules SET sub_db_id = (SELECT id FROM field_rule WHERE rule_id = i.rule_db_id)
      WHERE local_id = i.local_id;

    ELSIF i.app_type = 'SourceRule' THEN
      IF NOT EXISTS (SELECT 1 FROM source_rule WHERE rule_id = i.rule_db_id) THEN
        sr_max := sr_max + 1;
        INSERT INTO source_rule(id, rule_id, created_at, updated_at, deleted)
        VALUES(sr_max::TEXT, i.rule_db_id, NOW(), NOW(), false);
      END IF;
      UPDATE _bq_rules SET sub_db_id = (SELECT id FROM source_rule WHERE rule_id = i.rule_db_id)
      WHERE local_id = i.local_id;

    ELSIF i.app_type IN ('PythonRule','UDFRule') THEN
      IF NOT EXISTS (SELECT 1 FROM python_fun_rule WHERE rule_id = i.rule_db_id) THEN
        pr_max := pr_max + 1;
        INSERT INTO python_fun_rule(id, rule_id, function_name, created_at, updated_at, deleted)
        VALUES(pr_max::TEXT, i.rule_db_id, i.expression, NOW(), NOW(), false);
      END IF;
      UPDATE _bq_rules SET sub_db_id = (SELECT id FROM python_fun_rule WHERE rule_id = i.rule_db_id)
      WHERE local_id = i.local_id;
    END IF;
  END LOOP;
END $$;

-- ============================================================
-- 5. ASOCIACIONES CAMPO-REGLA
-- ============================================================

DO $$
DECLARE
  i      RECORD;
  f      TEXT;
  sf_id  TEXT;
BEGIN
  FOR i IN SELECT * FROM _bq_rules ORDER BY local_id LOOP
    IF i.sub_db_id IS NULL THEN CONTINUE; END IF;
    FOREACH f IN ARRAY i.target_fields LOOP
      SELECT db_id INTO sf_id FROM _bq_fields
      WHERE source_slug = i.source_slug AND field_name = f;
      IF sf_id IS NULL THEN CONTINUE; END IF;

      IF i.app_type = 'FieldRule' THEN
        INSERT INTO field_rule_source_field(field_rule_id, source_field_id)
        VALUES(i.sub_db_id, sf_id)
        ON CONFLICT DO NOTHING;

      ELSIF i.app_type IN ('PythonRule','UDFRule') THEN
        INSERT INTO python_fun_rule_source_field(python_fun_rule_id, source_field_id)
        VALUES(i.sub_db_id, sf_id)
        ON CONFLICT DO NOTHING;
      END IF;
    END LOOP;
  END LOOP;
END $$;

-- ============================================================
-- 6. ENLAZAR REGLAS DE REMEDIACIÓN CON SU DIAGNÓSTICO
-- ============================================================

DO $$
DECLARE
  rem RECORD;
  diag_offset_rules TEXT[] := ARRAY(
    SELECT rule_name FROM _bq_rules WHERE rule_type = 'DIAGNOSIS' ORDER BY local_id
  );
BEGIN
  FOR rem IN
    SELECT r2.rule_db_id AS rem_id,
           r1.rule_db_id AS diag_id
    FROM _bq_rules r2
    JOIN _bq_rules r1 ON r1.source_slug = r2.source_slug
      AND r1.rule_type = 'DIAGNOSIS'
      AND r2.rule_type = 'REMEDIATION'
      AND r1.target_fields && r2.target_fields
      AND r1.local_id < r2.local_id
  LOOP
    UPDATE rule
    SET diagnosis_rule_id = rem.diag_id,
        updated_at = NOW()
    WHERE id = rem.rem_id
      AND diagnosis_rule_id IS NULL;
  END LOOP;
END $$;

-- ============================================================
-- 7. PLANES DE REMEDIACIÓN (fix_plan)
-- ============================================================

DO $$
DECLARE
  fp_max BIGINT;
  i      RECORD;
BEGIN
  SELECT COALESCE(MAX(CAST(id AS BIGINT)), 0) INTO fp_max FROM fix_plan;
  FOR i IN
    SELECT rule_db_id, rule_name, description, source_slug, dimension
    FROM _bq_rules
    WHERE rule_type = 'REMEDIATION' AND rule_db_id IS NOT NULL
  LOOP
    IF NOT EXISTS (SELECT 1 FROM fix_plan WHERE rule_id = i.rule_db_id) THEN
      fp_max := fp_max + 1;
      INSERT INTO fix_plan(id, rule_id, name, description, status, created_at, updated_at, deleted)
      VALUES(
        fp_max::TEXT,
        i.rule_db_id,
        'Plan: ' || i.rule_name,
        'Plan de remediación automático para: ' || i.description,
        'ACTIVE',
        NOW(), NOW(), false
      );
    END IF;
  END LOOP;
END $$;

-- ============================================================
-- 8. VALIDACIONES Y REPORTE FINAL
-- ============================================================

DO $$
DECLARE
  cnt_rules     INTEGER;
  cnt_fr        INTEGER;
  cnt_sr        INTEGER;
  cnt_pr        INTEGER;
  cnt_assoc     INTEGER;
  cnt_fp        INTEGER;
BEGIN
  SELECT COUNT(*) INTO cnt_rules FROM _bq_rules WHERE rule_db_id IS NOT NULL;
  SELECT COUNT(*) INTO cnt_fr    FROM _bq_rules WHERE app_type = 'FieldRule' AND sub_db_id IS NOT NULL;
  SELECT COUNT(*) INTO cnt_sr    FROM _bq_rules WHERE app_type = 'SourceRule' AND sub_db_id IS NOT NULL;
  SELECT COUNT(*) INTO cnt_pr    FROM _bq_rules WHERE app_type IN ('PythonRule','UDFRule') AND sub_db_id IS NOT NULL;
  SELECT COUNT(*) INTO cnt_assoc FROM field_rule_source_field frsf
    JOIN field_rule fr ON fr.id = frsf.field_rule_id
    JOIN rule r ON r.id = fr.rule_id
    WHERE r.name LIKE '%| DIAG' OR r.name LIKE '%| REM' OR r.name LIKE '%| PYTHON';
  SELECT COUNT(*) INTO cnt_fp FROM fix_plan;

  RAISE NOTICE '======================================================';
  RAISE NOTICE 'BLOOQUALITY - Resultado de inserción:';
  RAISE NOTICE '  Reglas insertadas     : %', cnt_rules;
  RAISE NOTICE '  FieldRule             : %', cnt_fr;
  RAISE NOTICE '  SourceRule            : %', cnt_sr;
  RAISE NOTICE '  PythonRule/UDFRule    : %', cnt_pr;
  RAISE NOTICE '  Asociaciones campo    : %', cnt_assoc;
  RAISE NOTICE '  Planes de remediación : %', cnt_fp;
  RAISE NOTICE '======================================================';

  IF cnt_rules < 240 THEN
    RAISE WARNING 'Menos de 240 reglas insertadas: %', cnt_rules;
  END IF;
END $$;

-- ============================================================
-- 9. LIMPIEZA DE TABLAS TEMPORALES
-- ============================================================

DROP TABLE IF EXISTS _bq_sources;
DROP TABLE IF EXISTS _bq_fields;
DROP TABLE IF EXISTS _bq_rules;

COMMIT;

-- FIN: blooquality_reglas_costos.sql
