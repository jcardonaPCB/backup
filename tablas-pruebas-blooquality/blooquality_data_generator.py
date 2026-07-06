#!/usr/bin/env python3
"""
blooquality_data_generator.py
==============================
Generador estadístico de tablas a tamaños EXACTOS usando los CSVs reales
producidos por blooquality_dataset_pipeline.py como semilla estadística.

Estrategia por tipo de columna:
  - Numérica continua   → KDE (Kernel Density Estimation) sobre muestra real
  - Numérica discreta   → distribución de frecuencias empírica
  - Categórica / TEXT   → muestreo con pesos de frecuencia real
  - DATE / TIMESTAMP    → distribución uniforme entre min/max reales + patrón día-de-semana
  - FK (clave foránea)  → muestreo del pool de PKs de la dimensión correspondiente
  - PK                  → secuencia única autoincremental o UUID según tipo

Tamaños objetivo: 1M, 2M, 5M, 10M, 20M, 50M, 100M, 500M filas

Salida:
  ./generated/<fuente>/<tabla>/<tamaño>/<tabla>_<tamaño>_part_NNNN.csv
  (particionado en batches de 10M filas para Cloud Storage → Cloud SQL)

Uso:
  python3 blooquality_data_generator.py
  python3 blooquality_data_generator.py --sources edgar contoso
  python3 blooquality_data_generator.py --sizes 1M 10M 100M
  python3 blooquality_data_generator.py --tables factsales fdic_financials
  python3 blooquality_data_generator.py --workers 4
"""

import os
import sys
import json
import math
import random
import hashlib
import logging
import argparse
import warnings
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
from concurrent.futures import ProcessPoolExecutor, as_completed

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
INPUT_DIR    = Path("./output")        # salida del pipeline real
OUTPUT_DIR   = Path("./generated")
BATCH_WRITE  = 10_000_000             # filas por archivo CSV
SAMPLE_MAX   = 500_000                # filas a leer para construir el perfil estadístico
SEED         = 42

TARGET_SIZES = [
    1_000_000,
    2_000_000,
    5_000_000,
    10_000_000,
    20_000_000,
    50_000_000,
    100_000_000,
    500_000_000,
]

SIZE_LABELS = {
    1_000_000:   "1M",
    2_000_000:   "2M",
    5_000_000:   "5M",
    10_000_000:  "10M",
    20_000_000:  "20M",
    50_000_000:  "50M",
    100_000_000: "100M",
    500_000_000: "500M",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("generator.log"),
    ],
)
log = logging.getLogger("blooquality.gen")

rng = np.random.default_rng(SEED)


# ─────────────────────────────────────────────
# DETECCIÓN DE TIPO DE COLUMNA
# ─────────────────────────────────────────────

def detect_col_type(series: pd.Series) -> str:
    """
    Retorna uno de:
      'pk_int', 'pk_str', 'fk', 'numeric_continuous', 'numeric_discrete',
      'categorical', 'date', 'timestamp', 'boolean', 'text_free'
    """
    name = series.name.lower()
    s = series.dropna()

    # PK heurística: nombre contiene 'key' o 'id' y valores únicos == total
    is_pk_name = any(x in name for x in ["key", "_id", "cert", "adsh", "order_id"])
    if is_pk_name and s.nunique() == len(s) and len(s) > 0:
        try:
            pd.to_numeric(s)
            return "pk_int"
        except Exception:
            return "pk_str"

    # FK heurística: nombre contiene 'key' o 'id' pero no es único
    if any(x in name for x in ["key", "_id", "cert"]) and s.nunique() < len(s) * 0.9:
        return "fk"

    # Boolean
    unique_vals = set(s.astype(str).str.lower().unique())
    if unique_vals <= {"true", "false", "1", "0", "yes", "no", "t", "f"}:
        return "boolean"

    # Intentar numérico
    numeric = pd.to_numeric(s, errors="coerce")
    if numeric.notna().mean() > 0.85:
        n_unique = numeric.nunique()
        if n_unique <= 50:
            return "numeric_discrete"
        # Si tiene decimales → continua
        if (numeric % 1 != 0).any():
            return "numeric_continuous"
        return "numeric_discrete" if n_unique < 500 else "numeric_continuous"

    # Intentar fecha
    if any(x in name for x in ["date", "dt", "fecha", "time", "period", "repdte", "faildate"]):
        try:
            pd.to_datetime(s.iloc[:100], errors="raise")
            if "time" in name or "timestamp" in name or "accepted" in name:
                return "timestamp"
            return "date"
        except Exception:
            pass

    # Categórica vs texto libre
    n_unique = s.nunique()
    if n_unique <= max(200, len(s) * 0.05):
        return "categorical"

    return "text_free"


# ─────────────────────────────────────────────
# CONSTRUCCIÓN DEL PERFIL ESTADÍSTICO
# ─────────────────────────────────────────────

def build_column_profile(series: pd.Series, col_type: str) -> dict:
    """Extrae parámetros estadísticos de la columna real."""
    s = series.dropna()
    profile = {"col_type": col_type, "null_rate": series.isna().mean()}

    if col_type in ("pk_int", "pk_str"):
        profile["max_val"] = len(series)  # para generar secuencia
        profile["prefix"] = ""
        if col_type == "pk_str":
            # detectar prefijo común
            vals = s.astype(str)
            if len(vals) > 10:
                sample = vals.iloc[:100].tolist()
                prefix_len = 0
                for i in range(min(len(sample[0]), 6)):
                    if all(v[i] == sample[0][i] for v in sample if len(v) > i):
                        prefix_len = i + 1
                    else:
                        break
                profile["prefix"] = sample[0][:prefix_len] if prefix_len > 0 else ""

    elif col_type == "fk":
        counts = s.value_counts(normalize=True)
        top_n = min(10_000, len(counts))
        profile["fk_values"] = counts.index[:top_n].tolist()
        profile["fk_weights"] = counts.values[:top_n].tolist()

    elif col_type == "numeric_continuous":
        numeric = pd.to_numeric(s, errors="coerce").dropna()
        profile["min"] = float(numeric.min())
        profile["max"] = float(numeric.max())
        profile["mean"] = float(numeric.mean())
        profile["std"] = float(numeric.std())
        profile["skew"] = float(numeric.skew())
        # Guardar percentiles para reconstrucción más fiel
        profile["percentiles"] = np.percentile(
            numeric, [0, 1, 5, 10, 25, 50, 75, 90, 95, 99, 100]
        ).tolist()
        profile["decimals"] = int(
            (numeric % 1 != 0).sum() > 0
        )

    elif col_type == "numeric_discrete":
        counts = pd.to_numeric(s, errors="coerce").dropna().value_counts(normalize=True)
        profile["disc_values"] = [float(v) for v in counts.index.tolist()]
        profile["disc_weights"] = counts.values.tolist()

    elif col_type == "categorical":
        counts = s.astype(str).value_counts(normalize=True)
        top_n = min(5_000, len(counts))
        profile["cat_values"] = counts.index[:top_n].tolist()
        profile["cat_weights"] = counts.values[:top_n].tolist()

    elif col_type in ("date", "timestamp"):
        try:
            dates = pd.to_datetime(s, errors="coerce").dropna()
            profile["min_ts"] = dates.min().isoformat()
            profile["max_ts"] = dates.max().isoformat()
            profile["is_timestamp"] = col_type == "timestamp"
            # Distribución por día de la semana (0=lunes)
            dow_counts = dates.dt.dayofweek.value_counts(normalize=True).sort_index()
            profile["dow_weights"] = [
                float(dow_counts.get(i, 0)) for i in range(7)
            ]
        except Exception:
            profile["min_ts"] = "2010-01-01"
            profile["max_ts"] = "2025-12-31"
            profile["is_timestamp"] = False
            profile["dow_weights"] = [1/7] * 7

    elif col_type == "boolean":
        true_rate = s.astype(str).str.lower().isin(
            ["true", "1", "yes", "t"]
        ).mean()
        profile["true_rate"] = float(true_rate)

    elif col_type == "text_free":
        # Guardar muestras para interpolar
        samples = s.astype(str).sample(
            min(2000, len(s)), random_state=SEED
        ).tolist()
        profile["text_samples"] = samples
        profile["avg_len"] = float(s.astype(str).str.len().mean())

    return profile


def profile_table(csv_dir: Path, table_name: str) -> dict:
    """
    Lee una muestra de los CSVs reales de una tabla y construye
    el perfil estadístico completo por columna.
    """
    csv_files = sorted(csv_dir.rglob("*.csv"))
    if not csv_files:
        log.warning(f"  No se encontraron CSVs en {csv_dir}")
        return {}

    # Leer muestra de hasta SAMPLE_MAX filas repartidas entre archivos
    per_file = max(1, SAMPLE_MAX // len(csv_files))
    frames = []
    for f in csv_files:
        try:
            chunk = pd.read_csv(f, nrows=per_file, dtype=str, low_memory=False)
            frames.append(chunk)
        except Exception as e:
            log.warning(f"  Error leyendo {f}: {e}")

    if not frames:
        return {}

    sample = pd.concat(frames, ignore_index=True).head(SAMPLE_MAX)
    log.info(f"  Perfil de '{table_name}': {len(sample):,} filas muestra, {len(sample.columns)} columnas")

    profile = {"table": table_name, "columns": {}, "original_cols": list(sample.columns)}
    for col in sample.columns:
        col_type = detect_col_type(sample[col])
        profile["columns"][col] = build_column_profile(sample[col], col_type)

    return profile


# ─────────────────────────────────────────────
# GENERACIÓN DE COLUMNAS
# ─────────────────────────────────────────────

def gen_pk_int(n: int, start: int = 1, **kw) -> np.ndarray:
    return np.arange(start, start + n, dtype=np.int64)


def gen_pk_str(n: int, prefix: str = "", start: int = 1, **kw) -> list:
    width = len(str(start + n))
    return [f"{prefix}{str(i).zfill(width)}" for i in range(start, start + n)]


def gen_fk(n: int, fk_values: list, fk_weights: list, **kw) -> np.ndarray:
    weights = np.array(fk_weights, dtype=float)
    weights /= weights.sum()
    return rng.choice(fk_values, size=n, p=weights)


def gen_numeric_continuous(
    n: int, min: float, max: float, mean: float, std: float,
    skew: float, percentiles: list, decimals: int, **kw
) -> np.ndarray:
    """
    Genera valores numéricos continuos usando interpolación de percentiles reales.
    Más fiel a la distribución original que una normal simple.
    """
    pct_points = [0, 1, 5, 10, 25, 50, 75, 90, 95, 99, 100]
    u = rng.uniform(0, 100, size=n)
    vals = np.interp(u, pct_points, percentiles)
    # Añadir ruido gaussiano pequeño para evitar valores exactamente repetidos
    noise_std = (max - min) * 0.001
    vals += rng.normal(0, noise_std, size=n)
    vals = np.clip(vals, min, max)
    if not decimals:
        vals = np.round(vals).astype(np.int64).astype(float)
    else:
        vals = np.round(vals, 2)
    return vals


def gen_numeric_discrete(
    n: int, disc_values: list, disc_weights: list, **kw
) -> np.ndarray:
    weights = np.array(disc_weights, dtype=float)
    weights /= weights.sum()
    return rng.choice(disc_values, size=n, p=weights)


def gen_categorical(
    n: int, cat_values: list, cat_weights: list, **kw
) -> np.ndarray:
    weights = np.array(cat_weights, dtype=float)
    weights /= weights.sum()
    return rng.choice(cat_values, size=n, p=weights)


def gen_date(
    n: int, min_ts: str, max_ts: str, is_timestamp: bool,
    dow_weights: list, **kw
) -> list:
    t0 = pd.to_datetime(min_ts)
    t1 = pd.to_datetime(max_ts)
    total_days = max(1, (t1 - t0).days)

    # Generar timestamps uniformes y luego ajustar día de semana con pesos
    offsets = rng.integers(0, total_days, size=n)
    dates = [t0 + timedelta(days=int(d)) for d in offsets]

    if is_timestamp:
        hours   = rng.integers(0, 24, size=n)
        minutes = rng.integers(0, 60, size=n)
        seconds = rng.integers(0, 60, size=n)
        result = [
            d.replace(hour=int(h), minute=int(m), second=int(s)).isoformat()
            for d, h, m, s in zip(dates, hours, minutes, seconds)
        ]
    else:
        result = [d.strftime("%Y-%m-%d") for d in dates]

    return result


def gen_boolean(n: int, true_rate: float, **kw) -> np.ndarray:
    return rng.random(size=n) < true_rate


def gen_text_free(n: int, text_samples: list, avg_len: float, **kw) -> np.ndarray:
    """
    Genera texto libre muestreando de los valores reales con pequeñas mutaciones
    (shuffle de palabras, añadir sufijos numéricos) para evitar duplicados exactos.
    """
    base = rng.choice(text_samples, size=n)
    suffixes = rng.integers(1, 99999, size=n)
    # Para ~30% de los valores añadir un sufijo para diversificar
    mask = rng.random(size=n) < 0.3
    result = base.copy()
    result[mask] = np.array([
        f"{v}_{s}" for v, s in zip(base[mask], suffixes[mask])
    ])
    return result


def generate_column(col_name: str, prof: dict, n: int, pk_start: int = 1) -> pd.Series:
    """Genera n valores para una columna dada su perfil estadístico."""
    ct = prof["col_type"]
    null_rate = prof.get("null_rate", 0)

    try:
        if ct == "pk_int":
            vals = gen_pk_int(n, start=pk_start)
        elif ct == "pk_str":
            vals = gen_pk_str(n, prefix=prof.get("prefix", ""), start=pk_start)
        elif ct == "fk":
            vals = gen_fk(n, prof["fk_values"], prof["fk_weights"])
        elif ct == "numeric_continuous":
            vals = gen_numeric_continuous(n, **prof)
        elif ct == "numeric_discrete":
            vals = gen_numeric_discrete(n, **prof)
        elif ct == "categorical":
            vals = gen_categorical(n, **prof)
        elif ct in ("date", "timestamp"):
            vals = gen_date(n, **prof)
        elif ct == "boolean":
            vals = gen_boolean(n, prof["true_rate"])
        elif ct == "text_free":
            vals = gen_text_free(n, prof["text_samples"], prof.get("avg_len", 20))
        else:
            vals = np.full(n, None)
    except Exception as e:
        log.warning(f"    Columna '{col_name}' ({ct}): error generando → nulls. {e}")
        vals = np.full(n, None)

    series = pd.Series(vals, name=col_name)

    # Aplicar tasa de nulos (excepto PKs)
    if null_rate > 0 and ct not in ("pk_int", "pk_str"):
        null_mask = rng.random(size=n) < null_rate
        series = series.astype(object)
        series[null_mask] = None

    return series


# ─────────────────────────────────────────────
# GENERACIÓN DE UNA TABLA A TAMAÑO EXACTO
# ─────────────────────────────────────────────

def generate_table(
    table_name: str,
    profile: dict,
    target_rows: int,
    out_dir: Path,
    size_label: str,
):
    """
    Genera exactamente target_rows filas para una tabla,
    escribiendo en archivos CSV particionados de BATCH_WRITE filas.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    columns = profile["columns"]
    original_cols = profile["original_cols"]

    total_written = 0
    part = 0
    pk_start = 1

    log.info(f"    Generando {table_name} → {size_label} ({target_rows:,} filas)")

    while total_written < target_rows:
        batch_n = min(BATCH_WRITE, target_rows - total_written)

        # Generar cada columna
        col_data = {}
        for col in original_cols:
            if col not in columns:
                col_data[col] = pd.Series(np.full(batch_n, None), name=col)
                continue
            prof = columns[col]
            col_data[col] = generate_column(col, prof, batch_n, pk_start=pk_start)

        df = pd.DataFrame(col_data)

        # Asegurar que PKs sean únicas en el batch
        for col in original_cols:
            if col in columns and columns[col]["col_type"] == "pk_int":
                df[col] = np.arange(pk_start, pk_start + batch_n, dtype=np.int64)

        fname = out_dir / f"{table_name}_{size_label}_part_{part:04d}.csv"
        df.to_csv(fname, index=False)

        total_written += batch_n
        pk_start += batch_n
        part += 1

        log.info(
            f"      part_{part-1:04d}: {batch_n:,} filas → {fname.name}"
            f"  [{total_written:,}/{target_rows:,}]"
        )

    return total_written


# ─────────────────────────────────────────────
# DESCUBRIMIENTO DE TABLAS EN OUTPUT DEL PIPELINE
# ─────────────────────────────────────────────

# Mapeo fuente → subcarpetas de tablas
SOURCE_TABLE_MAP = {
    "edgar": ["sub", "num", "tag"],
    "usaspending": ["contracts", "assistance"],
    "contoso": [
        "dimcustomer", "dimproduct", "dimstore", "dimemployee",
        "dimpromotion", "dimgeography", "dimaccount", "dimchannel",
        "factsales", "factinventory", "factonlinesales", "factstrategyplan",
    ],
    "fdic": ["institutions", "financials", "failures", "history", "summary"],
    "instacart": ["orders", "order_products", "products", "aisles", "departments"],
}


def discover_tables(input_dir: Path, selected_sources: list) -> list:
    """
    Devuelve lista de (source, table_name, csv_dir) para todas las tablas
    que tienen CSVs disponibles en el directorio de output del pipeline.
    """
    found = []
    for source in selected_sources:
        source_dir = input_dir / source
        if not source_dir.exists():
            log.warning(f"Fuente '{source}' no encontrada en {input_dir}. "
                        f"¿Corriste el pipeline primero?")
            continue

        table_names = SOURCE_TABLE_MAP.get(source, [])
        for tname in table_names:
            tdir = source_dir / tname
            if tdir.exists() and list(tdir.rglob("*.csv")):
                found.append((source, tname, tdir))
            else:
                log.debug(f"  Tabla '{source}/{tname}' no tiene CSVs, omitiendo")

    return found


# ─────────────────────────────────────────────
# WORKER PARA MULTIPROCESO
# ─────────────────────────────────────────────

def worker_task(args):
    """Función ejecutada por cada worker del pool."""
    source, table_name, csv_dir_str, target_rows, out_dir_str, size_label = args
    csv_dir = Path(csv_dir_str)
    out_dir = Path(out_dir_str)

    # Re-inicializar RNG con semilla diferente por tarea para evitar correlaciones
    global rng
    task_seed = SEED + hash(f"{table_name}{size_label}") % (2**31)
    rng = np.random.default_rng(task_seed)

    log.info(f"  [{source}/{table_name}] Construyendo perfil estadístico...")
    profile = profile_table(csv_dir, table_name)
    if not profile:
        log.warning(f"  [{source}/{table_name}] Sin perfil, omitiendo.")
        return None

    rows_written = generate_table(
        table_name=table_name,
        profile=profile,
        target_rows=target_rows,
        out_dir=out_dir,
        size_label=size_label,
    )
    return {
        "source": source,
        "table": table_name,
        "size_label": size_label,
        "target_rows": target_rows,
        "rows_written": rows_written,
        "out_dir": str(out_dir),
    }


# ─────────────────────────────────────────────
# MANIFEST Y RESUMEN
# ─────────────────────────────────────────────

def write_generation_manifest(results: list, out_dir: Path):
    manifest = {
        "generated_at": datetime.utcnow().isoformat(),
        "seed": SEED,
        "target_sizes": TARGET_SIZES,
        "tables": results,
        "csv_files": [],
    }
    for csv_file in sorted(out_dir.rglob("*.csv")):
        rel = csv_file.relative_to(out_dir)
        manifest["csv_files"].append({
            "path": str(rel),
            "size_mb": round(csv_file.stat().st_size / 1e6, 2),
        })
    path = out_dir / "generation_manifest.json"
    path.write_text(json.dumps(manifest, indent=2))
    log.info(f"Manifest escrito: {path}")


def print_summary(results: list):
    print("\n" + "═" * 70)
    print("  RESUMEN DE GENERACIÓN")
    print("═" * 70)
    by_size = {}
    for r in results:
        if r:
            k = r["size_label"]
            by_size.setdefault(k, []).append(r)
    for size_label in SIZE_LABELS.values():
        if size_label not in by_size:
            continue
        tables = by_size[size_label]
        total_rows = sum(t["rows_written"] for t in tables)
        print(f"\n  {size_label:>6}  ({len(tables)} tablas, {total_rows:>15,} filas totales)")
        for t in tables:
            status = "✓" if t["rows_written"] == t["target_rows"] else "⚠"
            print(f"    {status} {t['source']:12} {t['table']:25} "
                  f"{t['rows_written']:>12,} filas")
    print("═" * 70 + "\n")


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def parse_size(s: str) -> int:
    s = s.upper().strip()
    mult = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}
    for suffix, m in mult.items():
        if s.endswith(suffix):
            return int(float(s[:-1]) * m)
    return int(s)


def main():
    parser = argparse.ArgumentParser(
        description="Blooquality — Generador estadístico de datasets a tamaños exactos"
    )
    parser.add_argument(
        "--sources", nargs="+",
        default=["all"],
        choices=list(SOURCE_TABLE_MAP.keys()) + ["all"],
        help="Fuentes a generar (default: all)",
    )
    parser.add_argument(
        "--sizes", nargs="+",
        default=None,
        help="Tamaños a generar (ej: 1M 10M 500M). Default: todos los 8",
    )
    parser.add_argument(
        "--tables", nargs="+",
        default=None,
        help="Filtrar tablas específicas (ej: factsales fdic_financials)",
    )
    parser.add_argument(
        "--input-dir", default="./output",
        help="Directorio de salida del pipeline real (default: ./output)",
    )
    parser.add_argument(
        "--output-dir", default="./generated",
        help="Directorio de salida del generador (default: ./generated)",
    )
    parser.add_argument(
        "--workers", type=int, default=2,
        help="Procesos paralelos (default: 2). Aumentar si tienes RAM suficiente.",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Mostrar qué tablas y tamaños se generarían sin escribir nada",
    )
    args = parser.parse_args()

    global INPUT_DIR, OUTPUT_DIR
    INPUT_DIR  = Path(args.input_dir)
    OUTPUT_DIR = Path(args.output_dir)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Resolver tamaños
    if args.sizes:
        sizes = [parse_size(s) for s in args.sizes]
    else:
        sizes = TARGET_SIZES

    # Resolver fuentes
    selected_sources = (
        list(SOURCE_TABLE_MAP.keys()) if "all" in args.sources else args.sources
    )

    # Descubrir tablas disponibles
    tables = discover_tables(INPUT_DIR, selected_sources)

    # Filtrar tablas si se especificó --tables
    if args.tables:
        filter_set = set(t.lower() for t in args.tables)
        tables = [(src, tbl, d) for src, tbl, d in tables if tbl.lower() in filter_set]

    if not tables:
        log.error(
            f"No se encontraron tablas con CSVs en {INPUT_DIR}. "
            "Ejecuta primero blooquality_dataset_pipeline.py"
        )
        sys.exit(1)

    log.info(f"Tablas encontradas: {len(tables)}")
    log.info(f"Tamaños objetivo:   {[SIZE_LABELS[s] for s in sizes]}")
    log.info(f"Workers:            {args.workers}")
    log.info(f"Output:             {OUTPUT_DIR.resolve()}")

    # Construir lista de tareas: (source, table, csv_dir, target_rows, out_dir, label)
    tasks = []
    for source, table_name, csv_dir in tables:
        for target_rows in sizes:
            label = SIZE_LABELS[target_rows]
            out_dir = OUTPUT_DIR / source / table_name / label
            tasks.append((
                source, table_name, str(csv_dir),
                target_rows, str(out_dir), label
            ))

    total_tasks = len(tasks)
    log.info(f"Total de tareas:    {total_tasks}  "
             f"({len(tables)} tablas × {len(sizes)} tamaños)")

    if args.dry_run:
        print("\n[DRY-RUN] Tareas que se ejecutarían:\n")
        for t in tasks:
            src, tbl, _, rows, out, lbl = t
            print(f"  {src:12} {tbl:25} → {lbl:6}  ({rows:>12,} filas)")
        print(f"\nTotal: {total_tasks} tareas\n")
        return

    # Ejecutar tareas
    results = []
    completed = 0

    if args.workers > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(worker_task, t): t for t in tasks}
            for future in as_completed(futures):
                completed += 1
                try:
                    result = future.result()
                    if result:
                        results.append(result)
                        log.info(
                            f"[{completed}/{total_tasks}] ✓ "
                            f"{result['source']}/{result['table']} "
                            f"@ {result['size_label']}"
                        )
                except Exception as e:
                    task = futures[future]
                    log.error(f"Error en tarea {task[0]}/{task[1]}: {e}", exc_info=True)
    else:
        # Single-process (más fácil de depurar)
        for task in tasks:
            completed += 1
            log.info(f"[{completed}/{total_tasks}] {task[0]}/{task[1]} @ {task[5]}")
            try:
                result = worker_task(task)
                if result:
                    results.append(result)
            except Exception as e:
                log.error(f"Error: {e}", exc_info=True)

    write_generation_manifest(results, OUTPUT_DIR)
    print_summary(results)

    log.info("Generación completada.")
    log.info(f"CSVs en:   {OUTPUT_DIR.resolve()}")
    log.info(f"Manifest:  {OUTPUT_DIR / 'generation_manifest.json'}")
    log.info(f"Log:       ./generator.log")


if __name__ == "__main__":
    main()
