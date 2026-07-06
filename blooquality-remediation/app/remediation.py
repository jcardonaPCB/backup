"""
Data remediation module for BlooQuality
Main class for data remediation using Pydantic configuration
"""

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql import Row
from pyspark.sql.types import StructType, StructField, StringType, BooleanType, TimestampType
from datetime import datetime
from typing import Dict, Any, List
from decimal import Decimal
import importlib.util
import logging
import re
import time
from pathlib import Path

# --------------------------------------------------------------------------- #
# Security: expression and identifier validators (B1 — SQL injection)
# --------------------------------------------------------------------------- #
_SAFE_EXPR = re.compile(r'^[A-Za-z0-9_\s\.\(\)\'\",=<>!%+\-\*/\|&~:\[\]\^\$\?\{\}]+$')
_SAFE_IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
_SAFE_UUID = re.compile(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$')


def _validate_expression(expr: str) -> None:
    """Raise ValueError if expr contains SQL injection characters (;, --)."""
    if ';' in expr or '--' in expr or not _SAFE_EXPR.match(expr):
        raise ValueError(f"Rule expression rejected (unsafe characters): {expr!r}")


def _validate_ident(name: str, label: str = "identifier") -> None:
    """Raise ValueError if name is not a safe SQL identifier."""
    if not _SAFE_IDENT.match(name):
        raise ValueError(f"Unsafe {label}: {name!r}")


def _validate_uuid(value: str, label: str = "run_id") -> None:
    """Raise ValueError if value is not a well-formed UUID (guards f-string SQL interpolation)."""
    if not _SAFE_UUID.match(value):
        raise ValueError(f"Unsafe {label}: {value!r}")

_psutil = __import__("psutil") if importlib.util.find_spec("psutil") else None

from app.config.settings import AppSettings
from app.dto.app_dto import AppConfig, Field, Source
from app.service.spark import SparkService
from app.metrics import MetricsCalculator
from app.versioning import TableVersionManager
from app.services.udf_functions import UdfValidator
from app.services.custom_functions import CustomFunctions
from app.services.ai_functions import AIFunctions
from app.services.ai_enrichment import AIEnrichment

_token_log = logging.getLogger(__name__ + ".TokenManager")


class TokenManager:
    """Collects Kubernetes/cgroup resource metrics for job cost reporting."""

    @staticmethod
    def _read_cgroup_int(paths: list[str]) -> int | None:
        for path in paths:
            p = Path(path)
            if not p.is_file():
                continue
            raw = p.read_text().strip()
            if raw and raw != "max" and raw.isdigit():
                return int(raw)
        return None

    @staticmethod
    def _cpu_millicore_seconds() -> int:
        # cgroup v2: usage_usec is cumulative CPU in microseconds → millicore·s = µs / 1000
        cpu_stat = Path("/sys/fs/cgroup/cpu.stat")
        if cpu_stat.is_file():
            for line in cpu_stat.read_text().splitlines():
                if line.startswith("usage_usec"):
                    parts = line.split()
                    if len(parts) == 2 and parts[1].isdigit():
                        return int(parts[1]) // 1000
        # cgroup v1: cpuacct.usage in nanoseconds → millicore·s = ns / 1_000_000
        val = TokenManager._read_cgroup_int(["/sys/fs/cgroup/cpuacct/cpuacct.usage"])
        if val is not None:
            return val // 1_000_000
        # psutil fallback
        if _psutil is None:
            _token_log.warning("cpu_millicore_seconds: cgroup no disponible y psutil no instalado, reportando 0")
            return 0
        cpu = _psutil.Process().cpu_times()
        return int((cpu.user + cpu.system) * 1000)

    @staticmethod
    def _mem_bytes() -> int:
        val = TokenManager._read_cgroup_int([
            "/sys/fs/cgroup/memory.current",             # cgroup v2
            "/sys/fs/cgroup/memory/memory.usage_in_bytes",  # cgroup v1
        ])
        if val is not None:
            return val
        if _psutil is None:
            _token_log.warning("mem_bytes: cgroup no disponible y psutil no instalado, reportando 0")
            return 0
        return _psutil.Process().memory_info().rss

    @staticmethod
    def _process_duration_seconds() -> int:
        if _psutil is None:
            _token_log.warning("process_duration_seconds: psutil no instalado, reportando 0")
            return 0
        return int(time.time() - _psutil.Process().create_time())

    @staticmethod
    def job_cost_data(job_name: str, run_id: str) -> dict:
        duration_s = TokenManager._process_duration_seconds()
        cpu_ms     = TokenManager._cpu_millicore_seconds()
        mem_mib_s  = (TokenManager._mem_bytes() // (1024 * 1024)) * duration_s

        if duration_s == 0:
            _token_log.warning(
                "job_cost_data: durationSeconds=0 — memMibSeconds también será 0  run_id=%s  job_name=%s",
                run_id, job_name,
            )
        elif mem_mib_s == 0:
            _token_log.warning(
                "job_cost_data: memMibSeconds=0 — no se pudo leer la memoria del proceso  run_id=%s  job_name=%s",
                run_id, job_name,
            )

        return {
            "jobType": "REMEDIATION",
            "jobName": job_name,
            "runId":   run_id,
            "costData": {
                "cpuMillicoreSeconds": cpu_ms,
                "memMibSeconds":       mem_mib_s,
                "durationSeconds":     duration_s,
            },
        }


def register_udfs(spark_session):
    """Register UDFs for address validation and remediation."""
    from pyspark.sql import SparkSession

    # Register UDFs for use in SQL
    spark_session.udf.register(
        "es_direccion_valida",
        UdfValidator.es_direccion_valida,
        BooleanType()
    )

    spark_session.udf.register(
        "remediar_direccion",
        UdfValidator.remediar_direccion,
        StringType()
    )
    spark_session.udf.register(
        "remediar_correo",
        UdfValidator.remediar_correo,
        StringType()
    )

    logging.getLogger(__name__).debug("UDFs registered for address validation and remediation")


class DataRemediator:
    """Main class for data remediation using Pydantic configuration"""
    
    def __init__(self, spark_service: SparkService, config: AppConfig, settings: AppSettings, tenant_id: str = None, source_schema: str = "tenant_data"):
        self.spark_service = spark_service
        self.spark = spark_service.get_spark_session()
        self.config = config
        self.settings = settings
        self.tenant_id = tenant_id
        self.source_schema = source_schema
        self.logger = self._setup_logger()

        # Register UDFs
        register_udfs(self.spark)

        # Index rules for fast access
        self.rules_by_id = {rule.id: rule for rule in config.rules}
        self.imported_rules_by_id = {rule.id: rule for rule in config.imported}

    def _setup_logger(self):
        """Return the module logger. Output/format/level are owned centrally by
        app.utils.app_logger (loguru sink + stdlib InterceptHandler); tenant context
        is bound once via configure_logging() in main.py."""
        return logging.getLogger(__name__)

    def load_source_data(self, source_table: str, sample_fraction: float = 1.0, pk_name: str = None) -> DataFrame:
        """Load data from PostgreSQL using SparkService.

        Returns a lazy DataFrame — no Spark action, no executor memory. The caller
        persists the filtered subset and counts after filtering (O(f) lifecycle).
        The TABLESAMPLE path (sample_fraction < 1.0) is unchanged — dev/testing only.

        pk_name, when provided, routes the full-table read through
        read_table_partitioned (hash-bucketed parallel JDBC reads) instead of
        read_table_single_scan, which pulls the entire table through one JDBC
        connection into a single partition before repartitioning — a pattern
        that OOMs the driver/executor on large tables (e.g. 1M-row sources).
        """
        if '.' not in source_table:
            full_table_name = f"{self.source_schema}.{source_table}"
        else:
            full_table_name = source_table

        self.logger.info(f"Loading data from: {full_table_name}")

        try:
            if sample_fraction < 1.0:
                query = f"""(
                    SELECT * FROM {full_table_name}
                    TABLESAMPLE BERNOULLI ({sample_fraction * 100})
                ) as sample_data"""
                df = self.spark_service.read_table(query)
            elif pk_name:
                df = self.spark_service.read_table_partitioned(full_table_name, pk=pk_name)
            else:
                df = self.spark_service.read_table_single_scan(full_table_name)

            self.logger.info(
                f"Source scan registered (lazy): {full_table_name} — "
                f"{df.rdd.getNumPartitions()} Spark partitions"
            )
            return df

        except Exception as e:
            self.logger.error(f"Error loading data from {source_table}: {str(e)}")
            raise

    def _get_field_rules(self, field: Field, rule_type: str, application_type: str = "FIELD") -> List[tuple]:
        """
        Get rules for a specific field
        Args:
            field: Field configuration
            rule_type: Type of rule (e.g., "DIAGNOSTIC", "REMEDIATION")
            application_type: Application type filter (e.g., "FIELD", "PYTHON_FUN")
        Returns: List of (rule_id/imported_id, expression, is_imported, application_type)
        """
        rules = []

        # Regular rules
        for rule_id in field.rules:
            if rule_id in self.rules_by_id:
                rule = self.rules_by_id[rule_id]
                if rule.type == rule_type and rule.applicationType == application_type:
                    rules.append((rule_id, rule.expression, False, rule.applicationType))

        # Imported rules
        for imported_id in field.importedRules:
            if imported_id in self.imported_rules_by_id:
                rule = self.imported_rules_by_id[imported_id]
                if rule.type == rule_type and rule.applicationType == application_type:
                    rules.append((imported_id, rule.expression, True, rule.applicationType))

        return rules

    def _get_source_rules(self, source: Source, rule_type: str) -> List[tuple]:
        """
        Get source-level rules
        Returns: List of (rule_id, expression)
        """
        rules = []
        
        for rule_id in source.rules:
            if rule_id in self.rules_by_id:
                rule = self.rules_by_id[rule_id]
                if rule.type == rule_type and rule.applicationType == "SOURCE":
                    rules.append((rule_id, rule.expression))
        
        return rules

    def _build_predicate(self, expression: str, field_name: str = None) -> str:
        """
        Build SQL predicate from rule expression.
        Replaces _FIELD_ with field name, converts PostgreSQL operators to Spark SQL,
        and validates the result against an allowlist to prevent SQL injection.
        """
        original_expr = expression

        if field_name:
            _validate_ident(field_name, "field name")
            expression = expression.replace("_FIELD_", field_name)

        # Convert PostgreSQL operators to Spark SQL
        expression = re.sub(r'\s+~\s+', ' RLIKE ', expression)
        expression = re.sub(r'\s+!~\s+', ' NOT RLIKE ', expression)
        expression = re.sub(r'\s+~\*\s+', ' RLIKE ', expression)

        # Validation: check for unreplaced _FIELD_
        if "_FIELD_" in expression:
            self.logger.warning(f"⚠️  Predicate contains unreplaced _FIELD_:")
            self.logger.warning(f"    Original: {original_expr}")
            self.logger.warning(f"    Processed: {expression}")
            self.logger.warning(f"    field_name received: {field_name}")

        _validate_expression(expression)
        return expression

    def apply_diagnostic_rules(self, df_data: DataFrame, source: Source) -> DataFrame:
        """Apply diagnostic rules to filter records that need remediation"""
        self.logger.info("Applying diagnostic rules (filtering)")
        
        df_data.createOrReplaceTempView("diagnostic_data")
        field_predicates = []
        
        # Build predicates per field
        for field in source.fields:
            diagnostic_rules = self._get_field_rules(field, "DIAGNOSTIC")
            
            if not diagnostic_rules:
                continue
            
            self.logger.info(f"Field '{field.name}': found {len(diagnostic_rules)} diagnostic rules")
            
            field_conditions = []
            for rule_id, expression, is_imported, app_type in diagnostic_rules:
                self.logger.debug(f"  Rule {rule_id} (imported={is_imported}, type={app_type})")
                self.logger.debug(f"    Original expression: {expression}")

                predicate = self._build_predicate(expression, field.name)
                self.logger.debug(f"    Processed expression: {predicate}")

                if "_FIELD_" in predicate:
                    self.logger.error(f"❌ ERROR: Predicate contains unreplaced _FIELD_!")
                    self.logger.error(f"    Field: {field.name}")
                    self.logger.error(f"    Rule: {rule_id}")
                    self.logger.error(f"    Expression: {expression}")
                    self.logger.error(f"    Predicate: {predicate}")

                field_conditions.append(predicate)
                
            
            if field_conditions:
                combined = "(" + " OR ".join(field_conditions) + ")"
                field_predicates.append(combined)
                self.logger.debug(f"  Combined predicate for '{field.name}': {combined}")
        
        if not field_predicates:
            self.logger.warning("No diagnostic rules found, returning all data")
            return df_data
        
        where_clause = " OR ".join(field_predicates)

        sql_query = f"SELECT * FROM diagnostic_data WHERE {where_clause}"
        self.logger.debug(f"Diagnostic SQL: {sql_query}")

        df_filtered = self.spark.sql(sql_query)

        self.logger.info(
            f"Diagnosis filter applied ({len(field_predicates)} conditions) — "
            f"counts will be reported after persist()"
        )

        return df_filtered

    def apply_remediation_rules(self, df_data: DataFrame, source: Source, run_id: str) -> DataFrame:
        """Apply remediation rules and generate audit trail"""
        self.logger.info("Applying remediation rules")
        
        df_data.createOrReplaceTempView("remediation_data")
        
        pk_name = self._get_primary_key(source.sourceTable, source.primaryKey)
        self.logger.debug(f"Primary key detected: {pk_name}")

        audit_results = []
        
        # Apply remediation to each field
        for field in source.fields:
            remediation_rules = self._get_field_rules(field, "REMEDIATION")
            
            if not remediation_rules:
                continue
            
            self.logger.info(f"Remediating field '{field.name}' with {len(remediation_rules)} rules")

            for rule_id, expression, is_imported, app_type in remediation_rules:
                try:
                    new_value_expr = self._build_predicate(expression, field.name)
                    
                    audit_df = self.spark.sql(f"""
                        SELECT 
                            '{run_id}' as run_id,
                            {pk_name} as original_pk,
                            '{field.name}' as column_name,
                            '{source.sourceTable}' as source,
                            CAST({field.name} AS STRING) as old_value,
                            CAST({new_value_expr} AS STRING) as new_value,
                            '{rule_id}' as rule_id
                        FROM remediation_data
                    """)
                    
                    audit_results.append(audit_df)
                    
                except Exception as e:
                    self.logger.error(f"Error applying rule {rule_id} on field {field.name}: {str(e)}")
                    continue
        
        if not audit_results:
            self.logger.warning("No audit records generated")
            return self.spark.createDataFrame([], StructType([
                StructField("run_id", StringType()),
                StructField("original_pk", StringType()),
                StructField("column_name", StringType()),
                StructField("source", StringType()),
                StructField("old_value", StringType()),
                StructField("new_value", StringType()),
                StructField("rule_id", StringType())
            ]))
        
        final_audit = audit_results[0]
        for df in audit_results[1:]:
            final_audit = final_audit.unionByName(df, allowMissingColumns=True)
        
        return final_audit

    def _get_primary_key(self, table_name: str, pk_override: str = None) -> str:
        """
        Get identifier column for a table.

        Resolution order:
        1. pk_override (from Source.primaryKey config)
        2. PRIMARY KEY constraint from DB
        3. First NOT NULL column from DB
        """
        if pk_override:
            self.logger.info(f"Using configured primaryKey: {pk_override}")
            return pk_override

        parts = table_name.split('.')
        schema = parts[0] if len(parts) == 2 else self.source_schema
        table = parts[1] if len(parts) == 2 else parts[0]

        # Try PRIMARY KEY constraint first
        pk_query = f"""(
            SELECT kcu.column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
            ON tc.constraint_name = kcu.constraint_name
            WHERE tc.table_schema = '{schema}'
            AND tc.table_name = '{table}'
            AND tc.constraint_type = 'PRIMARY KEY'
            LIMIT 1
        ) as pk_query"""

        try:
            df_pk = self.spark_service.read_table(pk_query)
            rows = df_pk.collect()

            if rows:
                return rows[0]["column_name"]

            self.logger.warning(f"Table {schema}.{table} has no PRIMARY KEY constraint, searching for NOT NULL column...")

            # Fallback 2: first NOT NULL column, excluding _remediation_* metadata columns
            # (they hold a run-level value shared by all rows, not a row identifier).
            notnull_query = f"""(
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = '{schema}'
                AND table_name = '{table}'
                AND is_nullable = 'NO'
                AND column_name NOT LIKE '_remediation_%'
                ORDER BY ordinal_position
                LIMIT 1
            ) as notnull_query"""

            df_nn = self.spark_service.read_table(notnull_query)
            rows_nn = df_nn.collect()

            if rows_nn:
                col_name = rows_nn[0]["column_name"]
                self.logger.info(f"Using NOT NULL column as identifier: {col_name}")
                return col_name

            # Fallback 3: scan candidate columns (id-like names first, then all) and pick
            # the first one whose values are fully non-null and unique across the table.
            self.logger.warning(
                f"Table {schema}.{table} has no NOT NULL non-metadata column — "
                f"scanning for a unique column to use as identifier..."
            )
            candidates_query = f"""(
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = '{schema}'
                AND table_name = '{table}'
                AND column_name NOT LIKE '_remediation_%'
                ORDER BY
                    CASE WHEN lower(column_name) = 'id' THEN 0
                         WHEN lower(column_name) LIKE '%\_id' ESCAPE '\\' THEN 1
                         WHEN lower(column_name) LIKE 'id\_%' ESCAPE '\\' THEN 2
                         ELSE 3
                    END,
                    ordinal_position
            ) as candidates_query"""

            candidates = [r["column_name"] for r in self.spark_service.read_table(candidates_query).collect()]
            full_table = f"{schema}.{table}"

            for col in candidates:
                safe_col = f'"{col}"'
                stats_query = f"""(
                    SELECT COUNT(*) AS total,
                           COUNT({safe_col}) AS notnull_count,
                           COUNT(DISTINCT {safe_col}) AS unique_count
                    FROM {full_table}
                ) as stats_q"""
                row = self.spark_service.read_table(stats_query).collect()[0]
                total = row["total"]
                if total > 0 and row["notnull_count"] == total and row["unique_count"] == total:
                    self.logger.info(f"Detected unique identifier column: {col} (cardinality={total})")
                    return col

            raise ValueError(
                f"Table {schema}.{table} has no PRIMARY KEY and no unique non-null column. "
                f"Set 'primaryKey' in source config to specify the identifier column."
            )

        except ValueError:
            raise
        except Exception as e:
            self.logger.error(f"Error getting PK from {schema}.{table}: {str(e)}")
            raise

    def execute_python_fun_rules(self, df_data: DataFrame, source: Source, rule_type: str = "REMEDIATION") -> Dict[str, Any]:
        """
        Execute PYTHON_FUN rules on the data.
        These are custom Python functions that operate on the entire DataFrame.

        Args:
            df_data: DataFrame to check
            source: Source configuration
            rule_type: Type of rule to execute ("DIAGNOSTIC" or "REMEDIATION")

        Returns:
            Dictionary with results from custom Python functions
        """
        self.logger.info(f"Executing PYTHON_FUN rules (type={rule_type})")
        python_fun_results = {}

        for field in source.fields:
            python_fun_rules = self._get_field_rules(field, rule_type, "PYTHON_FUN")

            if not python_fun_rules:
                continue

            self.logger.info(f"Field '{field.name}': found {len(python_fun_rules)} PYTHON_FUN rules")

            for rule_id, expression, is_imported, app_type in python_fun_rules:
                try:
                    # Call the appropriate custom function based on expression
                    if expression == "check_field_duplicates":
                        result = CustomFunctions.check_field_duplicates(df_data, field.name)

                        check_key = f"{source.sourceTable}.{field.name}.rule_{rule_id}"
                        python_fun_results[check_key] = result

                        if result["has_duplicates"]:
                            self.logger.warning(
                                f"PYTHON_FUN check failed: {source.sourceTable}.{field.name} - "
                                f"Rule {rule_id} - {result['unique_duplicated_values']} duplicate values found"
                            )
                        else:
                            self.logger.info(f"PYTHON_FUN check passed: {source.sourceTable}.{field.name} - Rule {rule_id}")
                    else:
                        self.logger.warning(f"Unknown PYTHON_FUN expression: {expression}")

                except Exception as e:
                    self.logger.error(f"Error executing PYTHON_FUN rule {rule_id} on field {field.name}: {str(e)}")
                    continue

        return python_fun_results

    def execute_ai_enrichment_rules(
        self,
        df_data: DataFrame,
        source: Source,
        rule_type: str = "REMEDIATION",   # debe coincidir con rule.type en el JSON
    ) -> tuple[Dict[str, Any], DataFrame]:
        """
        Execute AI_ENRICHMENT rules on the data.

        Each rule derives a new column from an existing field using a generative model.
        The enriched DataFrame is threaded through all rules so every new column is
        available to subsequent rules.

        Args:
            df_data: DataFrame to enrich
            source: Source configuration
            rule_type: Type of rule to execute

        Returns:
            Tuple of (results_dict, enriched_df) where results_dict is keyed by
            source.field.rule_id and enriched_df carries all new columns.
        """
        self.logger.debug(f"AI_ENRICHMENT entered (type={rule_type}, fields={len(source.fields)})")
        ai_enrichment_results = {}

        for field in source.fields:
            ai_enrich_rules = self._get_field_rules(field, rule_type, "AI_ENRICHMENT")

            if not ai_enrich_rules:
                continue

            self.logger.debug(f"Field '{field.name}': {len(ai_enrich_rules)} AI_ENRICHMENT rules")

            for rule_id, expression, is_imported, app_type in ai_enrich_rules:
                try:
                    rule = self.rules_by_id.get(rule_id)

                    new_column_name = getattr(rule, "targetColumn", None) or f"enr_{field.name}"
                    model_name = rule.model if rule else None

                    self.logger.debug(
                        f"AI_ENRICHMENT {source.sourceTable}.{field.name} -> {new_column_name} "
                        f"(rule={rule_id}, model={model_name})"
                    )

                    result = AIEnrichment.execute_ai_enrichment(
                        df=df_data,
                        field_name=field.name,
                        new_column_name=new_column_name,
                        prompt_template=expression,
                        model_name=model_name,
                        field_type=field.internalType or "string",
                    )

                    # Thread the enriched DataFrame forward so subsequent rules see new columns
                    df_data = result["enriched_df"]

                    check_key = f"{source.sourceTable}.{field.name}.rule_{rule_id}"
                    ai_enrichment_results[check_key] = {
                        "has_enrichment": result["has_enrichment"],
                        "source_field": field.name,
                        "new_column": result["new_column"],
                        "total_enriched": result["total_enriched"],
                        "mappings": result.get("mappings", []),
                        "rule_id": str(rule_id),
                        "model_name": model_name or "gemini-2.0-flash",
                    }

                    if result["has_enrichment"]:
                        self.logger.info(
                            f"AI_ENRICHMENT {source.sourceTable}.{field.name} -> column '{new_column_name}' "
                            f"({result['total_enriched']} values mapped)"
                        )
                    else:
                        self.logger.debug(
                            f"AI_ENRICHMENT {source.sourceTable}.{field.name} rule {rule_id}: no enrichments"
                        )

                except Exception as e:
                    self.logger.error(
                        f"Error in AI_ENRICHMENT rule {rule_id} on field {field.name}: {e}",
                        exc_info=True,
                    )

        return ai_enrichment_results, df_data
    def execute_ai_fun_rules(
        self,
        df_data: DataFrame,
        source: Source,
        python_fun_results: Dict[str, Any],
        rule_type: str = "REMEDIATION",
    ) -> Dict[str, Any]:
        """
        Execute AI_FUN remediation rules on the data.

        These rules use generative AI to suggest corrections for invalid values
        detected by prior diagnosis.

        Args:
            df_data: DataFrame to remediate
            source: Source configuration
            python_fun_results: Results from prior diagnosis (PYTHON_FUN and AI_FUN checks)
            rule_type: Type of rule to execute

        Returns:
            Dictionary with AI remediation results keyed by source.field.rule_id
        """
        self.logger.debug(f"AI_FUN entered (type={rule_type}, fields={len(source.fields)})")
        ai_remediation_results = {}

        # Resolve audited table name: bq_audited_tables.{base_table}_audited
        base_table = source.sourceTable.split(".")[-1]
        audited_table = f"bq_audited_tables.{base_table}_audited"

        # Load invalid values from the audited table produced by diagnosis.
        # Key: (field column, diagnosis rule id) -> list of distinct invalid values.
        audited_invalid_by_field_rule: Dict[tuple, List[str]] = {}
        try:
            df_audited = self.spark_service.read_table(audited_table)
            audited_columns = set(df_audited.columns)
            self.logger.debug(f"[AI_FUN] Audited table '{audited_table}' columns: {df_audited.columns}")

            if {"Nombre_columna", "Id_regla", "Valor_no_conforme", "Estado_conformidad"}.issubset(audited_columns):
                field_col = "Nombre_columna"
                rule_cols = ["Id_regla"]
                invalid_col = "Valor_no_conforme"
                status_col = "Estado_conformidad"
            elif {"columna_con_hallazgo", "nombre_regla", "hallazgo", "estado_conformidad"}.issubset(audited_columns):
                field_col = "columna_con_hallazgo"
                rule_cols = []
                if "rule_id" in audited_columns:
                    rule_cols.append("rule_id")
                rule_cols.append("nombre_regla")
                invalid_col = "hallazgo"
                status_col = "estado_conformidad"
            else:
                raise ValueError(
                    f"Audited table schema does not contain supported AI_FUN columns. "
                    f"Available columns: {df_audited.columns}"
                )

            self.logger.debug(
                f"[AI_FUN] Reading invalid values from '{audited_table}' using "
                f"field='{field_col}', rules={rule_cols}, invalid='{invalid_col}', status='{status_col}'"
            )

            no_conforme_rows = (
                df_audited
                .filter(F.upper(F.trim(F.col(status_col))) == F.lit("NO CONFORME"))
                .select(
                    F.col(field_col).alias("_audit_field"),
                    F.col(invalid_col).alias("_audit_invalid"),
                    *[F.col(rule_col).cast("string").alias(f"_audit_rule_{idx}") for idx, rule_col in enumerate(rule_cols)],
                )
                .filter(F.col("_audit_invalid").isNotNull())
                .distinct()
                .collect()
            )
            for row in no_conforme_rows:
                for idx, _rule_col in enumerate(rule_cols):
                    audit_rule = row[f"_audit_rule_{idx}"]
                    if audit_rule is None:
                        continue
                    key = (row["_audit_field"], str(audit_rule))
                    if key not in audited_invalid_by_field_rule:
                        audited_invalid_by_field_rule[key] = []
                    audited_invalid_by_field_rule[key].append(row["_audit_invalid"])

            available_keys = list(audited_invalid_by_field_rule.keys())
            self.logger.info(
                f"[AI_FUN] Loaded {sum(len(v) for v in audited_invalid_by_field_rule.values())} invalid values "
                f"across {len(available_keys)} (field, rule) pairs"
            )
            self.logger.debug(f"[AI_FUN] Available audited (field, rule) keys: {available_keys[:50]}")
        except Exception as e:
            self.logger.warning(
                f"[AI_FUN] Could not load audited table '{audited_table}': {e}. "
                "Falling back to python_fun_results."
            )

        self.logger.debug(
            f"[AI_FUN] python_fun_results keys: "
            f"{list(python_fun_results.keys()) if python_fun_results else '(empty)'}"
        )

        for field in source.fields:
            ai_fun_rules = self._get_field_rules(field, rule_type, "AI_FUN")

            if not ai_fun_rules:
                continue

            self.logger.debug(f"Field '{field.name}': {len(ai_fun_rules)} AI_FUN rules")

            for rule_id, expression, is_imported, app_type in ai_fun_rules:
                try:
                    rule = self.rules_by_id.get(rule_id)
                    diagnosis_rule_id = getattr(rule, "diagnosisRuleId", None)
                    audit_rule_candidates = []
                    if diagnosis_rule_id:
                        audit_rule_candidates.append(str(diagnosis_rule_id))
                    audit_rule_candidates.append(str(rule_id))
                    audit_keys = [(field.name, candidate) for candidate in audit_rule_candidates]
                    self.logger.info(
                        f"[AI_FUN] Searching invalid values for source='{source.sourceTable}', "
                        f"field='{field.name}', remediation_rule='{rule_id}', diagnosis_rule='{diagnosis_rule_id}', "
                        f"audit_keys={audit_keys}"
                    )

                    matched_audit_key = next(
                        (audit_key for audit_key in audit_keys if audit_key in audited_invalid_by_field_rule),
                        None,
                    )
                    if matched_audit_key:
                        invalid_values = audited_invalid_by_field_rule[matched_audit_key]
                        self.logger.info(
                            f"[AI_FUN] Found {len(invalid_values)} invalid values in audited table for {matched_audit_key}. "
                            f"Sample: {invalid_values[:10]}"
                        )
                    else:
                        self.logger.warning(
                            f"[AI_FUN] No audited invalid values found for candidate keys {audit_keys}. "
                            f"Available keys: {list(audited_invalid_by_field_rule.keys())[:50]}"
                        )
                        invalid_values = []
                        matched_python_keys = []
                        for check_key, check_result in python_fun_results.items():
                            if field.name in check_key and source.sourceTable in check_key:
                                matched_python_keys.append(check_key)
                                invalid_values.extend(
                                    check_result.get("sample_duplicate_values", [])
                                )
                        self.logger.info(
                            f"[AI_FUN] python_fun_results fallback matched keys for field '{field.name}': "
                            f"{matched_python_keys}; invalid_count={len(invalid_values)}; sample={invalid_values[:10]}"
                        )

                    model_name = rule.model if rule else None

                    result = AIFunctions.execute_ai_remediation(
                        df=df_data,
                        field_name=field.name,
                        prompt_template=expression,
                        invalid_values=invalid_values,
                        model_name=model_name,
                        field_type=field.internalType or "string",
                    )

                    check_key = f"{source.sourceTable}.{field.name}.rule_{rule_id}"
                    ai_remediation_results[check_key] = result

                    if result["has_remediations"]:
                        self.logger.info(
                            f"AI_FUN remediation: {source.sourceTable}.{field.name} - "
                            f"Rule {rule_id} - {result['total_remediated']} corrections suggested"
                        )
                    else:
                        self.logger.info(
                            f"AI_FUN remediation: {source.sourceTable}.{field.name} - "
                            f"Rule {rule_id} - no corrections needed"
                        )

                except Exception as e:
                    self.logger.error(
                        f"Error executing AI_FUN rule {rule_id} on field {field.name}: {str(e)}"
                    )
                    continue

        return ai_remediation_results

    def _write_remediation_results(
        self,
        run_id: str,
        source_table: str,
        field_name: str,
        rule_id: int,
        remediation_result: Dict[str, Any],
        target_schema: str = "bq_results",
    ) -> None:
        """Write AI remediation results to bq_results.ai_remediation."""
        remediation_schema = StructType([
            StructField("run_id", StringType(), False),
            StructField("source_name", StringType(), False),
            StructField("column_name", StringType(), False),
            StructField("rule_id", StringType(), False),
            StructField("original_value", StringType(), True),
            StructField("corrected_value", StringType(), True),
            StructField("reason", StringType(), True),
            StructField("ai_confidence", StringType(), True),
            StructField("timestamp", TimestampType(), False),
        ])

        rows = []
        timestamp = datetime.now()

        for rem in remediation_result["remediations"]:
            rows.append(Row(
                run_id=run_id,
                source_name=source_table,
                column_name=field_name,
                rule_id=str(rule_id),
                original_value=str(rem["original"]),
                corrected_value=str(rem["corrected"]),
                reason=str(rem.get("reason", "")),
                ai_confidence=str(remediation_result["ai_confidence"]),
                timestamp=timestamp,
            ))

        if rows:
            df = self.spark.createDataFrame(rows, schema=remediation_schema)
            self.save_to_postgres(df, f"{target_schema}.ai_remediation")
            self.logger.info(
                f"Wrote {len(rows)} remediation suggestions to {target_schema}.ai_remediation"
            )

    def _load_existing_diagnosis(
        self,
        gcs_base: str,
        base_table: str,
    ) -> "DataFrame | None":
        """
        Check GCS for a pending (status=pending) diagnosis file for this table.
        Returns df_bad loaded from GCS Parquet, or None if no reusable diagnosis exists.
        Non-fatal: any GCS error returns None so fresh diagnosis proceeds.
        """
        import json as _json
        from google.cloud import storage as _gcs

        bucket_name = gcs_base.replace("gs://", "").split("/")[0]
        blob_prefix = gcs_base.replace("gs://", "").partition("/")[2]
        manifest_blob_path = f"{blob_prefix}/{base_table}/_manifest.json"

        try:
            client = _gcs.Client()
            blob = client.bucket(bucket_name).blob(manifest_blob_path)
            if not blob.exists():
                return None
            manifest = _json.loads(blob.download_as_text())
            if manifest.get("status") != "pending":
                return None
            self.logger.info(
                f"Reusing pending diagnosis: table={base_table} "
                f"run_id={manifest['run_id']} rows={manifest['row_count']:,} "
                f"timestamp={manifest['timestamp']}"
            )
            return self.spark.read.parquet(manifest["data_path"])
        except Exception as e:
            self.logger.warning(
                f"Could not read diagnosis manifest ({base_table}): {e} — running fresh diagnosis"
            )
            return None

    def save_to_postgres(self, df: DataFrame, table_name: str, mode: str = "append", parallel: bool = True):
        """Save DataFrame to PostgreSQL using SparkService.

        parallel=False forces coalesce(1) — use for tiny writes like r_control and metrics
        where FK ordering matters and row count is always small.
        """
        record_count = df.count()
        try:
            self.spark_service.write_table(df, table_name, mode=mode, parallel=parallel)
            self.logger.info(f"Saved {record_count:,} records to {table_name}")
        except Exception as e:
            self.logger.error(f"Error saving data to {table_name}: {e}", exc_info=True)
            raise

    def run_complete_remediation(
        self, 
        source_id: int, 
        run_id: str, 
        sample_fraction: float = 1.0,
        calculate_metrics: bool = True,
        target_schema: str = "bq_results"
    ) -> Dict[str, Any]:
        """
        Execute complete remediation process for a specific source
        
        Args:
            source_id: Source ID to remediate
            run_id: UUID of the run
            sample_fraction: Sample fraction (0-1)
            calculate_metrics: Whether to calculate detailed metrics
            target_schema: Target schema
        
        Returns:
            Dict with remediation results
        """
        start_time = datetime.now()
        
        source = next((s for s in self.config.sources if s.id == source_id), None)
        if not source:
            raise ValueError(f"Source with ID {source_id} not found in configuration")
        
        self.logger.debug(f"Starting complete remediation for: {source.sourceTable}")

        import json as _json
        from google.cloud import storage as _gcs_storage

        diagnosis_gcs_base = self.settings.diagnosis_failed_records_bucket
        base_table = source.sourceTable.split(".")[-1]

        # 1. Lightweight DB COUNT — no executor memory, always fresh.
        original_count = self.spark_service.count_rows(
            f"{self.source_schema}.{source.sourceTable}"
        )

        # Resolve identifier column once — reused for the partitioned read below
        # and for remediation/versioning later in this method.
        pk_name = self._get_primary_key(source.sourceTable, source.primaryKey)
        self.logger.info(f"Identifier column resolved: {pk_name}")

        # 2. Check for a reusable pending diagnosis from a previous run.
        df_bad = self._load_existing_diagnosis(diagnosis_gcs_base, base_table)
        _diagnosis_from_cache = df_bad is not None

        if not _diagnosis_from_cache:
            # Fresh diagnosis: single lazy JDBC scan → filter → pin f rows.
            df_source = self.load_source_data(source.sourceTable, sample_fraction, pk_name=pk_name)
            df_bad = self.apply_diagnostic_rules(df_source, source)
            df_bad.persist()
            filtered_count = df_bad.count()    # triggers the single JDBC scan

            # Write findings + manifest to GCS for traceability / resume capability.
            gcs_data_path = f"{diagnosis_gcs_base}/{base_table}/data"
            try:
                df_bad.write.mode("overwrite").parquet(gcs_data_path)
                manifest = {
                    "table": source.sourceTable,
                    "run_id": run_id,
                    "timestamp": datetime.now().isoformat(),
                    "row_count": filtered_count,
                    "status": "pending",
                    "data_path": gcs_data_path,
                }
                _bucket_name = diagnosis_gcs_base.replace("gs://", "").split("/")[0]
                _blob_prefix = diagnosis_gcs_base.replace("gs://", "").partition("/")[2]
                _manifest_blob = f"{_blob_prefix}/{base_table}/_manifest.json"
                _gcs_storage.Client().bucket(_bucket_name).blob(_manifest_blob).upload_from_string(
                    _json.dumps(manifest, indent=2), content_type="application/json"
                )
                self.logger.info(
                    f"✓ Diagnosis findings → {gcs_data_path} ({filtered_count:,} rows)"
                )
            except Exception as _gcs_err:
                self.logger.warning(f"GCS diagnosis write failed (non-fatal): {_gcs_err}")

            del df_source    # drop source lineage — full N never held in executor memory
        else:
            df_bad.persist()
            filtered_count = df_bad.count()

        self.logger.info(
            f"Non-compliant rows: {filtered_count:,} of {original_count:,} "
            f"({filtered_count/original_count*100:.2f}%) "
            f"[{'cached' if _diagnosis_from_cache else 'fresh'}]"
        )
        
        if filtered_count == 0:
            self.logger.info("No records need remediation")

            control_data = {
                "run_id": run_id,
                "timestamp": datetime.now(),
                "source_table": source.sourceTable,
                "versioned_table": None,
                "enriched_table": None,
                "total_records": original_count,
                "records_needing_remediation": 0,
                "total_transformed": 0,
                "total_failed": 0,
                "success_rate": Decimal("100.00"),
                "missing_values_count": 0,
                "missing_values_percent": Decimal("0.00"),
                "duplicate_count": 0,
                "duplicate_percent": Decimal("0.00"),
                "numeric_stats": None,
                "sample_fraction": sample_fraction,
                "execution_time_seconds": int((datetime.now() - start_time).total_seconds())
            }

            # Use MetricsCalculator's schema to avoid type inference issues
            metrics_calc = MetricsCalculator(self.spark_service, run_id)
            df_control = metrics_calc._crear_dataframe_con_schema([control_data], metrics_calc.CONTROL_SCHEMA)
            self.save_to_postgres(df_control, f"{target_schema}.r_control", mode="append", parallel=False)
            df_bad.unpersist()
            return {
                "status": "success",
                "run_id": run_id,
                "source_table": source.sourceTable,
                "versioned_table": None,
                "versioned_record_count": 0,
                "total_records": original_count,
                "records_needing_remediation": 0,
                "total_transformed": 0,
                "total_failed": 0,
                "success_rate": 100.0
            }


        # 3. Apply remediation
        df_audit_raw = self.apply_remediation_rules(df_bad, source, run_id)

        # Config-derived flag: does this source have any FIELD REMEDIATION rules?
        # Replaces the old df_audit_raw.count() > 0 check, which recomputed the
        # full lineage (a complete f×C Spark job) just to produce a boolean.
        has_field_rules = any(
            self._get_field_rules(f, "REMEDIATION") for f in source.fields
        )

        # 3.1 Per-rule breakdown (from raw audit before dedup)
        df_rules_stats = (
            df_audit_raw.groupBy("rule_id")
            .agg(
                F.count("*").alias("total"),
                F.sum(F.when(F.col("new_value").isNotNull(), 1).otherwise(0)).alias("success"),
                F.sum(F.when(F.col("new_value").isNull(), 1).otherwise(0)).alias("failed")
            )
        )
        rules_breakdown = []
        for row in df_rules_stats.collect():
            t = int(row["total"])
            s = int(row["success"])
            f = int(row["failed"])
            rules_breakdown.append({
                "rule_id": row["rule_id"],
                "total": t,
                "success": s,
                "failed": f,
                "success_rate": round((s / t * 100), 2) if t > 0 else 0
            })

        # 3.2 Multi-rule records: records touched by >1 rule (for transformation history)
        # Spark join replaces the old driver-side collect+isin anti-pattern.
        df_multi_rule_pks = (
            df_audit_raw.filter("new_value IS NOT NULL")
            .groupBy("original_pk")
            .agg(F.countDistinct("rule_id").alias("rule_count"))
            .filter("rule_count > 1")
            .select("original_pk")
        )
        df_multi = (
            df_audit_raw
            .join(df_multi_rule_pks, on="original_pk", how="inner")
            .filter("new_value IS NOT NULL")
        )

        # multi_rule_records is reporting-only data (persisted in bq_results.remediation).
        # For large sources the full collect exceeds driver maxResultSize, so we only
        # include a bounded sample (first 500 pks) plus the total count.
        _MULTI_RULE_SAMPLE = 500
        df_multi_agg = (
            df_multi
            .groupBy("original_pk")
            .agg(
                F.collect_list(
                    F.struct(
                        F.col("rule_id"),
                        F.col("column_name"),
                        F.col("old_value"),
                        F.col("new_value"),
                    )
                ).alias("transformations")
            )
        )
        multi_rule_total: int = df_multi_agg.count()
        multi_rule_records = [
            {
                "record_pk": r["original_pk"],
                "transformations": [
                    {
                        "rule_id": t["rule_id"],
                        "column": t["column_name"],
                        "old_value": t["old_value"],
                        "new_value": t["new_value"],
                    }
                    for t in r["transformations"]
                ],
            }
            for r in df_multi_agg.limit(_MULTI_RULE_SAMPLE).collect()
        ]

        self.logger.info(f"Rules breakdown: {len(rules_breakdown)} rules")
        self.logger.info(f"Records with multi-rule transformations: {multi_rule_total:,} (sample: {len(multi_rule_records)})")

        # 3.4 Deduplicate: keep only the result from the highest rule_id per (pk, column)
        from pyspark.sql.window import Window
        w = Window.partitionBy("original_pk", "column_name").orderBy(F.col("rule_id").cast("int").desc())
        df_audit = (
            df_audit_raw
            .withColumn("_rn", F.row_number().over(w))
            .filter(F.col("_rn") == 1)
            .drop("_rn")
        )

        # 3.4.1 Build df_corr: lazy projection of df_bad through deduped corrections.
        # df_bad remains persisted until after df_corr is written (upsert step).
        version_manager = TableVersionManager(self.spark_service, self.source_schema)
        df_corr = version_manager._build_corrected_df(
            df_bad=df_bad,
            df_remediation=df_audit,
            source_table=source.sourceTable,
            run_id=run_id,
            pk_name=pk_name,
        )

        # 3.5. Execute PYTHON_FUN rules (custom Python validation/checks on non-compliant rows)
        python_fun_results = self.execute_python_fun_rules(df_bad, source)
        if python_fun_results:
            self.logger.info(f"✓ Executed {len(python_fun_results)} PYTHON_FUN checks")

        # 3.6. Execute AI_FUN remediation rules on the f non-compliant rows
        ai_remediation_results = self.execute_ai_fun_rules(
            df_bad, source, python_fun_results
        )
        if ai_remediation_results:
            self.logger.info(f"✓ Executed {len(ai_remediation_results)} AI_FUN remediation checks")

        # 3.7. Convert AI_FUN suggestions into standard remediation audit rows via a
        # single join — replaces the previous per-suggestion filter().count() loop
        # that launched one Spark job per AI correction.
        ai_suggestion_rows = []
        for check_key, ai_result in ai_remediation_results.items():
            if not ai_result.get("has_remediations"):
                continue
            parts = check_key.rsplit(".rule_", 1)
            ai_field = parts[0].replace(f"{source.sourceTable}.", "", 1)
            ai_rule_id = parts[1] if len(parts) > 1 else "0"
            for rem in ai_result.get("remediations", []):
                original_val = rem.get("original")
                corrected_val = rem.get("corrected")
                if not original_val or not corrected_val or original_val == corrected_val:
                    continue
                ai_suggestion_rows.append((ai_field, str(original_val), str(corrected_val), str(ai_rule_id)))

        if ai_suggestion_rows:
            from pyspark.sql.types import StructType as ST, StructField as SF
            suggestions_schema = ST([
                SF("_ai_field",     StringType(), False),
                SF("_ai_original",  StringType(), False),
                SF("_ai_corrected", StringType(), False),
                SF("_ai_rule_id",   StringType(), False),
            ])
            df_suggestions = self.spark.createDataFrame(ai_suggestion_rows, suggestions_schema)

            # Explode suggestions across all affected non-compliant rows in one join.
            # Each unique (field, original_value) pair joins to all matching f-row subset.
            distinct_fields = list({r[0] for r in ai_suggestion_rows})
            source_cols = (
                df_bad
                .select(
                    F.col(pk_name).cast("string").alias("_src_pk"),
                    *[F.col(f).cast("string").alias(f"_src_{f}") for f in distinct_fields]
                )
            )
            # Unpivot source into (pk, field, value) for the join
            unpivot_exprs = []
            for f in distinct_fields:
                unpivot_exprs.append(
                    F.struct(
                        F.lit(f).alias("_col"),
                        F.col(f"_src_{f}").alias("_val"),
                    )
                )
            df_src_long = (
                source_cols
                .select("_src_pk", F.explode(F.array(*unpivot_exprs)).alias("_kv"))
                .select("_src_pk", F.col("_kv._col").alias("_src_field"), F.col("_kv._val").alias("_src_val"))
            )
            df_ai_audit = (
                df_src_long
                .join(df_suggestions,
                      (df_src_long["_src_field"] == df_suggestions["_ai_field"]) &
                      (df_src_long["_src_val"] == df_suggestions["_ai_original"]),
                      how="inner")
                .select(
                    F.lit(run_id).alias("run_id"),
                    F.col("_src_pk").alias("original_pk"),
                    F.col("_src_field").alias("column_name"),
                    F.lit(source.sourceTable).alias("source"),
                    F.col("_src_val").alias("old_value"),
                    F.col("_ai_corrected").alias("new_value"),
                    F.col("_ai_rule_id").alias("rule_id"),
                )
            )
            ai_match_count = df_ai_audit.count()
            self.logger.info(f"[AI_FUN] Single-join produced {ai_match_count:,} AI audit rows")
            if ai_match_count > 0:
                df_audit = df_audit.unionByName(df_ai_audit, allowMissingColumns=True)

        #3.8 Execute AI_ENRICHMENT enrichment rules on the f non-compliant rows
        ai_enrichment_results, df_bad = self.execute_ai_enrichment_rules(
            df_bad, source, rule_type="REMEDIATION"
        )
        enriched_table_name = None
        enriched_record_count = 0
        df_valores_enrichment = None
        enrichment_rows = []
        if ai_enrichment_results:
            self.logger.info(f"✓ Executed {len(ai_enrichment_results)} AI_ENRICHMENT checks")

            # 3.8.1 Save valores_enrichment audit rows
            enrichment_rows = []
            for check_key, enr in ai_enrichment_results.items():
                if not enr.get("has_enrichment"):
                    continue
                for m in enr.get("mappings", []):
                    enrichment_rows.append({
                        "run_id": run_id,
                        "source_table": source.sourceTable,
                        "source_field": enr["source_field"],
                        "target_column": enr["new_column"],
                        "original_value": str(m["original"]),
                        "enriched_value": str(m["enriched"]),
                        "rule_id": enr["rule_id"],
                        "model_name": enr["model_name"],
                    })

            if enrichment_rows:
                enr_schema = StructType([
                    StructField("run_id",         StringType(), True),
                    StructField("source_table",   StringType(), True),
                    StructField("source_field",   StringType(), True),
                    StructField("target_column",  StringType(), True),
                    StructField("original_value", StringType(), True),
                    StructField("enriched_value", StringType(), True),
                    StructField("rule_id",        StringType(), True),
                    StructField("model_name",     StringType(), True),
                ])
                df_valores_enrichment = self.spark.createDataFrame(enrichment_rows, enr_schema)
                # NOTE: save happens AFTER r_control (FK constraint), see step 8 below
            else:
                df_valores_enrichment = None

            # 3.8.2 Create separate versioned enriched table
            try:
                enr_version_manager = TableVersionManager(self.spark_service, self.source_schema)
                enriched_table_name, enriched_record_count = enr_version_manager.create_enriched_table(
                    df_enriched=df_bad,
                    source_table=source.sourceTable,
                    run_id=run_id,
                )
                self.logger.info(f"✓ Enriched versioned table: {enriched_table_name} ({enriched_record_count:,} records)")
            except Exception as enr_err:
                self.logger.error(f"❌ Error creating enriched versioned table: {enr_err}", exc_info=True)

        # 4. Calculate basic metrics based on UNIQUE RECORDS (PKs), not transformation rows.
        # Exclude rows where old == new (rule produced no actual change).
        # Use IS NULL check on old_value because NULL != 'x' evaluates to NULL in SQL.
        # persist() BEFORE the count so this first action materializes the cache —
        # after it, df_audit no longer depends on df_bad's lineage.
        df_audit.persist()
        total_transformed = (
            df_audit.filter(
                "new_value IS NOT NULL AND (old_value IS NULL OR new_value != old_value)"
            )
            .select("original_pk").distinct().count()
        )

        # Only count as "failed" records that actually went through a FIELD rule but got no
        # transformation. has_field_rules comes from the config (computed at step 3) — if all
        # rules errored out the records were genuinely not fixed, so counting them as failed
        # is more accurate than the old df_audit_raw.count() emptiness check.
        not_fixed = (filtered_count - total_transformed) if has_field_rules else 0

        # 4.5. Checkpoint df_corr and release df_bad early. df_corr's lineage runs through
        # df_bad (single-join projection), so unpersisting df_bad without a materialized
        # checkpoint would force the upsert below to recompute from the full JDBC scan.
        # All other df_bad consumers (PYTHON_FUN, AI_FUN, AI_ENRICHMENT, df_audit) have
        # already run/materialized by this point. Any failure here (including
        # setCheckpointDir itself — e.g. filesystem scheme not available) is non-fatal:
        # we fall back to the old behavior, df_bad stays cached until after the upsert.
        ckpt_path = None
        try:
            ckpt_path = self.spark_service.set_run_checkpoint_dir(self.tenant_id, run_id)
            df_corr = df_corr.checkpoint(eager=True)
            df_bad.unpersist()
        except Exception as ckpt_err:
            self.logger.warning(f"Checkpoint failed, keeping df_bad persisted (fallback): {ckpt_err}")

        # 5. Upsert the f corrected rows into the canonical {table}_fixed table (O(f) write).
        versioned_table_name = None
        versioned_record_count = 0

        try:
            versioned_table_name, versioned_record_count = version_manager.upsert_remediated_table(
                df_corr=df_corr,
                source_table=source.sourceTable,
                pk_name=pk_name,
                estimated_rows=filtered_count,
            )
            self.logger.info(f"✓ Upserted {versioned_record_count:,} rows → {versioned_table_name}")

        except Exception as version_error:
            self.logger.error(f"Error upserting remediated table: {version_error}", exc_info=True)
            versioned_table_name = None
        finally:
            if ckpt_path:
                self.spark_service.cleanup_checkpoint_dir(ckpt_path)

        # Release the f-row source subset if the checkpoint fallback kept it cached.
        if df_bad.is_cached:
            df_bad.unpersist()

        # 5.5. Optional incremental versioned snapshot ({table}_fixed_v1, _v2, ...) —
        # off by default (ENABLE_VERSIONED_FIXED_TABLES). Distinct from the canonical
        # upsert above: this is a full O(N) copy of the entire source table with
        # corrections applied, not an O(f) upsert of just the corrected rows. df_source
        # is intentionally re-read here (fresh, partitioned) rather than reused, since
        # the O(f) memory lifecycle already dropped/never loaded the full-table
        # reference by this point (fresh-diagnosis path deletes it; the diagnosis-cache
        # path never loads it at all).
        if self.settings.enable_versioned_fixed_tables:
            try:
                df_source_snapshot = self.load_source_data(
                    source.sourceTable, sample_fraction, pk_name=pk_name
                )
                versioned_snapshot_name, versioned_snapshot_count = version_manager.create_remediated_table(
                    df_source=df_source_snapshot,
                    df_remediation=df_audit,
                    source_table=source.sourceTable,
                    run_id=run_id,
                    pk_name=pk_name,
                )
                self.logger.info(
                    f"✓ Created versioned snapshot {versioned_snapshot_name} "
                    f"({versioned_snapshot_count:,} rows)"
                )
            except Exception as snapshot_error:
                self.logger.error(
                    f"Error creating versioned snapshot table: {snapshot_error}", exc_info=True
                )

        # 6. Prepare control data
        control_data = {
            "run_id": run_id,
            "timestamp": datetime.now(),
            "source_table": source.sourceTable,
            "versioned_table": versioned_table_name,
            "enriched_table": enriched_table_name,
            "total_records": original_count,
            "records_needing_remediation": filtered_count,
            "total_transformed": total_transformed,
            "total_failed": not_fixed,
            "sample_fraction": sample_fraction
        }

        # 7. Write r_control FIRST (parent record must exist before foreign key references)
        if calculate_metrics:
            try:
                metrics_calculator = MetricsCalculator(self.spark_service, run_id)
                metrics_calculator.calcular_y_guardar_todas_metricas(
                    control_data,
                    df_audit,
                    target_schema,
                    include_distribution=False
                )
                self.logger.info("✓ Metrics calculated and saved")
            except Exception as metrics_error:
                self.logger.error(f"Error calculating metrics: {str(metrics_error)}")

                # calcular_y_guardar_todas_metricas() writes r_control BEFORE it writes
                # r_metrics_detail, so a failure in the metrics-detail step still leaves
                # a valid r_control row for this run_id. Only write the placeholder
                # fallback row when that first write never happened — otherwise this
                # INSERT hits r_control's PK and crashes the whole job on what was
                # originally a non-fatal metrics error.
                _validate_uuid(run_id)
                _validate_ident(target_schema, "target_schema")
                existing = self.spark_service.count_rows(
                    f"(SELECT 1 FROM {target_schema}.r_control WHERE run_id = '{run_id}') AS _rc"
                )
                if existing == 0:
                    control_data.update({
                        "success_rate": Decimal(str(round((total_transformed / original_count * 100), 2))) if original_count > 0 else Decimal("100.00"),
                        "missing_values_count": 0,
                        "missing_values_percent": Decimal("0.00"),
                        "duplicate_count": 0,
                        "duplicate_percent": Decimal("0.00"),
                        "numeric_stats": None,
                        "execution_time_seconds": int((datetime.now() - start_time).total_seconds())
                    })
                    # Use MetricsCalculator's schema to avoid type inference issues
                    metrics_calc = MetricsCalculator(self.spark_service, run_id)
                    df_control = metrics_calc._crear_dataframe_con_schema([control_data], metrics_calc.CONTROL_SCHEMA)
                    self.save_to_postgres(df_control, f"{target_schema}.r_control", mode="append")
        else:
            control_data.update({
                "success_rate": Decimal(str(round((total_transformed / original_count * 100), 2))) if original_count > 0 else Decimal("100.00"),
                "missing_values_count": 0,
                "missing_values_percent": Decimal("0.00"),
                "duplicate_count": 0,
                "duplicate_percent": Decimal("0.00"),
                "numeric_stats": None,
                "execution_time_seconds": int((datetime.now() - start_time).total_seconds())
            })
            # Use MetricsCalculator's schema to avoid type inference issues
            metrics_calc = MetricsCalculator(self.spark_service, run_id)
            df_control = metrics_calc._crear_dataframe_con_schema([control_data], metrics_calc.CONTROL_SCHEMA)
            self.save_to_postgres(df_control, f"{target_schema}.r_control", mode="append", parallel=False)

        # 8. Save results AFTER r_control (FK constraint: run_id must exist in r_control first)
        # Large audit + enrichment writes use parallel=True (up to _WRITE_PARTITIONS connections).
        # Drop exact no-ops (rule returned the same value, null-safe): they dominated the
        # measured 38M-row write (42 of 58 min wall-clock) and carry no information. Failed
        # rows (new_value NULL with non-NULL old_value) are kept for diagnostics/dashboards.
        # Metrics above are unaffected — they were computed on the full cached df_audit.
        df_audit_write = df_audit.filter("NOT (old_value <=> new_value)")
        self.save_to_postgres(df_audit_write, f"{target_schema}.remediation", mode="append", parallel=True)

        if df_valores_enrichment is not None:
            self.save_to_postgres(df_valores_enrichment, f"{target_schema}.valores_enrichment", mode="append", parallel=True)
            self.logger.info(f"✓ Saved {len(enrichment_rows)} rows to {target_schema}.valores_enrichment")

        # 9. Release the f-row audit from executor memory — all writes complete.
        df_audit.unpersist()
    
        # Build AI_FUN summary for output.json
        ai_fun_summary = []
        for check_key, result in ai_remediation_results.items():
            parts = check_key.rsplit(".rule_", 1)
            ai_fun_summary.append({
                "check_key": check_key,
                "has_remediations": result["has_remediations"],
                "total_suggested": result["total_remediated"],
                "ai_summary": result.get("ai_summary", ""),
                "ai_confidence": result.get("ai_confidence", 0.0),
                "remediations": result.get("remediations", []),
            })

        # Build AI_ENRICHMENT summary for output.json
        ai_enrichment_summary = []
        for check_key, enr in ai_enrichment_results.items():
            ai_enrichment_summary.append({
                "check_key": check_key,
                "source_field": enr["source_field"],
                "target_column": enr["new_column"],
                "has_enrichment": enr["has_enrichment"],
                "total_values_mapped": enr["total_enriched"],
                "rule_id": enr["rule_id"],
                "model_name": enr["model_name"],
                "enriched_table": enriched_table_name,
                "enriched_record_count": enriched_record_count,
            })

        return {
            "status": "success",
            "run_id": run_id,
            "source_table": source.sourceTable,
            "versioned_table": versioned_table_name,
            "versioned_record_count": versioned_record_count,
            "enriched_table": enriched_table_name,
            "enriched_record_count": enriched_record_count,
            "total_records": original_count,
            "records_needing_remediation": filtered_count,
            "total_transformed": total_transformed,
            "total_failed": not_fixed,
            "unique_records_transformed": total_transformed,
            "success_rate": (total_transformed / original_count * 100) if original_count > 0 else 100.0,
            "rules_breakdown": rules_breakdown,
            "multi_rule_records": multi_rule_records,
            "multi_rule_record_count": multi_rule_total,
            "ai_fun_summary": ai_fun_summary,
            "ai_enrichment_summary": ai_enrichment_summary,
        }
