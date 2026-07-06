#!/usr/bin/env python3
"""
blooquality_dataset_pipeline.py
================================
Pipeline completo de descarga, parseo y preprocesamiento de datasets públicos
para el proyecto Blooquality (Procibernetica).

Fuentes:
  1. SEC EDGAR XBRL         → tablas fiscales/financieras por empresa y sector
  2. USASpending.gov        → proveedores y contratos por NAICS (construcción, salud)
  3. ContosoRetailDW        → clientes, inventario, ventas (Hugging Face)
  4. FDIC Call Reports      → datos bancarios reales
  5. Instacart              → inventario / retail (requiere descarga manual previa)

Salida:
  - CSVs particionados en batches de 10M filas
  - Listos para importar a Google Cloud Storage → Cloud SQL (PostgreSQL)
  - Estructura: ./output/<fuente>/<tabla>/<tabla>_part_NNNN.csv

Requisitos (Fedora 43):
  sudo dnf install python3-pip python3-devel gcc
  pip install requests pandas pyarrow tqdm kaggle datasets

Uso:
  python3 blooquality_dataset_pipeline.py [--sources all|edgar|usaspending|contoso|fdic|instacart]
  python3 blooquality_dataset_pipeline.py --sources edgar usaspending
  python3 blooquality_dataset_pipeline.py --dry-run   # solo muestra lo que haría
"""

import os
import sys
import json
import gzip
import zipfile
import shutil
import argparse
import logging
import requests
import pandas as pd
import time
from pathlib import Path
from datetime import datetime
from tqdm import tqdm

# ─────────────────────────────────────────────
# CONFIG GLOBAL
# ─────────────────────────────────────────────
OUTPUT_DIR   = Path("./output")
DOWNLOAD_DIR = Path("./downloads")
BATCH_SIZE   = 10_000_000   # 10M filas por partición CSV
CHUNK_SIZE   = 500_000      # filas por chunk al leer en memoria
HTTP_TIMEOUT = 120
MAX_RETRIES  = 5
RETRY_DELAY  = 10           # segundos entre reintentos

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("pipeline.log"),
    ],
)
log = logging.getLogger("blooquality")


# ─────────────────────────────────────────────
# UTILIDADES GENERALES
# ─────────────────────────────────────────────

def ensure_dirs(*dirs):
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)


def download_file(url: str, dest: Path, desc: str = "") -> Path:
    """Descarga con reintentos, reanuda si el archivo parcial existe."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")

    headers = {}
    resume_pos = 0
    if tmp.exists():
        resume_pos = tmp.stat().st_size
        headers["Range"] = f"bytes={resume_pos}-"
        log.info(f"Reanudando descarga desde byte {resume_pos:,}: {dest.name}")

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = requests.get(url, stream=True, timeout=HTTP_TIMEOUT, headers=headers)
            if r.status_code == 416:          # rango ya completo
                tmp.rename(dest)
                return dest
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0)) + resume_pos
            mode = "ab" if resume_pos else "wb"
            with open(tmp, mode) as f, tqdm(
                total=total, initial=resume_pos,
                unit="B", unit_scale=True, desc=desc or dest.name, leave=False
            ) as bar:
                for chunk in r.iter_content(chunk_size=1 << 20):
                    f.write(chunk)
                    bar.update(len(chunk))
            tmp.rename(dest)
            log.info(f"Descargado: {dest}")
            return dest
        except Exception as e:
            log.warning(f"Intento {attempt}/{MAX_RETRIES} fallido: {e}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY * attempt)
    raise RuntimeError(f"No se pudo descargar: {url}")


def write_batched_csv(df_iter, out_dir: Path, table_name: str, first_df: pd.DataFrame = None):
    """
    Escribe un iterador de DataFrames en archivos CSV particionados de BATCH_SIZE filas.
    Devuelve el número total de filas escritas.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    part = 0
    total_rows = 0
    buffer = [] if first_df is None else [first_df]

    def flush(rows_df: pd.DataFrame, part_num: int):
        path = out_dir / f"{table_name}_part_{part_num:04d}.csv"
        rows_df.to_csv(path, index=False)
        log.info(f"  → {path.name}  ({len(rows_df):,} filas)")
        return path

    accumulated = pd.concat(buffer, ignore_index=True) if buffer else pd.DataFrame()

    for chunk in df_iter:
        if accumulated.empty:
            accumulated = chunk
        else:
            accumulated = pd.concat([accumulated, chunk], ignore_index=True)

        while len(accumulated) >= BATCH_SIZE:
            flush(accumulated.iloc[:BATCH_SIZE], part)
            total_rows += BATCH_SIZE
            accumulated = accumulated.iloc[BATCH_SIZE:].reset_index(drop=True)
            part += 1

    if not accumulated.empty:
        flush(accumulated, part)
        total_rows += len(accumulated)

    return total_rows


def normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """snake_case, sin espacios ni caracteres especiales."""
    df.columns = (
        df.columns.str.strip()
        .str.lower()
        .str.replace(r"[^\w]", "_", regex=True)
        .str.replace(r"_+", "_", regex=True)
        .str.strip("_")
    )
    return df


# ─────────────────────────────────────────────
# 1. SEC EDGAR XBRL
# ─────────────────────────────────────────────
# Descarga los Financial Statements Data Sets trimestrales.
# Produce tablas: sub (submissions), num (numeric facts), tag (taxonomy tags)
# SIC codes filtrados: construcción (1500-1799), salud (8000-8099),
#                      banca (6000-6199), retail (5200-5999),
#                      materiales construcción (3200-3399)

EDGAR_BASE = "https://www.sec.gov/Archives/edgar/full-index"
EDGAR_FS   = "https://www.sec.gov/dera/data/financial-statements"

# Lista de quarters disponibles (2009 Q1 → 2025 Q4)
def edgar_quarters():
    quarters = []
    for year in range(2009, 2026):
        for q in range(1, 5):
            quarters.append((year, q))
    return quarters


SIC_SECTORS = {
    "construccion":          range(1500, 1800),
    "materiales_construccion": range(3200, 3400),
    "banca":                 range(6000, 6200),
    "salud":                 range(8000, 8100),
    "retail":                range(5200, 6000),
}


def edgar_sic_filter(sic_series: pd.Series) -> pd.Series:
    """Devuelve máscara booleana para SIC codes de los 5 sectores."""
    mask = pd.Series(False, index=sic_series.index)
    numeric = pd.to_numeric(sic_series, errors="coerce").fillna(0).astype(int)
    for sector, rng in SIC_SECTORS.items():
        mask |= numeric.isin(rng)
    return mask


def download_edgar(dry_run=False):
    log.info("═══ SEC EDGAR XBRL ═══")
    raw_dir = DOWNLOAD_DIR / "edgar"
    out_dir = OUTPUT_DIR / "edgar"
    ensure_dirs(raw_dir, out_dir)

    quarters = edgar_quarters()
    log.info(f"Quarters a descargar: {len(quarters)} ({quarters[0]} → {quarters[-1]})")

    # Acumuladores por tabla
    sub_frames, num_frames, tag_frames = [], [], []

    for year, q in quarters:
        q_label = f"{year}q{q}"
        url = f"https://www.sec.gov/Archives/edgar/full-index/{year}/QTR{q}/company.gz"
        zip_url = f"https://www.sec.gov/dera/data/financial-statements/{q_label}.zip"

        zip_path = raw_dir / f"{q_label}.zip"
        if dry_run:
            log.info(f"[DRY-RUN] Descargaría: {zip_url}")
            continue

        try:
            if not zip_path.exists():
                download_file(zip_url, zip_path, desc=q_label)
        except Exception as e:
            log.warning(f"Quarter {q_label} no disponible: {e}")
            continue

        try:
            with zipfile.ZipFile(zip_path) as zf:
                names = zf.namelist()

                # sub.tsv — una fila por submission (empresa + periodo)
                sub_name = next((n for n in names if "sub" in n.lower()), None)
                if sub_name:
                    with zf.open(sub_name) as f:
                        sub = pd.read_csv(f, sep="\t", dtype=str, low_memory=False)
                        sub = normalize_column_names(sub)
                        # filtrar por SIC
                        if "sic" in sub.columns:
                            sub = sub[edgar_sic_filter(sub["sic"])]
                        sub["quarter"] = q_label
                        sub_frames.append(sub)

                # num.tsv — hechos numéricos XBRL
                num_name = next((n for n in names if "num" in n.lower()), None)
                if num_name and sub_frames:
                    adsh_set = set(sub_frames[-1]["adsh"].dropna())
                    with zf.open(num_name) as f:
                        num = pd.read_csv(f, sep="\t", dtype=str, low_memory=False)
                        num = normalize_column_names(num)
                        if "adsh" in num.columns:
                            num = num[num["adsh"].isin(adsh_set)]
                        num["quarter"] = q_label
                        num_frames.append(num)

                # tag.tsv — taxonomía XBRL
                tag_name = next((n for n in names if "tag" in n.lower()), None)
                if tag_name:
                    with zf.open(tag_name) as f:
                        tag = pd.read_csv(f, sep="\t", dtype=str, low_memory=False)
                        tag = normalize_column_names(tag)
                        tag["quarter"] = q_label
                        tag_frames.append(tag)

        except Exception as e:
            log.warning(f"Error procesando {q_label}: {e}")
            continue

        # Flush parcial cada 4 quarters para no acumular demasiado en RAM
        if len(sub_frames) >= 4:
            _edgar_flush(sub_frames, num_frames, tag_frames, out_dir)
            sub_frames, num_frames, tag_frames = [], [], []

    # Flush final
    if sub_frames or num_frames or tag_frames:
        _edgar_flush(sub_frames, num_frames, tag_frames, out_dir)

    log.info("SEC EDGAR → DONE")


def _edgar_flush(sub_frames, num_frames, tag_frames, out_dir):
    if sub_frames:
        df = pd.concat(sub_frames, ignore_index=True)
        write_batched_csv(iter([]), out_dir / "sub", "sub", first_df=df)
    if num_frames:
        df = pd.concat(num_frames, ignore_index=True)
        write_batched_csv(iter([]), out_dir / "num", "num", first_df=df)
    if tag_frames:
        df = pd.concat(tag_frames, ignore_index=True).drop_duplicates()
        write_batched_csv(iter([]), out_dir / "tag", "tag", first_df=df)


# ─────────────────────────────────────────────
# 2. USASpending.gov
# ─────────────────────────────────────────────
# Awards (contratos) por NAICS: construcción (236,237,238), salud (621,622,623,624)
# Descarga vía API bulk download de USASpending
# Tablas: awards, subawards, recipients (proveedores)

USASPENDING_API = "https://api.usaspending.gov/api/v2"

NAICS_SECTORS = {
    "construccion": ["236", "237", "238"],
    "salud":        ["621", "622", "623", "624"],
    "retail":       ["441", "442", "443", "444", "445", "446", "448",
                     "451", "452", "453", "454"],
    "materiales":   ["327", "331", "332"],
}

# USASpending ofrece bulk downloads anuales por tipo de award
USASPENDING_BULK = "https://files.usaspending.gov/award_data_archive"


def download_usaspending(dry_run=False):
    log.info("═══ USASpending.gov ═══")
    raw_dir = DOWNLOAD_DIR / "usaspending"
    out_dir = OUTPUT_DIR / "usaspending"
    ensure_dirs(raw_dir, out_dir)

    # Años disponibles
    years = list(range(2001, 2026))
    award_types = ["contracts", "assistance"]   # contratos y subvenciones

    all_naics = []
    for codes in NAICS_SECTORS.values():
        all_naics.extend(codes)

    for year in years:
        for atype in award_types:
            fname = f"FY{year}_{atype.capitalize()}_Full_20240101.zip"
            url = f"{USASPENDING_BULK}/{fname}"
            local = raw_dir / fname

            if dry_run:
                log.info(f"[DRY-RUN] Descargaría: {url}")
                continue

            # Intentar URL real (el nombre exacto varía; probar variantes)
            # La API de discovery da el link exacto:
            try:
                disc = requests.get(
                    f"{USASPENDING_API}/bulk_download/list_monthly_files/?type={atype}&fiscal_year={year}",
                    timeout=HTTP_TIMEOUT
                )
                if disc.ok:
                    files_info = disc.json().get("monthly_files", [])
                    if files_info:
                        url = files_info[-1].get("url", url)
                        fname = Path(url).name
                        local = raw_dir / fname
            except Exception:
                pass  # usar URL construida manualmente

            if local.exists():
                log.info(f"Ya existe: {local.name}")
            else:
                try:
                    download_file(url, local, desc=f"USASpending {year} {atype}")
                except Exception as e:
                    log.warning(f"No disponible {year} {atype}: {e}")
                    continue

            # Procesar ZIP
            try:
                with zipfile.ZipFile(local) as zf:
                    csv_files = [n for n in zf.namelist() if n.endswith(".csv")]
                    for csv_name in csv_files:
                        table_key = "contracts" if "contract" in csv_name.lower() else "assistance"
                        tbl_out = out_dir / table_key
                        tbl_out.mkdir(parents=True, exist_ok=True)

                        with zf.open(csv_name) as f:
                            chunks = pd.read_csv(
                                f, chunksize=CHUNK_SIZE, dtype=str, low_memory=False,
                                on_bad_lines="skip"
                            )

                            def filtered_chunks(chunks):
                                for chunk in chunks:
                                    chunk = normalize_column_names(chunk)
                                    # Filtrar por NAICS
                                    naics_col = next(
                                        (c for c in chunk.columns if "naics" in c), None
                                    )
                                    if naics_col:
                                        mask = chunk[naics_col].str[:3].isin(all_naics)
                                        chunk = chunk[mask]
                                    if not chunk.empty:
                                        chunk["fiscal_year"] = year
                                        yield chunk

                            write_batched_csv(
                                filtered_chunks(chunks),
                                tbl_out,
                                f"{table_key}_{year}"
                            )
            except Exception as e:
                log.warning(f"Error procesando {local.name}: {e}")

    log.info("USASpending → DONE")


# ─────────────────────────────────────────────
# 3. ContosoRetailDW (Hugging Face)
# ─────────────────────────────────────────────
# Tablas: DimCustomer, DimProduct, DimStore, DimEmployee,
#         FactSales, FactInventory, FactOnlineSales, DimAccount

CONTOSO_TABLES = [
    "DimCustomer", "DimProduct", "DimStore", "DimEmployee",
    "DimPromotion", "DimGeography", "DimAccount", "DimChannel",
    "FactSales", "FactInventory", "FactOnlineSales", "FactStrategyPlan",
]

CONTOSO_HF_REPO = "jocapc/ContosoRetailDW"


def download_contoso(dry_run=False):
    log.info("═══ ContosoRetailDW (Hugging Face) ═══")
    out_dir = OUTPUT_DIR / "contoso"
    ensure_dirs(out_dir)

    if dry_run:
        log.info(f"[DRY-RUN] Descargaría repo HF: {CONTOSO_HF_REPO}")
        return

    try:
        from datasets import load_dataset
    except ImportError:
        log.error("Instala: pip install datasets")
        return

    for table in CONTOSO_TABLES:
        log.info(f"  Cargando tabla: {table}")
        try:
            ds = load_dataset(
                CONTOSO_HF_REPO,
                name=table,
                split="train",
                streaming=False,     # descargar completo
            )
            df = ds.to_pandas()
            df = normalize_column_names(df)
            tbl_out = out_dir / table.lower()
            write_batched_csv(iter([]), tbl_out, table.lower(), first_df=df)
            log.info(f"  {table}: {len(df):,} filas")
        except Exception as e:
            log.warning(f"  Error en {table}: {e}")
            # Fallback: intentar Parquet directo desde HF
            _contoso_parquet_fallback(table, out_dir)


def _contoso_parquet_fallback(table: str, out_dir: Path):
    """Descarga el parquet directo si el API de datasets falla."""
    base = f"https://huggingface.co/datasets/{CONTOSO_HF_REPO}/resolve/main/data"
    for ext in [f"{table}.parquet", f"{table}.csv", f"{table}.csv.gz"]:
        url = f"{base}/{ext}"
        local = DOWNLOAD_DIR / "contoso" / ext
        try:
            download_file(url, local, desc=f"Contoso/{ext}")
            if ext.endswith(".parquet"):
                df = pd.read_parquet(local)
            elif ext.endswith(".gz"):
                df = pd.read_csv(local, compression="gzip", dtype=str, low_memory=False)
            else:
                df = pd.read_csv(local, dtype=str, low_memory=False)
            df = normalize_column_names(df)
            tbl_out = out_dir / table.lower()
            write_batched_csv(iter([]), tbl_out, table.lower(), first_df=df)
            return
        except Exception as e:
            log.debug(f"    Fallback {ext} fallido: {e}")


# ─────────────────────────────────────────────
# 4. FDIC Call Reports (banca)
# ─────────────────────────────────────────────
# API pública: https://banks.data.fdic.gov/api/
# Tablas: institutions, financials, summary, history, failures

FDIC_API = "https://banks.data.fdic.gov/api"

FDIC_ENDPOINTS = {
    "institutions": {
        "url": f"{FDIC_API}/institutions",
        "fields": [
            "REPDTE","CERT","INSTNAME","CITY","STNAME","ASSET","DEP",
            "NETINC","INTINC","EINTEXP","NIMBLC","ROA","ROE","LNLSNET",
            "INTPTEXP","NONII","NONIX","RBCT1","SC","LNLSQ","NUMEMP",
            "STALP","YEAR","CLASS","CHARTER","REPDTE","ACTIVE",
        ],
        "sort_by": "REPDTE",
    },
    "financials": {
        "url": f"{FDIC_API}/financials",
        "fields": [
            "REPDTE","CERT","ASSET","DEP","LNLSNET","INTINC","EINTEXP",
            "NONII","NONIX","NETINC","ROA","ROE","RBCT1","SC","LNLSQ",
            "INTPTEXP","NIMBLC","YEAR",
        ],
        "sort_by": "REPDTE",
    },
    "summary": {
        "url": f"{FDIC_API}/summary",
        "fields": None,  # todos
        "sort_by": "REPDTE",
    },
    "history": {
        "url": f"{FDIC_API}/history",
        "fields": None,
        "sort_by": "PROCDATE",
    },
    "failures": {
        "url": f"{FDIC_API}/failures",
        "fields": None,
        "sort_by": "FAILDATE",
    },
}

FDIC_PAGE_SIZE = 10_000  # max permitido por la API


def download_fdic(dry_run=False):
    log.info("═══ FDIC Call Reports ═══")
    out_dir = OUTPUT_DIR / "fdic"
    ensure_dirs(out_dir)

    for table, cfg in FDIC_ENDPOINTS.items():
        log.info(f"  Descargando: {table}")
        if dry_run:
            log.info(f"  [DRY-RUN] GET {cfg['url']}")
            continue

        tbl_out = out_dir / table
        tbl_out.mkdir(parents=True, exist_ok=True)
        offset = 0
        part = 0
        total = 0
        all_rows = []

        while True:
            params = {
                "limit":   FDIC_PAGE_SIZE,
                "offset":  offset,
                "sort_by": cfg["sort_by"],
                "sort_order": "ASC",
                "output":  "json",
            }
            if cfg.get("fields"):
                params["fields"] = ",".join(cfg["fields"])

            try:
                r = requests.get(cfg["url"], params=params, timeout=HTTP_TIMEOUT)
                r.raise_for_status()
                data = r.json()
            except Exception as e:
                log.warning(f"  Error FDIC {table} offset={offset}: {e}")
                time.sleep(5)
                break

            rows = data.get("data", [])
            if not rows:
                break

            # data es lista de dicts {data: {...}}
            flat = [row.get("data", row) for row in rows]
            df = pd.DataFrame(flat)
            df = normalize_column_names(df)
            all_rows.append(df)
            total += len(df)
            offset += FDIC_PAGE_SIZE

            # Flush parcial
            if total >= BATCH_SIZE:
                big = pd.concat(all_rows, ignore_index=True)
                path = tbl_out / f"{table}_part_{part:04d}.csv"
                big.to_csv(path, index=False)
                log.info(f"    → {path.name} ({len(big):,} filas)")
                all_rows = []
                total = 0
                part += 1

            # Respetar rate limit
            time.sleep(0.3)

            if len(rows) < FDIC_PAGE_SIZE:
                break  # última página

        # Flush final
        if all_rows:
            big = pd.concat(all_rows, ignore_index=True)
            path = tbl_out / f"{table}_part_{part:04d}.csv"
            big.to_csv(path, index=False)
            log.info(f"    → {path.name} ({len(big):,} filas)")

    log.info("FDIC → DONE")


# ─────────────────────────────────────────────
# 5. Instacart Market Basket
# ─────────────────────────────────────────────
# Requiere descarga manual desde Kaggle porque necesita aceptar términos.
# El script detecta si los archivos ya están y los procesa.
# Instrucciones de descarga manual impresas en pantalla.
#
# Tablas: orders, order_products, products, aisles, departments

INSTACART_FILES = {
    "orders":           "orders.csv",
    "order_products":   ["order_products__prior.csv", "order_products__train.csv"],
    "products":         "products.csv",
    "aisles":           "aisles.csv",
    "departments":      "departments.csv",
}

INSTACART_RAW_DIR = DOWNLOAD_DIR / "instacart"


def _instacart_instructions():
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║  INSTACART — Descarga manual requerida                               ║
║                                                                      ║
║  1. Ve a: https://www.kaggle.com/competitions/instacart-market-      ║
║           basket-analysis/data                                       ║
║  2. Acepta los términos de la competencia                            ║
║  3. Descarga TODOS los archivos CSV                                  ║
║  4. Colócalos en:                                                    ║
║     ./downloads/instacart/                                           ║
║                                                                      ║
║  Alternativamente, con kaggle CLI:                                   ║
║    pip install kaggle                                                ║
║    # Configura ~/.kaggle/kaggle.json con tu API key                  ║
║    kaggle competitions download -c instacart-market-basket-analysis  ║
║    unzip instacart-market-basket-analysis.zip -d ./downloads/instacart/ ║
║                                                                      ║
║  Una vez descargados, vuelve a ejecutar este script.                 ║
╚══════════════════════════════════════════════════════════════════════╝
""")


def download_instacart(dry_run=False):
    log.info("═══ Instacart Market Basket ═══")
    out_dir = OUTPUT_DIR / "instacart"
    ensure_dirs(out_dir, INSTACART_RAW_DIR)

    if dry_run:
        _instacart_instructions()
        return

    # Verificar si están los archivos
    orders_path = INSTACART_RAW_DIR / "orders.csv"
    if not orders_path.exists():
        # Intentar descarga automática con kaggle CLI
        ret = os.system(
            f"kaggle competitions download -c instacart-market-basket-analysis "
            f"-p {INSTACART_RAW_DIR} --unzip 2>/dev/null"
        )
        if ret != 0 or not orders_path.exists():
            _instacart_instructions()
            log.warning("Instacart: archivos no encontrados. Ver instrucciones arriba.")
            return

    log.info("  Procesando archivos Instacart...")

    # orders
    df = pd.read_csv(INSTACART_RAW_DIR / "orders.csv", dtype=str, low_memory=False)
    df = normalize_column_names(df)
    write_batched_csv(iter([]), out_dir / "orders", "orders", first_df=df)
    log.info(f"  orders: {len(df):,} filas")

    # order_products (prior + train combinados)
    op_parts = []
    for fname in ["order_products__prior.csv", "order_products__train.csv"]:
        fpath = INSTACART_RAW_DIR / fname
        if fpath.exists():
            part_df = pd.read_csv(fpath, dtype=str, low_memory=False)
            part_df = normalize_column_names(part_df)
            op_parts.append(part_df)
    if op_parts:
        op = pd.concat(op_parts, ignore_index=True)
        write_batched_csv(iter([]), out_dir / "order_products", "order_products", first_df=op)
        log.info(f"  order_products: {len(op):,} filas")

    # products, aisles, departments
    for tbl in ["products", "aisles", "departments"]:
        fpath = INSTACART_RAW_DIR / f"{tbl}.csv"
        if fpath.exists():
            df = pd.read_csv(fpath, dtype=str, low_memory=False)
            df = normalize_column_names(df)
            write_batched_csv(iter([]), out_dir / tbl, tbl, first_df=df)
            log.info(f"  {tbl}: {len(df):,} filas")

    log.info("Instacart → DONE")


# ─────────────────────────────────────────────
# MANIFESTO DE TABLAS (para referencia Cloud SQL)
# ─────────────────────────────────────────────

def write_manifest():
    """Genera un JSON con el catálogo de archivos producidos, listo para scripting GCS."""
    manifest = {"generated_at": datetime.utcnow().isoformat(), "tables": []}

    for csv_file in sorted(OUTPUT_DIR.rglob("*.csv")):
        rel = csv_file.relative_to(OUTPUT_DIR)
        parts = rel.parts
        source = parts[0] if len(parts) > 1 else "unknown"
        table = parts[1] if len(parts) > 2 else parts[-1].replace(".csv", "")
        manifest["tables"].append({
            "source":    source,
            "table":     table,
            "file":      str(rel),
            "full_path": str(csv_file.resolve()),
            "size_mb":   round(csv_file.stat().st_size / 1e6, 2),
            "rows_approx": "~" + str(
                round(csv_file.stat().st_size / 200)  # heurística ~200 bytes/fila
            ),
        })

    manifest_path = OUTPUT_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))
    log.info(f"Manifest escrito: {manifest_path}")
    return manifest_path


# ─────────────────────────────────────────────
# SCRIPT AUXILIAR: upload a GCS
# ─────────────────────────────────────────────

GCS_UPLOAD_SCRIPT = """\
#!/usr/bin/env bash
# upload_to_gcs.sh
# Sube todos los CSVs del directorio output/ a un bucket de GCS.
# Uso: bash upload_to_gcs.sh gs://mi-bucket/blooquality-datasets/
#
# Requiere: gcloud SDK autenticado con permisos Storage Object Creator

set -euo pipefail

BUCKET="${1:-gs://blooquality-datasets}"
SRC_DIR="./output"

echo "Subiendo CSVs de $SRC_DIR → $BUCKET"

# Subida paralela con 8 procesos simultáneos
find "$SRC_DIR" -name "*.csv" | \\
  xargs -P 8 -I{} bash -c '
    file="{}"
    rel="${file#./output/}"
    dest="'"$BUCKET"'/$rel"
    echo "  → $dest"
    gsutil -q cp "$file" "$dest"
  '

echo "Upload completo."

# Importar a Cloud SQL (PostgreSQL) tabla por tabla
# Requiere: Cloud SQL instance con Cloud Storage integration habilitada
# Ajusta INSTANCE, DATABASE, y el mapeo tabla→archivo según tu esquema

: <<'IMPORT_EXAMPLE'
gcloud sql import csv INSTANCE_NAME \\
  gs://mi-bucket/blooquality-datasets/edgar/sub/sub_part_0000.csv \\
  --database=DATABASE_NAME \\
  --table=edgar_sub \\
  --columns=adsh,cik,name,sic,countryba,stprba,cityba,zipba,former,quarter

# Para tablas grandes (>10M filas), importar part a part:
for f in $(gsutil ls gs://mi-bucket/blooquality-datasets/edgar/num/); do
  echo "Importando $f ..."
  gcloud sql import csv INSTANCE_NAME "$f" \\
    --database=DATABASE_NAME \\
    --table=edgar_num \\
    --quiet
done
IMPORT_EXAMPLE
"""

CLOUD_SQL_DDL = """\
-- cloud_sql_schema.sql
-- DDL para todas las tablas en Cloud SQL (PostgreSQL)
-- Ejecutar ANTES de importar los CSVs

-- ── SEC EDGAR ──────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS edgar_sub (
    adsh          TEXT PRIMARY KEY,
    cik           TEXT,
    name          TEXT,
    sic           SMALLINT,
    countryba     TEXT,
    stprba        TEXT,
    cityba        TEXT,
    zipba         TEXT,
    former        TEXT,
    changed       TEXT,
    afs           TEXT,
    wksi          TEXT,
    fye           TEXT,
    form          TEXT,
    period        TEXT,
    filed         DATE,
    accepted      TIMESTAMP,
    prevrpt       TEXT,
    detail        TEXT,
    instance      TEXT,
    nciks         SMALLINT,
    aciks         TEXT,
    quarter       TEXT
);

CREATE TABLE IF NOT EXISTS edgar_num (
    adsh          TEXT,
    tag           TEXT,
    version       TEXT,
    coreg         TEXT,
    ddate         TEXT,
    qtrs          SMALLINT,
    uom           TEXT,
    value         NUMERIC,
    footnote      TEXT,
    quarter       TEXT,
    PRIMARY KEY (adsh, tag, ddate, qtrs, coreg)
);

CREATE TABLE IF NOT EXISTS edgar_tag (
    tag           TEXT,
    version       TEXT,
    custom        TEXT,
    abstract      TEXT,
    datatype      TEXT,
    iord          TEXT,
    crdr          TEXT,
    tlabel        TEXT,
    doc           TEXT,
    quarter       TEXT,
    PRIMARY KEY (tag, version)
);

CREATE INDEX IF NOT EXISTS idx_edgar_sub_sic    ON edgar_sub(sic);
CREATE INDEX IF NOT EXISTS idx_edgar_sub_filed  ON edgar_sub(filed);
CREATE INDEX IF NOT EXISTS idx_edgar_num_adsh   ON edgar_num(adsh);
CREATE INDEX IF NOT EXISTS idx_edgar_num_tag    ON edgar_num(tag);


-- ── USASpending ────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS usaspending_contracts (
    unique_award_key              TEXT,
    award_id_piid                 TEXT,
    naics_code                    TEXT,
    naics_description             TEXT,
    recipient_name                TEXT,
    recipient_uei                 TEXT,
    recipient_country_code        TEXT,
    recipient_state_code          TEXT,
    period_of_performance_start   DATE,
    period_of_performance_end     DATE,
    federal_action_obligation     NUMERIC,
    base_and_all_options_value    NUMERIC,
    awarding_agency_name          TEXT,
    awarding_sub_agency_name      TEXT,
    awarding_office_name          TEXT,
    contract_award_type           TEXT,
    type_of_contract_pricing      TEXT,
    product_or_service_code       TEXT,
    fiscal_year                   SMALLINT
);

CREATE TABLE IF NOT EXISTS usaspending_assistance (
    unique_award_key              TEXT,
    award_id_fain                 TEXT,
    naics_code                    TEXT,
    recipient_name                TEXT,
    recipient_uei                 TEXT,
    recipient_state_code          TEXT,
    action_date                   DATE,
    federal_action_obligation     NUMERIC,
    total_obligated_amount        NUMERIC,
    awarding_agency_name          TEXT,
    assistance_type               TEXT,
    fiscal_year                   SMALLINT
);

CREATE INDEX IF NOT EXISTS idx_usas_contracts_naics ON usaspending_contracts(naics_code);
CREATE INDEX IF NOT EXISTS idx_usas_contracts_year  ON usaspending_contracts(fiscal_year);
CREATE INDEX IF NOT EXISTS idx_usas_assist_naics    ON usaspending_assistance(naics_code);


-- ── Contoso Retail DW ──────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS contoso_dimcustomer (
    customerkey       BIGINT PRIMARY KEY,
    geographykey      INT,
    customertype      TEXT,
    companyname       TEXT,
    firstname         TEXT,
    lastname          TEXT,
    emailaddress      TEXT,
    gender            TEXT,
    birthdate         DATE,
    yearlyincome      NUMERIC,
    totalchildren     SMALLINT,
    education         TEXT,
    occupation        TEXT,
    houseownerflag    BOOLEAN,
    numbercarsowned   SMALLINT
);

CREATE TABLE IF NOT EXISTS contoso_dimproduct (
    productkey        BIGINT PRIMARY KEY,
    productsubcategorykey INT,
    productname       TEXT,
    manufacturer      TEXT,
    unitcost          NUMERIC,
    unitprice         NUMERIC,
    availableforSaleDate DATE
);

CREATE TABLE IF NOT EXISTS contoso_factsales (
    saleskey          BIGINT,
    datekey           INT,
    channelkey        INT,
    storekey          INT,
    productkey        BIGINT,
    promotionkey      INT,
    customerkey       BIGINT,
    currencykey       INT,
    unitsold          INT,
    salesamount       NUMERIC,
    returnamount      NUMERIC,
    discountamount    NUMERIC,
    totalcost         NUMERIC
);

CREATE TABLE IF NOT EXISTS contoso_factinventory (
    inventorykey      BIGINT,
    datekey           INT,
    storekey          INT,
    productkey        BIGINT,
    unitcost          NUMERIC,
    onhandquantity    INT,
    onorderquantity   INT,
    safetystock       INT,
    minstock          INT,
    maxstock          INT,
    days_in_stock     INT
);

CREATE INDEX IF NOT EXISTS idx_contoso_sales_product  ON contoso_factsales(productkey);
CREATE INDEX IF NOT EXISTS idx_contoso_sales_customer ON contoso_factsales(customerkey);
CREATE INDEX IF NOT EXISTS idx_contoso_sales_date     ON contoso_factsales(datekey);
CREATE INDEX IF NOT EXISTS idx_contoso_inv_product    ON contoso_factinventory(productkey);


-- ── FDIC ───────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS fdic_institutions (
    cert          INT PRIMARY KEY,
    instname      TEXT,
    city          TEXT,
    stname        TEXT,
    stalp         CHAR(2),
    asset         NUMERIC,
    dep           NUMERIC,
    netinc        NUMERIC,
    intinc        NUMERIC,
    nonii         NUMERIC,
    roa           NUMERIC,
    roe           NUMERIC,
    lnlsnet       NUMERIC,
    rbct1         NUMERIC,
    numemp        INT,
    class         TEXT,
    charter       TEXT,
    active        TEXT,
    repdte        DATE,
    year          SMALLINT
);

CREATE TABLE IF NOT EXISTS fdic_financials (
    cert          INT,
    repdte        DATE,
    asset         NUMERIC,
    dep           NUMERIC,
    lnlsnet       NUMERIC,
    intinc        NUMERIC,
    eintexp       NUMERIC,
    nonii         NUMERIC,
    nonix         NUMERIC,
    netinc        NUMERIC,
    roa           NUMERIC,
    roe           NUMERIC,
    rbct1         NUMERIC,
    sc            NUMERIC,
    lnlsq         NUMERIC,
    intptexp      NUMERIC,
    nimblc        NUMERIC,
    year          SMALLINT,
    PRIMARY KEY (cert, repdte)
);

CREATE TABLE IF NOT EXISTS fdic_failures (
    cert          INT PRIMARY KEY,
    instname      TEXT,
    city          TEXT,
    stalp         CHAR(2),
    faildate      DATE,
    savr          TEXT,
    restype       TEXT,
    qbfdep        NUMERIC,
    qbfasset      NUMERIC,
    cost          NUMERIC,
    charter       TEXT
);

CREATE INDEX IF NOT EXISTS idx_fdic_fin_cert   ON fdic_financials(cert);
CREATE INDEX IF NOT EXISTS idx_fdic_fin_year   ON fdic_financials(year);


-- ── Instacart ──────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS instacart_orders (
    order_id               BIGINT PRIMARY KEY,
    user_id                INT,
    eval_set               TEXT,
    order_number           SMALLINT,
    order_dow              SMALLINT,
    order_hour_of_day      SMALLINT,
    days_since_prior_order NUMERIC
);

CREATE TABLE IF NOT EXISTS instacart_order_products (
    order_id               BIGINT,
    product_id             INT,
    add_to_cart_order      SMALLINT,
    reordered              SMALLINT,
    PRIMARY KEY (order_id, product_id)
);

CREATE TABLE IF NOT EXISTS instacart_products (
    product_id             INT PRIMARY KEY,
    product_name           TEXT,
    aisle_id               SMALLINT,
    department_id          SMALLINT
);

CREATE TABLE IF NOT EXISTS instacart_aisles (
    aisle_id               SMALLINT PRIMARY KEY,
    aisle                  TEXT
);

CREATE TABLE IF NOT EXISTS instacart_departments (
    department_id          SMALLINT PRIMARY KEY,
    department             TEXT
);

CREATE INDEX IF NOT EXISTS idx_inst_op_product ON instacart_order_products(product_id);
CREATE INDEX IF NOT EXISTS idx_inst_orders_user ON instacart_orders(user_id);
"""


def write_aux_scripts():
    upload_path = OUTPUT_DIR / "upload_to_gcs.sh"
    upload_path.write_text(GCS_UPLOAD_SCRIPT)
    upload_path.chmod(0o755)
    log.info(f"Script GCS escrito: {upload_path}")

    ddl_path = OUTPUT_DIR / "cloud_sql_schema.sql"
    ddl_path.write_text(CLOUD_SQL_DDL)
    log.info(f"DDL Cloud SQL escrito: {ddl_path}")


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

SOURCES = {
    "edgar":       download_edgar,
    "usaspending": download_usaspending,
    "contoso":     download_contoso,
    "fdic":        download_fdic,
    "instacart":   download_instacart,
}


def main():
    parser = argparse.ArgumentParser(
        description="Blooquality — Pipeline de descarga y preprocesamiento de datasets públicos"
    )
    parser.add_argument(
        "--sources", nargs="+",
        default=["all"],
        choices=list(SOURCES.keys()) + ["all"],
        help="Fuentes a procesar (default: all)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Mostrar qué se haría sin descargar ni escribir nada",
    )
    parser.add_argument(
        "--output-dir", default="./output",
        help="Directorio de salida para CSVs (default: ./output)",
    )
    parser.add_argument(
        "--download-dir", default="./downloads",
        help="Directorio de descarga de archivos raw (default: ./downloads)",
    )
    parser.add_argument(
        "--batch-size", type=int, default=10_000_000,
        help="Filas por partición CSV (default: 10,000,000)",
    )
    args = parser.parse_args()

    global OUTPUT_DIR, DOWNLOAD_DIR, BATCH_SIZE
    OUTPUT_DIR   = Path(args.output_dir)
    DOWNLOAD_DIR = Path(args.download_dir)
    BATCH_SIZE   = args.batch_size

    ensure_dirs(OUTPUT_DIR, DOWNLOAD_DIR)

    selected = list(SOURCES.keys()) if "all" in args.sources else args.sources

    log.info(f"Blooquality Dataset Pipeline — {datetime.utcnow().isoformat()}")
    log.info(f"Fuentes: {selected}")
    log.info(f"Output:  {OUTPUT_DIR.resolve()}")
    log.info(f"Batch:   {BATCH_SIZE:,} filas/archivo")
    log.info(f"Dry-run: {args.dry_run}")

    for source in selected:
        try:
            SOURCES[source](dry_run=args.dry_run)
        except Exception as e:
            log.error(f"Error en fuente '{source}': {e}", exc_info=True)

    if not args.dry_run:
        write_aux_scripts()
        write_manifest()

    log.info("Pipeline completado.")
    log.info(f"CSVs en:         {OUTPUT_DIR.resolve()}")
    log.info(f"Schema DDL en:   {OUTPUT_DIR / 'cloud_sql_schema.sql'}")
    log.info(f"Upload script:   {OUTPUT_DIR / 'upload_to_gcs.sh'}")
    log.info(f"Log completo:    ./pipeline.log")


if __name__ == "__main__":
    main()
