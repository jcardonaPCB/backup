"""
Sistema de versionamiento para tablas remediadas
Genera tablas con formato: schema.table_fixed_v1, schema.table_fixed_v2, etc.
"""

import re
from typing import Optional, Tuple, List
from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from app.service.spark import SparkService
from app.utils.app_logger import logger

# Re-use the same validator already defined in remediation.py — avoids duplication.
# Only the identifier validator is needed here (schema/table/column names).
from app.remediation import _validate_ident


class TableVersionManager:
    """Maneja el versionamiento de tablas remediadas"""
    
    def __init__(self, spark_service: SparkService, source_schema: str = "tenant_data"):
        self.spark_service = spark_service
        self.spark = spark_service.get_spark_session()
        self.source_schema = source_schema
        self.logger = logger
    
    def parse_table_name(self, table_name: str) -> Tuple[str, str, Optional[int]]:
        """
        Parsea un nombre de tabla y extrae schema, nombre base y versión.

        Examples:
            'public.customers' -> ('public', 'customers', None)
            'public.customers_fixed_v1' -> ('public', 'customers', 1)
            'sales.orders_fixed_v5' -> ('sales', 'orders', 5)

        Returns:
            (schema, base_table_name, version)
        """
        parts = table_name.split('.')

        if len(parts) == 2:
            schema = parts[0]
            table_part = parts[1]
        else:
            schema = self.source_schema
            table_part = parts[0]
        
        # Buscar patrón _fixed_vX al final
        version_pattern = r'^(.+?)(?:_fixed_v(\d+))?$'
        match = re.match(version_pattern, table_part)
        
        if match:
            base_name = match.group(1)
            version_str = match.group(2)
            version = int(version_str) if version_str else None
            return schema, base_name, version
        
        return schema, table_part, None
    
    def get_latest_version(self, schema: str, base_table: str) -> int:
        """
        Obtiene la última versión existente de una tabla.
        Si no existe ninguna versión, retorna 0.
        
        Args:
            schema: Schema de la tabla
            base_table: Nombre base de la tabla (sin _fixed_vX)
        
        Returns:
            Número de la última versión (0 si no existe ninguna)
        """
        try:
            _validate_ident(schema, "schema")
            _validate_ident(base_table, "base_table")
            # Consultar todas las tablas del schema
            query = f"""(
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = '{schema}'
                AND table_name LIKE '{base_table}_fixed_v%'
            ) as version_query"""
            
            df_tables = self.spark_service.read_table(query)
            tables = [row['table_name'] for row in df_tables.collect()]
            
            if not tables:
                return 0
            
            # Extraer números de versión
            versions = []
            for table in tables:
                match = re.search(r'_fixed_v(\d+)$', table)
                if match:
                    versions.append(int(match.group(1)))
            
            return max(versions) if versions else 0
            
        except Exception as e:
            self.logger.warning(f"Error obteniendo versión de {schema}.{base_table}: {str(e)}")
            return 0
    
    def get_next_version_table_name(self, source_table: str, target_schema: str = "bq_versioned_tables") -> str:
        """
        Genera el nombre de la siguiente versión de una tabla.

        Examples:
            'tenant_data.customers' -> 'public.customers_fixed_v1'
            'public.customers_fixed_v1' -> 'public.customers_fixed_v2'

        Args:
            source_table: Nombre de la tabla fuente
            target_schema: Schema destino para la tabla fixed (default: public)

        Returns:
            Nombre de la nueva tabla versionada
        """
        _schema, base_table, current_version = self.parse_table_name(source_table)

        # Obtener última versión existente en el schema destino
        latest_version = self.get_latest_version(target_schema, base_table)

        # La nueva versión es la mayor entre current_version y latest_version, + 1
        if current_version:
            next_version = max(current_version, latest_version) + 1
        else:
            next_version = latest_version + 1

        new_table_name = f"{target_schema}.{base_table}_fixed_v{next_version}"

        self.logger.info(f"Tabla versionada: {source_table} -> {new_table_name}")

        return new_table_name
    
    def get_version_history(self, schema: str, base_table: str) -> List[dict]:
        """
        Obtiene el historial de versiones de una tabla.
        
        Returns:
            Lista de dicts con información de cada versión
        """
        try:
            query = f"""(
                SELECT 
                    table_name,
                    pg_size_pretty(pg_total_relation_size(quote_ident(table_schema) || '.' || quote_ident(table_name))) as size,
                    (SELECT COUNT(*) FROM {schema}." || table_name || ") as row_count
                FROM information_schema.tables 
                WHERE table_schema = '{schema}'
                AND (table_name = '{base_table}' OR table_name LIKE '{base_table}_fixed_v%')
                ORDER BY table_name
            ) as history_query"""
            
            df_history = self.spark_service.read_table(query)
            
            history = []
            for row in df_history.collect():
                table_name = row['table_name']
                _, _, version = self.parse_table_name(f"{schema}.{table_name}")
                
                history.append({
                    'table_name': f"{schema}.{table_name}",
                    'version': version if version else 0,
                    'size': row.get('size', 'N/A'),
                    'row_count': row.get('row_count', 0)
                })
            
            return sorted(history, key=lambda x: x['version'])
            
        except Exception as e:
            self.logger.error(f"Error obteniendo historial de {schema}.{base_table}: {str(e)}")
            return []
    
    def create_remediated_table(
        self,
        df_source: DataFrame,
        df_remediation: DataFrame,
        source_table: str,
        run_id: str,
        pk_name: str = None
    ) -> Tuple[str, int]:
        """
        Crea una nueva tabla remediada con versionamiento.
        
        Proceso:
        1. Obtiene la siguiente versión disponible
        2. Une los datos originales con las remediaciones
        3. Aplica las transformaciones
        4. Guarda en la nueva tabla versionada
        
        Args:
            df_source: DataFrame con datos originales
            df_remediation: DataFrame con remediaciones (tabla remediation)
            source_table: Nombre de la tabla fuente
            run_id: UUID del run
        
        Returns:
            (nombre_tabla_nueva, records_count)
        """
        self.logger.debug(f"Creando tabla remediada versionada para: {source_table}")

        # 1. Generar nombre de nueva tabla
        new_table_name = self.get_next_version_table_name(source_table)
        
        # 2. Obtener primary key
        schema, base_table, _ = self.parse_table_name(source_table)
        if not pk_name:
            pk_name = self._get_primary_key(source_table)

        self.logger.info(f"Primary key: {pk_name}")
        
        # 3. Filtrar remediaciones de este run
        df_rem_filtered = df_remediation.filter(F.col("run_id") == run_id)

        # 4. Preparar remediaciones: agrupar por PK y columna, priorizando la regla con mayor ID
        from pyspark.sql.window import Window
        w = Window.partitionBy("original_pk", "column_name").orderBy(F.col("rule_id").cast("int").desc())
        df_rem_pivot = (
            df_rem_filtered
            .filter(F.col("new_value").isNotNull())  # Solo valores exitosos
            .withColumn("_rn", F.row_number().over(w))
            .filter(F.col("_rn") == 1)
            .select("original_pk", "column_name", "new_value")
        )

        # Obtener lista de columnas que fueron remediadas
        remediated_columns = [row['column_name'] for row in
                              df_rem_pivot.select("column_name").distinct().collect()]

        self.logger.info(f"Columnas a remediar: {remediated_columns}")

        # Validate all column/pk identifiers before interpolating them into SQL
        _validate_ident(pk_name, "primary key")
        for col in remediated_columns:
            _validate_ident(col, "remediated column")

        # 5. Single-join strategy (same as _build_corrected_df): fold all corrections
        # into one map(column -> new_value) per PK, then LEFT JOIN once and apply with
        # getItem. A JOIN per remediated column (the previous approach) OOMs on wide
        # sources — per-task state scales with the number of columns, not just rows.
        df_corr_map = (
            df_rem_pivot
            .groupBy("original_pk")
            .agg(F.map_from_entries(
                F.collect_list(F.struct("column_name", "new_value"))
            ).alias("_corr_map"))
        )
        df_joined = df_source.join(
            df_corr_map,
            F.col(pk_name).cast("string") == df_corr_map["original_pk"],
            "left",
        )
        select_cols = [
            F.coalesce(F.col("_corr_map").getItem(col), F.col(col).cast("string")).alias(col)
            if col in remediated_columns and col != pk_name else F.col(col)
            for col in df_source.columns
        ]
        df_remediated = df_joined.select(*select_cols)

        # 7. Agregar metadata de remediación
        df_remediated = df_remediated.withColumn("_remediation_run_id", F.lit(run_id))
        df_remediated = df_remediated.withColumn("_remediation_timestamp", F.current_timestamp())

        # 8. Guardar en nueva tabla
        target_schema = new_table_name.split('.')[0]
        record_count = df_remediated.count()
        self.logger.info(f"Guardando {record_count:,} registros en {new_table_name}")

        # Wide full-table snapshot (N rows, all source columns) — size partitions the
        # same way as the staging write in upsert_remediated_table (~10K rows/partition)
        # instead of the flat default, which OOMs on large sources.
        snapshot_partitions = max(16, -(-record_count // 10_000))  # ceil division
        self.spark_service.write_table(
            df_remediated,
            new_table_name,
            mode="errorifexists",
            num_partitions=snapshot_partitions,
        )

        self._post_creation_grants(new_table_name)

        self.logger.info(f"✓ Tabla remediada {new_table_name} ({record_count:,} registros)")

        return new_table_name, record_count
    
    def _post_creation_grants(self, table_name: str) -> None:
        """Transfer ownership to postgres and grant full access to postgres.
        Runs as bloospark (the table owner), so both statements are always permitted."""
        statements = [
            f'ALTER TABLE {table_name} OWNER TO postgres',
            f'GRANT ALL ON TABLE {table_name} TO "postgres"',
        ]
        for sql in statements:
            try:
                self.spark_service.execute_pg_statement(sql)
                self.logger.info(f"✓ {sql}")
            except Exception as e:
                self.logger.warning(f"post_creation_grants: {e} | sql={sql}")

    def _get_primary_key(self, table_name: str) -> str:
        """
        Obtiene el nombre de la primary key de una tabla.
        Por defecto usa 'id' como columna PK.
        """
        # Use 'id' as the default primary key column
        return "id"
    
    def get_next_enriched_table_name(self, source_table: str, target_schema: str = "bq_versioned_tables") -> str:
        """Generate the next versioned enrichment table name using pattern _enriched_v{n}."""
        _schema, base_table, _ = self.parse_table_name(source_table)

        _validate_ident(target_schema, "target_schema")
        _validate_ident(base_table, "base_table")

        try:
            query = f"""(
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = '{target_schema}'
                AND table_name LIKE '{base_table}_enriched_v%'
            ) as enriched_version_query"""
            df_tables = self.spark_service.read_table(query)
            tables = [row["table_name"] for row in df_tables.collect()]
        except Exception:
            tables = []

        versions = []
        for t in tables:
            m = re.search(r"_enriched_v(\d+)$", t)
            if m:
                versions.append(int(m.group(1)))

        next_version = (max(versions) + 1) if versions else 1
        return f"{target_schema}.{base_table}_enriched_v{next_version}"

    def create_enriched_table(
        self,
        df_enriched: DataFrame,
        source_table: str,
        run_id: str,
    ) -> Tuple[str, int]:
        """
        Save the enriched DataFrame as a new versioned table.

        Unlike create_remediated_table, no join with a remediation audit table is needed —
        df_enriched already contains the new columns produced by AI_ENRICHMENT rules.

        Args:
            df_enriched: DataFrame with all original columns plus new enriched columns
            source_table: Original source table name (used for naming)
            run_id: Run UUID for traceability metadata

        Returns:
            (new_table_name, record_count)
        """
        new_table_name = self.get_next_enriched_table_name(source_table)
        self.logger.info(f"Creating enriched versioned table: {source_table} -> {new_table_name}")

        df_out = (
            df_enriched
            .withColumn("_enrichment_run_id", F.lit(run_id))
            .withColumn("_enrichment_timestamp", F.current_timestamp())
        )

        record_count = df_out.count()
        self.logger.info(f"Saving {record_count:,} records to {new_table_name}")

        self.spark_service.write_table(df_out, new_table_name, mode="errorifexists")
        self._post_creation_grants(new_table_name)

        self.logger.info(f"✓ Enriched table created: {new_table_name} ({record_count:,} records)")
        return new_table_name, record_count

    def compare_versions(
        self,
        table_v1: str,
        table_v2: str,
        pk_name: str
    ) -> dict:
        """
        Compara dos versiones de una tabla y genera estadísticas de diferencias.
        
        Args:
            table_v1: Nombre de tabla versión 1
            table_v2: Nombre de tabla versión 2
            pk_name: Nombre de la primary key
        
        Returns:
            Dict con estadísticas de comparación
        """
        self.logger.info(f"Comparando versiones: {table_v1} vs {table_v2}")
        
        try:
            df_v1 = self.spark_service.read_table(table_v1)
            df_v2 = self.spark_service.read_table(table_v2)
            
            # Contar diferencias por columna
            differences = {}
            
            common_columns = set(df_v1.columns) & set(df_v2.columns)
            common_columns.discard(pk_name)
            common_columns.discard('_remediation_run_id')
            common_columns.discard('_remediation_timestamp')
            
            for col in common_columns:
                # Join y comparar
                df_compare = df_v1.alias("v1").join(
                    df_v2.alias("v2"),
                    F.col(f"v1.{pk_name}") == F.col(f"v2.{pk_name}"),
                    "inner"
                )
                
                diff_count = df_compare.filter(
                    F.col(f"v1.{col}") != F.col(f"v2.{col}")
                ).count()
                
                if diff_count > 0:
                    differences[col] = diff_count
            
            total_records = df_v1.count()
            
            return {
                "table_v1": table_v1,
                "table_v2": table_v2,
                "total_records": total_records,
                "columns_changed": len(differences),
                "differences_by_column": differences,
                "total_changes": sum(differences.values())
            }
            
        except Exception as e:
            self.logger.error(f"Error comparando versiones: {str(e)}")
            raise

    # ------------------------------------------------------------------
    # O(f) write path — Exposure Model A
    # ------------------------------------------------------------------

    def _build_corrected_df(
        self,
        df_bad: DataFrame,
        df_remediation: DataFrame,
        source_table: str,
        run_id: str,
        pk_name: str,
    ) -> DataFrame:
        """
        Project df_bad (the f non-compliant rows) through the deduped audit corrections.
        Returns df_corr — same schema as df_bad with corrected column values, plus
        _remediation_run_id / _remediation_timestamp metadata. Does NOT write anything.
        """
        _schema, base_table, _ = self.parse_table_name(source_table)

        # Deduplicate audit: keep highest rule_id per (pk, column) — same logic as
        # create_remediated_table lines 216-223.
        from pyspark.sql.window import Window as _W
        w = _W.partitionBy("original_pk", "column_name").orderBy(F.col("rule_id").cast("int").desc())
        df_rem_pivot = (
            df_remediation
            .filter((F.col("run_id") == run_id) & F.col("new_value").isNotNull())
            .withColumn("_rn", F.row_number().over(w))
            .filter(F.col("_rn") == 1)
            .select("original_pk", "column_name", "new_value")
        )

        remediated_columns = [
            row["column_name"]
            for row in df_rem_pivot.select("column_name").distinct().collect()
        ]
        self.logger.info(f"_build_corrected_df: {len(remediated_columns)} columns to correct")

        if not remediated_columns:
            return (
                df_bad
                .withColumn("_remediation_run_id", F.lit(run_id))
                .withColumn("_remediation_timestamp", F.current_timestamp())
            )

        _validate_ident(pk_name, "primary key")
        for col in remediated_columns:
            _validate_ident(col, "remediated column")

        # Single-join strategy: fold all corrections into one map(column → new_value)
        # per PK, then LEFT JOIN once and apply with getItem. The previous approach
        # generated one LEFT JOIN per remediated column (C joins, C shuffles) whose
        # per-task state OOM'd executors on wide sources (C=38 measured). Per-task
        # memory is now independent of C. No duplicate map keys: df_rem_pivot is
        # already deduped per (pk, column) by the window above.
        df_corr_map = (
            df_rem_pivot
            .groupBy("original_pk")
            .agg(F.map_from_entries(
                F.collect_list(F.struct("column_name", "new_value"))
            ).alias("_corr_map"))
        )
        df_joined = df_bad.join(
            df_corr_map,
            F.col(pk_name).cast("string") == df_corr_map["original_pk"],
            "left",
        )
        # Same semantics as the old COALESCE(r_col.new_value, CAST(s.col AS STRING)):
        # remediated columns come out as STRING, everything else keeps its type.
        select_cols = [
            F.coalesce(F.col("_corr_map").getItem(col), F.col(col).cast("string")).alias(col)
            if col in remediated_columns and col != pk_name else F.col(col)
            for col in df_bad.columns
        ]
        df_corr = df_joined.select(*select_cols)
        df_corr = df_corr.withColumn("_remediation_run_id", F.lit(run_id))
        df_corr = df_corr.withColumn("_remediation_timestamp", F.current_timestamp())
        return df_corr

    def upsert_remediated_table(
        self,
        df_corr: DataFrame,
        source_table: str,
        pk_name: str,
        estimated_rows: int = 0,
    ) -> Tuple[str, int]:
        """
        Upsert the f corrected rows into the canonical {table}_fixed table (Exposure Model A).
        Requires the canonical table + unique constraint to exist (one-time DDL backfill).

        Steps:
          1. Write df_corr to a staging table (overwrite — idempotent on retry).
          2. INSERT … ON CONFLICT (pk) DO UPDATE from staging → canonical.
          3. Return (canonical_table_name, record_count).

        estimated_rows (typically the caller's filtered_count) sizes the staging write's
        partition count — df_corr carries every corrected column (wide rows), so the
        default _WRITE_PARTITIONS=16 concentrates too much materialized data per task on
        large sources (e.g. 1M rows) and OOMs the executor. Target ~10K rows/partition,
        same density as read_table_partitioned.
        """
        _schema, base_table, _ = self.parse_table_name(source_table)
        _validate_ident(base_table, "base_table")
        _validate_ident(pk_name, "primary key")

        canonical = f"bq_versioned_tables.{base_table}_fixed"
        staging   = f"bq_versioned_tables.{base_table}_fixed_staging"

        # 1. Write f corrected rows to staging (overwrite — safe to retry).
        staging_partitions = max(16, -(-estimated_rows // 10_000))  # ceil division
        self.spark_service.write_table(
            df_corr, staging, mode="overwrite", num_partitions=staging_partitions
        )
        record_count = self.spark_service.count_rows(staging)

        # 2. Upsert staging → canonical.
        cols = [c for c in df_corr.columns if c != pk_name]
        update_set = ", ".join(f'"{c}"=EXCLUDED."{c}"' for c in cols)
        self.spark_service.execute_pg_statement(f"""
            INSERT INTO {canonical}
            SELECT * FROM {staging}
            ON CONFLICT ({pk_name}) DO UPDATE SET {update_set}
        """)

        self.logger.info(
            f"✓ Upserted {record_count:,} rows → {canonical} (pk={pk_name})"
        )

        # 3. Drop staging (best-effort — next run overwrites it anyway).
        try:
            self.spark_service.execute_pg_statement(f"DROP TABLE IF EXISTS {staging}")
        except Exception as e:
            self.logger.warning(f"Could not drop staging table {staging}: {e}")

        return canonical, record_count


def print_version_history(version_manager: TableVersionManager, source_table: str):
    """Imprime el historial de versiones de una tabla de forma legible"""
    schema, base_table, _ = version_manager.parse_table_name(source_table)

    logger.info(f"HISTORIAL DE VERSIONES: {schema}.{base_table}")

    history = version_manager.get_version_history(schema, base_table)

    if not history:
        logger.info("No se encontraron versiones")
        return

    for item in history:
        version_str = "original" if item['version'] == 0 else f"v{item['version']}"
        logger.info(
            f"  {version_str:<10} {item['table_name']:<40} "
            f"{item['row_count']:>15,} {item['size']:>15}"
        )