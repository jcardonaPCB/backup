#!/usr/bin/env python3
"""
Perfilador de datos de producción — DAMA-DMBOK2 aligned
Migrado de PyDeequ a: Cuallee + SodaCore + PySpark nativo

Cobertura DAMA (Chapter 13):
  - Completeness    → null_count / record_count: proporción de valores no-nulos.
  - Uniqueness      → distinct_count / non_null_count: proporción de valores no-nulos que son únicos.
  - Validity        → strings: legit_ratio (non-empty after trim); float: 1−nan_rate; int/date/bool: 1.0
  - Timeliness      → % de fechas dentro de ventana TIMEDELTA_HOURS (default 48h); solo date/timestamp.
  - Reasonability   → 1 − outlier_rate (Tukey IQR x1.5); numéricos y fechas con IQR > 0.
  - Consistency     → strings: ratio patrón estructural dominante (A/0); numéricos/fechas via SodaCore.
  - Integrity       → SodaCore: reference checks en YAML
  - Accuracy        → requiere fuente externa (fuera de scope)
"""

import math
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window
from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

from app.config.database_config import DatabaseConfig
from app.utils.logger import logger

# Clasificación de tipos Spark por familia
NUMERIC_TYPES = {"int", "bigint", "long", "double", "float", "decimal", "integer", "short", "tinyint"}
FLOAT_TYPES   = {"float", "double"}
DATE_TYPES    = {"date", "timestamp"}
STRING_TYPES  = {"string"}
TARGET_SCHEMA = "bq_results"
TIMEDELTA_HOURS    = int(os.getenv("TIMEDELTA",            "48"))      # horas para is_fresh
JDBC_PARTITION_ROWS = int(os.getenv("JDBC_PARTITION_ROWS", "500000"))  # filas objetivo por partición
JDBC_MAX_PARTITIONS = int(os.getenv("JDBC_MAX_PARTITIONS", "16"))      # tope duro de particiones


def _to_float(v) -> float | None:
    """Convierte Decimal / int / float a float Python. Devuelve None si v es None."""
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


class TokenManager:
    """Collects Kubernetes/cgroup resource metrics for job cost reporting."""

    @staticmethod
    def _read_cgroup_int(paths: list[str]) -> int | None:
        for path in paths:
            try:
                with open(path) as f:
                    val = f.read().strip()
                    if val and val != "max":
                        return int(val)
            except (OSError, ValueError):
                continue
        return None

    @staticmethod
    def _cpu_millicore_seconds() -> int:
        # cgroup v2: usage_usec is cumulative CPU in microseconds → millicore·s = µs / 1000
        try:
            with open("/sys/fs/cgroup/cpu.stat") as f:
                for line in f:
                    if line.startswith("usage_usec"):
                        return int(line.split()[1]) // 1000
        except OSError:
            pass
        # cgroup v1: cpuacct.usage in nanoseconds → millicore·s = ns / 1_000_000
        val = TokenManager._read_cgroup_int(["/sys/fs/cgroup/cpuacct/cpuacct.usage"])
        if val is not None:
            return val // 1_000_000
        # psutil fallback
        try:
            import psutil
            cpu = psutil.Process().cpu_times()
            return int((cpu.user + cpu.system) * 1000)
        except Exception:
            return 0

    @staticmethod
    def _mem_bytes() -> int:
        val = TokenManager._read_cgroup_int([
            "/sys/fs/cgroup/memory.current",             # cgroup v2
            "/sys/fs/cgroup/memory/memory.usage_in_bytes",  # cgroup v1
        ])
        if val is not None:
            return val
        try:
            import psutil
            return psutil.Process().memory_info().rss
        except Exception:
            return 0

    @staticmethod
    def _process_duration_seconds() -> int:
        try:
            import psutil
            return int(time.time() - psutil.Process().create_time())
        except Exception:
            return 0

    @staticmethod
    def job_cost_data(job_name: str, run_id: str) -> dict:
        duration_s = TokenManager._process_duration_seconds() #duration in seconds
        cpu_ms     = TokenManager._cpu_millicore_seconds() #cpu_miliseconds
        mem_mib_s  = (TokenManager._mem_bytes() // (1024 * 1024)) * duration_s #memory_milibites_seconds

        return {
            "jobType": "PROFILING",
            "jobName": job_name,
            "runId":   run_id,
            "costData": {
                "cpuMillicoreSeconds": cpu_ms,
                "memMibSeconds":       mem_mib_s,
                "durationSeconds":     duration_s,
            },
        }


class SecretManager:
    """Manejo de secretos del cluster (Kubernetes)"""

    @staticmethod
    def get_secret(secret_name: str) -> str:
        secret_value = os.getenv(secret_name)
        if secret_value:
            return secret_value

        b64_secret = os.getenv(f"{secret_name}_B64")
        if b64_secret:
            import base64
            try:
                return base64.b64decode(b64_secret).decode("utf-8")
            except Exception:
                pass

        raise ValueError(f"No se pudo obtener el secreto: {secret_name}")


class ProductionDataProfiler:
    """
    Perfilador de datos alineado con DAMA-DMBOK2 Chapter 13.

    Arquitectura de 3 capas:
      1. PySpark nativo  → estadísticos descriptivos (Reasonability)
      2. Cuallee         → checks automáticos sin configuración (5 dimensiones DAMA)
      3. SodaCore        → reglas de negocio YAML + Integrity referencial
    """

    def __init__(self, spark: SparkSession, db_config: DatabaseConfig):
        self.spark = spark
        self.db_config = db_config

        self._partition_rows = JDBC_PARTITION_ROWS
        self._max_partitions = JDBC_MAX_PARTITIONS

        if db_config.user is None or db_config.password is None:
            # Cloud SQL IAM connector
            self.__jdbc_url = (
                f"jdbc:postgresql://google/{db_config.name}"
                f"?cloudSqlInstance={db_config.host}"
                f"&socketFactory=com.google.cloud.sql.postgres.SocketFactory"
                f"&enableIamAuth=true"
                f"&sslmode=disable"
            )
            self.__db_properties = {
                "user": os.environ["DB_IAM_USER"],
                "driver": "org.postgresql.Driver",
                "fetchsize": "50000",
                "queryTimeout": "300",
            }
            self._pg8000_dsn = None  # IAM mode: no direct connection available
        else:
            self.__jdbc_url = f"jdbc:postgresql://{db_config.host}/{db_config.name}"
            self.__db_properties = {
                "user": db_config.user,
                "password": db_config.password,
                "driver": "org.postgresql.Driver",
                "sslmode": "require",
                "stringtype": "unspecified",
                "ApplicationName": "DataProfiling-Blooquality",
                "fetchsize": "50000",
                "queryTimeout": "300",
            }
            self._pg8000_dsn = {
                "host": db_config.host,
                "port": db_config.port,
                "database": db_config.name,
                "user": db_config.user,
                "password": db_config.password,
            }

    # ─────────────────────────────────────────────────────────────────────────
    # Carga de datos
    # ─────────────────────────────────────────────────────────────────────────

    def _query_partition_bounds(self, table_name: str) -> dict | None:
        """Pre-query via pg8000 para descubrir parámetros de particionamiento JDBC.

        Retorna dict con partition_column/lower_bound/upper_bound/num_partitions,
        o None para hacer un read de una sola partición (Cloud SQL IAM, tablas
        pequeñas, tablas sin columna entera, o cualquier fallo de conexión).
        """
        if not getattr(self, "_pg8000_dsn", None):
            return None  # Cloud SQL IAM: sin conexión directa disponible

        schema, table = table_name.split(".", 1) if "." in table_name else ("public", table_name)
        import math
        import pg8000.native
        try:
            conn = pg8000.native.Connection(**self._pg8000_dsn)
            try:
                rows = conn.run(
                    """SELECT column_name FROM information_schema.columns
                       WHERE table_schema=:schema AND table_name=:table
                         AND data_type IN ('integer','bigint','smallint')
                       ORDER BY ordinal_position LIMIT 1""",
                    schema=schema, table=table,
                )
                if not rows:
                    return None
                col = rows[0][0]
                result = conn.run(
                    f'SELECT MIN("{col}"), MAX("{col}"), COUNT(*) FROM "{schema}"."{table}"'
                )
                min_val, max_val, count = result[0]
                if min_val is None or count == 0:
                    return None
                num_parts = max(1, min(self._max_partitions,
                                      math.ceil(count / self._partition_rows)))
                if num_parts == 1:
                    return None  # tabla pequeña: una partición es suficiente
                return {
                    "partition_column": col,
                    "lower_bound": int(min_val),
                    "upper_bound": int(max_val) + 1,  # +1 asegura que el último row cae en el último bucket
                    "num_partitions": num_parts,
                }
            finally:
                conn.close()
        except Exception as e:
            logger.warning(f"Auto-partition bounds query failed para {table_name}: {e}")
            return None

    def load_source_data(self, source_table: str, sample_fraction: float = 1.0) -> Tuple[Any, int]:
        """Carga datos desde PostgreSQL con sampling opcional y auto-particionamiento JDBC."""
        logger.info(f"Cargando datos de tabla: {source_table}")
        try:
            if sample_fraction < 1.0:
                query = (
                    f"(SELECT * FROM {source_table} "
                    f"TABLESAMPLE BERNOULLI ({sample_fraction * 100})) as sample_data"
                )
            else:
                query = f"(SELECT * FROM {source_table}) as full_data"

            bounds = self._query_partition_bounds(source_table)
            if bounds:
                logger.debug(
                    f"Auto-partitioning {source_table} sobre '{bounds['partition_column']}' "
                    f"en {bounds['num_partitions']} particiones "
                    f"[{bounds['lower_bound']}, {bounds['upper_bound']})"
                )
                df = self.spark.read.jdbc(
                    url=self.__jdbc_url,
                    table=query,
                    column=bounds["partition_column"],
                    lowerBound=bounds["lower_bound"],
                    upperBound=bounds["upper_bound"],
                    numPartitions=bounds["num_partitions"],
                    properties=self.__db_properties,
                )
            else:
                df = self.spark.read.jdbc(
                    url=self.__jdbc_url, table=query, properties=self.__db_properties
                )

            df.cache()
            record_count = df.count()

            logger.info(f"Datos cargados: {record_count:,} registros, {len(df.columns)} columnas")

            if record_count == 0:
                raise ValueError(f"La tabla {source_table} está vacía o no existe")

            return df, record_count

        except Exception as e:
            logger.error(f"Error cargando datos de {source_table}: {str(e)}")
            raise

    # ─────────────────────────────────────────────────────────────────────────
    # Pipeline principal
    # ─────────────────────────────────────────────────────────────────────────

    def run_profiling(self, df, table_name: str, record_count: int | None = None) -> Dict[str, Any]:
        """
        Ejecuta perfilado completo DAMA-aligned (3 capas):
          1. Estadísticos descriptivos via PySpark nativo  (5 acciones Spark)
             + Correlaciones Pearson inter-columna         (1 acción Spark)
          2. Métricas DAMA derivadas de Capa 1             (0 acciones Spark)
          3. Reglas de negocio + Integrity via SodaCore    (1 acción Spark)

        record_count: si se pasa desde load_source_data evita un df.count() duplicado.
        """
        run_id = str(uuid.uuid4())
        logger.info(f"Ejecutando perfilado DAMA para: {table_name} [run_id={run_id}]")
        if record_count is None:
            record_count = df.count()

        # Capa 1 — Estadísticos descriptivos (5 acciones Spark)
        logger.info("Capa 1/3 — Estadísticos descriptivos (PySpark)...")
        column_profiles = self._compute_statistics(df, record_count)

        # Correlaciones Pearson entre columnas numéricas (1 acción Spark adicional)
        correlation_pairs = self._compute_correlations(df)
        if correlation_pairs:
            logger.info(f"  Correlaciones: {len(correlation_pairs)} pares con |r| ≥ 0.5")

        # Capa 2 — Métricas DAMA derivadas sin coste extra de Spark
        logger.info("Capa 2/3 — Métricas DAMA (derivadas, 0 acciones Spark)...")
        analysis_metrics: Dict[str, Any] = self._run_cuallee_checks(column_profiles, record_count)

        # Capa 3 — Reglas de negocio + Integrity (SodaCore)
        logger.info("Capa 3/3 — Reglas de negocio + Integrity (SodaCore)...")
        soda_metrics = self._run_soda_checks(df, table_name)
        analysis_metrics.update(soda_metrics)

        logger.info(
            f"Perfilado completado: {len(column_profiles)} columnas, "
            f"{len(analysis_metrics)} métricas totales, "
            f"{len(soda_metrics)} métricas SodaCore"
        )

        return {
            "run_id": run_id,
            "table_name": table_name,
            "record_count": record_count,
            "column_count": len(column_profiles),
            "profiling_timestamp": datetime.now(timezone.utc).isoformat(),
            "column_profiles": column_profiles,
            "analysis_metrics": analysis_metrics,
            "correlation_pairs": correlation_pairs,
        }

    # ─────────────────────────────────────────────────────────────────────────
    # Capa 1: Estadísticos descriptivos (PySpark nativo)
    # ─────────────────────────────────────────────────────────────────────────

    def _compute_statistics(self, df, record_count: int) -> Dict[str, Any]:
        """
        Calcula estadísticos por columna en 4 acciones Spark (antes: 7).
        Dimensión DAMA: Reasonability
        """
        dtypes = dict(df.dtypes)
        columns = df.columns
        numeric_cols = [c for c, t in dtypes.items() if t.lower().split("(")[0] in NUMERIC_TYPES]
        float_cols   = {c for c, t in dtypes.items() if t.lower().split("(")[0] in FLOAT_TYPES}
        date_cols    = [c for c, t in dtypes.items() if t.lower() in DATE_TYPES]
        string_cols  = [c for c, t in dtypes.items() if t.lower() in STRING_TYPES]

        # ── Acción 1: null counts + distinct counts (fusión de Pasadas 1 y 2) ──
        # Aliases indexados para evitar colisión cuando dos columnas tengan el mismo nombre base.
        null_exprs = [F.count(F.when(F.isnull(c), 1)).alias(f"__n{i}") for i, c in enumerate(columns)]
        dist_exprs = [F.countDistinct(c).alias(f"__d{i}")               for i, c in enumerate(columns)]
        _r1 = df.select(null_exprs + dist_exprs).collect()[0].asDict()
        null_counts     = {c: _r1[f"__n{i}"] or 0 for i, c in enumerate(columns)}
        distinct_counts = {c: _r1[f"__d{i}"] or 0 for i, c in enumerate(columns)}

        # ── Acción 2: stats numéricos + stats de fechas (fusión de Pasadas 3 y 4) ──
        stat_exprs = []
        for c in numeric_cols:
            stat_exprs += [
                F.min(F.col(c).cast("double")).alias(f"{c}__min"),
                F.max(F.col(c).cast("double")).alias(f"{c}__max"),
                F.avg(F.col(c).cast("double")).alias(f"{c}__mean"),
                F.stddev(F.col(c).cast("double")).alias(f"{c}__stddev"),
                F.sum(F.col(c).cast("double")).alias(f"{c}__sum"),
                F.percentile_approx(F.col(c).cast("double"), 0.25).alias(f"{c}__q1"),
                F.percentile_approx(F.col(c).cast("double"), 0.50).alias(f"{c}__median"),
                F.percentile_approx(F.col(c).cast("double"), 0.75).alias(f"{c}__q3"),
                # is_positive: valores >= 0 (null se ignora en count — no se cuenta como negativo)
                F.count(F.when(F.col(c).cast("double") >= 0, 1)).alias(f"{c}__pos_count"),
            ]
            if c in float_cols:
                stat_exprs.append(F.count(F.when(F.isnan(c), 1)).alias(f"{c}__nan_count"))
        if date_cols:
            freshness_threshold = datetime.now(timezone.utc) - timedelta(hours=TIMEDELTA_HOURS)
            for c in date_cols:
                stat_exprs += [
                    F.min(c).alias(f"{c}__min"),
                    F.max(c).alias(f"{c}__max"),
                    F.percentile_approx(F.col(c).cast("long"), 0.25).alias(f"{c}__q1"),
                    F.percentile_approx(F.col(c).cast("long"), 0.75).alias(f"{c}__q3"),
                    F.count(F.when(
                        F.col(c).cast("timestamp") >= F.lit(freshness_threshold), 1
                    )).alias(f"{c}__fresh_count"),
                    # is_on_weekday: días hábiles Lun–Vie (dayofweek 2=Lun … 6=Vie)
                    F.count(F.when(
                        F.dayofweek(F.col(c)).between(2, 6), 1
                    )).alias(f"{c}__weekday_count"),
                ]
        stats: Dict[str, Any] = df.select(stat_exprs).collect()[0].asDict() if stat_exprs else {}

        # ── Construcción de expresiones de outliers (requiere Q1/Q3 de Acción 2) ──
        # IQR = 0 → distribución sin dispersión → Tukey no aplica (falso positivo masivo).
        outlier_exprs = []
        for c in numeric_cols:
            q1_val, q3_val = stats.get(f"{c}__q1"), stats.get(f"{c}__q3")
            if q1_val is not None and q3_val is not None:
                iqr_val = q3_val - q1_val
                if iqr_val > 0:
                    lo, hi = q1_val - 1.5 * iqr_val, q3_val + 1.5 * iqr_val
                    outlier_exprs.append(
                        F.count(F.when(
                            (F.col(c).cast("double") < lo) | (F.col(c).cast("double") > hi), 1
                        )).alias(f"{c}__outliers")
                    )
        for c in date_cols:
            q1_val, q3_val = stats.get(f"{c}__q1"), stats.get(f"{c}__q3")
            if q1_val is not None and q3_val is not None:
                iqr_val = q3_val - q1_val
                if iqr_val > 0:
                    lo, hi = q1_val - 1.5 * iqr_val, q3_val + 1.5 * iqr_val
                    outlier_exprs.append(
                        F.count(F.when(
                            (F.col(c).cast("long") < lo) | (F.col(c).cast("long") > hi), 1
                        )).alias(f"{c}__outliers")
                    )

        # ── Acción 3: stats de strings + outliers (fusión de Pasadas 5 y 6) ──
        # Valores considerados null-like: presencia semántica de ausencia aunque no sean SQL NULL.
        _NULLLIKE_VALUES = ("NULL", "N/A", "NA", "NONE", "-", "ND", "UNDEFINED", "UNKNOWN", "N/D")

        str_exprs = []
        for c in string_cols:
            str_exprs += [
                F.min(F.length(c)).alias(f"{c}__min_len"),
                F.max(F.length(c)).alias(f"{c}__max_len"),
                F.count(F.when(F.length(c) == 0, 1)).alias(f"{c}__empty_count"),
                # is_legit: strings no-vacías tras trim (captura " ", "\t", etc. además de "")
                F.count(F.when(F.length(F.trim(c)) > 0, 1)).alias(f"{c}__legit_count"),
                # null-like: strings que representan ausencia de valor aunque no sean NULL
                F.count(F.when(
                    F.upper(F.trim(F.col(c))).isin(list(_NULLLIKE_VALUES)), 1
                )).alias(f"{c}__nulllike_count"),
            ]
        str_outlier_stats: Dict[str, Any] = {}
        if str_exprs or outlier_exprs:
            str_outlier_stats = df.select(str_exprs + outlier_exprs).collect()[0].asDict()

        # ── Acción 4: consistencia estructural de strings — stack() en vez de N unions ──
        # stack() lee la tabla una sola vez y genera N filas virtuales por fila original,
        # eliminando los N-1 shuffles que producía la cadena de union().
        # Patrón: letras→A, dígitos→0, especiales se mantienen.
        # Score = count(patrón más frecuente) / non_null  →  ratio 0.0–1.0
        consistency_stats: Dict[str, Any] = {}
        if string_cols:
            stack_parts = []
            for c in string_cols:
                ec = c.replace("`", "``")   # escape backtick en identificador SQL
                el = c.replace("'", "''")   # escape comilla en literal SQL
                pat = (
                    f"regexp_replace(regexp_replace(`{ec}`, '[A-Za-zÀ-ÿ]', 'A'), '[0-9]', '0')"
                )
                stack_parts.extend([f"'{el}'", pat])
            stack_sql = (
                f"stack({len(string_cols)}, {', '.join(stack_parts)}) as (col_name, pattern)"
            )
            w = Window.partitionBy("col_name").orderBy(F.col("cnt").desc())
            top_rows = (
                df.selectExpr(stack_sql)
                  .filter(F.col("pattern").isNotNull() & (F.length("pattern") > 0))
                  .groupBy("col_name", "pattern")
                  .agg(F.count("*").alias("cnt"))
                  .withColumn("rn", F.row_number().over(w))
                  .filter(F.col("rn") == 1)
                  .select("col_name", "cnt")
                  .collect()
            )
            consistency_stats = {row["col_name"]: int(row["cnt"]) for row in top_rows}

        # ── Acción 5: entropía de Shannon normalizada ──
        # H = -Σ p(v)·log₂(p(v)) / log₂(n_distintos)  → 0=concentrado, 1=uniforme
        # Solo columnas con 1 < distinct_count ≤ 10_000 (evita OOM en alta cardinalidad).
        # stack() lee la tabla una vez para todas las columnas elegibles.
        entropy_scores: Dict[str, float] = {}
        entropy_cols = [c for c in columns if 1 < distinct_counts.get(c, 0) <= 10_000]
        if entropy_cols:
            stack_parts_e = []
            for c in entropy_cols:
                ec = c.replace("`", "``")
                el = c.replace("'", "''")
                stack_parts_e.extend([f"'{el}'", f"CAST(`{ec}` AS STRING)"])
            stack_sql_e = (
                f"stack({len(entropy_cols)}, {', '.join(stack_parts_e)}) as (col_name, val)"
            )
            entropy_data = (
                df.selectExpr(stack_sql_e)
                  .filter(F.col("val").isNotNull())
                  .groupBy("col_name", "val").agg(F.count("*").alias("freq"))
                  .groupBy("col_name").agg(
                      F.collect_list("freq").alias("freqs"),
                      F.sum("freq").alias("total"),
                  )
                  .collect()
            )
            for row in entropy_data:
                freqs = row["freqs"]
                total = int(row["total"])
                n = len(freqs)
                if n <= 1 or total == 0:
                    entropy_scores[row["col_name"]] = 0.0
                    continue
                raw = -sum((f / total) * math.log2(f / total) for f in freqs if f > 0)
                entropy_scores[row["col_name"]] = round(raw / math.log2(n), 6)

        # ── Ensamblado del perfil por columna ──────────────────────────────────
        column_profiles: Dict[str, Any] = {}
        for col_name in columns:
            col_type_raw  = dtypes[col_name]
            col_type_base = col_type_raw.lower().split("(")[0]
            null_count    = null_counts.get(col_name) or 0
            completeness  = (record_count - null_count) / record_count if record_count > 0 else 0.0

            profile: Dict[str, Any] = {
                "column_name":              col_name,
                "data_type":                col_type_raw,
                "null_count":               null_count,
                "completeness":             completeness,
                "approximate_num_distinct": distinct_counts.get(col_name) or 0,
                "is_data_type_inferred":    False,
                "entropy_score":            entropy_scores.get(col_name),
            }

            non_null_count = record_count - null_count

            if col_type_base in NUMERIC_TYPES:
                q1_val   = stats.get(f"{col_name}__q1")
                q3_val   = stats.get(f"{col_name}__q3")
                iqr_val  = (q3_val - q1_val) if (q1_val is not None and q3_val is not None) else None
                pos_count = stats.get(f"{col_name}__pos_count")
                profile.update({
                    "minimum":        stats.get(f"{col_name}__min"),
                    "maximum":        stats.get(f"{col_name}__max"),
                    "mean":           stats.get(f"{col_name}__mean"),
                    "std_deviation":  stats.get(f"{col_name}__stddev"),
                    "sum":            stats.get(f"{col_name}__sum"),
                    "q1":             q1_val,
                    "median":         stats.get(f"{col_name}__median"),
                    "q3":             q3_val,
                    "iqr":            iqr_val,
                    "nan_count":      int(stats.get(f"{col_name}__nan_count") or 0)
                                      if col_type_base in FLOAT_TYPES else None,
                    "outlier_count":  int(str_outlier_stats.get(f"{col_name}__outliers") or 0)
                                      if f"{col_name}__outliers" in str_outlier_stats else None,
                    "positive_count": int(pos_count) if pos_count is not None else None,
                    "positive_ratio": float(pos_count / non_null_count)
                                      if (pos_count is not None and non_null_count > 0) else None,
                })
            elif col_type_base in DATE_TYPES:
                min_val       = stats.get(f"{col_name}__min")
                max_val       = stats.get(f"{col_name}__max")
                weekday_count = stats.get(f"{col_name}__weekday_count")
                profile.update({
                    "minimum":        str(min_val) if min_val is not None else None,
                    "maximum":        str(max_val) if max_val is not None else None,
                    "outlier_count":  int(str_outlier_stats.get(f"{col_name}__outliers") or 0)
                                      if f"{col_name}__outliers" in str_outlier_stats else None,
                    "fresh_count":    stats.get(f"{col_name}__fresh_count"),
                    "weekday_count":  int(weekday_count) if weekday_count is not None else None,
                    "weekday_ratio":  float(weekday_count / non_null_count)
                                      if (weekday_count is not None and non_null_count > 0) else None,
                })
            elif col_type_base in STRING_TYPES:
                top_count     = consistency_stats.get(col_name)
                legit_count   = int(str_outlier_stats.get(f"{col_name}__legit_count") or 0)
                nulllike_count = int(str_outlier_stats.get(f"{col_name}__nulllike_count") or 0)
                profile.update({
                    "min_length":        str_outlier_stats.get(f"{col_name}__min_len"),
                    "max_length":        str_outlier_stats.get(f"{col_name}__max_len"),
                    "empty_count":       int(str_outlier_stats.get(f"{col_name}__empty_count") or 0),
                    "legit_count":       legit_count,
                    "nulllike_count":    nulllike_count,
                    "legit_ratio":       float(legit_count / non_null_count)
                                         if non_null_count > 0 else None,
                    "consistency_score": float(top_count / non_null_count)
                                         if (top_count is not None and non_null_count > 0) else None,
                })

            column_profiles[col_name] = profile

        return column_profiles

    def _compute_correlations(self, df) -> List[Dict[str, Any]]:
        """
        Correlaciones de Pearson entre todos los pares de columnas numéricas.
        1 acción Spark: 1 select().first() con todos los pares en paralelo.
        Solo retorna pares con |r| >= 0.5 para evitar ruido.
        """
        dtypes = dict(df.dtypes)
        numeric_cols = [c for c, t in dtypes.items() if t.lower().split("(")[0] in NUMERIC_TYPES]
        pairs = [(a, b) for i, a in enumerate(numeric_cols) for b in numeric_cols[i + 1:]]
        if not pairs:
            return []

        corr_exprs = [
            F.corr(F.col(a).cast("double"), F.col(b).cast("double")).alias(f"__c{i}")
            for i, (a, b) in enumerate(pairs)
        ]
        corr_row = df.select(corr_exprs).collect()[0].asDict()

        result = []
        for i, (a, b) in enumerate(pairs):
            r = corr_row.get(f"__c{i}")
            if r is None:
                continue
            r = float(r)
            if abs(r) >= 0.5:
                result.append({"column_a": a, "column_b": b, "pearson_r": r, "abs_r": abs(r)})

        return sorted(result, key=lambda x: x["abs_r"], reverse=True)

    # ─────────────────────────────────────────────────────────────────────────
    # Capa 3: Reglas de negocio + Integrity (SodaCore)
    # ─────────────────────────────────────────────────────────────────────────

    def _run_cuallee_checks(self, column_profiles: Dict[str, Any], record_count: int) -> Dict[str, Any]:
        """Capa 2: métricas is_complete / is_unique derivadas de column_profiles (0 acciones Spark)."""
        metrics: Dict[str, Any] = {}
        for col_name, profile in column_profiles.items():
            distinct  = profile["approximate_num_distinct"]
            null_count = int(profile.get("null_count") or 0)
            non_null   = record_count - null_count
            metrics[f"cuallee__is_complete__{col_name}"] = profile["completeness"]
            # DAMA uniqueness: distinct / non_null — proporción de valores no-nulos que son únicos.
            # Dividir por record_count (incluye NULLs) subestimaría la unicidad cuando hay nulos.
            metrics[f"cuallee__is_unique__{col_name}"] = (
                distinct / non_null if non_null > 0 else 0.0
            )
        return metrics

    def _run_soda_checks(self, df, table_name: str) -> Dict[str, Any]:
        """
        Reglas de negocio via SodaCL YAML.
        Dimensiones DAMA: Integrity (referencial), Timeliness, Anomaly Detection.

        Busca YAML en: checks/{schema}_{table}.yml
        Fallback: check row_count > 0 generado dinámicamente.
        Clave de salida: soda__{nombre_check}
        """
        try:
            from soda.scan import Scan

            safe_name = table_name.replace(".", "_").replace("-", "_")
            yaml_path = Path("checks") / f"{safe_name}.yml"

            # Registrar como vista temporal (necesario para reference checks)
            df.createOrReplaceTempView(safe_name)

            scan = Scan()
            scan.set_data_source_name("spark_df")
            scan.add_spark_session(self.spark)

            if yaml_path.exists():
                scan.add_sodacl_yaml_file(str(yaml_path))
                logger.info(f"SodaCore: usando YAML {yaml_path}")
            else:
                # Fallback mínimo: verifica que la tabla tiene datos
                fallback_yaml = f"checks for {safe_name}:\n  - row_count > 0\n"
                scan.add_sodacl_yaml_str(fallback_yaml)
                logger.info(f"SodaCore: YAML no encontrado para {table_name}, usando fallback")

            scan.execute()

            # API varía entre versiones de soda-core — probar en orden
            metrics: Dict[str, Any] = {}
            checks_list = []
            for method in ("get_all_checks_results", "get_checks_result", "_checks"):
                candidate = getattr(scan, method, None)
                if candidate is not None:
                    checks_list = candidate() if callable(candidate) else candidate
                    break

            for item in checks_list:
                check_obj  = getattr(item, "check", item)
                check_name = getattr(check_obj, "name", str(check_obj)).replace(" ", "_")
                outcome    = getattr(item, "outcome", None) or getattr(check_obj, "outcome", None)
                if outcome is not None:
                    outcome_str = outcome.name.lower() if hasattr(outcome, "name") else str(outcome).lower()
                    metrics[f"soda__{check_name}"] = 1.0 if outcome_str == "pass" else 0.0

            # Fallback mínimo si ningún método devolvió resultados
            if not metrics and hasattr(scan, "has_check_fails"):
                metrics["soda__overall"] = 0.0 if scan.has_check_fails() else 1.0

            return metrics

        except Exception as e:
            logger.error(f"Error en checks SodaCore: {str(e)}")
            return {}
        

    # ─────────────────────────────────────────────────────────────────────────
    # Persistencia de resultados (mismo esquema PostgreSQL)
    # ─────────────────────────────────────────────────────────────────────────

    def save_profiling_results(self, results: Dict[str, Any]):
        """Guarda resultados en 3 tablas PostgreSQL: p_control + profiling_results + profiling_correlation_results"""
        logger.info(f"Guardando resultados en esquema: {TARGET_SCHEMA} [run_id={results['run_id']}]")
        try:
            self._save_p_control(results)
            self._save_profiling_results(results)
            self._save_profiling_correlation_results(results["run_id"], results.get("correlation_pairs", []))
            logger.info("Resultados guardados exitosamente")
        except Exception as e:
            logger.error(f"Error guardando resultados: {str(e)}")
            raise

    def _save_p_control(self, results: Dict[str, Any]):
        """p_control: una fila por ejecución (control + trazabilidad)"""
        soda_metrics = {k: v for k, v in results["analysis_metrics"].items() if k.startswith("soda__")}
         # general_quality: promedio del score DAMA por columna
        # Por columna: promedio de dimensiones disponibles (ignora None)
        # Por tabla: promedio de scores de todas las columnas
        col_scores = []
        analysis_metrics = results["analysis_metrics"]
        record_count = results["record_count"]
        for col_name, profile in results["column_profiles"].items():
            col_type_base = profile["data_type"].lower().split("(")[0]
            is_numeric = col_type_base in NUMERIC_TYPES
            is_float   = col_type_base in FLOAT_TYPES
            is_date    = col_type_base in DATE_TYPES
            is_string  = col_type_base in STRING_TYPES
            null_count = int(profile.get("null_count") or 0)
            non_null   = record_count - null_count
            outlier_count = profile.get("outlier_count")

            completeness  = analysis_metrics.get(f"cuallee__is_complete__{col_name}")
            uniqueness    = analysis_metrics.get(f"cuallee__is_unique__{col_name}")

            if is_string:
                # legit_ratio cubre vacíos + whitespace-only; mejor proxy de Validity que empty_count
                validity = profile.get("legit_ratio")
            elif is_float and non_null > 0:
                nan_c = profile.get("nan_count") or 0
                validity = float(1.0 - nan_c / non_null)
            elif is_numeric or is_date:
                validity = 1.0
            elif col_type_base == "boolean":
                validity = 1.0   # Spark enforces boolean — siempre válido
            else:
                validity = None

            fresh_count   = profile.get("fresh_count") if is_date else None
            timeliness    = float(fresh_count / non_null) if (is_date and fresh_count is not None and non_null > 0) else None
            reasonability = float(1.0 - outlier_count / non_null) if (
                (is_numeric or is_date) and outlier_count is not None and non_null > 0
            ) else None
            consistency   = profile.get("consistency_score") if is_string else None

            dims = [d for d in [completeness, uniqueness, validity, timeliness, reasonability, consistency] if d is not None]
            if dims:
                col_scores.append(sum(dims) / len(dims))

        general_quality = (
            round(sum(col_scores) / len(col_scores), 4) if col_scores else None
        )
        row = [{
            "run_id":             results["run_id"],
            "profiling_date":     datetime.now(timezone.utc),
            "table_name":         results["table_name"],
            "profiling_time":     float(getattr(self, "_profiling_duration", 0.0)),
            "column_count":       results["column_count"],
            "row_count":          results["record_count"],
            "data_count":         results["record_count"] * results["column_count"],
            "spark_app_id":       self.spark.sparkContext.applicationId,
            "soda_checks_passed": sum(1 for v in soda_metrics.values() if v == 1.0),
            "soda_checks_total":  len(soda_metrics),
            "general_quality":    general_quality,
        }]
        schema = StructType([
            StructField("run_id",             StringType(),    False),
            StructField("profiling_date",     TimestampType(), False),
            StructField("table_name",         StringType(),    False),
            StructField("profiling_time",     DoubleType(),    True),
            StructField("column_count",       IntegerType(),   True),
            StructField("row_count",          LongType(),      True),
            StructField("data_count",         LongType(),      True),
            StructField("spark_app_id",       StringType(),    True),
            StructField("soda_checks_passed", IntegerType(),   True),
            StructField("soda_checks_total",  IntegerType(),   True),
            StructField("general_quality",    DoubleType(),    True),
        ])
        df = self.spark.createDataFrame(row, schema)
        props = {**self.__db_properties, "stringtype": "unspecified"}
        df.write.jdbc(
            url=self.__jdbc_url,
            table=f"{TARGET_SCHEMA}.p_control",
            properties=props,
            mode="append",
        )

    def _save_profiling_results(self, results: Dict[str, Any]):
        """profiling_results: una fila por columna — estadísticos + dimensiones DAMA"""
        analysis_metrics = results["analysis_metrics"]
        record_count = results["record_count"]
        rows = []

        for col_name, profile in results["column_profiles"].items():
            col_type_base = profile["data_type"].lower().split("(")[0]
            is_numeric = col_type_base in NUMERIC_TYPES
            is_float   = col_type_base in FLOAT_TYPES
            is_date    = col_type_base in DATE_TYPES
            is_string  = col_type_base in STRING_TYPES

            null_count    = int(profile.get("null_count") or 0)
            non_null      = record_count - null_count

            # ── Estadísticos ──────────────────────────────────────────────────
            min_value = max_value = None
            if is_numeric or is_date:
                raw_min = profile.get("minimum")
                raw_max = profile.get("maximum")
                min_value = str(raw_min) if raw_min is not None else None
                max_value = str(raw_max) if raw_max is not None else None

            nan_count = profile.get("nan_count")          # float/double only
            outlier_count = profile.get("outlier_count")  # numeric + date

            # ── Dimensiones DAMA ──────────────────────────────────────────────
            dama_completeness = analysis_metrics.get(f"cuallee__is_complete__{col_name}")
            dama_uniqueness   = analysis_metrics.get(f"cuallee__is_unique__{col_name}")

            # Validity: varía por tipo
            if is_string:
                # legit_ratio cubre vacíos + whitespace-only; mejor proxy de Validity que empty_count
                dama_validity = profile.get("legit_ratio")
            elif is_float and non_null > 0:
                nan_c = nan_count or 0
                dama_validity = float(1.0 - nan_c / non_null)
            elif is_numeric or is_date:
                dama_validity = 1.0   # Spark enforcement garantiza tipo válido
            elif col_type_base == "boolean":
                dama_validity = 1.0   # Spark enforcement garantiza boolean válido
            else:
                dama_validity = None

            # Timeliness: ratio de filas con fecha dentro de la ventana TIMEDELTA_HOURS
            # Calculado en Pasada 4 de _compute_statistics via PySpark nativo
            dama_timeliness = None
            if is_date and non_null > 0:
                fresh_count = profile.get("fresh_count")
                if fresh_count is not None:
                    dama_timeliness = float(fresh_count / non_null)

            # Consistency: ratio de registros que siguen el patrón estructural predominante
            # Calculado en Pasada 7 — solo aplica a columnas string
            dama_consistency = None
            if is_string and non_null > 0:
                consistency_score = profile.get("consistency_score")
                if consistency_score is not None:
                    dama_consistency = consistency_score

            # Reasonability: outliers Tukey
            # - Numérico: outliers por valor (distribución estadística)
            # - Fecha: outliers por epoch (detecta fechas anómalas en datos persistentes)
            dama_reasonability = None
            if (is_numeric or is_date) and outlier_count is not None and non_null > 0:
                dama_reasonability = float(1.0 - outlier_count / non_null)

            rows.append({
                "run_id":              results["run_id"],
                "column_name":         col_name,
                "data_type":           profile["data_type"],
                "null_count":          null_count,
                "distinct_count":      int(profile.get("approximate_num_distinct") or 0),
                "min_value":           min_value,
                "max_value":           max_value,
                "mean":                _to_float(profile.get("mean")) if is_numeric else None,
                "std_deviation":       _to_float(profile.get("std_deviation")) if is_numeric else None,
                "sum":                 _to_float(profile.get("sum")) if is_numeric else None,
                "q1":                  _to_float(profile.get("q1")) if is_numeric else None,
                "median":              _to_float(profile.get("median")) if is_numeric else None,
                "q3":                  _to_float(profile.get("q3")) if is_numeric else None,
                "iqr":                 _to_float(profile.get("iqr")) if is_numeric else None,
                "nan_count":           nan_count,
                "min_length":          profile.get("min_length") if is_string else None,
                "max_length":          profile.get("max_length") if is_string else None,
                "outlier_count":       outlier_count,
                "positive_ratio":      _to_float(profile.get("positive_ratio")) if is_numeric else None,
                "legit_count":         profile.get("legit_count") if is_string else None,
                "nulllike_count":      profile.get("nulllike_count") if is_string else None,
                "legit_ratio":         _to_float(profile.get("legit_ratio")) if is_string else None,
                "weekday_ratio":       _to_float(profile.get("weekday_ratio")) if is_date else None,
                "entropy_score":       _to_float(profile.get("entropy_score")),
                "dama_completeness":   dama_completeness,
                "dama_uniqueness":     dama_uniqueness,
                "dama_validity":       dama_validity,
                "dama_timeliness":     dama_timeliness,
                "dama_reasonability":  dama_reasonability,
                "dama_consistency":    dama_consistency,
            })

        if not rows:
            return

        schema = StructType([
            StructField("run_id",             StringType(),    False),
            StructField("column_name",        StringType(),    False),
            StructField("data_type",          StringType(),    True),
            StructField("null_count",         LongType(),      True),
            StructField("distinct_count",     LongType(),      True),
            StructField("min_value",          StringType(),    True),
            StructField("max_value",          StringType(),    True),
            StructField("mean",               DoubleType(),    True),
            StructField("std_deviation",      DoubleType(),    True),
            StructField("sum",                DoubleType(),    True),
            StructField("q1",                 DoubleType(),    True),
            StructField("median",             DoubleType(),    True),
            StructField("q3",                 DoubleType(),    True),
            StructField("iqr",                DoubleType(),    True),
            StructField("nan_count",          LongType(),      True),
            StructField("min_length",         LongType(),      True),
            StructField("max_length",         LongType(),      True),
            StructField("outlier_count",      LongType(),      True),
            StructField("positive_ratio",     DoubleType(),    True),
            StructField("legit_count",        LongType(),      True),
            StructField("nulllike_count",     LongType(),      True),
            StructField("legit_ratio",        DoubleType(),    True),
            StructField("weekday_ratio",      DoubleType(),    True),
            StructField("entropy_score",      DoubleType(),    True),
            StructField("dama_completeness",  DoubleType(),    True),
            StructField("dama_uniqueness",    DoubleType(),    True),
            StructField("dama_validity",      DoubleType(),    True),
            StructField("dama_timeliness",    DoubleType(),    True),
            StructField("dama_reasonability", DoubleType(),    True),
            StructField("dama_consistency",   DoubleType(),    True),
        ])
        df = self.spark.createDataFrame(rows, schema)
        props = {**self.__db_properties, "stringtype": "unspecified"}
        df.write.jdbc(
            url=self.__jdbc_url,
            table=f"{TARGET_SCHEMA}.profiling_results",
            properties=props,
            mode="append",
        )

    def _save_profiling_correlation_results(self, run_id: str, correlations: List[Dict[str, Any]]):
        """profiling_correlation_results: una fila por par con |r| >= 0.5"""
        if not correlations:
            return

        rows = [{"run_id": run_id, **c} for c in correlations]
        schema = StructType([
            StructField("run_id",    StringType(), False),
            StructField("column_a",  StringType(), False),
            StructField("column_b",  StringType(), False),
            StructField("pearson_r", DoubleType(), True),
            StructField("abs_r",     DoubleType(), True),
        ])
        df = self.spark.createDataFrame(rows, schema)
        props = {**self.__db_properties, "stringtype": "unspecified"}
        df.write.jdbc(
            url=self.__jdbc_url,
            table=f"{TARGET_SCHEMA}.profiling_correlation_results",
            properties=props,
            mode="append",
        )


# ─────────────────────────────────────────────────────────────────────────────
# Spark session factory
# ─────────────────────────────────────────────────────────────────────────────

def create_spark_session_production(app_name: str = "DataProfiling-Production") -> SparkSession:
    """
    Crea sesión Spark
    """
    jars_dir = Path("deps/jars")

    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")

    builder = (
        SparkSession.builder
        .appName(app_name)
        .master("local[1]")                                    # 1 hilo: evita churn de Python workers
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.executor.heartbeatInterval", "60s")     # heartbeat menos frecuente
        .config("spark.network.timeout", "600s")               # 10 min timeout de red
        .config("spark.storage.blockManagerSlaveTimeoutMs", "600000")
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
        .config("spark.sql.adaptive.skewJoin.enabled", "true")
        .config("spark.sql.adaptive.localShuffleReader.enabled", "true")
        .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer")
        .config("spark.sql.repl.eagerEval.enabled", "true")
    )

    if jars_dir.exists():
        logger.info("Usando JARs del directorio deps/jars")
        builder = builder.config(
            "spark.jars", ",".join(str(p) for p in jars_dir.iterdir())
        )
    else:
        # Fallback IVY para desarrollo local
        logger.warning("Directorio deps/jars no encontrado, usando IVY fallback")
        builder = builder.config(
            "spark.jars.packages",
            ",".join([
                "org.postgresql:postgresql:42.7.7",
                "com.google.cloud.sql:postgres-socket-factory:1.27.0",
            ]),
        )

    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark
