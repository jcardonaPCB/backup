--
-- PostgreSQL database dump
--

\restrict 1aEZwngSDDnfXvA9kBn2VjgqWUnZpajs26HN54hQnAPlRVfjG4PS01DaDx3v1Zn

-- Dumped from database version 17.9
-- Dumped by pg_dump version 17.10 (Ubuntu 17.10-1.pgdg24.04+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: .liquibase_blooquality_api; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA ".liquibase_blooquality_api";


ALTER SCHEMA ".liquibase_blooquality_api" OWNER TO postgres;

--
-- Name: .liquibase_bq_api; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA ".liquibase_bq_api";


ALTER SCHEMA ".liquibase_bq_api" OWNER TO postgres;

--
-- Name: bq_audited_tables; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA bq_audited_tables;


ALTER SCHEMA bq_audited_tables OWNER TO postgres;

--
-- Name: bq_catalog; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA bq_catalog;


ALTER SCHEMA bq_catalog OWNER TO postgres;

--
-- Name: bq_dashboards; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA bq_dashboards;


ALTER SCHEMA bq_dashboards OWNER TO postgres;

--
-- Name: bq_internal; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA bq_internal;


ALTER SCHEMA bq_internal OWNER TO postgres;

--
-- Name: bq_results; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA bq_results;


ALTER SCHEMA bq_results OWNER TO postgres;

--
-- Name: bq_versioned_tables; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA bq_versioned_tables;


ALTER SCHEMA bq_versioned_tables OWNER TO postgres;

--
-- Name: google_ml_integration; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS google_ml_integration WITH SCHEMA public;


--
-- Name: EXTENSION google_ml_integration; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION google_ml_integration IS 'Google extension for ML integration';


--
-- Name: tenant_data; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA tenant_data;


ALTER SCHEMA tenant_data OWNER TO postgres;

--
-- Name: pgcrypto; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA public;


--
-- Name: EXTENSION pgcrypto; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION pgcrypto IS 'cryptographic functions';


--
-- Name: uuid-ossp; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA public;


--
-- Name: EXTENSION "uuid-ossp"; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION "uuid-ossp" IS 'generate universally unique identifiers (UUIDs)';


--
-- Name: cron_job_frequency; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.cron_job_frequency AS ENUM (
    'DAILY',
    'WEEKLY',
    'MONTHLY',
    'YEARLY'
);


ALTER TYPE public.cron_job_frequency OWNER TO postgres;

--
-- Name: cron_job_status; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.cron_job_status AS ENUM (
    'ACTIVE',
    'INACTIVE'
);


ALTER TYPE public.cron_job_status OWNER TO postgres;

--
-- Name: cron_job_type; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.cron_job_type AS ENUM (
    'DIAGNOSIS',
    'REMEDIATION',
    'PROFILING'
);


ALTER TYPE public.cron_job_type OWNER TO postgres;

--
-- Name: finding_status; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.finding_status AS ENUM (
    'ACTIVE',
    'INACTIVE'
);


ALTER TYPE public.finding_status OWNER TO postgres;

--
-- Name: fix_plan_action_type; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.fix_plan_action_type AS ENUM (
    'FIX',
    'CLEANING',
    'ENRICHMENT',
    'AREA_PERSON'
);


ALTER TYPE public.fix_plan_action_type OWNER TO postgres;

--
-- Name: fix_plan_priority; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.fix_plan_priority AS ENUM (
    'LOW',
    'MEDIUM',
    'HIGH'
);


ALTER TYPE public.fix_plan_priority OWNER TO postgres;

--
-- Name: fix_plan_status; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.fix_plan_status AS ENUM (
    'ANALYSIS',
    'DEVELOPMENT',
    'TESTING',
    'DEPLOYMENT',
    'CLOSING'
);


ALTER TYPE public.fix_plan_status OWNER TO postgres;

--
-- Name: information_asset_classification_type; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.information_asset_classification_type AS ENUM (
    'HIGH',
    'LOW',
    'MEDIUM'
);


ALTER TYPE public.information_asset_classification_type OWNER TO postgres;

--
-- Name: information_asset_confidentiality; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.information_asset_confidentiality AS ENUM (
    'HIGH',
    'LOW',
    'MEDIUM'
);


ALTER TYPE public.information_asset_confidentiality OWNER TO postgres;

--
-- Name: information_asset_format; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.information_asset_format AS ENUM (
    'POSTGRES'
);


ALTER TYPE public.information_asset_format OWNER TO postgres;

--
-- Name: information_asset_integrity; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.information_asset_integrity AS ENUM (
    'HIGH',
    'LOW',
    'MEDIUM'
);


ALTER TYPE public.information_asset_integrity OWNER TO postgres;

--
-- Name: information_asset_language; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.information_asset_language AS ENUM (
    'ENGLISH',
    'FRENCH',
    'GERMAN',
    'ITALIAN',
    'OTHER',
    'SPANISH'
);


ALTER TYPE public.information_asset_language OWNER TO postgres;

--
-- Name: rule_dimension; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.rule_dimension AS ENUM (
    'COMPLETENESS',
    'CONSISTENCY',
    'VALIDITY',
    'INTEGRITY',
    'UNIQUENESS',
    'ACCURACY'
);


ALTER TYPE public.rule_dimension OWNER TO postgres;

--
-- Name: rule_status; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.rule_status AS ENUM (
    'ACTIVE',
    'INACTIVE'
);


ALTER TYPE public.rule_status OWNER TO postgres;

--
-- Name: rule_type_enum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.rule_type_enum AS ENUM (
    'DIAGNOSIS',
    'REMEDIATION'
);


ALTER TYPE public.rule_type_enum OWNER TO postgres;

--
-- Name: update_frequency; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.update_frequency AS ENUM (
    'DAILY',
    'MONTHLY',
    'QUARTERLY',
    'WEEKLY'
);


ALTER TYPE public.update_frequency OWNER TO postgres;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: databasechangelog; Type: TABLE; Schema: .liquibase_bq_api; Owner: postgres
--

CREATE TABLE ".liquibase_bq_api".databasechangelog (
    id character varying(255) NOT NULL,
    author character varying(255) NOT NULL,
    filename character varying(255) NOT NULL,
    dateexecuted timestamp without time zone NOT NULL,
    orderexecuted integer NOT NULL,
    exectype character varying(10) NOT NULL,
    md5sum character varying(35),
    description character varying(255),
    comments character varying(255),
    tag character varying(255),
    liquibase character varying(20),
    contexts character varying(255),
    labels character varying(255),
    deployment_id character varying(10)
);


ALTER TABLE ".liquibase_bq_api".databasechangelog OWNER TO postgres;

--
-- Name: databasechangeloglock; Type: TABLE; Schema: .liquibase_bq_api; Owner: postgres
--

CREATE TABLE ".liquibase_bq_api".databasechangeloglock (
    id integer NOT NULL,
    locked boolean NOT NULL,
    lockgranted timestamp without time zone,
    lockedby character varying(255)
);


ALTER TABLE ".liquibase_bq_api".databasechangeloglock OWNER TO postgres;

--
-- Name: bancos_cooperativas_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.bancos_cooperativas_audited (
    id text,
    matricula text,
    razon_social text,
    telefono text,
    correo text,
    source_name text NOT NULL,
    filial text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.bancos_cooperativas_audited OWNER TO postgres;

--
-- Name: caq_datos_proveedores_fixed_v5_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.caq_datos_proveedores_fixed_v5_audited (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone,
    source_name text NOT NULL,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.caq_datos_proveedores_fixed_v5_audited OWNER TO postgres;

--
-- Name: caq_datos_proveedores_fixed_v6_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.caq_datos_proveedores_fixed_v6_audited (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone,
    source_name text,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text,
    failure_type text,
    estado_conformidad text
);


ALTER TABLE bq_audited_tables.caq_datos_proveedores_fixed_v6_audited OWNER TO postgres;

--
-- Name: carboquimica_datos_clientes_fixed_v2_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.carboquimica_datos_clientes_fixed_v2_audited (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp text,
    source_name text NOT NULL,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.carboquimica_datos_clientes_fixed_v2_audited OWNER TO postgres;

--
-- Name: carboquimica_datos_clientes_fixed_v5_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.carboquimica_datos_clientes_fixed_v5_audited (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone,
    source_name text NOT NULL,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.carboquimica_datos_clientes_fixed_v5_audited OWNER TO postgres;

--
-- Name: inventario_total_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.inventario_total_audited (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad integer,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    source_name text NOT NULL,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.inventario_total_audited OWNER TO postgres;

--
-- Name: lam_datos_clientes_fixed_v7_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.lam_datos_clientes_fixed_v7_audited (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp text,
    source_name text NOT NULL,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.lam_datos_clientes_fixed_v7_audited OWNER TO postgres;

--
-- Name: lam_datos_proveedores_fixed_v6_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.lam_datos_proveedores_fixed_v6_audited (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone,
    source_name text NOT NULL,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.lam_datos_proveedores_fixed_v6_audited OWNER TO postgres;

--
-- Name: lam_datos_proveedores_fixed_v9_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.lam_datos_proveedores_fixed_v9_audited (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone,
    source_name text,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text,
    failure_type text,
    estado_conformidad text
);


ALTER TABLE bq_audited_tables.lam_datos_proveedores_fixed_v9_audited OWNER TO postgres;

--
-- Name: nvt_datos_clientes_fixed_v2_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.nvt_datos_clientes_fixed_v2_audited (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    id text,
    subsidiary_id text,
    _remediation_run_id text,
    _remediation_timestamp text,
    source_name text NOT NULL,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.nvt_datos_clientes_fixed_v2_audited OWNER TO postgres;

--
-- Name: nvt_datos_proveedores_fixed_v5_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.nvt_datos_proveedores_fixed_v5_audited (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone,
    source_name text NOT NULL,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.nvt_datos_proveedores_fixed_v5_audited OWNER TO postgres;

--
-- Name: nvt_datos_proveedores_fixed_v6_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.nvt_datos_proveedores_fixed_v6_audited (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone,
    source_name text,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text,
    failure_type text,
    estado_conformidad text
);


ALTER TABLE bq_audited_tables.nvt_datos_proveedores_fixed_v6_audited OWNER TO postgres;

--
-- Name: ovcf_gastos_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.ovcf_gastos_audited (
    id text,
    periodo text,
    pagos text,
    obligaciones text,
    nombre_entidad text,
    nombre_cuenta text,
    nom_vigencia_del_gasto text,
    nom_terceros text,
    nom_situacion_de_fondos text,
    nom_sectorial text,
    nom_sector text,
    nom_seccion_presupuestal text,
    nom_programatico_mga text,
    nom_politica_publica text,
    nom_fuentes_financiacion text,
    nom_cpc text,
    cuenta text,
    compromisos text,
    codigo_entidad text,
    cod_vigencia_del_gasto text,
    cod_terceros text,
    cod_situacion_de_fondos text,
    cod_sectorial text,
    cod_sector text,
    cod_seccion_presupuestal text,
    cod_programatico_mga text,
    cod_politica_publica text,
    cod_fuentes_financiacion text,
    cod_cpc text,
    bpin text,
    ambito_nombre text,
    ambito_codigo text,
    source_name text NOT NULL,
    filial text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.ovcf_gastos_audited OWNER TO postgres;

--
-- Name: pri_datos_clientes_fixed_v2_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.pri_datos_clientes_fixed_v2_audited (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp text,
    source_name text NOT NULL,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.pri_datos_clientes_fixed_v2_audited OWNER TO postgres;

--
-- Name: pri_datos_proveedores_fixed_v5_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.pri_datos_proveedores_fixed_v5_audited (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone,
    source_name text NOT NULL,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.pri_datos_proveedores_fixed_v5_audited OWNER TO postgres;

--
-- Name: pri_datos_proveedores_fixed_v6_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.pri_datos_proveedores_fixed_v6_audited (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone,
    source_name text,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text,
    failure_type text,
    estado_conformidad text
);


ALTER TABLE bq_audited_tables.pri_datos_proveedores_fixed_v6_audited OWNER TO postgres;

--
-- Name: proyectos_datos_basicos_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.proyectos_datos_basicos_audited (
    id text,
    "Bpin" text,
    "NombreProyecto" text,
    "ObjetivoGeneral" text,
    "EstadoProyecto" text,
    "Horizonte" text,
    "Sector" text,
    "EntidadResponsable" text,
    "ProgramaPresupuestal" text,
    "TipoProyecto" text,
    "PlanDesarrolloNacional" text,
    "ValorTotalProyecto" numeric(24,8),
    "ValorVigenteProyecto" numeric(24,8),
    "ValorObligacionProyecto" numeric(24,8),
    "ValorPagoProyecto" numeric(24,8),
    "SubEstadoProyecto" text,
    "CodigoEntidadResponsable" text,
    "TotalBeneficiario" bigint,
    source_name text NOT NULL,
    filial text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.proyectos_datos_basicos_audited OWNER TO postgres;

--
-- Name: recaudo_fiscal_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.recaudo_fiscal_audited (
    periodo text,
    codigo_entidad text,
    nombre_entidad text,
    cuenta text,
    nombre_cuenta text,
    ambito_codigo text,
    ambito_nombre text,
    aplica_destinacion_especifica text,
    numero_norma text,
    recaudo_vac_ss text,
    recaudo_vac_cs text,
    recaudo_van_ss text,
    recaudo_van_cs text,
    cod_cpc text,
    nom_cpc text,
    cod_detalle_sectorial text,
    nom_detalle_sectorial text,
    cod_fuentes_financiacion text,
    nom_fuentes_financiacion text,
    cod_tipo_norma_destinacion text,
    nom_tipo_norma_destinacion text,
    cod_tipo_norma text,
    nom_tipo_norma text,
    numero_fecha_norma text,
    fecha_norma text,
    cod_terceros text,
    nom_terceros text,
    cod_politica_publica text,
    nom_politica_publica text,
    total_recaudo text,
    id text,
    source_name text NOT NULL,
    filial text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.recaudo_fiscal_audited OWNER TO postgres;

--
-- Name: tarjetas_credito_debito_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.tarjetas_credito_debito_audited (
    id text,
    tipoentidad integer,
    codigoentidad bigint,
    nombreentidad text,
    fechacorte date,
    cod_uca integer,
    nombre_uca text,
    subcuenta bigint,
    descripcion text,
    persona_natural bigint,
    persona_juridica bigint,
    total_tarjetas bigint,
    source_name text NOT NULL,
    filial text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.tarjetas_credito_debito_audited OWNER TO postgres;

--
-- Name: xxx_datos_proveesores_fixed_audited; Type: TABLE; Schema: bq_audited_tables; Owner: postgres
--

CREATE TABLE bq_audited_tables.xxx_datos_proveesores_fixed_audited (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone,
    source_name text NOT NULL,
    filial text,
    rule_id text,
    nombre_regla text,
    columna_con_hallazgo text,
    hallazgo text,
    run_id text NOT NULL,
    failure_type text,
    estado_conformidad text NOT NULL
);


ALTER TABLE bq_audited_tables.xxx_datos_proveesores_fixed_audited OWNER TO postgres;

--
-- Name: catalog_changes; Type: TABLE; Schema: bq_catalog; Owner: postgres
--

CREATE TABLE bq_catalog.catalog_changes (
    id integer NOT NULL,
    table_name text NOT NULL,
    column_name text NOT NULL,
    old_type text,
    new_type text,
    change_type text,
    detected_at timestamp without time zone DEFAULT now(),
    schema_name text,
    tracking_run_id uuid
);


ALTER TABLE bq_catalog.catalog_changes OWNER TO postgres;

--
-- Name: catalog_changes_id_seq; Type: SEQUENCE; Schema: bq_catalog; Owner: postgres
--

CREATE SEQUENCE bq_catalog.catalog_changes_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bq_catalog.catalog_changes_id_seq OWNER TO postgres;

--
-- Name: catalog_changes_id_seq; Type: SEQUENCE OWNED BY; Schema: bq_catalog; Owner: postgres
--

ALTER SEQUENCE bq_catalog.catalog_changes_id_seq OWNED BY bq_catalog.catalog_changes.id;


--
-- Name: connections; Type: TABLE; Schema: bq_catalog; Owner: postgres
--

CREATE TABLE bq_catalog.connections (
    connection_id uuid DEFAULT gen_random_uuid() NOT NULL,
    engine_type text NOT NULL,
    host text,
    database text NOT NULL,
    schema_name text,
    created_at timestamp without time zone DEFAULT now(),
    expires_at timestamp without time zone DEFAULT (now() + '04:00:00'::interval)
);


ALTER TABLE bq_catalog.connections OWNER TO postgres;

--
-- Name: field_snapshots; Type: TABLE; Schema: bq_catalog; Owner: postgres
--

CREATE TABLE bq_catalog.field_snapshots (
    id integer NOT NULL,
    table_name text NOT NULL,
    column_name text NOT NULL,
    data_type text,
    snapshot_date date DEFAULT CURRENT_DATE,
    schema_name text,
    snapshot_version integer DEFAULT 1 NOT NULL
);


ALTER TABLE bq_catalog.field_snapshots OWNER TO postgres;

--
-- Name: field_snapshots_id_seq; Type: SEQUENCE; Schema: bq_catalog; Owner: postgres
--

CREATE SEQUENCE bq_catalog.field_snapshots_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bq_catalog.field_snapshots_id_seq OWNER TO postgres;

--
-- Name: field_snapshots_id_seq; Type: SEQUENCE OWNED BY; Schema: bq_catalog; Owner: postgres
--

ALTER SEQUENCE bq_catalog.field_snapshots_id_seq OWNED BY bq_catalog.field_snapshots.id;


--
-- Name: import_jobs; Type: TABLE; Schema: bq_catalog; Owner: postgres
--

CREATE TABLE bq_catalog.import_jobs (
    job_id uuid DEFAULT gen_random_uuid() NOT NULL,
    connection_id uuid,
    schema_name text,
    source_table text NOT NULL,
    target_table text NOT NULL,
    if_exists text DEFAULT 'skip'::text NOT NULL,
    status text DEFAULT 'pending'::text NOT NULL,
    row_count bigint,
    error_msg text,
    created_at timestamp without time zone DEFAULT now(),
    started_at timestamp without time zone,
    finished_at timestamp without time zone
);


ALTER TABLE bq_catalog.import_jobs OWNER TO postgres;

--
-- Name: table_registry; Type: TABLE; Schema: bq_catalog; Owner: postgres
--

CREATE TABLE bq_catalog.table_registry (
    id integer NOT NULL,
    source_engine text NOT NULL,
    source_host text,
    source_database text NOT NULL,
    source_schema text,
    source_table text NOT NULL,
    target_table text NOT NULL,
    status text DEFAULT 'IMPORTED'::text NOT NULL,
    row_count bigint,
    imported_at timestamp without time zone DEFAULT now(),
    last_viewed_at timestamp without time zone,
    notes text
);


ALTER TABLE bq_catalog.table_registry OWNER TO postgres;

--
-- Name: table_registry_id_seq; Type: SEQUENCE; Schema: bq_catalog; Owner: postgres
--

CREATE SEQUENCE bq_catalog.table_registry_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bq_catalog.table_registry_id_seq OWNER TO postgres;

--
-- Name: table_registry_id_seq; Type: SEQUENCE OWNED BY; Schema: bq_catalog; Owner: postgres
--

ALTER SEQUENCE bq_catalog.table_registry_id_seq OWNED BY bq_catalog.table_registry.id;


--
-- Name: ai_fun_rule; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.ai_fun_rule (
    id bigint NOT NULL
);


ALTER TABLE bq_internal.ai_fun_rule OWNER TO postgres;

--
-- Name: TABLE ai_fun_rule; Type: COMMENT; Schema: bq_internal; Owner: postgres
--

COMMENT ON TABLE bq_internal.ai_fun_rule IS 'Extends rule for AI_FUN application type (diagnosis and remediation).';


--
-- Name: ai_fun_rule_context_columns; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.ai_fun_rule_context_columns (
    ai_fun_rule_id integer,
    context_columns text
);


ALTER TABLE bq_internal.ai_fun_rule_context_columns OWNER TO postgres;

--
-- Name: ai_fun_rule_source_field; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.ai_fun_rule_source_field (
    ai_fun_rule_id bigint NOT NULL,
    source_fields_id bigint NOT NULL
);


ALTER TABLE bq_internal.ai_fun_rule_source_field OWNER TO postgres;

--
-- Name: cron_job; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.cron_job (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    deleted boolean DEFAULT false NOT NULL,
    subsidiary_id bigint NOT NULL,
    type public.cron_job_type NOT NULL,
    frequency public.cron_job_frequency NOT NULL,
    status public.cron_job_status DEFAULT 'ACTIVE'::public.cron_job_status NOT NULL,
    information_asset_id bigint NOT NULL
);


ALTER TABLE bq_internal.cron_job OWNER TO postgres;

--
-- Name: cron_job_id_seq; Type: SEQUENCE; Schema: bq_internal; Owner: postgres
--

ALTER TABLE bq_internal.cron_job ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME bq_internal.cron_job_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: external_rule; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.external_rule (
    external_rule uuid NOT NULL,
    sf_id bigint NOT NULL
);


ALTER TABLE bq_internal.external_rule OWNER TO postgres;

--
-- Name: field_rule; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.field_rule (
    id bigint NOT NULL
);


ALTER TABLE bq_internal.field_rule OWNER TO postgres;

--
-- Name: field_rule_source_field; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.field_rule_source_field (
    rules_id bigint NOT NULL,
    source_fields_id bigint NOT NULL
);


ALTER TABLE bq_internal.field_rule_source_field OWNER TO postgres;

--
-- Name: field_type; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.field_type (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    deleted boolean DEFAULT false NOT NULL,
    subsidiary_id bigint,
    name text NOT NULL
);


ALTER TABLE bq_internal.field_type OWNER TO postgres;

--
-- Name: field_type_id_seq; Type: SEQUENCE; Schema: bq_internal; Owner: postgres
--

ALTER TABLE bq_internal.field_type ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME bq_internal.field_type_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: finding; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.finding (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    deleted boolean DEFAULT false NOT NULL,
    subsidiary_id bigint NOT NULL,
    name text NOT NULL,
    description text,
    analysis text NOT NULL,
    date date NOT NULL,
    status public.finding_status DEFAULT 'ACTIVE'::public.finding_status NOT NULL,
    information_asset_id bigint NOT NULL,
    rule_id bigint NOT NULL,
    source_field_id bigint NOT NULL,
    fix_plan_id bigint NOT NULL
);


ALTER TABLE bq_internal.finding OWNER TO postgres;

--
-- Name: finding_id_seq; Type: SEQUENCE; Schema: bq_internal; Owner: postgres
--

ALTER TABLE bq_internal.finding ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME bq_internal.finding_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: fix_plan; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.fix_plan (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    deleted boolean DEFAULT false NOT NULL,
    subsidiary_id bigint NOT NULL,
    finding_id bigint NOT NULL,
    fix_rule_id bigint NOT NULL,
    action_type public.fix_plan_action_type NOT NULL,
    quality_manager text NOT NULL,
    priority public.fix_plan_priority NOT NULL,
    status public.fix_plan_status DEFAULT 'ANALYSIS'::public.fix_plan_status NOT NULL,
    comments text
);


ALTER TABLE bq_internal.fix_plan OWNER TO postgres;

--
-- Name: fix_plan_id_seq; Type: SEQUENCE; Schema: bq_internal; Owner: postgres
--

ALTER TABLE bq_internal.fix_plan ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME bq_internal.fix_plan_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: glossary; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.glossary (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    deleted boolean DEFAULT false NOT NULL,
    subsidiary_id bigint,
    name text NOT NULL,
    description text
);


ALTER TABLE bq_internal.glossary OWNER TO postgres;

--
-- Name: glossary_id_seq; Type: SEQUENCE; Schema: bq_internal; Owner: postgres
--

ALTER TABLE bq_internal.glossary ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME bq_internal.glossary_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: glossary_source_field; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.glossary_source_field (
    source_fields_id bigint NOT NULL,
    glossary_id bigint NOT NULL
);


ALTER TABLE bq_internal.glossary_source_field OWNER TO postgres;

--
-- Name: information_asset; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.information_asset (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    deleted boolean DEFAULT false NOT NULL,
    name text NOT NULL,
    classification_type public.information_asset_classification_type NOT NULL,
    confidentiality public.information_asset_confidentiality NOT NULL,
    custodian text NOT NULL,
    integrity public.information_asset_integrity NOT NULL,
    dependency text NOT NULL,
    format public.information_asset_format NOT NULL,
    language public.information_asset_language NOT NULL,
    update_frequency public.update_frequency NOT NULL,
    subsidiary_id bigint NOT NULL,
    information_asset_id bigint
);


ALTER TABLE bq_internal.information_asset OWNER TO postgres;

--
-- Name: information_asset_id_seq; Type: SEQUENCE; Schema: bq_internal; Owner: postgres
--

ALTER TABLE bq_internal.information_asset ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME bq_internal.information_asset_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: information_asset_source; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.information_asset_source (
    information_assets_id bigint NOT NULL,
    sources_id bigint NOT NULL
);


ALTER TABLE bq_internal.information_asset_source OWNER TO postgres;

--
-- Name: python_fun_rule; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.python_fun_rule (
    id bigint NOT NULL
);


ALTER TABLE bq_internal.python_fun_rule OWNER TO postgres;

--
-- Name: python_fun_rule_source_field; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.python_fun_rule_source_field (
    python_fun_rule_id bigint NOT NULL,
    source_fields_id bigint NOT NULL
);


ALTER TABLE bq_internal.python_fun_rule_source_field OWNER TO postgres;

--
-- Name: rule; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.rule (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    deleted boolean DEFAULT false NOT NULL,
    name text NOT NULL,
    description text,
    expression text NOT NULL,
    dimension public.rule_dimension NOT NULL,
    type public.rule_type_enum NOT NULL,
    status public.rule_status DEFAULT 'ACTIVE'::public.rule_status NOT NULL,
    application_type text,
    subsidiary_id bigint,
    rule_type_id bigint,
    model character varying(255) DEFAULT NULL::character varying,
    context_columns character varying(255)[],
    diagnosis_rule_id bigint,
    excel_rule_id character varying(10) DEFAULT NULL::character varying,
    CONSTRAINT rule_application_type_check CHECK ((application_type = ANY (ARRAY['FieldRule'::text, 'SourceRule'::text, 'PythonFunRule'::text, 'AIFunRule'::text])))
);


ALTER TABLE bq_internal.rule OWNER TO postgres;

--
-- Name: COLUMN rule.model; Type: COMMENT; Schema: bq_internal; Owner: postgres
--

COMMENT ON COLUMN bq_internal.rule.model IS 'AI model name, e.g. gemini-2.0-flash. Only used for AIFunRule.';


--
-- Name: COLUMN rule.excel_rule_id; Type: COMMENT; Schema: bq_internal; Owner: postgres
--

COMMENT ON COLUMN bq_internal.rule.excel_rule_id IS 'ID de la regla en el catálogo Calidad_Datos_Maestros_SFD.xlsx';


--
-- Name: rule_id_seq; Type: SEQUENCE; Schema: bq_internal; Owner: postgres
--

ALTER TABLE bq_internal.rule ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME bq_internal.rule_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: rule_type; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.rule_type (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    deleted boolean DEFAULT false NOT NULL,
    name text NOT NULL,
    subsidiary_id bigint
);


ALTER TABLE bq_internal.rule_type OWNER TO postgres;

--
-- Name: rule_type_id_seq; Type: SEQUENCE; Schema: bq_internal; Owner: postgres
--

ALTER TABLE bq_internal.rule_type ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME bq_internal.rule_type_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: source; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.source (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    deleted boolean DEFAULT false NOT NULL,
    name text NOT NULL,
    source_table text NOT NULL,
    subsidiary_id bigint NOT NULL
);


ALTER TABLE bq_internal.source OWNER TO postgres;

--
-- Name: source_field; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.source_field (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    deleted boolean DEFAULT false NOT NULL,
    name text NOT NULL,
    internal_type text NOT NULL,
    friendly_name text,
    source_id bigint NOT NULL,
    type_id bigint
);


ALTER TABLE bq_internal.source_field OWNER TO postgres;

--
-- Name: source_field_id_seq; Type: SEQUENCE; Schema: bq_internal; Owner: postgres
--

ALTER TABLE bq_internal.source_field ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME bq_internal.source_field_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: source_id_seq; Type: SEQUENCE; Schema: bq_internal; Owner: postgres
--

ALTER TABLE bq_internal.source ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME bq_internal.source_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: source_rule; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.source_rule (
    id bigint NOT NULL,
    source_id bigint NOT NULL
);


ALTER TABLE bq_internal.source_rule OWNER TO postgres;

--
-- Name: subsidiary; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.subsidiary (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    deleted boolean DEFAULT false NOT NULL,
    name text NOT NULL,
    nit text NOT NULL,
    contact text NOT NULL
);


ALTER TABLE bq_internal.subsidiary OWNER TO postgres;

--
-- Name: subsidiary_id_seq; Type: SEQUENCE; Schema: bq_internal; Owner: postgres
--

ALTER TABLE bq_internal.subsidiary ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME bq_internal.subsidiary_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: subsidiary_users; Type: TABLE; Schema: bq_internal; Owner: postgres
--

CREATE TABLE bq_internal.subsidiary_users (
    user_id uuid NOT NULL,
    username text NOT NULL,
    subsidiary_id bigint NOT NULL
);


ALTER TABLE bq_internal.subsidiary_users OWNER TO postgres;

--
-- Name: analysis_metrics; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.analysis_metrics (
    table_name text NOT NULL,
    metric_name text NOT NULL,
    metric_value text,
    profiling_date timestamp without time zone NOT NULL
);


ALTER TABLE bq_results.analysis_metrics OWNER TO postgres;

--
-- Name: autodiagnosis_details; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.autodiagnosis_details (
    id bigint NOT NULL,
    run_id text NOT NULL,
    source_id bigint,
    source_name text,
    analysis_date timestamp with time zone DEFAULT now() NOT NULL,
    column_name text,
    rule_id text NOT NULL,
    failed_count integer DEFAULT 0 NOT NULL,
    invalid_count integer DEFAULT 0 NOT NULL,
    warning_count integer DEFAULT 0 NOT NULL,
    row_count bigint DEFAULT 0 NOT NULL,
    failed_percent double precision DEFAULT 0.0 NOT NULL,
    outcome text DEFAULT 'AI_DETECTED'::text NOT NULL,
    record_id text,
    failed_value text,
    subsidiary_id text,
    failure_type text,
    dimension text,
    severity text,
    check_expression text,
    rationale text,
    ai_summary text,
    ai_confidence text
);


ALTER TABLE bq_results.autodiagnosis_details OWNER TO postgres;

--
-- Name: autodiagnosis_details_id_seq; Type: SEQUENCE; Schema: bq_results; Owner: postgres
--

CREATE SEQUENCE bq_results.autodiagnosis_details_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bq_results.autodiagnosis_details_id_seq OWNER TO postgres;

--
-- Name: autodiagnosis_details_id_seq; Type: SEQUENCE OWNED BY; Schema: bq_results; Owner: postgres
--

ALTER SEQUENCE bq_results.autodiagnosis_details_id_seq OWNED BY bq_results.autodiagnosis_details.id;


--
-- Name: autodiagnosis_results; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.autodiagnosis_results (
    id bigint NOT NULL,
    run_id character varying NOT NULL,
    source_id bigint NOT NULL,
    analysis_date timestamp with time zone DEFAULT now() NOT NULL,
    model_used character varying,
    rule_suggestions jsonb,
    findings jsonb,
    suggested_sodacl text,
    overall_summary text,
    prompt_tokens integer,
    completion_tokens integer,
    analysis_duration double precision
);


ALTER TABLE bq_results.autodiagnosis_results OWNER TO postgres;

--
-- Name: TABLE autodiagnosis_results; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON TABLE bq_results.autodiagnosis_results IS 'Resultados del análisis inteligente (LLM) post-profiling. Una fila = un análisis IA sobre un run.
     El LLM lee profiling_results + source_field.metadata y genera:
     - rule_suggestions: checks SodaCL recomendados por columna con severidad
     - findings: hallazgos con recomendaciones de corrección
     - suggested_sodacl: YAML listo para copiar a checks/bq_results_{tabla}.yml
     - overall_summary: resumen narrativo de la calidad del dataset
     JOIN con p_control: autodiagnosis_results.run_id = p_control.run_id.';


--
-- Name: COLUMN autodiagnosis_results.model_used; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.autodiagnosis_results.model_used IS 'Nombre del modelo GGUF utilizado (ej: Qwen2.5-3B-Instruct-Q4_K_M.gguf).
     Permite rastrear qué versión del modelo generó cada análisis.';


--
-- Name: COLUMN autodiagnosis_results.rule_suggestions; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.autodiagnosis_results.rule_suggestions IS 'Array JSONB de sugerencias de reglas. Cada elemento: {column, dimension, check_expression, rationale, severity}.
     severity: HIGH | MEDIUM | LOW.
     check_expression: expresión SodaCL lista para usar (ej: "- missing_count(col) = 0").';


--
-- Name: COLUMN autodiagnosis_results.findings; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.autodiagnosis_results.findings IS 'Array JSONB de hallazgos de calidad. Cada elemento: {column, severity, finding, recommendation}.
     Documenta problemas detectados (ej: alta tasa de nulos, outliers, campos vacíos) con acción sugerida.';


--
-- Name: COLUMN autodiagnosis_results.suggested_sodacl; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.autodiagnosis_results.suggested_sodacl IS 'YAML SodaCL completo generado por el LLM. Puede copiarse directamente a
     checks/bq_results_{tabla}.yml para activar los checks en la siguiente ejecución de profiling.';


--
-- Name: autodiagnosis_results_id_seq; Type: SEQUENCE; Schema: bq_results; Owner: postgres
--

CREATE SEQUENCE bq_results.autodiagnosis_results_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bq_results.autodiagnosis_results_id_seq OWNER TO postgres;

--
-- Name: autodiagnosis_results_id_seq; Type: SEQUENCE OWNED BY; Schema: bq_results; Owner: postgres
--

ALTER SEQUENCE bq_results.autodiagnosis_results_id_seq OWNED BY bq_results.autodiagnosis_results.id;


--
-- Name: column_profiles; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.column_profiles (
    table_name text NOT NULL,
    column_name text NOT NULL,
    data_type text,
    completeness double precision,
    distinct_count bigint,
    min_value text,
    max_value text,
    mean_value double precision,
    std_deviation double precision,
    is_inferred_type boolean,
    profiling_date timestamp without time zone NOT NULL,
    record_count bigint
);


ALTER TABLE bq_results.column_profiles OWNER TO postgres;

--
-- Name: d_control; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.d_control (
    run_id uuid NOT NULL,
    "timestamp" timestamp without time zone DEFAULT now() NOT NULL,
    data_source_name text NOT NULL,
    scan_results jsonb NOT NULL,
    has_errors boolean NOT NULL,
    has_warnings boolean NOT NULL,
    has_failures boolean NOT NULL,
    total_checks integer NOT NULL,
    total_failed integer NOT NULL
);


ALTER TABLE bq_results.d_control OWNER TO postgres;

--
-- Name: diagnosis; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.diagnosis (
    id integer NOT NULL,
    run_id uuid,
    rule_id bigint NOT NULL,
    column_name text NOT NULL,
    source text NOT NULL,
    passed_count integer NOT NULL,
    failed_count integer NOT NULL,
    invalid_count integer NOT NULL,
    warning_count integer NOT NULL,
    row_count bigint NOT NULL,
    failed_percent double precision NOT NULL,
    outcome text NOT NULL
);


ALTER TABLE bq_results.diagnosis OWNER TO postgres;

--
-- Name: diagnosis_id_seq; Type: SEQUENCE; Schema: bq_results; Owner: postgres
--

CREATE SEQUENCE bq_results.diagnosis_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bq_results.diagnosis_id_seq OWNER TO postgres;

--
-- Name: diagnosis_id_seq; Type: SEQUENCE OWNED BY; Schema: bq_results; Owner: postgres
--

ALTER SEQUENCE bq_results.diagnosis_id_seq OWNED BY bq_results.diagnosis.id;


--
-- Name: failed_records_audit; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.failed_records_audit (
    run_id text NOT NULL,
    source_name text NOT NULL,
    record_id text,
    rule_id text NOT NULL,
    column_name text,
    failed_value text,
    failure_type text,
    "timestamp" timestamp without time zone NOT NULL,
    ai_summary text,
    ai_confidence text,
    subsidiary_id character varying
);


ALTER TABLE bq_results.failed_records_audit OWNER TO postgres;

--
-- Name: non_compliant_samples; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.non_compliant_samples (
    id integer NOT NULL,
    run_id uuid,
    rule_id character varying(255) NOT NULL,
    source_name text NOT NULL,
    column_name text NOT NULL,
    non_compliant_value text,
    record_identifier text,
    duplicates_count integer,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    ai_summary text,
    ai_confidence text
);


ALTER TABLE bq_results.non_compliant_samples OWNER TO postgres;

--
-- Name: non_compliant_samples_id_seq; Type: SEQUENCE; Schema: bq_results; Owner: postgres
--

CREATE SEQUENCE bq_results.non_compliant_samples_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bq_results.non_compliant_samples_id_seq OWNER TO postgres;

--
-- Name: non_compliant_samples_id_seq; Type: SEQUENCE OWNED BY; Schema: bq_results; Owner: postgres
--

ALTER SEQUENCE bq_results.non_compliant_samples_id_seq OWNED BY bq_results.non_compliant_samples.id;


--
-- Name: p_control; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.p_control (
    run_id character varying NOT NULL,
    profiling_date timestamp with time zone NOT NULL,
    table_name character varying NOT NULL,
    profiling_time double precision,
    spark_app_id character varying,
    column_count integer,
    row_count bigint,
    data_count bigint,
    soda_checks_passed integer,
    soda_checks_total integer,
    general_quality double precision
);


ALTER TABLE bq_results.p_control OWNER TO postgres;

--
-- Name: TABLE p_control; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON TABLE bq_results.p_control IS 'Registro de control por ejecución de profiling. Una fila = un run completo sobre una tabla.
     Llave de join con profiling_results: run_id.';


--
-- Name: COLUMN p_control.run_id; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.p_control.run_id IS 'UUID v4 generado al inicio de run_profiling(). Identifica unívocamente cada ejecución.
     Es la llave primaria y llave de join con profiling_results.';


--
-- Name: COLUMN p_control.profiling_date; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.p_control.profiling_date IS 'Timestamp UTC del momento en que se guardaron los resultados. Permite tracking histórico.';


--
-- Name: COLUMN p_control.table_name; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.p_control.table_name IS 'Nombre completo de la tabla evaluada en formato schema.tabla (ej: public.orders).';


--
-- Name: COLUMN p_control.profiling_time; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.p_control.profiling_time IS 'Duración total de la ejecución de profiling en segundos (desde run_profiling() hasta save).';


--
-- Name: COLUMN p_control.spark_app_id; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.p_control.spark_app_id IS 'Spark Application ID para correlacionar con los logs del cluster y el Spark UI.';


--
-- Name: COLUMN p_control.column_count; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.p_control.column_count IS 'Número de columnas de la tabla que fueron evaluadas en este run.';


--
-- Name: COLUMN p_control.row_count; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.p_control.row_count IS 'Número de registros evaluados. Si se usó sampling, es el tamaño de la muestra, no el total.';


--
-- Name: COLUMN p_control.data_count; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.p_control.data_count IS 'Total de celdas evaluadas = row_count × column_count. Métrica de volumen de evaluación DAMA.';


--
-- Name: COLUMN p_control.soda_checks_passed; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.p_control.soda_checks_passed IS 'Número de checks SodaCore (reglas YAML) que pasaron. SodaCore cubre: Consistency e Integrity.';


--
-- Name: COLUMN p_control.soda_checks_total; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.p_control.soda_checks_total IS 'Total de checks SodaCore ejecutados. 0 si no existe YAML para la tabla (usa fallback row_count).';


--
-- Name: profiling_results; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.profiling_results (
    run_id character varying NOT NULL,
    column_name character varying NOT NULL,
    data_type character varying,
    null_count bigint,
    distinct_count bigint,
    min_value character varying,
    max_value character varying,
    mean double precision,
    std_deviation double precision,
    sum double precision,
    q1 double precision,
    median double precision,
    q3 double precision,
    iqr double precision,
    nan_count bigint,
    min_length bigint,
    max_length bigint,
    outlier_count bigint,
    dama_completeness double precision,
    dama_uniqueness double precision,
    dama_validity double precision,
    dama_timeliness double precision,
    dama_reasonability double precision,
    dama_consistency double precision
);


ALTER TABLE bq_results.profiling_results OWNER TO postgres;

--
-- Name: TABLE profiling_results; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON TABLE bq_results.profiling_results IS 'Resultados de profiling por columna. Una fila = una columna evaluada en un run.
     DAMA-DMBOK2 Chapter 13: cubre 5 dimensiones automáticamente (Completeness, Uniqueness,
     Validity, Timeliness, Reasonability). Consistency e Integrity via SodaCore YAML.
     JOIN con p_control: profiling_results.run_id = p_control.run_id.';


--
-- Name: COLUMN profiling_results.run_id; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.run_id IS 'FK hacia p_control.run_id. Identifica a qué ejecución pertenece esta fila.';


--
-- Name: COLUMN profiling_results.null_count; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.null_count IS 'Conteo absoluto de valores NULL. Complementa dama_completeness (null_count / row_count = null_rate).';


--
-- Name: COLUMN profiling_results.distinct_count; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.distinct_count IS 'Valores únicos en la columna (sin contar NULLs). Base del cálculo de Uniqueness.';


--
-- Name: COLUMN profiling_results.min_value; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.min_value IS 'Valor mínimo como texto. Para numéricos: valor numérico real. Para fechas: ISO 8601.
     NULL para columnas string (usar min_length en su lugar).';


--
-- Name: COLUMN profiling_results.iqr; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.iqr IS 'Rango Intercuartil = Q3 − Q1. Mide la dispersión del 50% central de los datos.
     IQR ≈ 0 indica baja variabilidad; IQR muy alto sugiere alta dispersión o outliers.';


--
-- Name: COLUMN profiling_results.nan_count; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.nan_count IS 'Solo float/double. NaN (Not a Number) es distinto de NULL: representa un cálculo inválido
     (ej: 0.0/0.0, sqrt(-1)). Su presencia indica corrupción en el proceso que generó los datos.';


--
-- Name: COLUMN profiling_results.outlier_count; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.outlier_count IS 'Outliers por el método de Tukey (IQR). Un valor es outlier si cae fuera de
     [Q1 − 1.5×IQR, Q3 + 1.5×IQR]. Base del cálculo de dama_reasonability.';


--
-- Name: COLUMN profiling_results.dama_completeness; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.dama_completeness IS 'DAMA Completeness (Chapter 13): proporción de valores no-nulos = (row_count − null_count) / row_count.
     1.0 = ningún NULL; 0.0 = todo NULL. Fuente: Cuallee is_complete() pass_rate.';


--
-- Name: COLUMN profiling_results.dama_uniqueness; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.dama_uniqueness IS 'DAMA Uniqueness (Chapter 13): proporción de registros sin duplicados.
     1.0 = todos los valores son únicos; 0.0 = todos duplicados. Fuente: Cuallee is_unique() pass_rate.';


--
-- Name: COLUMN profiling_results.dama_validity; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.dama_validity IS 'DAMA Validity (Chapter 13): conformidad con el dominio de valores esperado.
     - string: % de valores con longitud ≥ 1 (no vacíos). Fuente: Cuallee has_min_length(1).
     - float/double: 1.0 − (nan_count / non_null_count). NaN = valor inválido.
     - int/bigint/date/timestamp: siempre 1.0 (Spark enforces tipo en carga).';


--
-- Name: COLUMN profiling_results.dama_timeliness; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.dama_timeliness IS 'DAMA Timeliness (Chapter 13): proporción de valores con antigüedad < 48h (umbral configurable).
     Solo aplica a columnas date y timestamp. NULL para otros tipos.
     Fuente: Cuallee is_fresh(timedelta(hours=48)) pass_rate.
     Nota: el umbral de 48h es un default; definir umbrales específicos en checks/bq_results_{tabla}.yml.';


--
-- Name: COLUMN profiling_results.dama_reasonability; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.dama_reasonability IS 'DAMA Reasonability (Chapter 13): grado en que los valores siguen una distribución esperada.
     Calculado como 1.0 − (outlier_count / non_null_count) usando cercas de Tukey.
     1.0 = sin outliers; valores bajos indican distribución anómala o datos corruptos.
     Solo aplica a columnas numéricas. NULL para string/date.';


--
-- Name: COLUMN profiling_results.dama_consistency; Type: COMMENT; Schema: bq_results; Owner: postgres
--

COMMENT ON COLUMN bq_results.profiling_results.dama_consistency IS 'DAMA Consistency (Chapter 13): conformidad con reglas de negocio y relaciones cross-columna.
     NULL por defecto — requiere configuración manual en checks/bq_results_{tabla}.yml (SodaCore YAML).
     Ejemplos de reglas: "si status=closed entonces close_date IS NOT NULL",
     "values in (customer_id) must exist in customers (id)".';


--
-- Name: r_control; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.r_control (
    run_id uuid NOT NULL,
    "timestamp" timestamp without time zone DEFAULT now() NOT NULL,
    source_table text NOT NULL,
    versioned_table text,
    total_records integer NOT NULL,
    records_needing_remediation integer NOT NULL,
    total_transformed integer NOT NULL,
    total_failed integer NOT NULL,
    success_rate numeric(5,2),
    missing_values_count integer,
    missing_values_percent numeric(5,2),
    duplicate_count integer,
    duplicate_percent numeric(5,2),
    numeric_stats jsonb,
    sample_fraction numeric(3,2) DEFAULT 1.0,
    execution_time_seconds integer
);


ALTER TABLE bq_results.r_control OWNER TO postgres;

--
-- Name: r_metrics_detail; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.r_metrics_detail (
    id integer NOT NULL,
    run_id uuid,
    metric_type text NOT NULL,
    dimension_value text NOT NULL,
    total_records integer,
    total_success integer,
    total_failed integer,
    success_rate numeric(5,2),
    additional_metrics jsonb
);


ALTER TABLE bq_results.r_metrics_detail OWNER TO postgres;

--
-- Name: r_metrics_detail_id_seq; Type: SEQUENCE; Schema: bq_results; Owner: postgres
--

CREATE SEQUENCE bq_results.r_metrics_detail_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bq_results.r_metrics_detail_id_seq OWNER TO postgres;

--
-- Name: r_metrics_detail_id_seq; Type: SEQUENCE OWNED BY; Schema: bq_results; Owner: postgres
--

ALTER SEQUENCE bq_results.r_metrics_detail_id_seq OWNED BY bq_results.r_metrics_detail.id;


--
-- Name: remediation; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.remediation (
    id integer NOT NULL,
    run_id uuid,
    rule_id text NOT NULL,
    column_name text NOT NULL,
    source text NOT NULL,
    original_pk text NOT NULL,
    old_value text,
    new_value text
);


ALTER TABLE bq_results.remediation OWNER TO postgres;

--
-- Name: remediation_id_seq; Type: SEQUENCE; Schema: bq_results; Owner: postgres
--

CREATE SEQUENCE bq_results.remediation_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bq_results.remediation_id_seq OWNER TO postgres;

--
-- Name: remediation_id_seq; Type: SEQUENCE OWNED BY; Schema: bq_results; Owner: postgres
--

ALTER SEQUENCE bq_results.remediation_id_seq OWNED BY bq_results.remediation.id;


--
-- Name: table_summaries; Type: TABLE; Schema: bq_results; Owner: postgres
--

CREATE TABLE bq_results.table_summaries (
    table_name text NOT NULL,
    record_count bigint,
    column_count integer,
    profiling_timestamp timestamp without time zone NOT NULL,
    profiling_duration_seconds double precision,
    spark_app_id text
);


ALTER TABLE bq_results.table_summaries OWNER TO postgres;

--
-- Name: caq_datos_proveedores_fixed_v6; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.caq_datos_proveedores_fixed_v6 (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id integer,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.caq_datos_proveedores_fixed_v6 OWNER TO postgres;

--
-- Name: carboquimica_datos_clientes_fixed_v3; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v3 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v3 OWNER TO postgres;

--
-- Name: carboquimica_datos_clientes_fixed_v4; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v4 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v4 OWNER TO postgres;

--
-- Name: carboquimica_datos_clientes_fixed_v5; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v5 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v5 OWNER TO postgres;

--
-- Name: carboquimica_datos_clientes_fixed_v6; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v6 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v6 OWNER TO postgres;

--
-- Name: carboquimica_datos_clientes_fixed_v7; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v7 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v7 OWNER TO postgres;

--
-- Name: inventario_total_fixed_v1; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.inventario_total_fixed_v1 (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad text,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.inventario_total_fixed_v1 OWNER TO postgres;

--
-- Name: inventario_total_fixed_v10; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.inventario_total_fixed_v10 (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad integer,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.inventario_total_fixed_v10 OWNER TO postgres;

--
-- Name: inventario_total_fixed_v11; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.inventario_total_fixed_v11 (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad integer,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.inventario_total_fixed_v11 OWNER TO postgres;

--
-- Name: inventario_total_fixed_v2; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.inventario_total_fixed_v2 (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad text,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.inventario_total_fixed_v2 OWNER TO postgres;

--
-- Name: inventario_total_fixed_v3; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.inventario_total_fixed_v3 (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad text,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.inventario_total_fixed_v3 OWNER TO postgres;

--
-- Name: inventario_total_fixed_v4; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.inventario_total_fixed_v4 (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad integer,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.inventario_total_fixed_v4 OWNER TO postgres;

--
-- Name: inventario_total_fixed_v5; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.inventario_total_fixed_v5 (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad integer,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.inventario_total_fixed_v5 OWNER TO postgres;

--
-- Name: inventario_total_fixed_v6; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.inventario_total_fixed_v6 (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad integer,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.inventario_total_fixed_v6 OWNER TO postgres;

--
-- Name: inventario_total_fixed_v7; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.inventario_total_fixed_v7 (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad integer,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.inventario_total_fixed_v7 OWNER TO postgres;

--
-- Name: inventario_total_fixed_v8; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.inventario_total_fixed_v8 (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad integer,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.inventario_total_fixed_v8 OWNER TO postgres;

--
-- Name: inventario_total_fixed_v9; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.inventario_total_fixed_v9 (
    id text,
    fecha timestamp with time zone,
    codigo_unico text,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad integer,
    stock_resultante integer,
    evidencia_adjunta text,
    timestamp_creacion timestamp with time zone,
    usuario_creacion text,
    timestamp_actualizacion timestamp with time zone,
    hash_integridad text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.inventario_total_fixed_v9 OWNER TO postgres;

--
-- Name: lam_datos_clientes_fixed_v10; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.lam_datos_clientes_fixed_v10 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.lam_datos_clientes_fixed_v10 OWNER TO postgres;

--
-- Name: lam_datos_clientes_fixed_v11; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.lam_datos_clientes_fixed_v11 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.lam_datos_clientes_fixed_v11 OWNER TO postgres;

--
-- Name: lam_datos_clientes_fixed_v8; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.lam_datos_clientes_fixed_v8 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.lam_datos_clientes_fixed_v8 OWNER TO postgres;

--
-- Name: lam_datos_clientes_fixed_v9; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.lam_datos_clientes_fixed_v9 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.lam_datos_clientes_fixed_v9 OWNER TO postgres;

--
-- Name: lam_datos_proveedores_fixed_v7; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.lam_datos_proveedores_fixed_v7 (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id integer,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.lam_datos_proveedores_fixed_v7 OWNER TO postgres;

--
-- Name: lam_datos_proveedores_fixed_v8; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.lam_datos_proveedores_fixed_v8 (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id integer,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.lam_datos_proveedores_fixed_v8 OWNER TO postgres;

--
-- Name: lam_datos_proveedores_fixed_v9; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.lam_datos_proveedores_fixed_v9 (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id integer,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.lam_datos_proveedores_fixed_v9 OWNER TO postgres;

--
-- Name: nvt_datos_clientes_fixed_v3; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.nvt_datos_clientes_fixed_v3 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    id text,
    subsidiary_id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.nvt_datos_clientes_fixed_v3 OWNER TO postgres;

--
-- Name: nvt_datos_clientes_fixed_v4; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.nvt_datos_clientes_fixed_v4 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    id text,
    subsidiary_id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.nvt_datos_clientes_fixed_v4 OWNER TO postgres;

--
-- Name: nvt_datos_proveedores_fixed_v6; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.nvt_datos_proveedores_fixed_v6 (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id integer,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.nvt_datos_proveedores_fixed_v6 OWNER TO postgres;

--
-- Name: pri_datos_clientes_fixed_v3; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.pri_datos_clientes_fixed_v3 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.pri_datos_clientes_fixed_v3 OWNER TO postgres;

--
-- Name: pri_datos_proveedores_fixed_v6; Type: TABLE; Schema: bq_versioned_tables; Owner: postgres
--

CREATE TABLE bq_versioned_tables.pri_datos_proveedores_fixed_v6 (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id integer,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE bq_versioned_tables.pri_datos_proveedores_fixed_v6 OWNER TO postgres;

--
-- Name: another; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.another (
    id integer NOT NULL,
    val character varying
);


ALTER TABLE tenant_data.another OWNER TO postgres;

--
-- Name: another_id_seq; Type: SEQUENCE; Schema: tenant_data; Owner: postgres
--

ALTER TABLE tenant_data.another ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME tenant_data.another_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: banca_operaciones_laft_auditoria; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.banca_operaciones_laft_auditoria (
    id_cliente bigint NOT NULL,
    tipo_persona character varying(255) NOT NULL,
    nombre_razonsocial character varying(200) NOT NULL,
    numero_id character varying(30) NOT NULL,
    nivel_riesgo_cliente character varying(20) NOT NULL,
    es_pep boolean DEFAULT false NOT NULL,
    actividad_economica_ciiu character varying(10) NOT NULL,
    ingresos_declarados_mensuales numeric(18,2) DEFAULT 0.00 NOT NULL,
    id_transaccion bigint NOT NULL,
    fecha_transaccion timestamp without time zone NOT NULL,
    tipo_operacion character varying(50) NOT NULL,
    monto_cop numeric(18,2) NOT NULL,
    monto_equivalente_usd numeric(18,2),
    canal character varying(50) NOT NULL,
    origen_fondos character varying(100) NOT NULL,
    destino character varying(100) NOT NULL,
    jurisdiccion_altoriesgo boolean DEFAULT false NOT NULL,
    consistencia_ingresos boolean DEFAULT true NOT NULL,
    indicador_inusual boolean DEFAULT false NOT NULL,
    indicador_sospechoso boolean DEFAULT false NOT NULL,
    indicador_fraude_fiscal boolean DEFAULT false NOT NULL,
    score_laft numeric(5,2) DEFAULT 0.00 NOT NULL,
    score_fraude_fiscal numeric(5,2),
    estado_auditoria character varying(30) DEFAULT 'Pendiente'::character varying NOT NULL,
    fecha_revision timestamp without time zone,
    auditor_id bigint,
    comentarios_auditoria text,
    reportado_uiaf boolean DEFAULT false NOT NULL,
    fecha_reportado_uiaf date,
    id_ros_uiaf character varying(50),
    evidencia_adjunta character varying(500),
    timestamp_creacion timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    usuario_creacion character varying(50) NOT NULL,
    timestamp_actualizacion timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    hash_integridad character varying(64),
    ai_fraud_analysis text,
    subsidiary_id integer DEFAULT 1 NOT NULL,
    codigo_swift character varying(20),
    entidad_bancaria_internacional character varying(100)
);


ALTER TABLE tenant_data.banca_operaciones_laft_auditoria OWNER TO postgres;

--
-- Name: bancos_cooperativas; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.bancos_cooperativas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    matricula text,
    razon_social text,
    telefono text,
    correo text
);


ALTER TABLE tenant_data.bancos_cooperativas OWNER TO postgres;

--
-- Name: caq_datos_proveedores_fixed_v5; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.caq_datos_proveedores_fixed_v5 (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id integer,
    id text NOT NULL,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE tenant_data.caq_datos_proveedores_fixed_v5 OWNER TO postgres;

--
-- Name: carboquimica_datos_clientes_fixed_v2; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.carboquimica_datos_clientes_fixed_v2 (
    nombre character varying(255),
    numero_de_identificacion character varying(255),
    fiscal_pais character varying(255),
    fiscal_numero_de_registro character varying(255),
    cuenta_clase_de_cliente character varying(255),
    cuenta_profile_class character varying(255),
    cuenta_limite_de_credtio character varying(255),
    cuenta_codigo_de_moneda character varying(255),
    cuenta_check_de_credito character varying(255),
    cuenta_termino_de_pago character varying(255),
    country character varying(255),
    address1 character varying(255),
    city character varying(255),
    state character varying(255),
    postal_code character varying(255),
    enter_party_site_information character varying(255),
    direccion_primaria character varying(255),
    tipo_de_documento character varying(255),
    actividad_economica character varying(255),
    naturaleza character varying(255),
    soporte_nof character varying(255),
    distrito character varying(255),
    salesperson character varying(255),
    site_customer_category_code character varying(255),
    finalidad character varying(255),
    revenue_account character varying(255),
    receivable_account character varying(255),
    person_first_name character varying(255),
    person_last_name character varying(255),
    telefono_completo character varying(255),
    email_address character varying(255),
    responsibility_type character varying(255),
    fiscal_class_code character varying(255),
    tax_classification_code character varying(255),
    subsidiary_id character varying(255),
    id uuid NOT NULL,
    _remediation_run_id character varying(255),
    _remediation_timestamp character varying(255)
);


ALTER TABLE tenant_data.carboquimica_datos_clientes_fixed_v2 OWNER TO postgres;

--
-- Name: carboquimica_datos_clientes_fixed_v5; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.carboquimica_datos_clientes_fixed_v5 (
    nombre text,
    numero_de_identificacion text,
    fiscal_pais text,
    fiscal_numero_de_registro text,
    cuenta_clase_de_cliente text,
    cuenta_profile_class text,
    cuenta_limite_de_credtio text,
    cuenta_codigo_de_moneda text,
    cuenta_check_de_credito text,
    cuenta_termino_de_pago text,
    country text,
    address1 text,
    city text,
    state text,
    postal_code text,
    enter_party_site_information text,
    direccion_primaria text,
    tipo_de_documento text,
    actividad_economica text,
    naturaleza text,
    soporte_nof text,
    distrito text,
    salesperson text,
    site_customer_category_code text,
    finalidad text,
    revenue_account text,
    receivable_account text,
    person_first_name text,
    person_last_name text,
    telefono_completo text,
    email_address text,
    responsibility_type text,
    fiscal_class_code text,
    tax_classification_code text,
    subsidiary_id text,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone
);


ALTER TABLE tenant_data.carboquimica_datos_clientes_fixed_v5 OWNER TO postgres;

--
-- Name: clientes_cuentas; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.clientes_cuentas (
    id text NOT NULL,
    nombre character varying(255) NOT NULL,
    numero_de_identificacion character varying(50) NOT NULL,
    tipo_de_documento character varying(50),
    naturaleza character varying(50),
    person_first_name character varying(100),
    person_last_name character varying(100),
    fiscal_pais character varying(100),
    fiscal_numero_de_registro character varying(50),
    fiscal_class_code character varying(50),
    tax_classification_code character varying(50),
    actividad_economica character varying(100),
    cuenta_clase_de_cliente character varying(50),
    cuenta_profile_class character varying(50),
    cuenta_limite_de_credito text,
    cuenta_codigo_de_moneda character varying(5),
    cuenta_check_de_credito text,
    cuenta_termino_de_pago character varying(50),
    receivable_account character varying(100),
    revenue_account character varying(100),
    country character varying(100),
    address1 character varying(255),
    city character varying(100),
    state character varying(100),
    postal_code bigint,
    distrito character varying(100),
    enter_party_site_information character varying(255),
    direccion_primaria text,
    site_customer_category_code character varying(50),
    telefono_completo character varying(50),
    email_address character varying(255),
    responsibility_type character varying(50),
    salesperson character varying(100),
    finalidad character varying(255),
    ultimo_contacto date
);


ALTER TABLE tenant_data.clientes_cuentas OWNER TO postgres;

--
-- Name: contrato; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.contrato (
    contrato_id uuid DEFAULT gen_random_uuid() NOT NULL,
    proveedor_id uuid NOT NULL,
    numero_contrato character varying(50) NOT NULL,
    tipo_contrato character varying(100) NOT NULL,
    fecha_inicio date NOT NULL,
    fecha_fin date NOT NULL,
    valor_contrato numeric(18,2) NOT NULL,
    moneda character varying(10) DEFAULT 'COP'::character varying NOT NULL,
    estado_contrato character varying(20) DEFAULT 'VIGENTE'::character varying NOT NULL,
    fecha_firma date NOT NULL,
    fecha_creacion timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    evidencia_adjunta character varying(500),
    timestamp_creacion timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    usuario_creacion character varying(50) NOT NULL,
    timestamp_actualizacion timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    hash_integridad character varying(64)
);


ALTER TABLE tenant_data.contrato OWNER TO postgres;

--
-- Name: datos_financieros_y_seguros_salud_50m; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.datos_financieros_y_seguros_salud_50m (
    id text,
    fuente_tabla text,
    periodo text,
    fecha_detalle text,
    codigo_entidad text,
    nombre_entidad text,
    region text,
    codigo_cuenta text,
    nombre_cuenta text,
    tipo_transaccion text,
    subtipo_transaccion text,
    monto_1 text,
    monto_2 text,
    monto_3 text,
    monto_4 text,
    codigo_sector text,
    nombre_sector text,
    codigo_programa text,
    nombre_programa text,
    cod_fuentes_financiacion text,
    nom_fuentes_financiacion text,
    ciudad text,
    codigo_postal text,
    latitud text,
    longitud text,
    indicador_1 text,
    atributo_1 text,
    atributo_2 text,
    atributo_3 text,
    atributo_4 text
);


ALTER TABLE tenant_data.datos_financieros_y_seguros_salud_50m OWNER TO postgres;

--
-- Name: estadistica_seguros; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.estadistica_seguros (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    "Año" character varying(20),
    "Mes" character varying(20),
    "Tipo Entidad" character varying(100),
    "Codigo Entidad" character varying(50),
    "Nombre Entidad" character varying(255),
    "Unidad de captura" character varying(100),
    "Nombre Unidad de Captura" character varying(255),
    "Subcuenta" character varying(100),
    "Nombre subcuenta" character varying(255),
    "Total" numeric(24,2),
    "Subtotal Ramos" numeric(24,2),
    "Automoviles" numeric(24,2),
    "SOAT" numeric(24,2),
    "Cumplimiento" numeric(24,2),
    "Responsabilidad_Civil_Mes" numeric(24,2),
    "Incendio_Mes" numeric(24,2),
    "Terremoto_Mes" numeric(24,2),
    "Sustraccion_Mes" numeric(24,2),
    "Transporte_Mes" numeric(24,2),
    "Corriente_Debil_Mes" numeric(24,2),
    "Todo_Riesgo_Contratista_Mes" numeric(24,2),
    "Manejo_Mes" numeric(24,2),
    "Lucro_Cesante_Mes" numeric(24,2),
    "Montaje_Rotura_Maquina_Mes" numeric(24,2),
    "Aviacion_Mes" numeric(24,2),
    "Navegacion_Y_Casco_Mes" numeric(24,2),
    "Minas_Y_Petroleos_Mes" numeric(24,2),
    "Vidrios_Mes" numeric(24,2),
    "Credito_Comercial_Mes" numeric(24,2),
    "Credito_A_Exportacion_Mes" numeric(24,2),
    "Agricola_Mes" numeric(24,2),
    "Semovientes_Mes" numeric(24,2),
    "Desempleo_Mes" numeric(24,2),
    "Hogar_Mes" numeric(24,2),
    "Excequias_Mes" numeric(24,2),
    "Accidentes_Personales_Mes" numeric(24,2),
    "Colectivo_Vida_Mes" numeric(24,2),
    "Educativo_Mes" numeric(24,2),
    "Vida_Grupo_Mes" numeric(24,2),
    "Salud_Mes" numeric(24,2),
    "Enfermedades_Alto_Costo_Mes" numeric(24,2),
    "Vida_Indivudual_Mes" numeric(24,2),
    "Prevision_Invali_Sobrev_Mes" numeric(24,2),
    "Riesgos_Profesionales_Mes" numeric(24,2),
    "Pensiones_Ley_100_Mes" numeric(24,2),
    "Pensiones_Voluntarias_Mes" numeric(24,2),
    "Pension_Conmuta_Pension_Mes" numeric(24,2),
    "Pat_Aut_Fdo_Pen_Volunta_Mes" numeric(24,2),
    "Rentas_Voluntarias_Mes" numeric(24,2),
    "BEPS_Mes" numeric(24,2),
    "Agropecuario_Mes" numeric(24,2),
    "Ope_No_Ramos_Mes" numeric(24,2),
    "Decenal" numeric(24,2),
    "Cumplimiento Entidades Estatales" numeric(24,2),
    "Cumplimiento Empresas Servicios Públicos" numeric(24,2),
    "Cumplimiento emp. industriales y comerciales del Estado" numeric(24,2),
    "Cumplimiento Disposiciones Legales" numeric(24,2),
    "Cumplimiento Causiones Judiciales" numeric(24,2),
    "Cumplimiento Arrendamiento" numeric(24,2),
    "Cumplimiento Particulares" numeric(24,2)
);


ALTER TABLE tenant_data.estadistica_seguros OWNER TO postgres;

--
-- Name: inventario_total; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.inventario_total (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    fecha timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    codigo_unico text NOT NULL,
    nombre_producto text,
    categoria text,
    tipo_movimiento text,
    cantidad integer,
    stock_resultante integer,
    evidencia_adjunta character varying(500),
    timestamp_creacion timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    usuario_creacion character varying(50) NOT NULL,
    timestamp_actualizacion timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    hash_integridad character varying(64)
);


ALTER TABLE tenant_data.inventario_total OWNER TO postgres;

--
-- Name: lam_datos_clientes_fixed_v7; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.lam_datos_clientes_fixed_v7 (
    nombre character varying(255),
    numero_de_identificacion character varying(255),
    fiscal_pais character varying(255),
    fiscal_numero_de_registro character varying(255),
    cuenta_clase_de_cliente character varying(255),
    cuenta_profile_class character varying(255),
    cuenta_limite_de_credtio character varying(255),
    cuenta_codigo_de_moneda character varying(255),
    cuenta_check_de_credito character varying(255),
    cuenta_termino_de_pago character varying(255),
    country character varying(255),
    address1 character varying(255),
    city character varying(255),
    state character varying(255),
    postal_code character varying(255),
    enter_party_site_information character varying(255),
    direccion_primaria character varying(255),
    tipo_de_documento character varying(255),
    actividad_economica character varying(255),
    naturaleza character varying(255),
    soporte_nof character varying(255),
    distrito character varying(255),
    salesperson character varying(255),
    site_customer_category_code character varying(255),
    finalidad character varying(255),
    revenue_account character varying(255),
    receivable_account character varying(255),
    person_first_name character varying(255),
    person_last_name character varying(255),
    telefono_completo character varying(255),
    email_address character varying(255),
    responsibility_type character varying(255),
    fiscal_class_code character varying(255),
    tax_classification_code character varying(255),
    subsidiary_id character varying(255),
    id uuid NOT NULL,
    _remediation_run_id character varying(255),
    _remediation_timestamp character varying(255)
);


ALTER TABLE tenant_data.lam_datos_clientes_fixed_v7 OWNER TO postgres;

--
-- Name: lam_datos_proveedores_fixed_v6; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.lam_datos_proveedores_fixed_v6 (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id integer,
    id text NOT NULL,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone
);


ALTER TABLE tenant_data.lam_datos_proveedores_fixed_v6 OWNER TO postgres;

--
-- Name: nvt_datos_clientes_fixed_v2; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.nvt_datos_clientes_fixed_v2 (
    nombre character varying(255),
    numero_de_identificacion character varying(255),
    fiscal_pais character varying(255),
    fiscal_numero_de_registro character varying(255),
    cuenta_clase_de_cliente character varying(255),
    cuenta_profile_class character varying(255),
    cuenta_limite_de_credtio character varying(255),
    cuenta_codigo_de_moneda character varying(255),
    cuenta_check_de_credito character varying(255),
    cuenta_termino_de_pago character varying(255),
    country character varying(255),
    address1 character varying(255),
    city character varying(255),
    state character varying(255),
    postal_code character varying(255),
    enter_party_site_information character varying(255),
    direccion_primaria character varying(255),
    tipo_de_documento character varying(255),
    actividad_economica character varying(255),
    naturaleza character varying(255),
    soporte_nof character varying(255),
    distrito character varying(255),
    salesperson character varying(255),
    site_customer_category_code character varying(255),
    finalidad character varying(255),
    revenue_account character varying(255),
    receivable_account character varying(255),
    person_first_name character varying(255),
    person_last_name character varying(255),
    telefono_completo character varying(255),
    email_address character varying(255),
    responsibility_type character varying(255),
    fiscal_class_code character varying(255),
    tax_classification_code character varying(255),
    id uuid NOT NULL,
    subsidiary_id character varying(255),
    _remediation_run_id character varying(255),
    _remediation_timestamp character varying(255)
);


ALTER TABLE tenant_data.nvt_datos_clientes_fixed_v2 OWNER TO postgres;

--
-- Name: nvt_datos_proveedores_fixed_v5; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.nvt_datos_proveedores_fixed_v5 (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id integer,
    id text,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE tenant_data.nvt_datos_proveedores_fixed_v5 OWNER TO postgres;

--
-- Name: ovcf_gastos; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.ovcf_gastos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    periodo text,
    pagos text,
    obligaciones text,
    nombre_entidad text,
    nombre_cuenta text,
    nom_vigencia_del_gasto text,
    nom_terceros text,
    nom_situacion_de_fondos text,
    nom_sectorial text,
    nom_sector text,
    nom_seccion_presupuestal text,
    nom_programatico_mga text,
    nom_politica_publica text,
    nom_fuentes_financiacion text,
    nom_cpc text,
    cuenta text,
    compromisos text,
    codigo_entidad text,
    cod_vigencia_del_gasto text,
    cod_terceros text,
    cod_situacion_de_fondos text,
    cod_sectorial text,
    cod_sector text,
    cod_seccion_presupuestal text,
    cod_programatico_mga text,
    cod_politica_publica text,
    cod_fuentes_financiacion text,
    cod_cpc text,
    bpin text,
    ambito_nombre text,
    ambito_codigo text
);


ALTER TABLE tenant_data.ovcf_gastos OWNER TO postgres;

--
-- Name: pri_datos_clientes_fixed_v2; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.pri_datos_clientes_fixed_v2 (
    nombre character varying(255),
    numero_de_identificacion character varying(255),
    fiscal_pais character varying(255),
    fiscal_numero_de_registro character varying(255),
    cuenta_clase_de_cliente character varying(255),
    cuenta_profile_class character varying(255),
    cuenta_limite_de_credtio character varying(255),
    cuenta_codigo_de_moneda character varying(255),
    cuenta_check_de_credito character varying(255),
    cuenta_termino_de_pago character varying(255),
    country character varying(255),
    address1 character varying(255),
    city character varying(255),
    state character varying(255),
    postal_code character varying(255),
    enter_party_site_information character varying(255),
    direccion_primaria character varying(255),
    tipo_de_documento character varying(255),
    actividad_economica character varying(255),
    naturaleza character varying(255),
    soporte_nof character varying(255),
    distrito character varying(255),
    salesperson character varying(255),
    site_customer_category_code character varying(255),
    finalidad character varying(255),
    revenue_account character varying(255),
    receivable_account character varying(255),
    person_first_name character varying(255),
    person_last_name character varying(255),
    telefono_completo character varying(255),
    email_address character varying(255),
    responsibility_type character varying(255),
    fiscal_class_code character varying(255),
    tax_classification_code character varying(255),
    subsidiary_id character varying(255),
    id uuid NOT NULL,
    _remediation_run_id character varying(255),
    _remediation_timestamp character varying(255)
);


ALTER TABLE tenant_data.pri_datos_clientes_fixed_v2 OWNER TO postgres;

--
-- Name: pri_datos_proveedores_fixed_v5; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.pri_datos_proveedores_fixed_v5 (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id integer,
    id text NOT NULL,
    _remediation_run_id text NOT NULL,
    _remediation_timestamp timestamp with time zone NOT NULL
);


ALTER TABLE tenant_data.pri_datos_proveedores_fixed_v5 OWNER TO postgres;

--
-- Name: proveedor; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.proveedor (
    proveedor_id uuid DEFAULT gen_random_uuid() NOT NULL,
    tipo_persona character varying(20) NOT NULL,
    razon_social character varying(200) NOT NULL,
    nombre_comercial character varying(200),
    tipo_identificacion character varying(20) NOT NULL,
    numero_identificacion character varying(50) NOT NULL,
    digito_verificacion character varying(5),
    fecha_registro timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    estado character varying(20) DEFAULT 'ACTIVO'::character varying NOT NULL,
    pais character varying(100) NOT NULL,
    ciudad character varying(100) NOT NULL,
    direccion character varying(200),
    telefono character varying(50),
    email character varying(150),
    actividad_economica character varying(200),
    riesgo_laft character varying(20),
    fecha_actualizacion timestamp without time zone,
    evidencia_adjunta character varying(500),
    timestamp_creacion timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    usuario_creacion character varying(50) NOT NULL,
    timestamp_actualizacion timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    hash_integridad character varying(64)
);


ALTER TABLE tenant_data.proveedor OWNER TO postgres;

--
-- Name: proyectos_datos_basicos; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.proyectos_datos_basicos (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    "Bpin" character varying(20),
    "NombreProyecto" text,
    "ObjetivoGeneral" text,
    "EstadoProyecto" character varying(100),
    "Horizonte" character varying(20),
    "Sector" character varying(150),
    "EntidadResponsable" character varying(255),
    "ProgramaPresupuestal" character varying(255),
    "TipoProyecto" character varying(50),
    "PlanDesarrolloNacional" text,
    "ValorTotalProyecto" numeric(24,8),
    "ValorVigenteProyecto" numeric(24,8),
    "ValorObligacionProyecto" numeric(24,8),
    "ValorPagoProyecto" numeric(24,8),
    "SubEstadoProyecto" character varying(100),
    "CodigoEntidadResponsable" character varying(50),
    "TotalBeneficiario" bigint
);


ALTER TABLE tenant_data.proyectos_datos_basicos OWNER TO postgres;

--
-- Name: recaudo_fiscal; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.recaudo_fiscal (
    periodo character varying,
    codigo_entidad character varying,
    nombre_entidad character varying,
    cuenta character varying,
    nombre_cuenta character varying,
    ambito_codigo character varying,
    ambito_nombre character varying,
    aplica_destinacion_especifica character varying,
    numero_norma character varying,
    recaudo_vac_ss character varying,
    recaudo_vac_cs character varying,
    recaudo_van_ss character varying,
    recaudo_van_cs character varying,
    cod_cpc character varying,
    nom_cpc character varying,
    cod_detalle_sectorial character varying,
    nom_detalle_sectorial character varying,
    cod_fuentes_financiacion character varying,
    nom_fuentes_financiacion character varying,
    cod_tipo_norma_destinacion character varying,
    nom_tipo_norma_destinacion character varying,
    cod_tipo_norma character varying,
    nom_tipo_norma character varying,
    numero_fecha_norma character varying,
    fecha_norma character varying,
    cod_terceros character varying,
    nom_terceros character varying,
    cod_politica_publica character varying,
    nom_politica_publica character varying,
    total_recaudo character varying,
    id uuid DEFAULT gen_random_uuid()
);


ALTER TABLE tenant_data.recaudo_fiscal OWNER TO postgres;

--
-- Name: tarjetas_credito_debito; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.tarjetas_credito_debito (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tipoentidad integer,
    codigoentidad bigint,
    nombreentidad character varying(255),
    fechacorte date,
    cod_uca integer,
    nombre_uca character varying(255),
    subcuenta bigint,
    descripcion text,
    persona_natural bigint,
    persona_juridica bigint,
    total_tarjetas bigint
);


ALTER TABLE tenant_data.tarjetas_credito_debito OWNER TO postgres;

--
-- Name: test; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.test (
    id integer NOT NULL,
    x integer,
    y integer,
    z integer,
    name text
);


ALTER TABLE tenant_data.test OWNER TO postgres;

--
-- Name: test_id_seq; Type: SEQUENCE; Schema: tenant_data; Owner: postgres
--

ALTER TABLE tenant_data.test ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME tenant_data.test_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: test_products_from_local; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.test_products_from_local (
    id text,
    name text,
    category text,
    price text,
    stock text,
    created_at text
);


ALTER TABLE tenant_data.test_products_from_local OWNER TO postgres;

--
-- Name: transacciones_seguro_medico; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.transacciones_seguro_medico (
    id character varying,
    fuente_tabla character varying,
    periodo character varying,
    fecha_detalle character varying,
    codigo_entidad character varying,
    nombre_entidad character varying,
    region character varying,
    codigo_cuenta character varying,
    nombre_cuenta character varying,
    tipo_transaccion character varying,
    subtipo_transaccion character varying,
    monto_1 character varying,
    monto_2 character varying,
    monto_3 character varying,
    monto_4 character varying,
    codigo_sector character varying,
    nombre_sector character varying,
    codigo_programa character varying,
    nombre_programa character varying,
    cod_fuentes_financiacion character varying,
    nom_fuentes_financiacion character varying,
    ciudad character varying,
    codigo_postal character varying,
    latitud character varying,
    longitud character varying,
    indicador_1 character varying,
    atributo_1 character varying,
    atributo_2 character varying,
    atributo_3 character varying,
    atributo_4 character varying
);


ALTER TABLE tenant_data.transacciones_seguro_medico OWNER TO postgres;

--
-- Name: xxx_datos_proveesores_fixed; Type: TABLE; Schema: tenant_data; Owner: postgres
--

CREATE TABLE tenant_data.xxx_datos_proveesores_fixed (
    cabecera_party_name1 text,
    cabecera_corporate_website text,
    cabecera_tax_classification_code text,
    cabecera_rep_registration_number text,
    cabecera_territory_short_name text,
    cabecera_supplier_tax_payer_id text,
    site_bu_name text,
    site_supplier_notif_method text,
    site_email_address text,
    site_invoice_currency_code text,
    site_payment_currency_code text,
    site_payment_terms text,
    site_bancos_country text,
    site_bancos_masked_account_num text,
    site_bancos_bank_name text,
    site_bancos_currency_code text,
    site_bancos_bank_account_name text,
    site_bancos_delivery_method text,
    site_bancos_remit_advice_email text,
    direcciones_country text,
    direcciones_address1 text,
    direcciones_city text,
    direcciones_postal_code text,
    direcciones_phone_number text,
    direcciones_email_address text,
    direcciones_document_type integer,
    direcciones_soporte_nof text,
    contactos_person_first_name text,
    contactos_person_middle_name text,
    contactos_person_last_name text,
    contactos_job_title text,
    contactos_administrative_contact text,
    contactos_phone_number text,
    contactos_email_address text,
    contactos_flag_cert_retenc text,
    subsidiary_id integer,
    id text,
    _remediation_run_id text,
    _remediation_timestamp timestamp with time zone
);


ALTER TABLE tenant_data.xxx_datos_proveesores_fixed OWNER TO postgres;

--
-- Name: catalog_changes id; Type: DEFAULT; Schema: bq_catalog; Owner: postgres
--

ALTER TABLE ONLY bq_catalog.catalog_changes ALTER COLUMN id SET DEFAULT nextval('bq_catalog.catalog_changes_id_seq'::regclass);


--
-- Name: field_snapshots id; Type: DEFAULT; Schema: bq_catalog; Owner: postgres
--

ALTER TABLE ONLY bq_catalog.field_snapshots ALTER COLUMN id SET DEFAULT nextval('bq_catalog.field_snapshots_id_seq'::regclass);


--
-- Name: table_registry id; Type: DEFAULT; Schema: bq_catalog; Owner: postgres
--

ALTER TABLE ONLY bq_catalog.table_registry ALTER COLUMN id SET DEFAULT nextval('bq_catalog.table_registry_id_seq'::regclass);


--
-- Name: autodiagnosis_details id; Type: DEFAULT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.autodiagnosis_details ALTER COLUMN id SET DEFAULT nextval('bq_results.autodiagnosis_details_id_seq'::regclass);


--
-- Name: autodiagnosis_results id; Type: DEFAULT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.autodiagnosis_results ALTER COLUMN id SET DEFAULT nextval('bq_results.autodiagnosis_results_id_seq'::regclass);


--
-- Name: diagnosis id; Type: DEFAULT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.diagnosis ALTER COLUMN id SET DEFAULT nextval('bq_results.diagnosis_id_seq'::regclass);


--
-- Name: non_compliant_samples id; Type: DEFAULT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.non_compliant_samples ALTER COLUMN id SET DEFAULT nextval('bq_results.non_compliant_samples_id_seq'::regclass);


--
-- Name: r_metrics_detail id; Type: DEFAULT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.r_metrics_detail ALTER COLUMN id SET DEFAULT nextval('bq_results.r_metrics_detail_id_seq'::regclass);


--
-- Name: remediation id; Type: DEFAULT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.remediation ALTER COLUMN id SET DEFAULT nextval('bq_results.remediation_id_seq'::regclass);


--
-- Name: databasechangeloglock databasechangeloglock_pkey; Type: CONSTRAINT; Schema: .liquibase_bq_api; Owner: postgres
--

ALTER TABLE ONLY ".liquibase_bq_api".databasechangeloglock
    ADD CONSTRAINT databasechangeloglock_pkey PRIMARY KEY (id);


--
-- Name: catalog_changes catalog_changes_pkey; Type: CONSTRAINT; Schema: bq_catalog; Owner: postgres
--

ALTER TABLE ONLY bq_catalog.catalog_changes
    ADD CONSTRAINT catalog_changes_pkey PRIMARY KEY (id);


--
-- Name: connections connections_pkey; Type: CONSTRAINT; Schema: bq_catalog; Owner: postgres
--

ALTER TABLE ONLY bq_catalog.connections
    ADD CONSTRAINT connections_pkey PRIMARY KEY (connection_id);


--
-- Name: field_snapshots field_snapshots_pkey; Type: CONSTRAINT; Schema: bq_catalog; Owner: postgres
--

ALTER TABLE ONLY bq_catalog.field_snapshots
    ADD CONSTRAINT field_snapshots_pkey PRIMARY KEY (id);


--
-- Name: import_jobs import_jobs_pkey; Type: CONSTRAINT; Schema: bq_catalog; Owner: postgres
--

ALTER TABLE ONLY bq_catalog.import_jobs
    ADD CONSTRAINT import_jobs_pkey PRIMARY KEY (job_id);


--
-- Name: table_registry table_registry_pkey; Type: CONSTRAINT; Schema: bq_catalog; Owner: postgres
--

ALTER TABLE ONLY bq_catalog.table_registry
    ADD CONSTRAINT table_registry_pkey PRIMARY KEY (id);


--
-- Name: table_registry uq_table_registry_source; Type: CONSTRAINT; Schema: bq_catalog; Owner: postgres
--

ALTER TABLE ONLY bq_catalog.table_registry
    ADD CONSTRAINT uq_table_registry_source UNIQUE (source_engine, source_database, source_schema, source_table);


--
-- Name: cron_job cron_job_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.cron_job
    ADD CONSTRAINT cron_job_pkey PRIMARY KEY (id);


--
-- Name: external_rule external_rule_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.external_rule
    ADD CONSTRAINT external_rule_pkey PRIMARY KEY (external_rule, sf_id);


--
-- Name: field_rule field_rule_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.field_rule
    ADD CONSTRAINT field_rule_pkey PRIMARY KEY (id);


--
-- Name: field_rule_source_field field_rule_source_field_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.field_rule_source_field
    ADD CONSTRAINT field_rule_source_field_pkey PRIMARY KEY (rules_id, source_fields_id);


--
-- Name: field_type field_type_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.field_type
    ADD CONSTRAINT field_type_pkey PRIMARY KEY (id);


--
-- Name: finding finding_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.finding
    ADD CONSTRAINT finding_pkey PRIMARY KEY (id);


--
-- Name: fix_plan fix_plan_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.fix_plan
    ADD CONSTRAINT fix_plan_pkey PRIMARY KEY (id);


--
-- Name: glossary glossary_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.glossary
    ADD CONSTRAINT glossary_pkey PRIMARY KEY (id);


--
-- Name: glossary_source_field glossary_source_field_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.glossary_source_field
    ADD CONSTRAINT glossary_source_field_pkey PRIMARY KEY (source_fields_id, glossary_id);


--
-- Name: information_asset information_asset_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.information_asset
    ADD CONSTRAINT information_asset_pkey PRIMARY KEY (id);


--
-- Name: information_asset_source information_asset_source_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.information_asset_source
    ADD CONSTRAINT information_asset_source_pkey PRIMARY KEY (information_assets_id, sources_id);


--
-- Name: ai_fun_rule pk_ai_fun_rule; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.ai_fun_rule
    ADD CONSTRAINT pk_ai_fun_rule PRIMARY KEY (id);


--
-- Name: ai_fun_rule_source_field pk_ai_fun_rule_source_field; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.ai_fun_rule_source_field
    ADD CONSTRAINT pk_ai_fun_rule_source_field PRIMARY KEY (ai_fun_rule_id, source_fields_id);


--
-- Name: python_fun_rule python_fun_rule_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.python_fun_rule
    ADD CONSTRAINT python_fun_rule_pkey PRIMARY KEY (id);


--
-- Name: python_fun_rule_source_field python_fun_rule_source_field_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.python_fun_rule_source_field
    ADD CONSTRAINT python_fun_rule_source_field_pkey PRIMARY KEY (python_fun_rule_id, source_fields_id);


--
-- Name: rule rule_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.rule
    ADD CONSTRAINT rule_pkey PRIMARY KEY (id);


--
-- Name: rule_type rule_type_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.rule_type
    ADD CONSTRAINT rule_type_pkey PRIMARY KEY (id);


--
-- Name: source_field source_field_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.source_field
    ADD CONSTRAINT source_field_pkey PRIMARY KEY (id);


--
-- Name: source source_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.source
    ADD CONSTRAINT source_pkey PRIMARY KEY (id);


--
-- Name: source_rule source_rule_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.source_rule
    ADD CONSTRAINT source_rule_pkey PRIMARY KEY (id);


--
-- Name: subsidiary subsidiary_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.subsidiary
    ADD CONSTRAINT subsidiary_pkey PRIMARY KEY (id);


--
-- Name: subsidiary_users subsidiary_users_pkey; Type: CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.subsidiary_users
    ADD CONSTRAINT subsidiary_users_pkey PRIMARY KEY (user_id, subsidiary_id);


--
-- Name: autodiagnosis_details autodiagnosis_details_pkey; Type: CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.autodiagnosis_details
    ADD CONSTRAINT autodiagnosis_details_pkey PRIMARY KEY (id);


--
-- Name: autodiagnosis_results autodiagnosis_results_pkey; Type: CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.autodiagnosis_results
    ADD CONSTRAINT autodiagnosis_results_pkey PRIMARY KEY (id);


--
-- Name: d_control d_control_pkey; Type: CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.d_control
    ADD CONSTRAINT d_control_pkey PRIMARY KEY (run_id);


--
-- Name: diagnosis diagnosis_pkey; Type: CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.diagnosis
    ADD CONSTRAINT diagnosis_pkey PRIMARY KEY (id);


--
-- Name: non_compliant_samples non_compliant_samples_pkey; Type: CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.non_compliant_samples
    ADD CONSTRAINT non_compliant_samples_pkey PRIMARY KEY (id);


--
-- Name: p_control pk_p_control; Type: CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.p_control
    ADD CONSTRAINT pk_p_control PRIMARY KEY (run_id);


--
-- Name: profiling_results pk_profiling_results; Type: CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.profiling_results
    ADD CONSTRAINT pk_profiling_results PRIMARY KEY (run_id, column_name);


--
-- Name: r_control r_control_pkey; Type: CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.r_control
    ADD CONSTRAINT r_control_pkey PRIMARY KEY (run_id);


--
-- Name: r_metrics_detail r_metrics_detail_pkey; Type: CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.r_metrics_detail
    ADD CONSTRAINT r_metrics_detail_pkey PRIMARY KEY (id);


--
-- Name: r_metrics_detail r_metrics_detail_run_id_metric_type_dimension_value_key; Type: CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.r_metrics_detail
    ADD CONSTRAINT r_metrics_detail_run_id_metric_type_dimension_value_key UNIQUE (run_id, metric_type, dimension_value);


--
-- Name: remediation remediation_pkey; Type: CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.remediation
    ADD CONSTRAINT remediation_pkey PRIMARY KEY (id);


--
-- Name: bancos_cooperativas bancos_cooperativas_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.bancos_cooperativas
    ADD CONSTRAINT bancos_cooperativas_pkey PRIMARY KEY (id);


--
-- Name: caq_datos_proveedores_fixed_v5 caq_datos_proveedores_fixed_v5_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.caq_datos_proveedores_fixed_v5
    ADD CONSTRAINT caq_datos_proveedores_fixed_v5_pkey PRIMARY KEY (id);


--
-- Name: carboquimica_datos_clientes_fixed_v2 carboquimica_datos_clientes_fixed_v2_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.carboquimica_datos_clientes_fixed_v2
    ADD CONSTRAINT carboquimica_datos_clientes_fixed_v2_pkey PRIMARY KEY (id);


--
-- Name: clientes_cuentas clientes_cuentas_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.clientes_cuentas
    ADD CONSTRAINT clientes_cuentas_pkey PRIMARY KEY (id);


--
-- Name: contrato contrato_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.contrato
    ADD CONSTRAINT contrato_pkey PRIMARY KEY (contrato_id);


--
-- Name: estadistica_seguros estadistica_seguros_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.estadistica_seguros
    ADD CONSTRAINT estadistica_seguros_pkey PRIMARY KEY (id);


--
-- Name: inventario_total inventario_total_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.inventario_total
    ADD CONSTRAINT inventario_total_pkey PRIMARY KEY (id);


--
-- Name: lam_datos_clientes_fixed_v7 lam_datos_clientes_fixed_v7_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.lam_datos_clientes_fixed_v7
    ADD CONSTRAINT lam_datos_clientes_fixed_v7_pkey PRIMARY KEY (id);


--
-- Name: lam_datos_proveedores_fixed_v6 lam_datos_proveedores_fixed_v6_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.lam_datos_proveedores_fixed_v6
    ADD CONSTRAINT lam_datos_proveedores_fixed_v6_pkey PRIMARY KEY (id);


--
-- Name: nvt_datos_clientes_fixed_v2 nvt_datos_clientes_fixed_v2_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.nvt_datos_clientes_fixed_v2
    ADD CONSTRAINT nvt_datos_clientes_fixed_v2_pkey PRIMARY KEY (id);


--
-- Name: ovcf_gastos ovcf_gastos_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.ovcf_gastos
    ADD CONSTRAINT ovcf_gastos_pkey PRIMARY KEY (id);


--
-- Name: pri_datos_clientes_fixed_v2 pri_datos_clientes_fixed_v2_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.pri_datos_clientes_fixed_v2
    ADD CONSTRAINT pri_datos_clientes_fixed_v2_pkey PRIMARY KEY (id);


--
-- Name: pri_datos_proveedores_fixed_v5 pri_datos_proveedores_fixed_v5_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.pri_datos_proveedores_fixed_v5
    ADD CONSTRAINT pri_datos_proveedores_fixed_v5_pkey PRIMARY KEY (id);


--
-- Name: proveedor proveedor_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.proveedor
    ADD CONSTRAINT proveedor_pkey PRIMARY KEY (proveedor_id);


--
-- Name: proyectos_datos_basicos proyectos_datos_basicos_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.proyectos_datos_basicos
    ADD CONSTRAINT proyectos_datos_basicos_pkey PRIMARY KEY (id);


--
-- Name: tarjetas_credito_debito tarjetas_credito_debito_pkey; Type: CONSTRAINT; Schema: tenant_data; Owner: postgres
--

ALTER TABLE ONLY tenant_data.tarjetas_credito_debito
    ADD CONSTRAINT tarjetas_credito_debito_pkey PRIMARY KEY (id);


--
-- Name: idx_catalog_changes_table_column; Type: INDEX; Schema: bq_catalog; Owner: postgres
--

CREATE INDEX idx_catalog_changes_table_column ON bq_catalog.catalog_changes USING btree (table_name, column_name);


--
-- Name: idx_connections_expires; Type: INDEX; Schema: bq_catalog; Owner: postgres
--

CREATE INDEX idx_connections_expires ON bq_catalog.connections USING btree (expires_at);


--
-- Name: idx_import_jobs_connection; Type: INDEX; Schema: bq_catalog; Owner: postgres
--

CREATE INDEX idx_import_jobs_connection ON bq_catalog.import_jobs USING btree (connection_id);


--
-- Name: idx_import_jobs_status; Type: INDEX; Schema: bq_catalog; Owner: postgres
--

CREATE INDEX idx_import_jobs_status ON bq_catalog.import_jobs USING btree (status);


--
-- Name: idx_table_registry_status; Type: INDEX; Schema: bq_catalog; Owner: postgres
--

CREATE INDEX idx_table_registry_status ON bq_catalog.table_registry USING btree (status);


--
-- Name: idx_table_registry_target; Type: INDEX; Schema: bq_catalog; Owner: postgres
--

CREATE INDEX idx_table_registry_target ON bq_catalog.table_registry USING btree (target_table);


--
-- Name: idx_unique_field_snapshot; Type: INDEX; Schema: bq_catalog; Owner: postgres
--

CREATE UNIQUE INDEX idx_unique_field_snapshot ON bq_catalog.field_snapshots USING btree (schema_name, table_name, column_name, snapshot_version);


--
-- Name: uk_finding_name; Type: INDEX; Schema: bq_internal; Owner: postgres
--

CREATE UNIQUE INDEX uk_finding_name ON bq_internal.finding USING btree (name) WHERE (deleted = false);


--
-- Name: uk_glossary_name; Type: INDEX; Schema: bq_internal; Owner: postgres
--

CREATE UNIQUE INDEX uk_glossary_name ON bq_internal.glossary USING btree (name) WHERE (deleted = false);


--
-- Name: uk_information_asset_name; Type: INDEX; Schema: bq_internal; Owner: postgres
--

CREATE UNIQUE INDEX uk_information_asset_name ON bq_internal.information_asset USING btree (name) WHERE (deleted = false);


--
-- Name: uk_rule_name; Type: INDEX; Schema: bq_internal; Owner: postgres
--

CREATE UNIQUE INDEX uk_rule_name ON bq_internal.rule USING btree (name) WHERE (deleted = false);


--
-- Name: uk_rule_type_name; Type: INDEX; Schema: bq_internal; Owner: postgres
--

CREATE UNIQUE INDEX uk_rule_type_name ON bq_internal.rule_type USING btree (name) WHERE (deleted = false);


--
-- Name: uk_source_name; Type: INDEX; Schema: bq_internal; Owner: postgres
--

CREATE UNIQUE INDEX uk_source_name ON bq_internal.source USING btree (name) WHERE (deleted = false);


--
-- Name: uk_source_source_table; Type: INDEX; Schema: bq_internal; Owner: postgres
--

CREATE UNIQUE INDEX uk_source_source_table ON bq_internal.source USING btree (source_table) WHERE (deleted = false);


--
-- Name: uk_subsidiary_name; Type: INDEX; Schema: bq_internal; Owner: postgres
--

CREATE UNIQUE INDEX uk_subsidiary_name ON bq_internal.subsidiary USING btree (name) WHERE (deleted = false);


--
-- Name: uk_subsidiary_nit; Type: INDEX; Schema: bq_internal; Owner: postgres
--

CREATE UNIQUE INDEX uk_subsidiary_nit ON bq_internal.subsidiary USING btree (nit) WHERE (deleted = false);


--
-- Name: idx_autodiagnosis_details_column; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_autodiagnosis_details_column ON bq_results.autodiagnosis_details USING btree (column_name);


--
-- Name: idx_autodiagnosis_details_run_id; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_autodiagnosis_details_run_id ON bq_results.autodiagnosis_details USING btree (run_id);


--
-- Name: idx_autodiagnosis_details_severity; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_autodiagnosis_details_severity ON bq_results.autodiagnosis_details USING btree (severity);


--
-- Name: idx_autodiagnosis_run; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_autodiagnosis_run ON bq_results.autodiagnosis_results USING btree (run_id);


--
-- Name: idx_autodiagnosis_source; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_autodiagnosis_source ON bq_results.autodiagnosis_results USING btree (source_id);


--
-- Name: idx_diagnosis_column_name; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_diagnosis_column_name ON bq_results.diagnosis USING btree (column_name);


--
-- Name: idx_diagnosis_source; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_diagnosis_source ON bq_results.diagnosis USING btree (source);


--
-- Name: idx_metrics_dimension; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_metrics_dimension ON bq_results.r_metrics_detail USING btree (dimension_value);


--
-- Name: idx_metrics_run_id; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_metrics_run_id ON bq_results.r_metrics_detail USING btree (run_id);


--
-- Name: idx_metrics_type; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_metrics_type ON bq_results.r_metrics_detail USING btree (metric_type);


--
-- Name: idx_profiling_results_run; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_profiling_results_run ON bq_results.profiling_results USING btree (run_id);


--
-- Name: idx_r_control_source; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_r_control_source ON bq_results.r_control USING btree (source_table);


--
-- Name: idx_r_control_timestamp; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_r_control_timestamp ON bq_results.r_control USING btree ("timestamp");


--
-- Name: idx_remediation_column; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_remediation_column ON bq_results.remediation USING btree (column_name);


--
-- Name: idx_remediation_rule_id; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_remediation_rule_id ON bq_results.remediation USING btree (rule_id);


--
-- Name: idx_remediation_run_id; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_remediation_run_id ON bq_results.remediation USING btree (run_id);


--
-- Name: idx_remediation_source; Type: INDEX; Schema: bq_results; Owner: postgres
--

CREATE INDEX idx_remediation_source ON bq_results.remediation USING btree (source);


--
-- Name: ai_fun_rule fk_ai_fun_rule_rule; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.ai_fun_rule
    ADD CONSTRAINT fk_ai_fun_rule_rule FOREIGN KEY (id) REFERENCES bq_internal.rule(id) ON DELETE CASCADE;


--
-- Name: ai_fun_rule_source_field fk_ai_fun_rule_source_field_rule; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.ai_fun_rule_source_field
    ADD CONSTRAINT fk_ai_fun_rule_source_field_rule FOREIGN KEY (ai_fun_rule_id) REFERENCES bq_internal.ai_fun_rule(id) ON DELETE CASCADE;


--
-- Name: ai_fun_rule_source_field fk_ai_fun_rule_source_field_source_field; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.ai_fun_rule_source_field
    ADD CONSTRAINT fk_ai_fun_rule_source_field_source_field FOREIGN KEY (source_fields_id) REFERENCES bq_internal.source_field(id) ON DELETE CASCADE;


--
-- Name: cron_job fk_cron_job_information_asset; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.cron_job
    ADD CONSTRAINT fk_cron_job_information_asset FOREIGN KEY (information_asset_id) REFERENCES bq_internal.information_asset(id);


--
-- Name: cron_job fk_cron_job_subsidiary; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.cron_job
    ADD CONSTRAINT fk_cron_job_subsidiary FOREIGN KEY (subsidiary_id) REFERENCES bq_internal.subsidiary(id) ON DELETE CASCADE;


--
-- Name: external_rule fk_external_rule_source_field; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.external_rule
    ADD CONSTRAINT fk_external_rule_source_field FOREIGN KEY (sf_id) REFERENCES bq_internal.source_field(id) ON DELETE CASCADE;


--
-- Name: field_rule fk_field_rule_rule; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.field_rule
    ADD CONSTRAINT fk_field_rule_rule FOREIGN KEY (id) REFERENCES bq_internal.rule(id) ON DELETE CASCADE;


--
-- Name: field_rule_source_field fk_field_rule_source_field_rule; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.field_rule_source_field
    ADD CONSTRAINT fk_field_rule_source_field_rule FOREIGN KEY (rules_id) REFERENCES bq_internal.field_rule(id) ON DELETE CASCADE;


--
-- Name: field_rule_source_field fk_field_rule_source_field_source_field; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.field_rule_source_field
    ADD CONSTRAINT fk_field_rule_source_field_source_field FOREIGN KEY (source_fields_id) REFERENCES bq_internal.source_field(id) ON DELETE CASCADE;


--
-- Name: finding fk_finding_fix_plan; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.finding
    ADD CONSTRAINT fk_finding_fix_plan FOREIGN KEY (fix_plan_id) REFERENCES bq_internal.fix_plan(id);


--
-- Name: finding fk_finding_information_asset; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.finding
    ADD CONSTRAINT fk_finding_information_asset FOREIGN KEY (information_asset_id) REFERENCES bq_internal.information_asset(id);


--
-- Name: finding fk_finding_rule; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.finding
    ADD CONSTRAINT fk_finding_rule FOREIGN KEY (rule_id) REFERENCES bq_internal.rule(id);


--
-- Name: finding fk_finding_source_field; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.finding
    ADD CONSTRAINT fk_finding_source_field FOREIGN KEY (source_field_id) REFERENCES bq_internal.source_field(id);


--
-- Name: finding fk_finding_subsidiary; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.finding
    ADD CONSTRAINT fk_finding_subsidiary FOREIGN KEY (subsidiary_id) REFERENCES bq_internal.subsidiary(id) ON DELETE CASCADE;


--
-- Name: fix_plan fk_fix_plan_finding; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.fix_plan
    ADD CONSTRAINT fk_fix_plan_finding FOREIGN KEY (finding_id) REFERENCES bq_internal.finding(id);


--
-- Name: fix_plan fk_fix_plan_rule; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.fix_plan
    ADD CONSTRAINT fk_fix_plan_rule FOREIGN KEY (fix_rule_id) REFERENCES bq_internal.rule(id);


--
-- Name: fix_plan fk_fix_plan_subsidiary; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.fix_plan
    ADD CONSTRAINT fk_fix_plan_subsidiary FOREIGN KEY (subsidiary_id) REFERENCES bq_internal.subsidiary(id) ON DELETE CASCADE;


--
-- Name: glossary_source_field fk_glossary_source_field_glossary; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.glossary_source_field
    ADD CONSTRAINT fk_glossary_source_field_glossary FOREIGN KEY (glossary_id) REFERENCES bq_internal.glossary(id) ON DELETE CASCADE;


--
-- Name: glossary_source_field fk_glossary_source_field_source_field; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.glossary_source_field
    ADD CONSTRAINT fk_glossary_source_field_source_field FOREIGN KEY (source_fields_id) REFERENCES bq_internal.source_field(id) ON DELETE CASCADE;


--
-- Name: glossary fk_glossary_subsidiary; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.glossary
    ADD CONSTRAINT fk_glossary_subsidiary FOREIGN KEY (subsidiary_id) REFERENCES bq_internal.subsidiary(id) ON DELETE CASCADE;


--
-- Name: information_asset_source fk_information_asset_source_information_asset; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.information_asset_source
    ADD CONSTRAINT fk_information_asset_source_information_asset FOREIGN KEY (information_assets_id) REFERENCES bq_internal.information_asset(id) ON DELETE CASCADE;


--
-- Name: information_asset_source fk_information_asset_source_source; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.information_asset_source
    ADD CONSTRAINT fk_information_asset_source_source FOREIGN KEY (sources_id) REFERENCES bq_internal.source(id) ON DELETE CASCADE;


--
-- Name: information_asset fk_information_asset_subsidiary; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.information_asset
    ADD CONSTRAINT fk_information_asset_subsidiary FOREIGN KEY (subsidiary_id) REFERENCES bq_internal.subsidiary(id) ON DELETE CASCADE;


--
-- Name: python_fun_rule fk_python_fun_rule_rule; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.python_fun_rule
    ADD CONSTRAINT fk_python_fun_rule_rule FOREIGN KEY (id) REFERENCES bq_internal.rule(id) ON DELETE CASCADE;


--
-- Name: python_fun_rule_source_field fk_python_fun_rule_source_field_rule; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.python_fun_rule_source_field
    ADD CONSTRAINT fk_python_fun_rule_source_field_rule FOREIGN KEY (python_fun_rule_id) REFERENCES bq_internal.python_fun_rule(id) ON DELETE CASCADE;


--
-- Name: python_fun_rule_source_field fk_python_fun_rule_source_field_source_field; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.python_fun_rule_source_field
    ADD CONSTRAINT fk_python_fun_rule_source_field_source_field FOREIGN KEY (source_fields_id) REFERENCES bq_internal.source_field(id) ON DELETE CASCADE;


--
-- Name: rule fk_rule_rule_type; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.rule
    ADD CONSTRAINT fk_rule_rule_type FOREIGN KEY (rule_type_id) REFERENCES bq_internal.rule_type(id);


--
-- Name: source_field fk_source_field_field_type; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.source_field
    ADD CONSTRAINT fk_source_field_field_type FOREIGN KEY (type_id) REFERENCES bq_internal.field_type(id);


--
-- Name: source_field fk_source_field_source; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.source_field
    ADD CONSTRAINT fk_source_field_source FOREIGN KEY (source_id) REFERENCES bq_internal.source(id) ON DELETE CASCADE;


--
-- Name: source_rule fk_source_rule_rule; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.source_rule
    ADD CONSTRAINT fk_source_rule_rule FOREIGN KEY (id) REFERENCES bq_internal.rule(id) ON DELETE CASCADE;


--
-- Name: source_rule fk_source_rule_source; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.source_rule
    ADD CONSTRAINT fk_source_rule_source FOREIGN KEY (source_id) REFERENCES bq_internal.source(id) ON DELETE CASCADE;


--
-- Name: source fk_source_subsidiary; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.source
    ADD CONSTRAINT fk_source_subsidiary FOREIGN KEY (subsidiary_id) REFERENCES bq_internal.subsidiary(id) ON DELETE CASCADE;


--
-- Name: subsidiary_users fk_subsidiary_users_subsidiary; Type: FK CONSTRAINT; Schema: bq_internal; Owner: postgres
--

ALTER TABLE ONLY bq_internal.subsidiary_users
    ADD CONSTRAINT fk_subsidiary_users_subsidiary FOREIGN KEY (subsidiary_id) REFERENCES bq_internal.subsidiary(id) ON DELETE CASCADE;


--
-- Name: diagnosis diagnosis_run_id_fkey; Type: FK CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.diagnosis
    ADD CONSTRAINT diagnosis_run_id_fkey FOREIGN KEY (run_id) REFERENCES bq_results.d_control(run_id);


--
-- Name: autodiagnosis_results fk_autodiagnosis_run; Type: FK CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.autodiagnosis_results
    ADD CONSTRAINT fk_autodiagnosis_run FOREIGN KEY (run_id) REFERENCES bq_results.p_control(run_id) ON DELETE CASCADE;


--
-- Name: profiling_results fk_profiling_results_run; Type: FK CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.profiling_results
    ADD CONSTRAINT fk_profiling_results_run FOREIGN KEY (run_id) REFERENCES bq_results.p_control(run_id) ON DELETE CASCADE;


--
-- Name: non_compliant_samples non_compliant_samples_run_id_fkey; Type: FK CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.non_compliant_samples
    ADD CONSTRAINT non_compliant_samples_run_id_fkey FOREIGN KEY (run_id) REFERENCES bq_results.d_control(run_id);


--
-- Name: r_metrics_detail r_metrics_detail_run_id_fkey; Type: FK CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.r_metrics_detail
    ADD CONSTRAINT r_metrics_detail_run_id_fkey FOREIGN KEY (run_id) REFERENCES bq_results.r_control(run_id);


--
-- Name: remediation remediation_run_id_fkey; Type: FK CONSTRAINT; Schema: bq_results; Owner: postgres
--

ALTER TABLE ONLY bq_results.remediation
    ADD CONSTRAINT remediation_run_id_fkey FOREIGN KEY (run_id) REFERENCES bq_results.r_control(run_id);


--
-- Name: SCHEMA ".liquibase_blooquality_api"; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA ".liquibase_blooquality_api" TO "blooquality-api@blooprod.iam";


--
-- Name: SCHEMA ".liquibase_bq_api"; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA ".liquibase_bq_api" TO "blooquality-api@blooprod.iam";


--
-- Name: SCHEMA bq_audited_tables; Type: ACL; Schema: -; Owner: postgres
--

GRANT ALL ON SCHEMA bq_audited_tables TO "bloospark@blooprod.iam";


--
-- Name: SCHEMA bq_catalog; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA bq_catalog TO "bloospark@blooprod.iam";
GRANT ALL ON SCHEMA bq_catalog TO "blooquality-catalog@blooprod.iam";


--
-- Name: SCHEMA bq_dashboards; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA bq_dashboards TO "bloospark@blooprod.iam";


--
-- Name: SCHEMA bq_internal; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA bq_internal TO "blooquality-api@blooprod.iam";
GRANT USAGE ON SCHEMA bq_internal TO "bloospark@blooprod.iam.gserviceaccount.com";
GRANT ALL ON SCHEMA bq_internal TO "bloospark@blooprod.iam";


--
-- Name: SCHEMA bq_results; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA bq_results TO "blooquality-api@blooprod.iam";
GRANT ALL ON SCHEMA bq_results TO "bloospark@blooprod.iam";


--
-- Name: SCHEMA bq_versioned_tables; Type: ACL; Schema: -; Owner: postgres
--

GRANT ALL ON SCHEMA bq_versioned_tables TO "bloospark@blooprod.iam";


--
-- Name: SCHEMA public; Type: ACL; Schema: -; Owner: pg_database_owner
--

GRANT ALL ON SCHEMA public TO cloudsqlsuperuser;
GRANT USAGE ON SCHEMA public TO "blooquality-api@blooprod.iam";


--
-- Name: SCHEMA tenant_data; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA tenant_data TO "bloospark@blooprod.iam";
GRANT ALL ON SCHEMA tenant_data TO "blooquality-catalog@blooprod.iam";


--
-- Name: FUNCTION armor(bytea); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.armor(bytea) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION armor(bytea, text[], text[]); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.armor(bytea, text[], text[]) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION crypt(text, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.crypt(text, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION dearmor(text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.dearmor(text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION decrypt(bytea, bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.decrypt(bytea, bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION decrypt_iv(bytea, bytea, bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.decrypt_iv(bytea, bytea, bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION digest(bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.digest(bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION digest(text, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.digest(text, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION embedding(model_id text, content text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.embedding(model_id text, content text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION encrypt(bytea, bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.encrypt(bytea, bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION encrypt_iv(bytea, bytea, bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.encrypt_iv(bytea, bytea, bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION gen_random_bytes(integer); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.gen_random_bytes(integer) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION gen_random_uuid(); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.gen_random_uuid() TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION gen_salt(text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.gen_salt(text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION gen_salt(text, integer); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.gen_salt(text, integer) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION hmac(bytea, bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.hmac(bytea, bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION hmac(text, text, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.hmac(text, text, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION ml_predict_row(model_endpoint text, args json, deployed_model_id text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.ml_predict_row(model_endpoint text, args json, deployed_model_id text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_armor_headers(text, OUT key text, OUT value text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_armor_headers(text, OUT key text, OUT value text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_key_id(bytea); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_key_id(bytea) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_pub_decrypt(bytea, bytea); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_pub_decrypt(bytea, bytea) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_pub_decrypt(bytea, bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_pub_decrypt(bytea, bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_pub_decrypt(bytea, bytea, text, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_pub_decrypt(bytea, bytea, text, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_pub_decrypt_bytea(bytea, bytea); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_pub_decrypt_bytea(bytea, bytea) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_pub_decrypt_bytea(bytea, bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_pub_decrypt_bytea(bytea, bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_pub_decrypt_bytea(bytea, bytea, text, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_pub_decrypt_bytea(bytea, bytea, text, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_pub_encrypt(text, bytea); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_pub_encrypt(text, bytea) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_pub_encrypt(text, bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_pub_encrypt(text, bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_pub_encrypt_bytea(bytea, bytea); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_pub_encrypt_bytea(bytea, bytea) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_pub_encrypt_bytea(bytea, bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_pub_encrypt_bytea(bytea, bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_sym_decrypt(bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_sym_decrypt(bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_sym_decrypt(bytea, text, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_sym_decrypt(bytea, text, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_sym_decrypt_bytea(bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_sym_decrypt_bytea(bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_sym_decrypt_bytea(bytea, text, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_sym_decrypt_bytea(bytea, text, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_sym_encrypt(text, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_sym_encrypt(text, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_sym_encrypt(text, text, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_sym_encrypt(text, text, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_sym_encrypt_bytea(bytea, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_sym_encrypt_bytea(bytea, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION pgp_sym_encrypt_bytea(bytea, text, text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.pgp_sym_encrypt_bytea(bytea, text, text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION uuid_generate_v1(); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.uuid_generate_v1() TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION uuid_generate_v1mc(); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.uuid_generate_v1mc() TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION uuid_generate_v3(namespace uuid, name text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.uuid_generate_v3(namespace uuid, name text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION uuid_generate_v4(); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.uuid_generate_v4() TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION uuid_generate_v5(namespace uuid, name text); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.uuid_generate_v5(namespace uuid, name text) TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION uuid_nil(); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.uuid_nil() TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION uuid_ns_dns(); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.uuid_ns_dns() TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION uuid_ns_oid(); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.uuid_ns_oid() TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION uuid_ns_url(); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.uuid_ns_url() TO "blooquality-api@blooprod.iam";


--
-- Name: FUNCTION uuid_ns_x500(); Type: ACL; Schema: public; Owner: postgres
--

GRANT ALL ON FUNCTION public.uuid_ns_x500() TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE databasechangelog; Type: ACL; Schema: .liquibase_bq_api; Owner: postgres
--

GRANT ALL ON TABLE ".liquibase_bq_api".databasechangelog TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE databasechangeloglock; Type: ACL; Schema: .liquibase_bq_api; Owner: postgres
--

GRANT ALL ON TABLE ".liquibase_bq_api".databasechangeloglock TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE caq_datos_proveedores_fixed_v5_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_audited_tables.caq_datos_proveedores_fixed_v5_audited TO "demo";


--
-- Name: TABLE caq_datos_proveedores_fixed_v6_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE bq_audited_tables.caq_datos_proveedores_fixed_v6_audited TO "bloospark@blooprod.iam";


--
-- Name: TABLE carboquimica_datos_clientes_fixed_v2_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_audited_tables.carboquimica_datos_clientes_fixed_v2_audited TO "demo";


--
-- Name: TABLE carboquimica_datos_clientes_fixed_v5_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_audited_tables.carboquimica_datos_clientes_fixed_v5_audited TO "demo";


--
-- Name: TABLE inventario_total_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_audited_tables.inventario_total_audited TO "demo";


--
-- Name: TABLE lam_datos_clientes_fixed_v7_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_audited_tables.lam_datos_clientes_fixed_v7_audited TO "demo";


--
-- Name: TABLE lam_datos_proveedores_fixed_v6_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_audited_tables.lam_datos_proveedores_fixed_v6_audited TO "demo";


--
-- Name: TABLE lam_datos_proveedores_fixed_v9_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE bq_audited_tables.lam_datos_proveedores_fixed_v9_audited TO "bloospark@blooprod.iam";


--
-- Name: TABLE nvt_datos_clientes_fixed_v2_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_audited_tables.nvt_datos_clientes_fixed_v2_audited TO "demo";


--
-- Name: TABLE nvt_datos_proveedores_fixed_v5_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_audited_tables.nvt_datos_proveedores_fixed_v5_audited TO "demo";


--
-- Name: TABLE nvt_datos_proveedores_fixed_v6_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE bq_audited_tables.nvt_datos_proveedores_fixed_v6_audited TO "bloospark@blooprod.iam";


--
-- Name: TABLE pri_datos_clientes_fixed_v2_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_audited_tables.pri_datos_clientes_fixed_v2_audited TO "demo";


--
-- Name: TABLE pri_datos_proveedores_fixed_v5_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_audited_tables.pri_datos_proveedores_fixed_v5_audited TO "demo";


--
-- Name: TABLE pri_datos_proveedores_fixed_v6_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE bq_audited_tables.pri_datos_proveedores_fixed_v6_audited TO "bloospark@blooprod.iam";


--
-- Name: TABLE xxx_datos_proveesores_fixed_audited; Type: ACL; Schema: bq_audited_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_audited_tables.xxx_datos_proveesores_fixed_audited TO "demo";


--
-- Name: TABLE catalog_changes; Type: ACL; Schema: bq_catalog; Owner: postgres
--

GRANT INSERT,DELETE,UPDATE ON TABLE bq_catalog.catalog_changes TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE bq_catalog.catalog_changes TO "blooquality-catalog@blooprod.iam";


--
-- Name: SEQUENCE catalog_changes_id_seq; Type: ACL; Schema: bq_catalog; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_catalog.catalog_changes_id_seq TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE connections; Type: ACL; Schema: bq_catalog; Owner: postgres
--

GRANT INSERT,DELETE,UPDATE ON TABLE bq_catalog.connections TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE bq_catalog.connections TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE field_snapshots; Type: ACL; Schema: bq_catalog; Owner: postgres
--

GRANT INSERT,DELETE,UPDATE ON TABLE bq_catalog.field_snapshots TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE bq_catalog.field_snapshots TO "blooquality-catalog@blooprod.iam";


--
-- Name: SEQUENCE field_snapshots_id_seq; Type: ACL; Schema: bq_catalog; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_catalog.field_snapshots_id_seq TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE import_jobs; Type: ACL; Schema: bq_catalog; Owner: postgres
--

GRANT INSERT,DELETE,UPDATE ON TABLE bq_catalog.import_jobs TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE bq_catalog.import_jobs TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE table_registry; Type: ACL; Schema: bq_catalog; Owner: postgres
--

GRANT INSERT,DELETE,UPDATE ON TABLE bq_catalog.table_registry TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE bq_catalog.table_registry TO "blooquality-catalog@blooprod.iam";


--
-- Name: SEQUENCE table_registry_id_seq; Type: ACL; Schema: bq_catalog; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_catalog.table_registry_id_seq TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE ai_fun_rule; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.ai_fun_rule TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.ai_fun_rule TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE ai_fun_rule_context_columns; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.ai_fun_rule_context_columns TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.ai_fun_rule_context_columns TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE ai_fun_rule_source_field; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.ai_fun_rule_source_field TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.ai_fun_rule_source_field TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE cron_job; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.cron_job TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.cron_job TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: SEQUENCE cron_job_id_seq; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_internal.cron_job_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE external_rule; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.external_rule TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.external_rule TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE field_rule; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.field_rule TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.field_rule TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE field_rule_source_field; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.field_rule_source_field TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.field_rule_source_field TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE field_type; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.field_type TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.field_type TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: SEQUENCE field_type_id_seq; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_internal.field_type_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE finding; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.finding TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.finding TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: SEQUENCE finding_id_seq; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_internal.finding_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE fix_plan; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.fix_plan TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.fix_plan TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: SEQUENCE fix_plan_id_seq; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_internal.fix_plan_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE glossary; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.glossary TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.glossary TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: SEQUENCE glossary_id_seq; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_internal.glossary_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE glossary_source_field; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.glossary_source_field TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.glossary_source_field TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE information_asset; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.information_asset TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.information_asset TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: SEQUENCE information_asset_id_seq; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_internal.information_asset_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE information_asset_source; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.information_asset_source TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.information_asset_source TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE python_fun_rule; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.python_fun_rule TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.python_fun_rule TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE python_fun_rule_source_field; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.python_fun_rule_source_field TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.python_fun_rule_source_field TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE rule; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.rule TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.rule TO "bloospark@blooprod.iam.gserviceaccount.com";
GRANT ALL ON TABLE bq_internal.rule TO "bloospark@blooprod.iam";


--
-- Name: SEQUENCE rule_id_seq; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_internal.rule_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE rule_type; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.rule_type TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.rule_type TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: SEQUENCE rule_type_id_seq; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_internal.rule_type_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE source; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.source TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.source TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE source_field; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.source_field TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.source_field TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: SEQUENCE source_field_id_seq; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_internal.source_field_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: SEQUENCE source_id_seq; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_internal.source_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE source_rule; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.source_rule TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.source_rule TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE subsidiary; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.subsidiary TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.subsidiary TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: SEQUENCE subsidiary_id_seq; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_internal.subsidiary_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE subsidiary_users; Type: ACL; Schema: bq_internal; Owner: postgres
--

GRANT ALL ON TABLE bq_internal.subsidiary_users TO "blooquality-api@blooprod.iam";
GRANT SELECT ON TABLE bq_internal.subsidiary_users TO "bloospark@blooprod.iam.gserviceaccount.com";


--
-- Name: TABLE analysis_metrics; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON TABLE bq_results.analysis_metrics TO "blooquality-api@blooprod.iam";
GRANT ALL ON TABLE bq_results.analysis_metrics TO "bloospark@blooprod.iam";


--
-- Name: TABLE autodiagnosis_details; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT INSERT,DELETE,UPDATE ON TABLE bq_results.autodiagnosis_details TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE bq_results.autodiagnosis_details TO "blooquality-api@blooprod.iam";


--
-- Name: SEQUENCE autodiagnosis_details_id_seq; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_results.autodiagnosis_details_id_seq TO "bloospark@blooprod.iam";
GRANT ALL ON SEQUENCE bq_results.autodiagnosis_details_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE autodiagnosis_results; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT INSERT,DELETE,UPDATE ON TABLE bq_results.autodiagnosis_results TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE bq_results.autodiagnosis_results TO "blooquality-api@blooprod.iam";


--
-- Name: SEQUENCE autodiagnosis_results_id_seq; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_results.autodiagnosis_results_id_seq TO "bloospark@blooprod.iam";
GRANT ALL ON SEQUENCE bq_results.autodiagnosis_results_id_seq TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE column_profiles; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON TABLE bq_results.column_profiles TO "blooquality-api@blooprod.iam";
GRANT ALL ON TABLE bq_results.column_profiles TO "bloospark@blooprod.iam";


--
-- Name: TABLE d_control; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON TABLE bq_results.d_control TO "blooquality-api@blooprod.iam";
GRANT ALL ON TABLE bq_results.d_control TO "bloospark@blooprod.iam";


--
-- Name: TABLE diagnosis; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON TABLE bq_results.diagnosis TO "blooquality-api@blooprod.iam";
GRANT ALL ON TABLE bq_results.diagnosis TO "bloospark@blooprod.iam";


--
-- Name: SEQUENCE diagnosis_id_seq; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_results.diagnosis_id_seq TO "blooquality-api@blooprod.iam";
GRANT ALL ON SEQUENCE bq_results.diagnosis_id_seq TO "bloospark@blooprod.iam";


--
-- Name: TABLE failed_records_audit; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON TABLE bq_results.failed_records_audit TO "blooquality-api@blooprod.iam";
GRANT ALL ON TABLE bq_results.failed_records_audit TO "bloospark@blooprod.iam";


--
-- Name: TABLE non_compliant_samples; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON TABLE bq_results.non_compliant_samples TO "blooquality-api@blooprod.iam";
GRANT ALL ON TABLE bq_results.non_compliant_samples TO "bloospark@blooprod.iam";


--
-- Name: SEQUENCE non_compliant_samples_id_seq; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_results.non_compliant_samples_id_seq TO "blooquality-api@blooprod.iam";
GRANT ALL ON SEQUENCE bq_results.non_compliant_samples_id_seq TO "bloospark@blooprod.iam";


--
-- Name: TABLE p_control; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE bq_results.p_control TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE bq_results.p_control TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE profiling_results; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE bq_results.profiling_results TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE bq_results.profiling_results TO "blooquality-api@blooprod.iam";


--
-- Name: TABLE r_control; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON TABLE bq_results.r_control TO "blooquality-api@blooprod.iam";
GRANT ALL ON TABLE bq_results.r_control TO "bloospark@blooprod.iam";


--
-- Name: TABLE r_metrics_detail; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON TABLE bq_results.r_metrics_detail TO "blooquality-api@blooprod.iam";
GRANT ALL ON TABLE bq_results.r_metrics_detail TO "bloospark@blooprod.iam";


--
-- Name: SEQUENCE r_metrics_detail_id_seq; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_results.r_metrics_detail_id_seq TO "blooquality-api@blooprod.iam";
GRANT ALL ON SEQUENCE bq_results.r_metrics_detail_id_seq TO "bloospark@blooprod.iam";


--
-- Name: TABLE remediation; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON TABLE bq_results.remediation TO "blooquality-api@blooprod.iam";
GRANT ALL ON TABLE bq_results.remediation TO "bloospark@blooprod.iam";


--
-- Name: SEQUENCE remediation_id_seq; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON SEQUENCE bq_results.remediation_id_seq TO "blooquality-api@blooprod.iam";
GRANT ALL ON SEQUENCE bq_results.remediation_id_seq TO "bloospark@blooprod.iam";


--
-- Name: TABLE table_summaries; Type: ACL; Schema: bq_results; Owner: postgres
--

GRANT ALL ON TABLE bq_results.table_summaries TO "blooquality-api@blooprod.iam";
GRANT ALL ON TABLE bq_results.table_summaries TO "bloospark@blooprod.iam";


--
-- Name: TABLE caq_datos_proveedores_fixed_v6; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.caq_datos_proveedores_fixed_v6 TO "demo";


--
-- Name: TABLE carboquimica_datos_clientes_fixed_v5; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v5 TO "demo";


--
-- Name: TABLE carboquimica_datos_clientes_fixed_v6; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v6 TO "demo";


--
-- Name: TABLE carboquimica_datos_clientes_fixed_v7; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.carboquimica_datos_clientes_fixed_v7 TO "demo";


--
-- Name: TABLE lam_datos_clientes_fixed_v10; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.lam_datos_clientes_fixed_v10 TO "demo";


--
-- Name: TABLE lam_datos_clientes_fixed_v11; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.lam_datos_clientes_fixed_v11 TO "demo";


--
-- Name: TABLE lam_datos_clientes_fixed_v8; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.lam_datos_clientes_fixed_v8 TO "demo";


--
-- Name: TABLE lam_datos_clientes_fixed_v9; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.lam_datos_clientes_fixed_v9 TO "demo";


--
-- Name: TABLE lam_datos_proveedores_fixed_v7; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.lam_datos_proveedores_fixed_v7 TO "demo";


--
-- Name: TABLE lam_datos_proveedores_fixed_v8; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.lam_datos_proveedores_fixed_v8 TO "demo";


--
-- Name: TABLE lam_datos_proveedores_fixed_v9; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.lam_datos_proveedores_fixed_v9 TO "demo";


--
-- Name: TABLE nvt_datos_clientes_fixed_v3; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.nvt_datos_clientes_fixed_v3 TO "demo";


--
-- Name: TABLE nvt_datos_clientes_fixed_v4; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.nvt_datos_clientes_fixed_v4 TO "demo";


--
-- Name: TABLE nvt_datos_proveedores_fixed_v6; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.nvt_datos_proveedores_fixed_v6 TO "demo";


--
-- Name: TABLE pri_datos_clientes_fixed_v3; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.pri_datos_clientes_fixed_v3 TO "demo";


--
-- Name: TABLE pri_datos_proveedores_fixed_v6; Type: ACL; Schema: bq_versioned_tables; Owner: postgres
--

GRANT ALL ON TABLE bq_versioned_tables.pri_datos_proveedores_fixed_v6 TO "demo";


--
-- Name: TABLE another; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.another TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.another TO "blooquality-catalog@blooprod.iam";


--
-- Name: SEQUENCE another_id_seq; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON SEQUENCE tenant_data.another_id_seq TO "bloospark@blooprod.iam";
GRANT ALL ON SEQUENCE tenant_data.another_id_seq TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE banca_operaciones_laft_auditoria; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.banca_operaciones_laft_auditoria TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.banca_operaciones_laft_auditoria TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE bancos_cooperativas; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.bancos_cooperativas TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.bancos_cooperativas TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE caq_datos_proveedores_fixed_v5; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.caq_datos_proveedores_fixed_v5 TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.caq_datos_proveedores_fixed_v5 TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE carboquimica_datos_clientes_fixed_v2; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.carboquimica_datos_clientes_fixed_v2 TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.carboquimica_datos_clientes_fixed_v2 TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE carboquimica_datos_clientes_fixed_v5; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.carboquimica_datos_clientes_fixed_v5 TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.carboquimica_datos_clientes_fixed_v5 TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE clientes_cuentas; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.clientes_cuentas TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.clientes_cuentas TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE contrato; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.contrato TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.contrato TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE datos_financieros_y_seguros_salud_50m; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.datos_financieros_y_seguros_salud_50m TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.datos_financieros_y_seguros_salud_50m TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE estadistica_seguros; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.estadistica_seguros TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.estadistica_seguros TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE inventario_total; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.inventario_total TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.inventario_total TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE lam_datos_clientes_fixed_v7; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.lam_datos_clientes_fixed_v7 TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.lam_datos_clientes_fixed_v7 TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE lam_datos_proveedores_fixed_v6; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.lam_datos_proveedores_fixed_v6 TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.lam_datos_proveedores_fixed_v6 TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE nvt_datos_clientes_fixed_v2; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.nvt_datos_clientes_fixed_v2 TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.nvt_datos_clientes_fixed_v2 TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE nvt_datos_proveedores_fixed_v5; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.nvt_datos_proveedores_fixed_v5 TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.nvt_datos_proveedores_fixed_v5 TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE ovcf_gastos; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.ovcf_gastos TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.ovcf_gastos TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE pri_datos_clientes_fixed_v2; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.pri_datos_clientes_fixed_v2 TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.pri_datos_clientes_fixed_v2 TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE pri_datos_proveedores_fixed_v5; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.pri_datos_proveedores_fixed_v5 TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.pri_datos_proveedores_fixed_v5 TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE proveedor; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.proveedor TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.proveedor TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE proyectos_datos_basicos; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.proyectos_datos_basicos TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.proyectos_datos_basicos TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE recaudo_fiscal; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.recaudo_fiscal TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.recaudo_fiscal TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE tarjetas_credito_debito; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.tarjetas_credito_debito TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.tarjetas_credito_debito TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE test; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.test TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.test TO "blooquality-catalog@blooprod.iam";


--
-- Name: SEQUENCE test_id_seq; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON SEQUENCE tenant_data.test_id_seq TO "bloospark@blooprod.iam";
GRANT ALL ON SEQUENCE tenant_data.test_id_seq TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE test_products_from_local; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.test_products_from_local TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.test_products_from_local TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE transacciones_seguro_medico; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.transacciones_seguro_medico TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.transacciones_seguro_medico TO "blooquality-catalog@blooprod.iam";


--
-- Name: TABLE xxx_datos_proveesores_fixed; Type: ACL; Schema: tenant_data; Owner: postgres
--

GRANT ALL ON TABLE tenant_data.xxx_datos_proveesores_fixed TO "bloospark@blooprod.iam";
GRANT ALL ON TABLE tenant_data.xxx_datos_proveesores_fixed TO "blooquality-catalog@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR SEQUENCES; Type: DEFAULT ACL; Schema: .liquibase_blooquality_api; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA ".liquibase_blooquality_api" GRANT ALL ON SEQUENCES TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR FUNCTIONS; Type: DEFAULT ACL; Schema: .liquibase_blooquality_api; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA ".liquibase_blooquality_api" GRANT ALL ON FUNCTIONS TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: .liquibase_blooquality_api; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA ".liquibase_blooquality_api" GRANT ALL ON TABLES TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR SEQUENCES; Type: DEFAULT ACL; Schema: .liquibase_bq_api; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA ".liquibase_bq_api" GRANT ALL ON SEQUENCES TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR FUNCTIONS; Type: DEFAULT ACL; Schema: .liquibase_bq_api; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA ".liquibase_bq_api" GRANT ALL ON FUNCTIONS TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: .liquibase_bq_api; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA ".liquibase_bq_api" GRANT ALL ON TABLES TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: bq_audited_tables; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_audited_tables GRANT SELECT,INSERT,DELETE,UPDATE ON TABLES TO "bloospark@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR SEQUENCES; Type: DEFAULT ACL; Schema: bq_catalog; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_catalog GRANT ALL ON SEQUENCES TO "blooquality-catalog@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR SEQUENCES; Type: DEFAULT ACL; Schema: bq_catalog; Owner: postgres
--

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA bq_catalog GRANT ALL ON SEQUENCES TO "blooquality-catalog@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: bq_catalog; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_catalog GRANT INSERT,DELETE,UPDATE ON TABLES TO "bloospark@blooprod.iam";
ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_catalog GRANT ALL ON TABLES TO "blooquality-catalog@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: bq_catalog; Owner: postgres
--

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA bq_catalog GRANT ALL ON TABLES TO "blooquality-catalog@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: bq_dashboards; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_dashboards GRANT INSERT,DELETE,UPDATE ON TABLES TO "bloospark@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR SEQUENCES; Type: DEFAULT ACL; Schema: bq_internal; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_internal GRANT ALL ON SEQUENCES TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR FUNCTIONS; Type: DEFAULT ACL; Schema: bq_internal; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_internal GRANT ALL ON FUNCTIONS TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: bq_internal; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_internal GRANT ALL ON TABLES TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR SEQUENCES; Type: DEFAULT ACL; Schema: bq_results; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_results GRANT ALL ON SEQUENCES TO "bloospark@blooprod.iam";
ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_results GRANT ALL ON SEQUENCES TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: bq_results; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_results GRANT INSERT,DELETE,UPDATE ON TABLES TO "bloospark@blooprod.iam";
ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_results GRANT ALL ON TABLES TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: bq_versioned_tables; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA bq_versioned_tables GRANT SELECT,INSERT,DELETE,UPDATE ON TABLES TO "bloospark@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR SEQUENCES; Type: DEFAULT ACL; Schema: public; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA public GRANT ALL ON SEQUENCES TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR FUNCTIONS; Type: DEFAULT ACL; Schema: public; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA public GRANT ALL ON FUNCTIONS TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: public; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA public GRANT ALL ON TABLES TO "blooquality-api@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR SEQUENCES; Type: DEFAULT ACL; Schema: tenant_data; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA tenant_data GRANT ALL ON SEQUENCES TO "bloospark@blooprod.iam";
ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA tenant_data GRANT ALL ON SEQUENCES TO "blooquality-catalog@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR SEQUENCES; Type: DEFAULT ACL; Schema: tenant_data; Owner: postgres
--

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA tenant_data GRANT ALL ON SEQUENCES TO "blooquality-catalog@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR FUNCTIONS; Type: DEFAULT ACL; Schema: tenant_data; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA tenant_data GRANT ALL ON FUNCTIONS TO "bloospark@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: tenant_data; Owner: demo
--

ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA tenant_data GRANT ALL ON TABLES TO "bloospark@blooprod.iam";
ALTER DEFAULT PRIVILEGES FOR ROLE "demo" IN SCHEMA tenant_data GRANT ALL ON TABLES TO "blooquality-catalog@blooprod.iam";


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: tenant_data; Owner: postgres
--

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA tenant_data GRANT ALL ON TABLES TO "blooquality-catalog@blooprod.iam";


--
-- PostgreSQL database dump complete
--

\unrestrict 1aEZwngSDDnfXvA9kBn2VjgqWUnZpajs26HN54hQnAPlRVfjG4PS01DaDx3v1Zn

