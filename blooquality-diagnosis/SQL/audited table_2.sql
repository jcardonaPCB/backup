-- =============================================
-- PASO 1: LIMPIAR OBJETOS EXISTENTES
-- =============================================
DROP FUNCTION IF EXISTS bq_audited_tables.do_refresh_audited_clientes(text, int) CASCADE;
DROP FUNCTION IF EXISTS bq_audited_tables.do_refresh_audited_clientes(text, integer) CASCADE;
DROP FUNCTION IF EXISTS bq_audited_tables.do_refresh_audited_clientes(text) CASCADE;
DROP FUNCTION IF EXISTS bq_audited_tables.do_refresh_audited_proveedores(text, int) CASCADE;
DROP FUNCTION IF EXISTS bq_audited_tables.do_refresh_audited_proveedores(text, integer) CASCADE;
DROP FUNCTION IF EXISTS bq_audited_tables.do_refresh_audited_proveedores(text) CASCADE;

DROP TABLE IF EXISTS bq_audited_tables.caq_datos_clientes_audited;
DROP TABLE IF EXISTS bq_audited_tables.lam_datos_clientes_audited;
DROP TABLE IF EXISTS bq_audited_tables.nvt_datos_clientes_audited;
DROP TABLE IF EXISTS bq_audited_tables.pri_datos_clientes_audited;
DROP TABLE IF EXISTS bq_audited_tables.caq_datos_proveedores_audited;
DROP TABLE IF EXISTS bq_audited_tables.lam_datos_proveedores_audited;
DROP TABLE IF EXISTS bq_audited_tables.nvt_datos_proveedores_audited;
DROP TABLE IF EXISTS bq_audited_tables.pri_datos_proveedores_audited;


-- =============================================
-- PASO 2: CREAR TABLAS VACÍAS (estructura)
-- =============================================

-- CLIENTES
CREATE TABLE bq_audited_tables.caq_datos_clientes_audited AS
SELECT u.nombre, u.numero_de_identificacion, u.fiscal_pais, u.fiscal_numero_de_registro,
    u.cuenta_clase_de_cliente, u.cuenta_profile_class, u.cuenta_limite_de_credtio,
    u.cuenta_codigo_de_moneda, u.cuenta_check_de_credito, u.cuenta_termino_de_pago,
    u.country, u.address1, u.city, u.state, u.postal_code, u.enter_party_site_information,
    u.direccion_primaria, u.tipo_de_documento, u.actividad_economica, u.naturaleza,
    u.soporte_nof, u.distrito, u.salesperson, u.site_customer_category_code, u.finalidad,
    u.revenue_account, u.receivable_account, u.person_first_name, u.person_last_name,
    u.telefono_completo, u.email_address, u.responsibility_type, u.fiscal_class_code,
    u.tax_classification_code, u.subsidiary_id, u.id::text AS id, fra.source_name,
    r.name AS nombre_regla, fra.column_name AS columna_con_hallazgo,
    fra.failed_value AS hallazgo,
    CASE WHEN fra.failed_value IS NULL THEN 'CONFORME' ELSE 'NO CONFORME' END AS estado_conformidad
FROM tenant_data.caq_datos_clientes_2 AS u
LEFT JOIN bq_results.failed_records_audit fra
    ON u.id::text = fra.record_id AND fra.source_name = 'caq_datos_clientes'
LEFT JOIN bq_internal.rule r ON fra.rule_id::integer = r.id
WHERE 1=0;

CREATE TABLE bq_audited_tables.lam_datos_clientes_audited AS
SELECT u.nombre, u.numero_de_identificacion, u.fiscal_pais, u.fiscal_numero_de_registro,
    u.cuenta_clase_de_cliente, u.cuenta_profile_class, u.cuenta_limite_de_credtio,
    u.cuenta_codigo_de_moneda, u.cuenta_check_de_credito, u.cuenta_termino_de_pago,
    u.country, u.address1, u.city, u.state, u.postal_code, u.enter_party_site_information,
    u.direccion_primaria, u.tipo_de_documento, u.actividad_economica, u.naturaleza,
    u.soporte_nof, u.distrito, u.salesperson, u.site_customer_category_code, u.finalidad,
    u.revenue_account, u.receivable_account, u.person_first_name, u.person_last_name,
    u.telefono_completo, u.email_address, u.responsibility_type, u.fiscal_class_code,
    u.tax_classification_code, u.subsidiary_id, u.id::text AS id, fra.source_name,
    r.name AS nombre_regla, fra.column_name AS columna_con_hallazgo,
    fra.failed_value AS hallazgo,
    CASE WHEN fra.failed_value IS NULL THEN 'CONFORME' ELSE 'NO CONFORME' END AS estado_conformidad
FROM tenant_data.lam_datos_clientes_2 AS u
LEFT JOIN bq_results.failed_records_audit fra
    ON u.id::text = fra.record_id AND fra.source_name = 'lam_datos_clientes'
LEFT JOIN bq_internal.rule r ON fra.rule_id::integer = r.id
WHERE 1=0;

CREATE TABLE bq_audited_tables.nvt_datos_clientes_audited AS
SELECT u.nombre, u.numero_de_identificacion, u.fiscal_pais, u.fiscal_numero_de_registro,
    u.cuenta_clase_de_cliente, u.cuenta_profile_class, u.cuenta_limite_de_credtio,
    u.cuenta_codigo_de_moneda, u.cuenta_check_de_credito, u.cuenta_termino_de_pago,
    u.country, u.address1, u.city, u.state, u.postal_code, u.enter_party_site_information,
    u.direccion_primaria, u.tipo_de_documento, u.actividad_economica, u.naturaleza,
    u.soporte_nof, u.distrito, u.salesperson, u.site_customer_category_code, u.finalidad,
    u.revenue_account, u.receivable_account, u.person_first_name, u.person_last_name,
    u.telefono_completo, u.email_address, u.responsibility_type, u.fiscal_class_code,
    u.tax_classification_code, u.subsidiary_id, u.id::text AS id, fra.source_name,
    r.name AS nombre_regla, fra.column_name AS columna_con_hallazgo,
    fra.failed_value AS hallazgo,
    CASE WHEN fra.failed_value IS NULL THEN 'CONFORME' ELSE 'NO CONFORME' END AS estado_conformidad
FROM tenant_data.nvt_datos_clientes_2 AS u
LEFT JOIN bq_results.failed_records_audit fra
    ON u.id::text = fra.record_id AND fra.source_name = 'nvt_datos_clientes'
LEFT JOIN bq_internal.rule r ON fra.rule_id::integer = r.id
WHERE 1=0;

CREATE TABLE bq_audited_tables.pri_datos_clientes_audited AS
SELECT u.nombre, u.numero_de_identificacion, u.fiscal_pais, u.fiscal_numero_de_registro,
    u.cuenta_clase_de_cliente, u.cuenta_profile_class, u.cuenta_limite_de_credtio,
    u.cuenta_codigo_de_moneda, u.cuenta_check_de_credito, u.cuenta_termino_de_pago,
    u.country, u.address1, u.city, u.state, u.postal_code, u.enter_party_site_information,
    u.direccion_primaria, u.tipo_de_documento, u.actividad_economica, u.naturaleza,
    u.soporte_nof, u.distrito, u.salesperson, u.site_customer_category_code, u.finalidad,
    u.revenue_account, u.receivable_account, u.person_first_name, u.person_last_name,
    u.telefono_completo, u.email_address, u.responsibility_type, u.fiscal_class_code,
    u.tax_classification_code, u.subsidiary_id, u.id::text AS id, fra.source_name,
    r.name AS nombre_regla, fra.column_name AS columna_con_hallazgo,
    fra.failed_value AS hallazgo,
    CASE WHEN fra.failed_value IS NULL THEN 'CONFORME' ELSE 'NO CONFORME' END AS estado_conformidad
FROM tenant_data.pri_datos_clientes_2 AS u
LEFT JOIN bq_results.failed_records_audit fra
    ON u.id::text = fra.record_id AND fra.source_name = 'pri_datos_clientes'
LEFT JOIN bq_internal.rule r ON fra.rule_id::integer = r.id
WHERE 1=0;

-- PROVEEDORES
CREATE TABLE bq_audited_tables.caq_datos_proveedores_audited AS
SELECT p.cabecera_party_name1, p.cabecera_corporate_website, p.cabecera_tax_classification_code,
    p.cabecera_rep_registration_number, p.cabecera_territory_short_name, p.cabecera_supplier_tax_payer_id,
    p.site_bu_name, p.site_supplier_notif_method, p.site_email_address,
    p.site_invoice_currency_code, p.site_payment_currency_code, p.site_payment_terms,
    p.site_bancos_country, p.site_bancos_masked_account_num, p.site_bancos_bank_name,
    p.site_bancos_currency_code, p.site_bancos_bank_account_name, p.site_bancos_delivery_method,
    p.site_bancos_remit_advice_email, p.direcciones_country, p.direcciones_address1,
    p.direcciones_city, p.direcciones_postal_code, p.direcciones_phone_number,
    p.direcciones_email_address, p.direcciones_document_type, p.direcciones_soporte_nof,
    p.contactos_person_first_name, p.contactos_person_middle_name, p.contactos_person_last_name,
    p.contactos_job_title, p.contactos_administrative_contact, p.contactos_phone_number,
    p.contactos_email_address, p.contactos_flag_cert_retenc, p.subsidiary_id, fra.source_name,
    p.id::text AS id,
    r.name AS nombre_regla, fra.column_name AS columna_con_hallazgo,
    fra.failed_value AS hallazgo,
    CASE WHEN fra.failed_value IS NULL THEN 'CONFORME' ELSE 'NO CONFORME' END AS estado_conformidad
FROM tenant_data.caq_datos_proveedores_2 AS p
LEFT JOIN bq_results.failed_records_audit fra
    ON p.id::text = fra.record_id AND fra.source_name = 'caq_datos_proveedores'
LEFT JOIN bq_internal.rule r ON fra.rule_id::integer = r.id
WHERE 1=0;

CREATE TABLE bq_audited_tables.lam_datos_proveedores_audited AS
SELECT p.cabecera_party_name1, p.cabecera_corporate_website, p.cabecera_tax_classification_code,
    p.cabecera_rep_registration_number, p.cabecera_territory_short_name, p.cabecera_supplier_tax_payer_id,
    p.site_bu_name, p.site_supplier_notif_method, p.site_email_address,
    p.site_invoice_currency_code, p.site_payment_currency_code, p.site_payment_terms,
    p.site_bancos_country, p.site_bancos_masked_account_num, p.site_bancos_bank_name,
    p.site_bancos_currency_code, p.site_bancos_bank_account_name, p.site_bancos_delivery_method,
    p.site_bancos_remit_advice_email, p.direcciones_country, p.direcciones_address1,
    p.direcciones_city, p.direcciones_postal_code, p.direcciones_phone_number,
    p.direcciones_email_address, p.direcciones_document_type, p.direcciones_soporte_nof,
    p.contactos_person_first_name, p.contactos_person_middle_name, p.contactos_person_last_name,
    p.contactos_job_title, p.contactos_administrative_contact, p.contactos_phone_number,
    p.contactos_email_address, p.contactos_flag_cert_retenc, p.subsidiary_id, fra.source_name,
    p.id::text AS id,
    r.name AS nombre_regla, fra.column_name AS columna_con_hallazgo,
    fra.failed_value AS hallazgo,
    CASE WHEN fra.failed_value IS NULL THEN 'CONFORME' ELSE 'NO CONFORME' END AS estado_conformidad
FROM tenant_data.lam_datos_proveedores_2 AS p
LEFT JOIN bq_results.failed_records_audit fra
    ON p.id::text = fra.record_id AND fra.source_name = 'lam_datos_proveedores'
LEFT JOIN bq_internal.rule r ON fra.rule_id::integer = r.id
WHERE 1=0;

CREATE TABLE bq_audited_tables.nvt_datos_proveedores_audited AS
SELECT p.cabecera_party_name1, p.cabecera_corporate_website, p.cabecera_tax_classification_code,
    p.cabecera_rep_registration_number, p.cabecera_territory_short_name, p.cabecera_supplier_tax_payer_id,
    p.site_bu_name, p.site_supplier_notif_method, p.site_email_address,
    p.site_invoice_currency_code, p.site_payment_currency_code, p.site_payment_terms,
    p.site_bancos_country, p.site_bancos_masked_account_num, p.site_bancos_bank_name,
    p.site_bancos_currency_code, p.site_bancos_bank_account_name, p.site_bancos_delivery_method,
    p.site_bancos_remit_advice_email, p.direcciones_country, p.direcciones_address1,
    p.direcciones_city, p.direcciones_postal_code, p.direcciones_phone_number,
    p.direcciones_email_address, p.direcciones_document_type, p.direcciones_soporte_nof,
    p.contactos_person_first_name, p.contactos_person_middle_name, p.contactos_person_last_name,
    p.contactos_job_title, p.contactos_administrative_contact, p.contactos_phone_number,
    p.contactos_email_address, p.contactos_flag_cert_retenc, p.subsidiary_id, fra.source_name,
    p.id::text AS id,
    r.name AS nombre_regla, fra.column_name AS columna_con_hallazgo,
    fra.failed_value AS hallazgo,
    CASE WHEN fra.failed_value IS NULL THEN 'CONFORME' ELSE 'NO CONFORME' END AS estado_conformidad
FROM tenant_data.nvt_datos_proveedores_2 AS p
LEFT JOIN bq_results.failed_records_audit fra
    ON p.id::text = fra.record_id AND fra.source_name = 'nvt_datos_proveedores'
LEFT JOIN bq_internal.rule r ON fra.rule_id::integer = r.id
WHERE 1=0;

CREATE TABLE bq_audited_tables.pri_datos_proveedores_audited AS
SELECT p.cabecera_party_name1, p.cabecera_corporate_website, p.cabecera_tax_classification_code,
    p.cabecera_rep_registration_number, p.cabecera_territory_short_name, p.cabecera_supplier_tax_payer_id,
    p.site_bu_name, p.site_supplier_notif_method, p.site_email_address,
    p.site_invoice_currency_code, p.site_payment_currency_code, p.site_payment_terms,
    p.site_bancos_country, p.site_bancos_masked_account_num, p.site_bancos_bank_name,
    p.site_bancos_currency_code, p.site_bancos_bank_account_name, p.site_bancos_delivery_method,
    p.site_bancos_remit_advice_email, p.direcciones_country, p.direcciones_address1,
    p.direcciones_city, p.direcciones_postal_code, p.direcciones_phone_number,
    p.direcciones_email_address, p.direcciones_document_type, p.direcciones_soporte_nof,
    p.contactos_person_first_name, p.contactos_person_middle_name, p.contactos_person_last_name,
    p.contactos_job_title, p.contactos_administrative_contact, p.contactos_phone_number,
    p.contactos_email_address, p.contactos_flag_cert_retenc, p.subsidiary_id, fra.source_name,
    p.id::text AS id,
    r.name AS nombre_regla, fra.column_name AS columna_con_hallazgo,
    fra.failed_value AS hallazgo,
    CASE WHEN fra.failed_value IS NULL THEN 'CONFORME' ELSE 'NO CONFORME' END AS estado_conformidad
FROM tenant_data.pri_datos_proveedores_2 AS p
LEFT JOIN bq_results.failed_records_audit fra
    ON p.id::text = fra.record_id AND fra.source_name = 'pri_datos_proveedores'
LEFT JOIN bq_internal.rule r ON fra.rule_id::integer = r.id
WHERE 1=0;


-- =============================================
-- PASO 3: CREAR FUNCIONES DE REFRESH
-- =============================================

CREATE OR REPLACE FUNCTION bq_audited_tables.do_refresh_audited_clientes(
    source_prefix text,
    p_run_id uuid DEFAULT NULL
)
RETURNS void AS $$
DECLARE
    target_table text := 'bq_audited_tables.' || source_prefix || '_datos_clientes_audited';
    source_name  text := source_prefix || '_datos_clientes_2';
    source_table text := 'tenant_data.' || source_prefix || '_datos_clientes_2';
    v_run_id     uuid;
BEGIN
    -- Resolve run_id: use provided or fall back to latest
    IF p_run_id IS NULL THEN
        SELECT run_id::uuid INTO v_run_id FROM bq_results.d_control ORDER BY timestamp DESC LIMIT 1;
    ELSE
        v_run_id := p_run_id;
    END IF;

    EXECUTE format('DELETE FROM %s', target_table);

    EXECUTE format('
        INSERT INTO %s
        SELECT u.nombre, u.numero_de_identificacion, u.fiscal_pais, u.fiscal_numero_de_registro,
            u.cuenta_clase_de_cliente, u.cuenta_profile_class, u.cuenta_limite_de_credtio,
            u.cuenta_codigo_de_moneda, u.cuenta_check_de_credito, u.cuenta_termino_de_pago,
            u.country, u.address1, u.city, u.state, u.postal_code, u.enter_party_site_information,
            u.direccion_primaria, u.tipo_de_documento, u.actividad_economica, u.naturaleza,
            u.soporte_nof, u.distrito, u.salesperson, u.site_customer_category_code, u.finalidad,
            u.revenue_account, u.receivable_account, u.person_first_name, u.person_last_name,
            u.telefono_completo, u.email_address, u.responsibility_type, u.fiscal_class_code,
            u.tax_classification_code, u.subsidiary_id, u.id::text, fra.source_name,
            r.name AS nombre_regla,
            fra.column_name AS columna_con_hallazgo,
            fra.failed_value AS hallazgo,
            CASE WHEN fra.failed_value IS NULL THEN ''CONFORME'' ELSE ''NO CONFORME'' END AS estado_conformidad
        FROM %s AS u
        LEFT JOIN bq_results.failed_records_audit fra
            ON u.id::text = fra.record_id
           AND fra.source_name = %L
           AND fra.run_id::uuid = %L
        LEFT JOIN bq_internal.rule r ON fra.rule_id::integer = r.id
        ORDER BY estado_conformidad DESC, u.id::text, fra.rule_id, fra.column_name',
        target_table, source_table, source_name, v_run_id
    );
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION bq_audited_tables.do_refresh_audited_proveedores(
    source_prefix text,
    p_run_id uuid DEFAULT NULL
)
RETURNS void AS $$
DECLARE
    target_table text := 'bq_audited_tables.' || source_prefix || '_datos_proveedores_audited';
    source_name  text := source_prefix || '_datos_proveedores_2';
    source_table text := 'tenant_data.' || source_prefix || '_datos_proveedores_2';
    v_run_id     uuid;
BEGIN
    -- Resolve run_id: use provided or fall back to latest
    IF p_run_id IS NULL THEN
        SELECT run_id::uuid INTO v_run_id FROM bq_results.d_control ORDER BY timestamp DESC LIMIT 1;
    ELSE
        v_run_id := p_run_id;
    END IF;

    EXECUTE format('DELETE FROM %s', target_table);

    EXECUTE format('
        INSERT INTO %s
        SELECT p.cabecera_party_name1, p.cabecera_corporate_website, p.cabecera_tax_classification_code,
            p.cabecera_rep_registration_number, p.cabecera_territory_short_name, p.cabecera_supplier_tax_payer_id,
            p.site_bu_name, p.site_supplier_notif_method, p.site_email_address,
            p.site_invoice_currency_code, p.site_payment_currency_code, p.site_payment_terms,
            p.site_bancos_country, p.site_bancos_masked_account_num, p.site_bancos_bank_name,
            p.site_bancos_currency_code, p.site_bancos_bank_account_name, p.site_bancos_delivery_method,
            p.site_bancos_remit_advice_email, p.direcciones_country, p.direcciones_address1,
            p.direcciones_city, p.direcciones_postal_code, p.direcciones_phone_number,
            p.direcciones_email_address, p.direcciones_document_type, p.direcciones_soporte_nof,
            p.contactos_person_first_name, p.contactos_person_middle_name, p.contactos_person_last_name,
            p.contactos_job_title, p.contactos_administrative_contact, p.contactos_phone_number,
            p.contactos_email_address, p.contactos_flag_cert_retenc, p.subsidiary_id, fra.source_name,
            p.id::text,
            r.name AS nombre_regla,
            fra.column_name AS columna_con_hallazgo,
            fra.failed_value AS hallazgo,
            CASE WHEN fra.failed_value IS NULL THEN ''CONFORME'' ELSE ''NO CONFORME'' END AS estado_conformidad
        FROM %s AS p
        LEFT JOIN bq_results.failed_records_audit fra
            ON p.id::text = fra.record_id
           AND fra.source_name = %L
           AND fra.run_id::uuid = %L
        LEFT JOIN bq_internal.rule r ON fra.rule_id::integer = r.id
        ORDER BY estado_conformidad DESC, p.id::text, fra.rule_id, fra.column_name',
        target_table, source_table, source_name, v_run_id
    );
END;
$$ LANGUAGE plpgsql;


-- =============================================
-- PASO 4: EJECUTAR REFRESH
-- =============================================

SELECT bq_audited_tables.do_refresh_audited_clientes('caq');
SELECT bq_audited_tables.do_refresh_audited_clientes('lam');
SELECT bq_audited_tables.do_refresh_audited_clientes('nvt');
SELECT bq_audited_tables.do_refresh_audited_clientes('pri');

SELECT bq_audited_tables.do_refresh_audited_proveedores('caq');
SELECT bq_audited_tables.do_refresh_audited_proveedores('lam');
SELECT bq_audited_tables.do_refresh_audited_proveedores('nvt');
SELECT bq_audited_tables.do_refresh_audited_proveedores('pri');