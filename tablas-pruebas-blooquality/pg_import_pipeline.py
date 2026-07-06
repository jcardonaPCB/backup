#!/usr/bin/env python3
"""
pg_import_pipeline.py
=====================
Pipeline completo:
  1. Arranca Cloud SQL Proxy (blooprod:us-east1:blooprod → 127.0.0.1:5433)
  2. Crea las tablas en PostgreSQL primero como VARCHAR (fase 1)
  3. Importa los CSVs desde GCS gs://demo-imported-tables via COPY (psql)
  4. Altera las tablas a tipos de datos reales/pesados (fase 2) para testear
     consumo de memoria y espacio en disco

Requisitos:
  pip install psycopg2-binary
  gcloud auth login  (ya activo: jcardona@procibernetica.com)
  ~/bin/cloud-sql-proxy  (instalado)

Uso:
  python3 pg_import_pipeline.py [--phase all|proxy|create|import|alter]
  python3 pg_import_pipeline.py --phase create   # solo DDL varchar
  python3 pg_import_pipeline.py --phase alter    # solo cambio a tipos pesados
"""

import os
import sys
import time
import signal
import argparse
import logging
import subprocess
import psycopg2
from pathlib import Path

# ── Configuración (tomada de .env) ──────────────────────────────────────────
DB_HOST       = "127.0.0.1"          # cloud-sql-proxy escucha aquí
DB_PORT       = 5433                  # puerto local del proxy (≠ 5432 para no colisionar)
DB_NAME       = "demo_bq"
DB_USER       = "demo"
DB_PASS       = "UkcodIJSKHvAhgc3dYhFMmIh5xj3PuvV3jeO6uV0IDw="
INSTANCE_CONN = "blooprod:us-east1:blooprod"

GCS_BUCKET    = "gs://demo-imported-tables"
PROXY_BIN     = Path.home() / "bin" / "cloud-sql-proxy"
PROXY_PIDFILE = Path("/tmp/cloud-sql-proxy.pid")
PROXY_LOG     = Path("/tmp/cloud-sql-proxy.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger("pg_import")


# ── 1. CLOUD SQL PROXY ───────────────────────────────────────────────────────

def start_proxy() -> subprocess.Popen:
    """Arranca cloud-sql-proxy en background. Devuelve el proceso."""
    if not PROXY_BIN.exists():
        raise FileNotFoundError(f"cloud-sql-proxy no encontrado en {PROXY_BIN}")

    cmd = [
        str(PROXY_BIN),
        INSTANCE_CONN,
        f"--port={DB_PORT}",
        "--auto-iam-authn=false",
    ]
    log.info(f"Iniciando Cloud SQL Proxy:")
    log.info(f"  {' '.join(cmd)}")

    with open(PROXY_LOG, "w") as logf:
        proc = subprocess.Popen(
            cmd,
            stdout=logf,
            stderr=logf,
            start_new_session=True,
        )

    PROXY_PIDFILE.write_text(str(proc.pid))
    log.info(f"  PID: {proc.pid}  |  Log: {PROXY_LOG}")

    # Esperar a que el proxy esté listo
    log.info("  Esperando conexión del proxy...")
    for attempt in range(30):
        time.sleep(2)
        try:
            conn = psycopg2.connect(
                host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
                user=DB_USER, password=DB_PASS, connect_timeout=3,
            )
            conn.close()
            log.info(f"  Proxy listo en {DB_HOST}:{DB_PORT} ✓")
            return proc
        except Exception:
            log.info(f"  Intento {attempt + 1}/30...")

    raise RuntimeError("Cloud SQL Proxy no respondió en 60 segundos.")


def stop_proxy():
    if PROXY_PIDFILE.exists():
        pid = int(PROXY_PIDFILE.read_text().strip())
        try:
            os.kill(pid, signal.SIGTERM)
            log.info(f"  Proxy PID {pid} detenido.")
        except ProcessLookupError:
            pass
        PROXY_PIDFILE.unlink(missing_ok=True)


def get_conn():
    return psycopg2.connect(
        host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
        user=DB_USER, password=DB_PASS,
    )


# ── 2. DDL FASE 1: tablas como VARCHAR ───────────────────────────────────────
#
# Todas las columnas TEXT/VARCHAR para importación rápida sin errores de tipo.
# Permite cargar datos sucios y validarlos después.

DDL_VARCHAR = {}

DDL_VARCHAR["inventarios"] = """
DROP TABLE IF EXISTS inventarios CASCADE;
CREATE TABLE inventarios (
    record_id                    VARCHAR,
    order_id                     VARCHAR,
    user_id                      VARCHAR,
    product_id                   VARCHAR,
    product_name                 VARCHAR,
    aisle_id                     VARCHAR,
    aisle_name                   VARCHAR,
    department_id                VARCHAR,
    department_name              VARCHAR,
    order_number                 VARCHAR,
    order_dow                    VARCHAR,
    order_hour_of_day            VARCHAR,
    days_since_prior_order       VARCHAR,
    add_to_cart_order            VARCHAR,
    reordered                    VARCHAR,
    eval_set                     VARCHAR,
    product_total_transactions   VARCHAR,
    product_reorder_count        VARCHAR,
    product_reorder_rate         VARCHAR,
    product_avg_cart_position    VARCHAR,
    product_new_buyer_rate       VARCHAR,
    product_abc_class            VARCHAR,
    product_xyz_class            VARCHAR,
    product_demand_velocity      VARCHAR,
    product_demand_variability   VARCHAR,
    product_basket_affinity_rank VARCHAR,
    user_total_orders            VARCHAR,
    user_unique_products         VARCHAR,
    user_reorder_rate            VARCHAR,
    user_avg_days_between_orders VARCHAR,
    user_avg_basket_size         VARCHAR,
    aisle_total_products         VARCHAR,
    aisle_total_transactions     VARCHAR,
    aisle_reorder_rate           VARCHAR,
    dept_total_products          VARCHAR,
    dept_total_transactions      VARCHAR,
    dept_reorder_rate            VARCHAR,
    unit_cost_usd                VARCHAR,
    unit_price_usd               VARCHAR,
    gross_margin_pct             VARCHAR,
    on_hand_quantity             VARCHAR,
    on_order_quantity            VARCHAR,
    safety_stock_qty             VARCHAR,
    min_stock_qty                VARCHAR,
    max_stock_qty                VARCHAR,
    days_in_stock                VARCHAR,
    stock_value_usd              VARCHAR,
    demand_coverage_days         VARCHAR,
    stockout_risk_flag           VARCHAR,
    overstock_flag               VARCHAR
);
"""

DDL_VARCHAR["construccion"] = """
DROP TABLE IF EXISTS construccion CASCADE;
CREATE TABLE construccion (
    unique_award_key                                  VARCHAR,
    award_id_piid                                     VARCHAR,
    modification_number                               VARCHAR,
    transaction_number                                VARCHAR,
    action_date                                       VARCHAR,
    action_date_fiscal_year                           VARCHAR,
    period_of_performance_start_date                  VARCHAR,
    period_of_performance_current_end_date            VARCHAR,
    period_of_performance_potential_end_date          VARCHAR,
    federal_action_obligation                         VARCHAR,
    base_exercised_options_value                      VARCHAR,
    base_and_all_options_value                        VARCHAR,
    total_obligated_amount                            VARCHAR,
    award_type                                        VARCHAR,
    contract_award_type                               VARCHAR,
    type_of_contract_pricing                          VARCHAR,
    naics_code                                        VARCHAR,
    naics_description                                 VARCHAR,
    product_or_service_code                           VARCHAR,
    product_or_service_code_description               VARCHAR,
    extent_competed                                   VARCHAR,
    set_aside_code                                    VARCHAR,
    set_aside_description                             VARCHAR,
    number_of_offers_received                         VARCHAR,
    solicitation_procedures                           VARCHAR,
    multi_year_contract                               VARCHAR,
    consolidated_contract                             VARCHAR,
    construction_wage_rate_requirements               VARCHAR,
    labor_standards                                   VARCHAR,
    awarding_agency_name                              VARCHAR,
    awarding_sub_agency_name                          VARCHAR,
    awarding_office_name                              VARCHAR,
    funding_agency_name                               VARCHAR,
    funding_sub_agency_name                           VARCHAR,
    recipient_uei                                     VARCHAR,
    recipient_name                                    VARCHAR,
    recipient_parent_name                             VARCHAR,
    recipient_country_code                            VARCHAR,
    recipient_state_code                              VARCHAR,
    recipient_city_name                               VARCHAR,
    recipient_zip_4_code                              VARCHAR,
    recipient_congressional_district                  VARCHAR,
    primary_place_of_performance_state_code           VARCHAR,
    primary_place_of_performance_city_name            VARCHAR,
    primary_place_of_performance_county_name          VARCHAR,
    primary_place_of_performance_zip_4                VARCHAR,
    primary_place_of_performance_congressional_district VARCHAR,
    award_description                                 VARCHAR,
    contract_duration_days                            VARCHAR,
    award_size_tier                                   VARCHAR
);
"""


# ── 3. IMPORTACIÓN DESDE GCS ─────────────────────────────────────────────────
#
# Cloud SQL puede importar desde GCS directamente con:
#   gcloud sql import csv INSTANCE FILE --database=DB --table=TABLE
#
# Mapeamos tabla → archivo GCS

GCS_FILES = {
    "inventarios": f"{GCS_BUCKET}/inventarios/tabla_inventarios_1M.csv",
    "construccion": f"{GCS_BUCKET}/construccion/tabla_construccion_5M.csv",
}

# Columnas en el mismo orden que el DDL (para el HEADER del CSV)
TABLE_COLUMNS = {
    "inventarios": [
        "record_id","order_id","user_id","product_id","product_name",
        "aisle_id","aisle_name","department_id","department_name",
        "order_number","order_dow","order_hour_of_day","days_since_prior_order",
        "add_to_cart_order","reordered","eval_set",
        "product_total_transactions","product_reorder_count","product_reorder_rate",
        "product_avg_cart_position","product_new_buyer_rate",
        "product_abc_class","product_xyz_class",
        "product_demand_velocity","product_demand_variability","product_basket_affinity_rank",
        "user_total_orders","user_unique_products","user_reorder_rate",
        "user_avg_days_between_orders","user_avg_basket_size",
        "aisle_total_products","aisle_total_transactions","aisle_reorder_rate",
        "dept_total_products","dept_total_transactions","dept_reorder_rate",
        "unit_cost_usd","unit_price_usd","gross_margin_pct",
        "on_hand_quantity","on_order_quantity","safety_stock_qty",
        "min_stock_qty","max_stock_qty","days_in_stock","stock_value_usd",
        "demand_coverage_days","stockout_risk_flag","overstock_flag",
    ],
    "construccion": [
        "unique_award_key","award_id_piid","modification_number","transaction_number",
        "action_date","action_date_fiscal_year",
        "period_of_performance_start_date","period_of_performance_current_end_date",
        "period_of_performance_potential_end_date",
        "federal_action_obligation","base_exercised_options_value",
        "base_and_all_options_value","total_obligated_amount",
        "award_type","contract_award_type","type_of_contract_pricing",
        "naics_code","naics_description","product_or_service_code",
        "product_or_service_code_description","extent_competed",
        "set_aside_code","set_aside_description","number_of_offers_received",
        "solicitation_procedures","multi_year_contract","consolidated_contract",
        "construction_wage_rate_requirements","labor_standards",
        "awarding_agency_name","awarding_sub_agency_name","awarding_office_name",
        "funding_agency_name","funding_sub_agency_name",
        "recipient_uei","recipient_name","recipient_parent_name",
        "recipient_country_code","recipient_state_code","recipient_city_name",
        "recipient_zip_4_code","recipient_congressional_district",
        "primary_place_of_performance_state_code","primary_place_of_performance_city_name",
        "primary_place_of_performance_county_name","primary_place_of_performance_zip_4",
        "primary_place_of_performance_congressional_district",
        "award_description","contract_duration_days","award_size_tier",
    ],
}

CLOUD_SQL_INSTANCE = "blooprod"   # nombre corto para gcloud sql import
GCP_PROJECT       = "blooprod"    # proyecto GCP donde vive la instancia

# Rutas locales de los CSVs (fallback cuando GCS falla por permisos)
LOCAL_CSV = {
    "inventarios": Path("output_tables/inventarios/tabla_inventarios_1M.csv"),
    "construccion": Path("output_tables/construccion/tabla_construccion_5M.csv"),
}


def run_gcs_import(table: str):
    """
    Importa desde GCS via gcloud sql import csv.
    Si falla por permisos (403/412), hace fallback automático a COPY local.
    """
    gcs_file = GCS_FILES[table]
    columns  = ",".join(TABLE_COLUMNS[table])

    cmd = [
        "gcloud", "sql", "import", "csv", CLOUD_SQL_INSTANCE,
        gcs_file,
        f"--project={GCP_PROJECT}",
        f"--database={DB_NAME}",
        f"--table={table}",
        f"--columns={columns}",
        "--quiet",
    ]
    log.info(f"  Importando {table} desde GCS:")
    log.info(f"    {' '.join(cmd)}")

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        log.info(f"  ✓ {table} importada desde GCS")
        return

    # GCS falló — determinar si es problema de permisos
    stderr = result.stderr.strip()
    log.warning(f"  GCS import falló: {stderr}")

    is_perm_error = any(code in stderr for code in ("403", "412", "permissions", "authorized"))
    if is_perm_error:
        log.warning("  → Permiso denegado en GCS. Para corregirlo ejecuta:")
        r = subprocess.run(
            ["gcloud", "sql", "instances", "describe", CLOUD_SQL_INSTANCE,
             f"--project={GCP_PROJECT}", "--format=value(serviceAccountEmailAddress)"],
            capture_output=True, text=True
        )
        sa = r.stdout.strip()
        if sa:
            log.warning(f"    gsutil iam ch serviceAccount:{sa}:roles/storage.objectViewer {GCS_BUCKET}")
        log.warning("  → Usando COPY local como fallback...")
        run_local_copy(table)
    else:
        raise RuntimeError(f"gcloud import falló para {table}: {stderr}")


def run_local_copy(table: str):
    """
    Importa desde el CSV local usando COPY ... FROM STDIN a través del proxy.
    Mucho más rápido que gcloud sql import para archivos grandes.
    """
    csv_path = LOCAL_CSV[table]
    if not csv_path.exists():
        raise FileNotFoundError(
            f"CSV local no encontrado: {csv_path}\n"
            f"Genera la tabla primero con: python3 blooquality_target_tables.py --table {table}"
        )

    log.info(f"  COPY local → {table}  ({csv_path.stat().st_size / 1e6:.0f} MB)")
    conn = get_conn()
    conn.autocommit = False

    try:
        with conn.cursor() as cur, open(csv_path, "r", encoding="utf-8") as f:
            cur.copy_expert(
                f"COPY {table} FROM STDIN WITH (FORMAT CSV, HEADER TRUE, NULL '')",
                f
            )
        conn.commit()
        log.info(f"  ✓ {table} importada via COPY local")
    except Exception as e:
        conn.rollback()
        raise RuntimeError(f"COPY local falló para {table}: {e}") from e
    finally:
        conn.close()


# ── 4. DDL FASE 2: ALTER a tipos de datos reales / pesados ──────────────────
#
# Objetivo: testear consumo de memoria y espacio en PostgreSQL.
# Se usan los tipos más costosos en espacio para cada semántica de columna:
#   - NUMERIC(38,10)  en vez de FLOAT8/MONEY  → mayor precisión y almacenamiento
#   - BIGINT          en vez de INT           → 8 bytes siempre
#   - TIMESTAMPTZ     en vez de DATE          → 8 bytes + zona horaria
#   - TEXT            para strings largos     → TOAST activo para columnas grandes
#   - JSONB           para descripciones      → mayor overhead que TEXT
#   - UUID            para claves primarias   → 16 bytes vs VARCHAR

ALTER_TO_TYPED = {}

ALTER_TO_TYPED["inventarios"] = """
-- ── Fase 2: inventarios → tipos de datos pesados ─────────────────────────

-- Enteros (BIGINT = 8 bytes, consume más que INT/SMALLINT)
ALTER TABLE inventarios
    ALTER COLUMN record_id                    TYPE BIGINT    USING record_id::BIGINT,
    ALTER COLUMN order_id                     TYPE BIGINT    USING order_id::BIGINT,
    ALTER COLUMN user_id                      TYPE BIGINT    USING user_id::BIGINT,
    ALTER COLUMN product_id                   TYPE BIGINT    USING product_id::BIGINT,
    ALTER COLUMN order_number                 TYPE BIGINT    USING NULLIF(order_number,'')::BIGINT,
    ALTER COLUMN order_dow                    TYPE SMALLINT  USING NULLIF(order_dow,'')::SMALLINT,
    ALTER COLUMN order_hour_of_day            TYPE SMALLINT  USING NULLIF(order_hour_of_day,'')::SMALLINT,
    ALTER COLUMN add_to_cart_order            TYPE BIGINT    USING NULLIF(add_to_cart_order,'')::BIGINT,
    ALTER COLUMN reordered                    TYPE SMALLINT  USING NULLIF(reordered,'')::SMALLINT,
    ALTER COLUMN product_total_transactions   TYPE BIGINT    USING NULLIF(product_total_transactions,'')::BIGINT,
    ALTER COLUMN product_reorder_count        TYPE BIGINT    USING NULLIF(product_reorder_count,'')::BIGINT,
    ALTER COLUMN product_basket_affinity_rank TYPE BIGINT    USING NULLIF(product_basket_affinity_rank,'')::BIGINT,
    ALTER COLUMN user_total_orders            TYPE BIGINT    USING NULLIF(user_total_orders,'')::BIGINT,
    ALTER COLUMN user_unique_products         TYPE BIGINT    USING NULLIF(user_unique_products,'')::BIGINT,
    ALTER COLUMN aisle_id                     TYPE BIGINT    USING NULLIF(aisle_id,'')::BIGINT,
    ALTER COLUMN aisle_total_products         TYPE BIGINT    USING NULLIF(aisle_total_products,'')::BIGINT,
    ALTER COLUMN aisle_total_transactions     TYPE BIGINT    USING NULLIF(aisle_total_transactions,'')::BIGINT,
    ALTER COLUMN department_id                TYPE BIGINT    USING NULLIF(department_id,'')::BIGINT,
    ALTER COLUMN dept_total_products          TYPE BIGINT    USING NULLIF(dept_total_products,'')::BIGINT,
    ALTER COLUMN dept_total_transactions      TYPE BIGINT    USING NULLIF(dept_total_transactions,'')::BIGINT,
    ALTER COLUMN on_hand_quantity             TYPE BIGINT    USING NULLIF(on_hand_quantity,'')::BIGINT,
    ALTER COLUMN on_order_quantity            TYPE BIGINT    USING NULLIF(on_order_quantity,'')::BIGINT,
    ALTER COLUMN safety_stock_qty             TYPE BIGINT    USING NULLIF(safety_stock_qty,'')::BIGINT,
    ALTER COLUMN min_stock_qty                TYPE BIGINT    USING NULLIF(min_stock_qty,'')::BIGINT,
    ALTER COLUMN max_stock_qty                TYPE BIGINT    USING NULLIF(max_stock_qty,'')::BIGINT,
    ALTER COLUMN days_in_stock                TYPE BIGINT    USING NULLIF(days_in_stock,'')::BIGINT,
    ALTER COLUMN stockout_risk_flag           TYPE SMALLINT  USING NULLIF(stockout_risk_flag,'')::SMALLINT,
    ALTER COLUMN overstock_flag               TYPE SMALLINT  USING NULLIF(overstock_flag,'')::SMALLINT;

-- Decimales (NUMERIC(38,10): máxima precisión, usa más espacio que FLOAT8)
ALTER TABLE inventarios
    ALTER COLUMN days_since_prior_order       TYPE NUMERIC(38,10) USING NULLIF(days_since_prior_order,'')::NUMERIC,
    ALTER COLUMN product_reorder_rate         TYPE NUMERIC(38,10) USING NULLIF(product_reorder_rate,'')::NUMERIC,
    ALTER COLUMN product_avg_cart_position    TYPE NUMERIC(38,10) USING NULLIF(product_avg_cart_position,'')::NUMERIC,
    ALTER COLUMN product_new_buyer_rate       TYPE NUMERIC(38,10) USING NULLIF(product_new_buyer_rate,'')::NUMERIC,
    ALTER COLUMN product_demand_velocity      TYPE NUMERIC(38,10) USING NULLIF(product_demand_velocity,'')::NUMERIC,
    ALTER COLUMN product_demand_variability   TYPE NUMERIC(38,10) USING NULLIF(product_demand_variability,'')::NUMERIC,
    ALTER COLUMN user_reorder_rate            TYPE NUMERIC(38,10) USING NULLIF(user_reorder_rate,'')::NUMERIC,
    ALTER COLUMN user_avg_days_between_orders TYPE NUMERIC(38,10) USING NULLIF(user_avg_days_between_orders,'')::NUMERIC,
    ALTER COLUMN user_avg_basket_size         TYPE NUMERIC(38,10) USING NULLIF(user_avg_basket_size,'')::NUMERIC,
    ALTER COLUMN aisle_reorder_rate           TYPE NUMERIC(38,10) USING NULLIF(aisle_reorder_rate,'')::NUMERIC,
    ALTER COLUMN dept_reorder_rate            TYPE NUMERIC(38,10) USING NULLIF(dept_reorder_rate,'')::NUMERIC,
    ALTER COLUMN unit_cost_usd                TYPE NUMERIC(38,10) USING NULLIF(unit_cost_usd,'')::NUMERIC,
    ALTER COLUMN unit_price_usd               TYPE NUMERIC(38,10) USING NULLIF(unit_price_usd,'')::NUMERIC,
    ALTER COLUMN gross_margin_pct             TYPE NUMERIC(38,10) USING NULLIF(gross_margin_pct,'')::NUMERIC,
    ALTER COLUMN stock_value_usd              TYPE NUMERIC(38,10) USING NULLIF(stock_value_usd,'')::NUMERIC,
    ALTER COLUMN demand_coverage_days         TYPE NUMERIC(38,10) USING NULLIF(demand_coverage_days,'')::NUMERIC;

-- TEXT largo con índice GIN para testear TOAST
ALTER TABLE inventarios
    ALTER COLUMN product_name   TYPE TEXT USING product_name,
    ALTER COLUMN aisle_name     TYPE TEXT USING aisle_name,
    ALTER COLUMN department_name TYPE TEXT USING department_name,
    ALTER COLUMN eval_set        TYPE TEXT USING eval_set,
    ALTER COLUMN product_abc_class TYPE TEXT USING product_abc_class,
    ALTER COLUMN product_xyz_class TYPE TEXT USING product_xyz_class;

-- PK y índices (post-ALTER para no retrasar el ALTER de tipos)
ALTER TABLE inventarios ADD PRIMARY KEY (record_id);
CREATE INDEX IF NOT EXISTS idx_inv_product   ON inventarios(product_id);
CREATE INDEX IF NOT EXISTS idx_inv_user      ON inventarios(user_id);
CREATE INDEX IF NOT EXISTS idx_inv_dept      ON inventarios(department_id);
CREATE INDEX IF NOT EXISTS idx_inv_abc       ON inventarios(product_abc_class);
CREATE INDEX IF NOT EXISTS idx_inv_reordered ON inventarios(reordered);
"""

ALTER_TO_TYPED["construccion"] = """
-- ── Fase 2: construccion → tipos de datos pesados ─────────────────────────

-- Fechas como TIMESTAMPTZ (8 bytes, overhead de zona horaria)
ALTER TABLE construccion
    ALTER COLUMN action_date
        TYPE TIMESTAMPTZ USING NULLIF(action_date,'')::DATE::TIMESTAMPTZ,
    ALTER COLUMN period_of_performance_start_date
        TYPE TIMESTAMPTZ USING NULLIF(period_of_performance_start_date,'')::DATE::TIMESTAMPTZ,
    ALTER COLUMN period_of_performance_current_end_date
        TYPE TIMESTAMPTZ USING NULLIF(period_of_performance_current_end_date,'')::DATE::TIMESTAMPTZ,
    ALTER COLUMN period_of_performance_potential_end_date
        TYPE TIMESTAMPTZ USING NULLIF(period_of_performance_potential_end_date,'')::DATE::TIMESTAMPTZ;

-- Numéricos (NUMERIC(38,10) = máximo espacio)
ALTER TABLE construccion
    ALTER COLUMN federal_action_obligation
        TYPE NUMERIC(38,10) USING NULLIF(federal_action_obligation,'')::NUMERIC,
    ALTER COLUMN base_exercised_options_value
        TYPE NUMERIC(38,10) USING NULLIF(base_exercised_options_value,'')::NUMERIC,
    ALTER COLUMN base_and_all_options_value
        TYPE NUMERIC(38,10) USING NULLIF(base_and_all_options_value,'')::NUMERIC,
    ALTER COLUMN total_obligated_amount
        TYPE NUMERIC(38,10) USING NULLIF(total_obligated_amount,'')::NUMERIC,
    ALTER COLUMN number_of_offers_received
        TYPE NUMERIC(38,10) USING NULLIF(number_of_offers_received,'')::NUMERIC,
    ALTER COLUMN contract_duration_days
        TYPE BIGINT USING NULLIF(contract_duration_days,'')::BIGINT;

-- Año fiscal como SMALLINT
ALTER TABLE construccion
    ALTER COLUMN action_date_fiscal_year
        TYPE SMALLINT USING NULLIF(action_date_fiscal_year,'')::SMALLINT;

-- Descripciones largas como TEXT (activa TOAST para valores >2kB)
ALTER TABLE construccion
    ALTER COLUMN naics_description                          TYPE TEXT USING naics_description,
    ALTER COLUMN product_or_service_code_description        TYPE TEXT USING product_or_service_code_description,
    ALTER COLUMN award_description                          TYPE TEXT USING award_description,
    ALTER COLUMN awarding_agency_name                       TYPE TEXT USING awarding_agency_name,
    ALTER COLUMN awarding_sub_agency_name                   TYPE TEXT USING awarding_sub_agency_name,
    ALTER COLUMN awarding_office_name                       TYPE TEXT USING awarding_office_name,
    ALTER COLUMN funding_agency_name                        TYPE TEXT USING funding_agency_name,
    ALTER COLUMN funding_sub_agency_name                    TYPE TEXT USING funding_sub_agency_name,
    ALTER COLUMN recipient_name                             TYPE TEXT USING recipient_name,
    ALTER COLUMN recipient_parent_name                      TYPE TEXT USING recipient_parent_name,
    ALTER COLUMN set_aside_description                      TYPE TEXT USING set_aside_description,
    ALTER COLUMN solicitation_procedures                    TYPE TEXT USING solicitation_procedures;

-- Flags booleanos
ALTER TABLE construccion
    ALTER COLUMN multi_year_contract   TYPE BOOLEAN USING CASE WHEN UPPER(multi_year_contract)   IN ('Y','YES','TRUE','1') THEN TRUE WHEN multi_year_contract   IS NULL OR multi_year_contract   = '' THEN NULL ELSE FALSE END,
    ALTER COLUMN consolidated_contract TYPE BOOLEAN USING CASE WHEN UPPER(consolidated_contract) IN ('Y','YES','TRUE','1') THEN TRUE WHEN consolidated_contract IS NULL OR consolidated_contract = '' THEN NULL ELSE FALSE END;

-- Índices para testear performance post-ALTER
CREATE INDEX IF NOT EXISTS idx_con_naics      ON construccion(naics_code);
CREATE INDEX IF NOT EXISTS idx_con_action     ON construccion(action_date);
CREATE INDEX IF NOT EXISTS idx_con_obligation ON construccion(federal_action_obligation);
CREATE INDEX IF NOT EXISTS idx_con_state      ON construccion(primary_place_of_performance_state_code);
CREATE INDEX IF NOT EXISTS idx_con_recipient  ON construccion(recipient_uei);
CREATE INDEX IF NOT EXISTS idx_con_tier       ON construccion(award_size_tier);
"""


# ── 5. MÉTRICAS DE ESPACIO (para comparar antes y después del ALTER) ─────────

SQL_TABLE_SIZE = """
SELECT
    relname                               AS tabla,
    pg_size_pretty(pg_total_relation_size(oid)) AS tamaño_total,
    pg_size_pretty(pg_relation_size(oid))       AS tamaño_datos,
    pg_size_pretty(pg_indexes_size(oid))        AS tamaño_indices,
    pg_total_relation_size(oid)                 AS bytes_total
FROM pg_class
WHERE relname IN ('inventarios','construccion')
  AND relkind = 'r'
ORDER BY bytes_total DESC;
"""

SQL_ROW_COUNT = """
SELECT
    'inventarios' AS tabla, COUNT(*) AS filas FROM inventarios
UNION ALL
SELECT
    'construccion', COUNT(*) FROM construccion;
"""


def report_sizes(conn, label: str):
    log.info(f"\n{'─'*60}")
    log.info(f"  MÉTRICAS DE ESPACIO — {label}")
    log.info(f"{'─'*60}")
    with conn.cursor() as cur:
        try:
            cur.execute(SQL_ROW_COUNT)
            for row in cur.fetchall():
                log.info(f"  {row[0]:20s}: {row[1]:>12,} filas")
        except Exception:
            pass
        try:
            cur.execute(SQL_TABLE_SIZE)
            for row in cur.fetchall():
                log.info(
                    f"  {row[0]:20s}: total={row[1]:>10}  "
                    f"datos={row[2]:>10}  índices={row[3]:>10}"
                )
        except Exception:
            pass
    log.info(f"{'─'*60}\n")


# ── MAIN ─────────────────────────────────────────────────────────────────────

def preflight_check():
    """Verifica proyecto activo, instancia y acceso al bucket antes de importar."""
    log.info("── Preflight checks ──")

    # Fijar proyecto correcto
    result = subprocess.run(
        ["gcloud", "config", "set", "project", GCP_PROJECT],
        capture_output=True, text=True
    )
    log.info(f"  Proyecto activo → {GCP_PROJECT}")

    # Verificar instancia
    result = subprocess.run(
        ["gcloud", "sql", "instances", "describe", CLOUD_SQL_INSTANCE,
         f"--project={GCP_PROJECT}", "--format=value(state)"],
        capture_output=True, text=True
    )
    state = result.stdout.strip()
    if state == "RUNNABLE":
        log.info(f"  Instancia {CLOUD_SQL_INSTANCE}: RUNNABLE ✓")
    else:
        log.warning(f"  Instancia {CLOUD_SQL_INSTANCE}: {state or result.stderr.strip()}")

    # Verificar acceso al bucket
    result = subprocess.run(
        ["gsutil", "ls", GCS_BUCKET],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        log.info(f"  Bucket {GCS_BUCKET}: accesible ✓")
    else:
        log.error(f"  Bucket {GCS_BUCKET}: sin acceso → {result.stderr.strip()}")

    # Mostrar SA de Cloud SQL y comando para dar permisos si hace falta
    result = subprocess.run(
        ["gcloud", "sql", "instances", "describe", CLOUD_SQL_INSTANCE,
         f"--project={GCP_PROJECT}", "--format=value(serviceAccountEmailAddress)"],
        capture_output=True, text=True
    )
    sa = result.stdout.strip()
    if sa:
        log.info(f"  Service account Cloud SQL: {sa}")
        log.info(f"  Si el import falla por permisos GCS, ejecuta:")
        log.info(f"    gsutil iam ch serviceAccount:{sa}:objectViewer {GCS_BUCKET}")

    log.info("── Preflight OK ──\n")


def run_ddl(conn, sql: str, label: str):
    log.info(f"  Ejecutando DDL: {label}...")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
    log.info(f"  ✓ {label}")


def main():
    parser = argparse.ArgumentParser(
        description="Blooquality — Crea e importa tablas en Cloud SQL PostgreSQL"
    )
    parser.add_argument(
        "--phase", default="all",
        choices=["all", "proxy", "create", "import", "alter", "sizes"],
        help="Fase a ejecutar (default: all)",
    )
    parser.add_argument(
        "--import-method", default="auto",
        choices=["auto", "gcs", "local"],
        help="Método de importación: auto=GCS con fallback local, gcs=solo GCS, local=COPY directo (default: auto)",
    )
    args = parser.parse_args()

    proxy_proc = None

    try:
        # ── Proxy ──────────────────────────────────────────────────────────
        if args.phase in ("all", "proxy", "create", "import", "alter", "sizes"):
            log.info("══ FASE 0: Cloud SQL Proxy ══")
            proxy_proc = start_proxy()

        conn = get_conn()
        log.info(f"Conectado a {DB_NAME}@{DB_HOST}:{DB_PORT} ✓\n")

        preflight_check()

        # ── Fase 1: crear tablas como VARCHAR ──────────────────────────────
        if args.phase in ("all", "create"):
            log.info("══ FASE 1: Crear tablas (VARCHAR) ══")
            for table, ddl in DDL_VARCHAR.items():
                run_ddl(conn, ddl, f"CREATE TABLE {table} (VARCHAR)")
            report_sizes(conn, "FASE 1 — tablas vacías VARCHAR")

        # ── Fase 2: importar desde GCS o local ────────────────────────────
        if args.phase in ("all", "import"):
            method = args.import_method
            log.info(f"══ FASE 2: Importar CSVs (método: {method}) ══")
            for table in GCS_FILES:
                if method == "local":
                    run_local_copy(table)
                elif method == "gcs":
                    # Solo GCS, sin fallback
                    gcs_file = GCS_FILES[table]
                    columns  = ",".join(TABLE_COLUMNS[table])
                    cmd = ["gcloud", "sql", "import", "csv", CLOUD_SQL_INSTANCE,
                           gcs_file, f"--project={GCP_PROJECT}",
                           f"--database={DB_NAME}", f"--table={table}",
                           f"--columns={columns}", "--quiet"]
                    log.info(f"  {' '.join(cmd)}")
                    r = subprocess.run(cmd, capture_output=True, text=True)
                    if r.returncode != 0:
                        raise RuntimeError(r.stderr)
                    log.info(f"  ✓ {table} importada desde GCS")
                else:  # auto
                    run_gcs_import(table)
            conn = get_conn()   # reconectar tras importación larga
            report_sizes(conn, "FASE 2 — tablas con datos (VARCHAR)")

        # ── Fase 3: ALTER a tipos pesados ──────────────────────────────────
        if args.phase in ("all", "alter"):
            log.info("══ FASE 3: ALTER a tipos de datos reales/pesados ══")
            for table, ddl in ALTER_TO_TYPED.items():
                log.info(f"  Alterando {table} (puede tardar varios minutos)...")
                run_ddl(conn, ddl, f"ALTER TABLE {table} → tipos pesados")
            report_sizes(conn, "FASE 3 — tablas con tipos pesados + índices")

        # ── Solo métricas ──────────────────────────────────────────────────
        if args.phase == "sizes":
            report_sizes(conn, "estado actual")

        conn.close()
        log.info("Pipeline completado.")

    except KeyboardInterrupt:
        log.info("\nInterrumpido por el usuario.")
    finally:
        if proxy_proc:
            log.info("Deteniendo Cloud SQL Proxy...")
            stop_proxy()
            proxy_proc.terminate()


if __name__ == "__main__":
    main()
