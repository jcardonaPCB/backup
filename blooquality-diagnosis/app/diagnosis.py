import ast
import json
import os
import re
import time
from typing import Optional, List, Dict, Any
from collections import Counter

import psutil as _psutil

import yaml
import pyspark.sql.functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType, 
    BooleanType, TimestampType, ArrayType
)
from pyspark.sql import DataFrame, SparkSession
from pyspark import Row
from soda.scan import Scan

from app.services.spark import SparkService
from app.utils.app_logger import logger
from app.services.udf_functions import UdfValidator
from app.services.custom_functions import CustomFunctions
from app.services.ai_functions import AIFunctions
from datetime import datetime, timezone



# Constants
SOURCE_LEVEL_SENTINEL = "__SOURCE__"  # Marker for source-level checks (no specific column)
IMPORTED_RULE_SENTINEL = "__IMPORTED__"  # Marker for imported rules
FIELD_PLACEHOLDER = "_FIELD_"  # Placeholder replaced with actual column name in expressions
TABLE_PLACEHOLDER = "_TABLE_"  # Placeholder for table name (if needed)
REF_FIELD_PLACEHOLDER_PATTERN = r'_REF_FIELD:([a-zA-Z0-9_.]+)\.([a-zA-Z0-9_]+)_'  # Cross-table field: _REF_FIELD:tabla_b.letra_
MAX_SAMPLES = 1  # Minimal truthy value — forces Soda to LIMIT 1 on sample query (0 is falsy → Soda ignores it and uses its default)
# Cochran's n for 95% confidence, ±5% margin, p=0.5 (max variance): n₀ = 1.96²·0.5·0.5/0.05² ≈ 385.
# Spark's limit() returns all rows when failures < AUDIT_SAMPLE_SIZE, so no data is lost for small sets.
AUDIT_SAMPLE_SIZE = 50000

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
            "jobType": "DIAGNOSIS",
            "jobName": job_name,
            "runId":   run_id,
            "costData": {
                "cpuMillicoreSeconds": cpu_ms,
                "memMibSeconds":       mem_mib_s,
                "durationSeconds":     duration_s,
            },
        }

class _PrometheusMetrics:
    """Pushes job metrics to a Prometheus PushGateway after every stage."""

    def __init__(self, pushgateway_url: str, run_id: str, tenant: str):
        from prometheus_client import CollectorRegistry, Gauge, push_to_gateway
        self._url = pushgateway_url
        self._push = push_to_gateway
        self._run_id = run_id
        self._tenant = tenant
        self._reg = CollectorRegistry()

        sl = ["stage", "run_id", "tenant"]
        self._duration = Gauge("blooquality_stage_duration_seconds", "Stage duration in seconds",       sl, registry=self._reg)
        self._cpu      = Gauge("blooquality_cpu_percent",            "Driver CPU % at stage end",       sl, registry=self._reg)
        self._ram      = Gauge("blooquality_ram_mb",                 "Driver RAM MB at stage end",      sl, registry=self._reg)
        self._rows     = Gauge("blooquality_table_rows_total",       "Rows in source table",
                               ["table", "run_id", "tenant"], registry=self._reg)
        self._checks   = Gauge("blooquality_checks_executed_total",  "Checks executed",
                               ["check_type", "run_id", "tenant"], registry=self._reg)
        self._failures = Gauge("blooquality_check_failures_total",   "Check failures",
                               ["check_type", "run_id", "tenant"], registry=self._reg)
        self._job_info = Gauge("blooquality_job_info",               "Job completion marker (always 1)",
                               ["run_id", "tenant", "status"], registry=self._reg)

    def record_and_push(self, stage: str, cpu: float, ram: float, **kwargs) -> None:
        lbl = [stage, self._run_id, self._tenant]
        self._cpu.labels(*lbl).set(cpu)
        self._ram.labels(*lbl).set(ram)
        if "duration_s" in kwargs:
            self._duration.labels(*lbl).set(float(kwargs["duration_s"]))
        if "rows" in kwargs and "table" in kwargs:
            self._rows.labels(str(kwargs["table"]), self._run_id, self._tenant).set(int(kwargs["rows"]))
        if "checks" in kwargs:
            self._checks.labels(stage, self._run_id, self._tenant).set(int(kwargs["checks"]))
        if "failures" in kwargs:
            self._failures.labels(stage, self._run_id, self._tenant).set(int(kwargs["failures"]))
        if stage in ("diagnosis_end", "job_total") and "status" in kwargs:
            self._job_info.labels(self._run_id, self._tenant, str(kwargs["status"])).set(1)
        try:
            self._push(
                self._url,
                job="blooquality_diagnosis",
                registry=self._reg,
                grouping_key={"run_id": self._run_id},
                timeout=5,
            )
        except Exception as exc:
            logger.warning(f"⚠ Prometheus push failed: {exc}")


_prom_metrics: "_PrometheusMetrics | None" = None


def _emit_metric(stage: str, **kwargs) -> None:
    """Print + log one scrapeable [METRIC] line, and push to Prometheus if configured."""
    proc = _psutil.Process(os.getpid())
    cpu = _psutil.cpu_percent(interval=None)
    ram = proc.memory_info().rss / 1_048_576
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    parts = " ".join(f"{k}={v}" for k, v in kwargs.items())
    line = f"[METRIC] ts={ts} stage={stage} cpu_pct={cpu:.1f} ram_mb={ram:.1f} {parts}"
    print(line, flush=True)
    logger.info(line)
    if _prom_metrics is not None:
        _prom_metrics.record_and_push(stage, cpu, ram, **kwargs)

# Allowed SQL operators for validation (whitelist approach)
ALLOWED_SQL_OPERATORS = {
    'RLIKE', 'NOT', 'AND', 'OR', '=', '>', '<', '>=', '<=', '!=', 
    'LIKE', 'IN', 'IS', 'NULL', 'BETWEEN', '+', '-', '*', '/', '%'
}

# Utility function optional to use when necessary to normalize column names due to the samples extraction process
def normalize_column_name(col):
    return col.name if hasattr(col, "name") else col

def parse_check_metadata(check_name: str) -> Dict[str, Optional[str]]:
    """
    Parse structured check name format: column_name||rule_id||check_type
    
    Returns:
        Dict with 'column_name', 'rule_id', 'check_type'
    """
    parts = check_name.split("||")
    
    if len(parts) != 3:
        logger.warning(f"Invalid check name format: {check_name}")
        return {
            'column_name': None,
            'rule_id': None,
            'check_type': 'UNKNOWN'
        }
    column_name = parts[0] if parts[0] != SOURCE_LEVEL_SENTINEL else None
    
    return {
        'column_name': column_name,
        'rule_id': parts[1],
        'check_type': parts[2]
    }

class SQLValidator:
    """
    SQL expression validation and sanitization.
    Provides static methods for validating SQL expressions and identifiers
    to prevent SQL injection and ensure Spark SQL compatibility.
    """
    
    # Dangerous SQL patterns that could indicate injection attempts
    DANGEROUS_PATTERNS = [
        r';\s*DROP',
        r';\s*DELETE',
        r';\s*INSERT',
        r';\s*UPDATE',
        r';\s*CREATE',
        r';\s*ALTER',
        r'--',           # SQL comments
        r'/\*',          # Block comment start
        r'\*/',          # Block comment end
        r'\bxp_',        # SQL Server extended procedures (word boundary)
        r'\bsp_',        # SQL Server system procedures (word boundary)
    ]
    
    # SQL reserved keywords that cannot be used as identifiers
    SQL_KEYWORDS = {
        'SELECT', 'FROM', 'WHERE', 'DROP', 'DELETE', 'INSERT', 'UPDATE',
        'CREATE', 'ALTER', 'TABLE', 'DATABASE', 'GRANT', 'REVOKE'
    }
    
    @staticmethod
    def validate_expression(expression: str) -> None:
        """
        Validate SQL expression to prevent injection attacks.
        
        Args:
            expression: SQL expression to validate
            
        Raises:
            ValueError: If expression contains dangerous patterns or unbalanced parentheses
        """
        if not expression or not isinstance(expression, str):
            raise ValueError("Expression must be a non-empty string")
        
        upper_expr = expression.upper()
        
        # Check for dangerous patterns
        for pattern in SQLValidator.DANGEROUS_PATTERNS:
            if re.search(pattern, upper_expr, re.IGNORECASE):
                raise ValueError(f"Expression contains forbidden pattern: {pattern}")
        
        # Check for balanced parentheses
        open_count = expression.count('(')
        close_count = expression.count(')')
        
        if open_count != close_count:
            logger.error(f"Unbalanced parentheses in expression: '{expression}'")
            logger.error(f"Open parentheses: {open_count}, Close parentheses: {close_count}")
            raise ValueError(f"Unbalanced parentheses in expression: {open_count} open, {close_count} close")
    
    @staticmethod
    def validate_identifier(identifier: str, allow_dots: bool = False) -> str:
        """
        Validate and sanitize SQL identifiers (table/column names).
        
        Args:
            identifier: Identifier to validate
            allow_dots: If True, allows dots for schema.table notation
            
        Returns:
            Sanitized identifier (cleaned of leading/trailing underscores)
            
        Raises:
            ValueError: If identifier is invalid or is a SQL keyword
        """
        if not identifier or not isinstance(identifier, str):
            raise ValueError("Identifier cannot be empty")
        
        # Handle schema.table notation
        if allow_dots and '.' in identifier:
            parts = identifier.split('.')
            if len(parts) > 3:  # catalog.schema.table is max
                raise ValueError(f"Too many parts in identifier: {identifier}")
            
            # Validate each part recursively
            validated_parts = []
            for part in parts:
                validated_parts.append(SQLValidator.validate_identifier(part, allow_dots=False))
            
            return '.'.join(validated_parts)
        
        # Remove leading/trailing underscores if present
        clean_id = identifier.strip('_')
        
        if not clean_id:
            raise ValueError(f"Identifier cannot be only underscores: {identifier}")
        
        # Only allow alphanumeric and underscores, must start with letter
        if not re.match(r'^[a-zA-Z][a-zA-Z0-9_]*$', clean_id):
            raise ValueError(f"Invalid identifier format: {identifier}")
        
        # Prevent SQL keywords
        if clean_id.upper() in SQLValidator.SQL_KEYWORDS:
            raise ValueError(f"Identifier cannot be SQL keyword: {identifier}")
        
        return clean_id
    
    @staticmethod
    def is_spark_format(expression: str) -> bool:
        """
        Detect if expression is already in Spark SQL format.
        
        Args:
            expression: SQL expression to check
            
        Returns:
            True if expression appears to be in Spark SQL format, False otherwise
        """
        # Spark-specific indicators
        spark_patterns = [
            r'\bRLIKE\b',
            r'\bNOT\s+RLIKE\b',
            r'`[a-zA-Z_][a-zA-Z0-9_]*`',
            r'\barray\s*\(',
            r'\bexplode\s*\(',
            r'\bCONCATENATE\s*\(',
            r'\bCOALESCE\s*\(',
        ]
        
        # Check for Spark patterns
        for pattern in spark_patterns:
            if re.search(pattern, expression, re.IGNORECASE):
                logger.debug(f"Detected Spark pattern: {pattern}")
                return True
        
        # PostgreSQL-specific operators (strong negative indicator)
        postgres_patterns = [
            r'(?<!\w)~(?!\w)',
            r'!~',
            r'\|\|',
            r'::',
        ]
        
        for pattern in postgres_patterns:
            if re.search(pattern, expression):
                logger.debug(f"Detected PostgreSQL pattern: {pattern}")
                return False
        
        # Default: assume Spark format if no PostgreSQL indicators found
        return True

def prepare_spark_expression(
    expression: str,
    column_name: Optional[str] = None,
    table_name: Optional[str] = None
) -> str:
    """
    Prepare expression for Spark SQL.
    Assumes input expressions are already valid Spark SQL.
    NO auto-quoting. NO rewriting.

    Supports cross-table field references via _REF_FIELD:tabla_b.letra_ placeholder.
    Example: _FIELD_ NOT IN (SELECT _REF_FIELD:tabla_b.letra_)
             → `codigo` NOT IN (SELECT letra FROM tabla_b)
    Both tables must be registered as Spark temp views (all sources in config are).
    """

    result = expression

    # Placeholders validation: if expression contains placeholders, corresponding names must be provided
    if TABLE_PLACEHOLDER in result and not table_name:
        raise ValueError(f"Expression contains {TABLE_PLACEHOLDER} but no table_name provided")

    if FIELD_PLACEHOLDER in result and not column_name:
        raise ValueError(f"Expression contains {FIELD_PLACEHOLDER} but no column_name provided")

    # Replace _REF_FIELD:tabla_b.campo_ → SELECT `campo` FROM tabla_b
    for m in re.finditer(REF_FIELD_PLACEHOLDER_PATTERN, result):
        full_match = m.group(0)
        ref_table = SQLValidator.validate_identifier(m.group(1), allow_dots=True)
        ref_col = SQLValidator.validate_identifier(m.group(2))
        result = result.replace(full_match, f"`{ref_col}` FROM {ref_table}")

    # Replace FIELD
    if column_name:
        clean_column = f"`{SQLValidator.validate_identifier(column_name)}`"
        result = result.replace(FIELD_PLACEHOLDER, clean_column)

    # Replace TABLE
    if table_name:
        clean_table = SQLValidator.validate_identifier(table_name, allow_dots=True)
        result = result.replace(TABLE_PLACEHOLDER, clean_table)

    # Minimum cleanup of JSON artifacts
    result = (
        result
        .replace('\\r\\n', ' ')
        .replace('\r\n', ' ')
        .replace('\n', ' ')
    )

    result = re.sub(r'\s+', ' ', result).strip()

    # Final validation to catch any remaining issues
    SQLValidator.validate_expression(result)

    print(f"Final prepared expression: {result}")
    return result


def extract_fail_condition(*args, **kwargs):
    """
    DEPRECATED: This function is no longer used.
    Use prepare_spark_expression() instead.
    """
    raise RuntimeError(
        "extract_fail_condition() is deprecated. "
        "Use prepare_spark_expression() instead."
    )


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safely divide two numbers, returning default if denominator is zero."""
    return (numerator / denominator) if denominator != 0 else default


def table_exists(spark_service: SparkService, table_name: str) -> bool:
    """Check if a table exists in the database."""
    try:
        df = spark_service.read_table(table_name)
        return df is not None
    except Exception:
        return False

def create_dataframes(
    session: SparkSession, 
    config: Any
) -> tuple[DataFrame, DataFrame, DataFrame, Optional[DataFrame]]:
    """
    Create Spark DataFrames from configuration.
    
    Args:
        session: Spark session
        config: Configuration object
        
    Returns:
        Tuple of (rules_df, sources_df, fields_df, imported_rules_df)
    """
    # Prepare fields with source reference
    fields_data = []
    for source in config.sources:
        for field in source.fields:
            field_dict = field.model_dump()
            field_dict['source'] = source.id
            fields_data.append(field_dict)

    logger.info(f"Prepared {len(fields_data)} fields")

    # Define schemas
    fields_schema = StructType([
        StructField("name", StringType(), False),
        StructField("internalType", StringType(), False),
        StructField("rules", ArrayType(IntegerType()), True),
        StructField("importedRules", ArrayType(StringType()), True),
        StructField("source", IntegerType(), False)
    ])

    sources_schema = StructType([
        StructField("id", IntegerType(), False),
        StructField("sourceTable", StringType(), False),
        StructField("rules", ArrayType(IntegerType()), True)
    ])

    rules_schema = StructType([
        StructField("id", IntegerType(), False),
        StructField("expression", StringType(), False),
        StructField("type", StringType(), False),
        StructField("applicationType", StringType(), False),
        StructField("model", StringType(), True),
        StructField("contextColumns", ArrayType(StringType()), True)
    ])

    imported_rules_schema = StructType([
        StructField("id", StringType(), False),
        StructField("expression", StringType(), False),
        StructField("type", StringType(), False)
    ])

    # Create DataFrames
    rules_df = session.createDataFrame([r.model_dump() for r in config.rules], schema=rules_schema)
    sources_df = session.createDataFrame(
        [s.model_dump(exclude={'fields'}) for s in config.sources],
        schema=sources_schema
    )
    fields_df = session.createDataFrame(fields_data, schema=fields_schema)

    # Handle imported rules
    imported_rules_df = None
    if config.imported:
        imported_rules_df = session.createDataFrame(
            [r.model_dump() for r in config.imported],
            schema=imported_rules_schema
        )
        logger.info(f"Loaded {len(config.imported)} imported DIAGNOSIS rules")

    return rules_df, sources_df, fields_df, imported_rules_df


def create_execution_plans(
    fields_df: DataFrame,
    rules_df: DataFrame,
    sources_df: DataFrame,
    imported_rules_df: Optional[DataFrame],
    has_ai_rules: bool = False
) -> tuple[DataFrame, Optional[DataFrame], Optional[DataFrame], DataFrame, Optional[DataFrame]]:
    """
    Create execution plans for different rule types.

    Returns:
        Tuple of (field_plan, imported_plan, source_plan, python_fun_plan, ai_fun_plan)
    """
    # Field-level rules plan (excluding PYTHON_FUN)
    fields_rules_df = fields_df.withColumn("rule_id", F.explode("rules"))
    field_plan = (
        fields_rules_df
        .join(rules_df, fields_rules_df.rule_id == rules_df.id)
        .filter(
            ((rules_df.applicationType == "FIELD") | (rules_df.applicationType == "FieldRule")) &
            (rules_df.type == "DIAGNOSIS")
        )
        .select("source", "name", "rule_id", "expression")
    )

    logger.info("Field-level rules plan created")

    # Custom Python rules plan (for check_field_duplicates, etc.)
    python_fun_plan = (
        fields_rules_df
        .join(rules_df, fields_rules_df.rule_id == rules_df.id)
        .filter(
            (rules_df.applicationType == "PYTHON_FUN") &
            (rules_df.type == "DIAGNOSIS")
        )
        .select("source", "name", "rule_id", "expression")
    )

    logger.info("Custom Python rules plan created")

    # AI-powered rules plan (for generative AI diagnosis)
    # Only built when config contains AI_FUN rules to avoid CANNOT_DETERMINE_TYPE
    # on the nullable model column when all values are None
    if has_ai_rules:
        ai_fun_plan = (
            fields_rules_df
            .join(rules_df, fields_rules_df.rule_id == rules_df.id)
            .filter(
                (rules_df.applicationType == "AI_FUN") &
                (rules_df.type == "DIAGNOSIS")
            )
            .select("source", "name", "rule_id", "expression",
                    fields_rules_df.internalType, rules_df.model, rules_df.contextColumns)
        )
        logger.info("AI rules plan created")
    else:
        ai_fun_plan = None
        logger.info("No AI_FUN rules in config, skipping AI rules plan")

    # Imported rules plan
    imported_plan = None
    if imported_rules_df is not None:
        fields_imported_df = fields_df.filter(
            F.size(F.col("importedRules")) > 0
        ).withColumn("imported_rule_id", F.explode("importedRules"))
        
        if fields_imported_df.count() > 0:
            imported_plan = (
                fields_imported_df
                .join(imported_rules_df, fields_imported_df.imported_rule_id == imported_rules_df.id)
                .filter(imported_rules_df.type == "DIAGNOSIS")
                .select("source", "name", "imported_rule_id", "expression")
            )
            logger.info(f"Imported rules plan created with {imported_plan.count()} combinations")

    # Source-level rules plan
    source_plan = None
    source_rules_df = sources_df.filter(
        F.size(F.col("rules")) > 0
    ).withColumn("rule_id", F.explode("rules"))

    if source_rules_df.count() > 0:
        source_plan = (
            source_rules_df
            .join(rules_df, source_rules_df.rule_id == rules_df.id)
            .filter(
                ((rules_df.applicationType == "SOURCE") | (rules_df.applicationType == "SourceRule")) & 
                (rules_df.type == "DIAGNOSIS")
            )
            .select(
                source_rules_df.id.alias("source_id"),
                source_rules_df.sourceTable,
                source_rules_df.rule_id,
                rules_df.expression
            )
        )
        logger.info(f"Source-level rules plan created with {source_plan.count()} combinations")

    return field_plan, imported_plan, source_plan, python_fun_plan, ai_fun_plan


def build_checks_for_source(
    source_id: int,
    field_plan: DataFrame,
    imported_plan: Optional[DataFrame],
    source_plan: Optional[DataFrame],
    fields_df: DataFrame,
    source_table: str
) -> tuple[List[Dict], List[Dict], List[Dict], Dict[str, str]]:
    """Build check configurations for a specific source.

    Returns:
        Tuple of (user_checks, imported_checks, source_checks, check_conditions)
        where check_conditions maps "{source_table}||{check_name}" -> exact fail_condition.
    """
    user_checks = []
    check_conditions: Dict[str, str] = {}
    
    for row in field_plan.filter(field_plan.source == source_id).collect():
        column_name_str = row["name"]
        
        fail_condition = prepare_spark_expression(
            row['expression'], 
            column_name=column_name_str,
            table_name=source_table 
        )
        
        clean_name = SQLValidator.validate_identifier(column_name_str, allow_dots=False)
        check_name = f"{clean_name}||{row['rule_id']}||FIELD"
        
        user_checks.append({
            "failed rows": {
                "name": check_name,
                "samples limit": MAX_SAMPLES,
                "fail condition": fail_condition
            }
        })
        check_conditions[f"{source_table}||{check_name}"] = fail_condition
    
    # Imported FIELD checks
    imported_checks = []
    if imported_plan:
        for row in imported_plan.filter(imported_plan.source == source_id).collect():
            fail_condition = prepare_spark_expression(
                row['expression'], 
                column_name=row['name'],
                table_name=source_table 
            )
            clean_name = SQLValidator.validate_identifier(row["name"], allow_dots=False)
            check_name = f"{clean_name}||{row['imported_rule_id']}||IMPORTED"
            
            imported_checks.append({
                "failed rows": {
                    "name": check_name,
                    "samples limit": MAX_SAMPLES,
                    "fail condition": fail_condition
                }
            })
            check_conditions[f"{source_table}||{check_name}"] = fail_condition
    
    # SOURCE-level checks
    source_checks = []
    if source_plan:
        for row in source_plan.filter(source_plan.source_id == source_id).collect():
            expression = row['expression']

            if FIELD_PLACEHOLDER in expression:
                source_fields = fields_df.filter(
                    fields_df.source == source_id
                ).select("name").collect()

                for field_row in source_fields:
                    field_name = field_row["name"]
                    expanded_expression = prepare_spark_expression(
                        expression, 
                        column_name=field_name,
                        table_name=source_table
                    )
                    clean_field = SQLValidator.validate_identifier(field_name, allow_dots=False)
                    check_name = f"{clean_field}||{row['rule_id']}||SOURCE_FIELD"
                    
                    source_checks.append({
                        "failed rows": {
                            "name": check_name,
                            "samples limit": MAX_SAMPLES,
                            "fail condition": expanded_expression
                        }
                    })
                    check_conditions[f"{source_table}||{check_name}"] = expanded_expression
                
                logger.info(f"Expanded SOURCE rule {row['rule_id']} to {len(source_fields)} checks")
            else:
                transformed_expression = prepare_spark_expression(
                    expression, 
                    column_name=None,
                    table_name=source_table 
                )
                check_name = f"{SOURCE_LEVEL_SENTINEL}||{row['rule_id']}||SOURCE"
                
                source_checks.append({
                    "failed rows": {
                        "name": check_name,
                        "samples limit": MAX_SAMPLES,
                        "fail condition": transformed_expression
                    }
                })
                check_conditions[f"{source_table}||{check_name}"] = transformed_expression

    return user_checks, imported_checks, source_checks, check_conditions

def register_address_udfs(spark_session: SparkSession) -> None:
    """Register UDFs for DIAN address validation and remediation."""

    # Registrar UDFs para uso en SQL
    spark_session.udf.register(
        "es_direccion_valida",
        UdfValidator.es_direccion_valida,
        BooleanType()
    )

    logger.info("✓ UDFs de validación de direcciones DIAN registradas")

class ResultsWriter:
    """
    Handles writing all diagnosis results to Postgres tables.
    Consolidates logic for control, summary, and non-compliant samples tables.
    """
    
    def __init__(self, spark_service: SparkService, session: SparkSession, run_id: str):
        self.spark_service = spark_service
        self.session = session
        self.run_id = run_id
        
        # Define schemas once during initialization
        self._init_schemas()
    
    def _init_schemas(self):
        """Initialize table schemas."""
        self.control_schema = StructType([
            StructField("run_id", StringType(), False),
            StructField("timestamp", TimestampType(), True),
            StructField("data_source_name", StringType(), False),
            StructField("scan_results", StringType(), False),
            StructField("has_errors", BooleanType(), False),
            StructField("has_warnings", BooleanType(), False),
            StructField("has_failures", BooleanType(), False),
            StructField("total_checks", IntegerType(), False),
            StructField("total_failed", IntegerType(), False),
        ])
        
        self.failed_records_audit_schema = StructType([
            StructField("run_id", StringType(), False),
            StructField("source_name", StringType(), False),
            StructField("record_id", StringType(), True),
            StructField("rule_id", StringType(), False),
            StructField("column_name", StringType(), True),
            StructField("failed_value", StringType(), True),
            StructField("failure_type", StringType(), True),
            StructField("timestamp", TimestampType(), False),
            StructField("subsidiary_id", StringType(), True),
        ])

    def write_all_results(
        self,
        results: Dict[str, Any],
        metadata: Dict[str, Dict[str, int]],
        scan: Scan,
        tenant: str,
        sources_metadata: Dict[str, str],
        table_mappings: Dict[str, str],
        check_conditions: Dict[str, str]
    ) -> None:
        """
        Write all result tables in sequence.

        Args:
            results: Soda scan results
            metadata: Source metadata (row counts)
            scan: Soda scan object
            tenant: Tenant identifier
            sources_metadata: Mapping of view_name to id_field_name
            table_mappings: Mapping of view_name to full_table_name
        """
        # Check if there are any checks to write (Soda checks or custom Python checks)
        has_soda_checks = results.get("checks") and len(results.get("checks", [])) > 0
        has_custom_checks = results.get("python_fun_checks") and len(results.get("python_fun_checks", {})) > 0

        if not has_soda_checks and not has_custom_checks:
            logger.warning("No checks executed, skipping write of result tables")
            return

        self._write_control(results, tenant)
        self._write_summary(results, metadata)
        self._write_failed_records_audit(results, scan, sources_metadata, table_mappings, check_conditions)

        logger.info(
            f"✓ All result tables written successfully for run_id: {self.run_id}"
        )

    
    def _write_control(self, results: Dict[str, Any], tenant: str) -> None:
        """Write control table with scan metadata."""

        # Count Soda checks
        soda_checks = results.get("checks", [])
        soda_total = len(soda_checks)
        soda_failed = len([c for c in soda_checks if c.get("outcome") == "fail"])

        # Count custom Python checks
        custom_checks = results.get("python_fun_checks", {})
        custom_total = len(custom_checks)
        custom_failed = sum(1 for r in custom_checks.values() if r.get("has_duplicates", False))

        control_rows = [Row(
            run_id=self.run_id,
            timestamp=results.get("scanStartTime") or datetime.now(),
            data_source_name=results.get("defaultDataSource", tenant),
            scan_results=json.dumps(results),
            has_errors=results.get("hasErrors", False),
            has_warnings=results.get("hasWarnings", False),
            has_failures=results.get("hasFailures", False),
            total_checks=soda_total + custom_total,
            total_failed=soda_failed + custom_failed
        )]
        
        control_df = self.session.createDataFrame(control_rows, schema=self.control_schema)
        self.spark_service.write_table(control_df, "bq_results.d_control")
        logger.info("✓ Wrote bq_results.d_control table")
    
    def _write_summary(self, results: Dict[str, Any], metadata: Dict[str, Dict[str, int]]) -> None:
        """Write summary table with check results."""
        summary_rows = []

        # Process Soda checks
        for check in results.get("checks", []):
            table_name = check.get("table")
            check_name = check.get("name", "")

            # Get row count from metadata
            row_count = metadata.get(table_name, {}).get("row_count", 0)
            print(f"Row count for {table_name}: {row_count}")

            # Get diagnostics
            diagnostics = check.get("diagnostics", {})
            failed_count = diagnostics.get("value", 0)
            invalid_count = 0
            warning_count = 0

            # Ensure integers
            failed_count = int(failed_count) if failed_count is not None else 0
            row_count = int(row_count) if row_count is not None else 0

            # Calculate passed count
            if row_count > 0 and failed_count >= 0:
                passed_count = max(0, row_count - failed_count)
            else:
                passed_count = 0

            logger.debug(f"Check: {check_name} | Outcome: {check.get('outcome')} | "
                        f"Failed: {failed_count} | Row count: {row_count} | "
                        f"Passed: {passed_count}")

            # Parse check metadata
            parsed = parse_check_metadata(check_name)
            column_name = parsed['column_name']
            rule_id = parsed['rule_id']

            summary_rows.append(Row(
                run_id=self.run_id,
                column_name=column_name if column_name else SOURCE_LEVEL_SENTINEL,
                rule_id=str(rule_id) if rule_id else None,
                passed_count=passed_count,
                failed_count=failed_count,
                invalid_count=invalid_count,
                warning_count=warning_count,
                row_count=row_count,
                failed_percent=safe_divide(failed_count * 100, row_count),
                source=table_name,
                outcome=check.get("outcome")
            ))

        # Process custom Python checks
        custom_checks = results.get("python_fun_checks", {})
        for check_key, check_result in custom_checks.items():
            # Parse check_key format: "table_name.field_name.rule_XX"
            parts = check_key.rsplit(".", 2)  # Split from right to get last 2 parts
            if len(parts) == 3:
                source_table = parts[0]
                column_name = parts[1]
                rule_part = parts[2]  # e.g., "rule_27"
                rule_id = rule_part.replace("rule_", "") if rule_part.startswith("rule_") else rule_part
            else:
                logger.warning(f"Could not parse custom check key: {check_key}")
                continue

            # Get row count from metadata
            row_count = metadata.get(source_table, {}).get("row_count", 0)

            # Get duplicate count
            failed_count = check_result.get("unique_duplicated_values", 0)
            has_duplicates = check_result.get("has_duplicates", False)

            # Calculate passed count (total unique values - duplicated values)
            passed_count = max(0, row_count - failed_count) if row_count > 0 else 0

            # Determine outcome
            outcome = "warn" if has_duplicates else "pass"

            logger.debug(f"Custom check: {check_key} | Outcome: {outcome} | "
                        f"Duplicates: {failed_count} | Row count: {row_count}")

            summary_rows.append(Row(
                run_id=self.run_id,
                column_name=column_name,
                rule_id=str(rule_id),
                passed_count=passed_count,
                failed_count=failed_count,
                invalid_count=0,
                warning_count=failed_count if has_duplicates else 0,
                row_count=row_count,
                failed_percent=safe_divide(failed_count * 100, row_count),
                source=source_table,
                outcome=outcome
            ))

        if summary_rows:
            summary_df = self.session.createDataFrame(summary_rows)
            self.spark_service.write_table(summary_df, "bq_results.diagnosis")
            logger.info(f"✓ Wrote {len(summary_rows)} rows to bq_results.diagnosis table "
                       f"({len(results.get('checks', []))} Soda + {len(custom_checks)} custom)")
        else:
            logger.warning("No summary rows to write")
    
    def _extract_fail_condition(
        self,
        check: Dict,
        column_name: Optional[str],
        full_table_name: str
    ) -> Optional[str]:
        """Extract and prepare the SQL fail condition from a Soda check definition."""
        definition = check.get("definition", "")
        match = re.search(r'fail condition:\s*(.+)', definition, re.DOTALL)
        if not match:
            logger.warning(f"Could not extract fail condition for {check.get('name')}")
            return None
        expression = match.group(1).strip()
        expression = re.sub(r'\s+', ' ', expression).strip()
        expression = re.sub(r'\s*[}\]]\s*$', '', expression)
        if expression.startswith("'") and expression.endswith("'"):
            expression = expression[1:-1].strip()
            expression = expression.replace("''", "'")
        elif expression.startswith('"') and expression.endswith('"'):
            expression = expression[1:-1].strip()
        return prepare_spark_expression(expression, column_name=column_name, table_name=full_table_name)

    def _process_check_samples(
        self, 
        check: Dict, 
        scan: Scan,
        table_mappings: Dict[str, str]
    ) -> List[Row]:
        """
        Process non-compliant samples for a single failed check.
        
        Returns:
            List of Row objects with non-compliant data
        """
        non_compliant_rows = []
        
        # Parse check metadata
        parsed = parse_check_metadata(check.get("name", ""))
        rule_id = parsed['rule_id']
        column_name = parsed['column_name']
        source_name = check.get("table")
        
        # Query directly using DataFrame API
        logger.info(
            f"Using direct query for {check.get('name')}"
        )
        non_compliant_rows = self._query_samples_directly(
            check, source_name, column_name, rule_id, table_mappings
        )
        
        return non_compliant_rows
    
    def _query_samples_directly(
        self,
        check: Dict,
        source_name: str,
        column_name: Optional[str],
        rule_id: str,
        table_mappings: Dict[str, str]
    ) -> List[Row]:
        """
        Fetch non-compliant rows using the SAME Spark SQL expression
        used in aggregation. No legacy parsing.
        """
        non_compliant_rows = []
        
        # Get the check definition
        definition = check.get("definition", "")
        
        # Extract expression from YAML definition
        match = re.search(r'fail condition:\s*(.+)', definition, re.DOTALL)
        if not match:
            logger.warning(f"Could not extract fail condition from definition for {check.get('name')}")
            return non_compliant_rows
        
        expression = match.group(1).strip()
        
        # Clean up the expression
        expression = re.sub(r'\s+', ' ', expression).strip()
        expression = re.sub(r'\s*[}\]]\s*$', '', expression)

        # Remove surrounding quotes if present and unescape YAML quotes
        if expression.startswith("'") and expression.endswith("'"):
            # YAML single-quoted string - unescape '' to '
            expression = expression[1:-1].strip()
            expression = expression.replace("''", "'")
        elif expression.startswith('"') and expression.endswith('"'):
            # Double-quoted string
            expression = expression[1:-1].strip()
        
        # Get full table name
        full_table_name = table_mappings.get(source_name, source_name)
        
        # Prepare the fail condition
        fail_condition = prepare_spark_expression(
            expression,
            column_name=column_name,
            table_name=full_table_name
        )

        logger.debug(f"Using fail condition for samples: {fail_condition}")

        # Get DataFrame and apply filter
        df = self.session.table(source_name)
        non_compliant_df = df.filter(F.expr(fail_condition))

        # Collect samples
        samples = non_compliant_df.collect()
        
        # Convert Row objects to dicts for easier processing
        samples_dicts = [row.asDict() for row in samples]
        
        # Process samples into Row objects
        if column_name and column_name != SOURCE_LEVEL_SENTINEL:
            
            invalid_values = [
                str(sample.get(column_name)) 
                for sample in samples_dicts 
                if column_name in sample
            ]
        else:
            invalid_values = []
            for sample in samples_dicts:
                for key, value in sample.items():
                    if value is not None:
                        invalid_values.append(f"{key}:{str(value)}")
                        break
        
        duplicates_counter = Counter(invalid_values)
        
        for non_compliant_value, count in duplicates_counter.items():
            matching_sample = next((
                s for s in samples_dicts if 
                (column_name and column_name != SOURCE_LEVEL_SENTINEL and 
                str(s.get(column_name)) == non_compliant_value) or
                (not column_name or column_name == SOURCE_LEVEL_SENTINEL and 
                any(f"{k}:{str(v)}" == non_compliant_value for k, v in s.items()))
            ), None)
            
            record_identifier = next(iter(matching_sample.values()), None) if matching_sample else None
            
            non_compliant_rows.append(Row(
                run_id=self.run_id,
                rule_id=str(rule_id) if rule_id else None,
                source_name=source_name,
                column_name=column_name if column_name else SOURCE_LEVEL_SENTINEL,
                non_compliant_value=non_compliant_value,
                record_identifier=str(record_identifier) if record_identifier else None,
                duplicates_count=int(count)
            ))
        
        return non_compliant_rows
    
    def _process_scan_samples(
        self,
        samples: List[Dict],
        source_name: str,
        column_name: Optional[str],
        rule_id: str
    ) -> List[Row]:
        """Process samples obtained from Soda scan."""
        non_compliant_rows = []
        
        if column_name and column_name != SOURCE_LEVEL_SENTINEL:
            invalid_values = [str(sample.get(column_name)) for sample in samples if column_name in sample]
        else:
            invalid_values = []
            for sample in samples:
                for key, value in sample.items():
                    if value is not None:
                        invalid_values.append(f"{key}:{str(value)}")
                        break
        
        duplicates_counter = Counter(invalid_values)
        
        for non_compliant_value, count in duplicates_counter.items():
            matching_sample = next((s for s in samples if 
                (column_name and column_name != SOURCE_LEVEL_SENTINEL and str(s.get(column_name)) == non_compliant_value) or
                (not column_name or column_name == SOURCE_LEVEL_SENTINEL and any(f"{k}:{str(v)}" == non_compliant_value for k, v in s.items()))
            ), None)
            record_identifier = next(iter(matching_sample.values()), None) if matching_sample else None
            
            non_compliant_rows.append(Row(
                run_id=self.run_id,
                rule_id=str(rule_id) if rule_id else None,
                source_name=source_name,
                column_name=column_name if column_name else SOURCE_LEVEL_SENTINEL,
                non_compliant_value=non_compliant_value,
                record_identifier=str(record_identifier) if record_identifier else None,
                duplicates_count=int(count)
            ))
        
        return non_compliant_rows

    def _write_failed_records_audit(
        self,
        results: Dict[str, Any],
        scan: Scan,
        sources_metadata: Dict[str, str],
        table_mappings: Dict[str, str],
        check_conditions: Dict[str, str]
    ) -> None:
        """Write failed records audit table.
        Batches all failed checks per source table into a single Spark job
        instead of one Spark job per check.
        """
        # Group failed Soda checks by source table (skip tables without id_field)
        checks_by_table: Dict[str, list] = {}
        for check in results.get("checks", []):
            if check.get("outcome") != "fail":
                continue
            source_name = check.get("table")
            if not sources_metadata.get(source_name):
                logger.warning(f"No fields.name configured for {source_name}, skipping audit records")
                continue
            checks_by_table.setdefault(source_name, []).append(check)

        timestamp = datetime.now()
        write_props = {
            "batchsize": "1000",
            "rewriteBatchedInserts": "true",
            "socketTimeout": "300",
            "connectTimeout": "60",
        }
        total_written = 0

        # ONE Spark write per source table — no collect() to driver
        for source_name, checks in checks_by_table.items():
            df = self.session.table(source_name)
            if "id" not in df.columns:
                logger.error(f"ID column 'id' not found in {source_name}")
                continue

            df.cache()
            check_dfs = []

            for check in checks:
                parsed = parse_check_metadata(check.get("name", ""))
                rule_id = parsed['rule_id']
                column_name = parsed['column_name']
                check_name_key = f'{source_name}||' + check.get('name', '')
                fail_condition = check_conditions.get(check_name_key)
                if not fail_condition:
                    logger.warning(f'No stored fail condition for check ' + str(check.get('name')) + ', skipping')
                    continue

                if column_name and column_name != SOURCE_LEVEL_SENTINEL:
                    if column_name not in df.columns:
                        logger.error(f"Column '{column_name}' not found in {source_name}")
                        continue
                    value_col = F.col(f"`{column_name}`").cast("string")
                    failure_type_expr = (
                        F.when(value_col.isNull(), "Completeness")
                        .when(value_col == "", "Completeness")
                        .when(F.length(value_col) > 255, "Validity")
                        .otherwise("Validity")
                    )
                    col_name_lit = column_name
                else:
                    value_col = F.lit("SOURCE_LEVEL_VIOLATION")
                    failure_type_expr = F.lit("Consistency")
                    col_name_lit = SOURCE_LEVEL_SENTINEL

                subsidiary_col = F.col("subsidiary_id").cast("string") if "subsidiary_id" in df.columns else F.lit(None).cast("string")
                check_dfs.append(
                    df.filter(F.expr(fail_condition))
                    .orderBy(F.rand(seed=42))        # random shuffle (heap-based on cached DF)
                    .limit(AUDIT_SAMPLE_SIZE)         # Cochran's n cap per rule
                    .select(
                        F.lit(self.run_id).alias("run_id"),
                        F.lit(source_name).alias("source_name"),
                        F.col("id").cast("string").alias("record_id"),
                        F.lit(str(rule_id) if rule_id else None).alias("rule_id"),
                        F.lit(col_name_lit).alias("column_name"),
                        value_col.alias("failed_value"),
                        failure_type_expr.alias("failure_type"),
                        F.lit(timestamp).cast(TimestampType()).alias("timestamp"),
                        subsidiary_col.alias("subsidiary_id"),
                    )
                )

            if not check_dfs:
                df.unpersist()
                continue

            combined = check_dfs[0]
            for d in check_dfs[1:]:
                combined = combined.union(d)

            logger.info(f"Writing audit records for {source_name} ({len(check_dfs)} checks batched)")
            self.spark_service.write_table(combined, "bq_results.failed_records_audit", extra_properties=write_props)
            total_written += 1
            df.unpersist()

        # Custom Python check failed records — small enough to collect
        custom_rows = []
        custom_checks = results.get("python_fun_checks", {})
        for check_key, check_result in custom_checks.items():
            if not check_result.get("has_duplicates", False):
                continue
            custom_rows.extend(self._get_custom_check_failed_records(check_key, check_result, sources_metadata))

        if custom_rows:
            if len(custom_rows) > AUDIT_SAMPLE_SIZE:
                import random as _random
                custom_rows = _random.sample(custom_rows, AUDIT_SAMPLE_SIZE)
            custom_df = self.session.createDataFrame(custom_rows, schema=self.failed_records_audit_schema)
            self.spark_service.write_table(custom_df, "bq_results.failed_records_audit", extra_properties=write_props)

        if total_written > 0 or custom_rows:
            logger.info(f"✓ Wrote audit records for {total_written} source table(s) + {len(custom_rows)} custom check records to bq_results.failed_records_audit")
        else:
            logger.info("No failed records to audit")

    def _get_failed_record_ids(
        self,
        check: Dict,
        source_name: str,
        column_name: Optional[str],
        rule_id: str,
        id_field: str,
        table_mappings: Dict[str, str]
    ) -> List[Row]:
        """Get failed records with their unique IDs."""

        audit_rows: List[Row] = []

        # Get the check definition
        definition = check.get("definition", "")
        
        # Extract expression from YAML definition
        match = re.search(r'fail condition:\s*(.+)', definition, re.DOTALL)
        if not match:
            logger.warning(f"Could not extract fail condition for {check.get('name')}")
            return audit_rows
        
        expression = match.group(1).strip()
        
        # Clean up the expression
        expression = re.sub(r'\s+', ' ', expression).strip()

        # Remove surrounding quotes if present and unescape YAML quotes
        if expression.startswith("'") and expression.endswith("'"):
            # YAML single-quoted string - unescape '' to '
            expression = expression[1:-1].strip()
            expression = expression.replace("''", "'")
        elif expression.startswith('"') and expression.endswith('"'):
            # Double-quoted string
            expression = expression[1:-1].strip()
        
        # Get full table name
        full_table_name = table_mappings.get(source_name, source_name)

        # Prepare and validate expression
        fail_condition = prepare_spark_expression(
            expression,
            column_name=column_name,
            table_name=full_table_name
        )
        SQLValidator.validate_expression(fail_condition)

        df = self.session.table(source_name)
        id_register = 'id'
        
        # Validate id column exists
        if id_register not in df.columns:
            logger.error(f"ID column '{id_register}' not found in {source_name}")
            return audit_rows

        # Build failed dataframe
        if column_name and column_name != SOURCE_LEVEL_SENTINEL:
            # FIELD level
            if column_name not in df.columns:
                logger.error(f"Column '{column_name}' not found in {source_name}")
                return audit_rows

            failed_df = (
                df
                .filter(F.expr(fail_condition))
                .select(id_register, column_name)
            )
        else:
            # SOURCE level
            failed_df = (
                df
                .filter(F.expr(fail_condition))
                .select(id_register)
            )

        timestamp = datetime.now()
        for sample in failed_df.toLocalIterator():
            record_id = (
                str(sample[id_register])
                if sample[id_register] is not None
                else None
            )

            if not record_id:
                continue

            if column_name and column_name != SOURCE_LEVEL_SENTINEL:
                # FIELD level
                failed_value = (
                    str(sample[column_name])
                    if sample[column_name] is not None
                    else "NULL"
                )
                failure_type = self._classify_failure_type(failed_value)
            else:
                # SOURCE level
                failed_value = "SOURCE_LEVEL_VIOLATION"
                failure_type = "SOURCE_VIOLATION"

            audit_rows.append(
                Row(
                    run_id=self.run_id,
                    source_name=source_name,
                    record_id=record_id,
                    rule_id=str(rule_id) if rule_id else None,
                    column_name=column_name or SOURCE_LEVEL_SENTINEL,
                    failed_value=failed_value,
                    failure_type=failure_type,
                    timestamp=timestamp
                )
            )

        return audit_rows

    def _get_custom_check_failed_records(
        self,
        check_key: str,
        check_result: Dict[str, Any],
        sources_metadata: Dict[str, str]
    ) -> List[Row]:
        """
        Get failed records for custom Python checks (e.g., duplicate detection).

        Args:
            check_key: Format "table_name.field_name.rule_XX"
            check_result: Custom check result with sample_duplicate_values
            sources_metadata: Mapping of view_name to id_field_name

        Returns:
            List of Row objects for failed_records_audit
        """
        audit_rows = []

        # Parse check_key format: "table_name.field_name.rule_XX"
        parts = check_key.rsplit(".", 2)
        if len(parts) != 3:
            logger.warning(f"Could not parse custom check key: {check_key}")
            return audit_rows

        source_table = parts[0]
        column_name = parts[1]
        rule_part = parts[2]  # e.g., "rule_27"
        rule_id = rule_part.replace("rule_", "") if rule_part.startswith("rule_") else rule_part

        # Get id_field for this source
        id_field = sources_metadata.get(source_table)
        if not id_field:
            logger.warning(f"No id_field configured for {source_table}, skipping custom check audit records")
            return audit_rows

        # Get sample duplicate values
        sample_values = check_result.get("sample_duplicate_values", [])
        if not sample_values:
            return audit_rows

        # Query the source table to get records with duplicate values
        try:
            df = self.session.table(source_table)
            id_register = 'id'

            # Validate columns exist
            if id_register not in df.columns:
                logger.error(f"ID column '{id_register}' not found in {source_table}")
                return audit_rows

            if column_name not in df.columns:
                logger.error(f"Column '{column_name}' not found in {source_table}")
                return audit_rows

            # Get column type for correct casting (rule_3: integer columns)
            col_type = dict(df.dtypes).get(column_name, "string")

            # context_columns stored in check_result when AI used multi-column sampling (rule_2)
            ctx_columns = check_result.get("context_columns", [])

            # Filter records that have invalid values
            for duplicate_value in sample_values:
                # --- Rule_2 case: value is a list like "['Papelería', 'Café']" ---
                # Extract field value and build multi-column filter
                parsed_list = None
                try:
                    parsed = ast.literal_eval(duplicate_value)
                    if isinstance(parsed, list):
                        parsed_list = parsed
                except (ValueError, SyntaxError):
                    pass

                if parsed_list is not None and len(parsed_list) >= 1:
                    field_filter_value = str(parsed_list[0]) if parsed_list[0] is not None else None
                    if field_filter_value is None:
                        continue
                    filter_cond = F.col(column_name) == field_filter_value
                    # Add context column filters (e.g. nombre_producto == "Café")
                    for i, ctx_col in enumerate(ctx_columns):
                        if i + 1 < len(parsed_list) and ctx_col in df.columns:
                            ctx_val = str(parsed_list[i + 1]) if parsed_list[i + 1] is not None else None
                            if ctx_val is not None:
                                filter_cond = filter_cond & (F.col(ctx_col) == ctx_val)
                    failed_str = field_filter_value
                else:
                    # --- Rule_3 case: numeric value as string, cast to column type ---
                    cast_value = F.lit(duplicate_value).cast(col_type)
                    filter_cond = F.col(column_name) == cast_value
                    failed_str = str(duplicate_value)

                has_subsidiary = "subsidiary_id" in df.columns
                cols_to_select = [id_register, column_name] + [c for c in ctx_columns if c in df.columns]
                if has_subsidiary and "subsidiary_id" not in cols_to_select:
                    cols_to_select.append("subsidiary_id")
                duplicate_records = (
                    df.filter(filter_cond)
                    .select(*cols_to_select)
                    .collect()
                )

                timestamp = datetime.now()
                for record in duplicate_records:
                    record_id = str(record[id_register]) if record[id_register] is not None else None
                    if not record_id:
                        continue

                    failed_value = str(record[column_name]) if record[column_name] is not None else "NULL"
                    subsidiary_id = str(record["subsidiary_id"]) if has_subsidiary and record["subsidiary_id"] is not None else None

                    audit_rows.append(Row(
                        run_id=self.run_id,
                        source_name=source_table,
                        record_id=record_id,
                        rule_id=str(rule_id),
                        column_name=column_name,
                        failed_value=failed_value,
                        failure_type="Accuracy",
                        timestamp=timestamp,
                        subsidiary_id=subsidiary_id,
                    ))

            logger.debug(
                f"Processed {len(audit_rows)} failed records for custom check {check_key}"
            )

        except Exception as e:
            logger.error(f"Error processing custom check failed records for {check_key}: {e}")

        return audit_rows

    def _classify_failure_type(self, value: str) -> str:
        """Classify the type of failure as a DAMA data quality dimension."""
        if value == "NULL" or value is None:
            return "Completeness"
        elif value == "":
            return "Completeness"
        elif len(value) > 255:
            return "Validity"
        else:
            return "Validity"

def create_audited_table(
    spark_service: SparkService,
    session: SparkSession,
    source_table: str,
    run_id: str
) -> None:
    """
    Create audit table joining original data with audit results (disaggregated),
    using ONLY bq_results tables.

    Each violation generates a separate row. Records without violations appear once
    with NULL audit values and Estado_conformidad = 'CONFORME'.
    """

    view_name = source_table.split('.')[-1] if '.' in source_table else source_table
    if '.' not in source_table:
        source_table = f"tenant_data.{source_table}"

    output_table = f"bq_audited_tables.{view_name}_audited"

    logger.info(f"Creating audited table for {view_name}")
    logger.info(f"Source table: {source_table}")
    logger.info(f"Output table: {output_table}")
    logger.info(f"Run ID: {run_id}")

    # Reuse the already-cached temp view from execute_diagnosis — avoids a new JDBC
    # read of potentially millions of rows that are already in Spark memory.
    try:
        source_df = session.table(view_name)
    except Exception:
        logger.warning(f"Temp view '{view_name}' not found, skipping audited table")
        return

    source_columns = source_df.columns

    if "id" not in source_columns:
        logger.error(f"Source table {source_table} does not have 'id' column")
        return

    source_df.createOrReplaceTempView(f"{view_name}_source")

    # Read audit records for this source+run using JDBC predicates (proper pushdown,
    # no subquery schema inference issues). Returns empty DF if no failures.
    has_audit_records = False
    if table_exists(spark_service, "bq_results.failed_records_audit"):
        audit_df = spark_service.read_table(
            "bq_results.failed_records_audit",
            predicates=[f"source_name = '{view_name}' AND run_id = '{run_id}'"],
        )
        audit_count = audit_df.count()
        logger.info(f"Audit records found for {view_name}: {audit_count}")

        if audit_count > 0:
            has_audit_records = True
            audit_df.createOrReplaceTempView("failed_audit")

    # Cast id and subsidiary_id to STRING for type consistency with SQL refresh functions
    source_cols_sql = ", ".join([
        f"CAST(u.`{c}` AS STRING) AS `{c}`" if c in ("id", "subsidiary_id") else f"u.`{c}`"
        for c in source_columns
    ])

    # Load rule name lookup (bq_internal.rule)
    rule_join = ""
    if table_exists(spark_service, "bq_internal.rule"):
        rule_df = spark_service.read_table("bq_internal.rule").select(
            F.col("id").cast("string").alias("_rule_id"),
            F.col("name").alias("_rule_name")
        )
        rule_df.createOrReplaceTempView("_bq_rule_lookup")
        rule_join = "LEFT JOIN _bq_rule_lookup rl ON fra.rule_id = rl._rule_id"

    # filial = subsidiary_id from source (text abbreviation like CAQ/LAM/NVT/PRI)
    filial_expr = (
        "CAST(u.subsidiary_id AS STRING)"
        if "subsidiary_id" in source_columns
        else "CAST(NULL AS STRING)"
    )
    regla_expr    = "rl._rule_name" if rule_join else "fra.rule_id"
    subsidiary_join = ""  # bq_internal.subsidiary is empty; subsidiary_id is stored as text in source

    if has_audit_records:
        query = f"""
        SELECT
            {source_cols_sql},
            '{view_name}'                    AS source_name,
            {filial_expr}                    AS filial,
            fra.rule_id                      AS rule_id,
            {regla_expr}                     AS nombre_regla,
            fra.column_name                  AS columna_con_hallazgo,
            fra.failed_value                 AS hallazgo,
            COALESCE(fra.run_id, '{run_id}') AS run_id,
            fra.failure_type                 AS failure_type,
            CASE
                WHEN fra.run_id IS NULL THEN 'CONFORME'
                ELSE 'NO CONFORME'
            END AS estado_conformidad
        FROM {view_name}_source u
        LEFT JOIN failed_audit fra
            ON CAST(u.id AS STRING) = fra.record_id
        {rule_join}
        {subsidiary_join}
        """
    else:
        query = f"""
        SELECT
            {source_cols_sql},
            '{view_name}'          AS source_name,
            CAST(NULL AS STRING)   AS filial,
            CAST(NULL AS STRING)   AS rule_id,
            CAST(NULL AS STRING)   AS nombre_regla,
            CAST(NULL AS STRING)   AS columna_con_hallazgo,
            CAST(NULL AS STRING)   AS hallazgo,
            '{run_id}'             AS run_id,
            CAST(NULL AS STRING)   AS failure_type,
            'CONFORME'             AS estado_conformidad
        FROM {view_name}_source u
        """

    logger.debug(query)

    result_df = session.sql(query)

    audit_columns = [
        "source_name",
        "filial",
        "rule_id",
        "nombre_regla",
        "columna_con_hallazgo",
        "hallazgo",
        "run_id",
        "failure_type",
        "estado_conformidad",
    ]

    result_df = result_df.select(list(source_columns) + audit_columns)

    logger.info(f"Writing audited results to {output_table}")
    spark_service.write_table(result_df, output_table, mode="overwrite")
    try:
   
        my_user = "bc-back"

        fix_query = f"""
            DO $$
            BEGIN
                IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '{my_user}') THEN
                    CREATE ROLE "{my_user}";
                END IF;
                GRANT USAGE ON SCHEMA bq_audited_tables TO "{my_user}";
                GRANT ALL PRIVILEGES ON TABLE {output_table} TO "{my_user}";
            END $$;
        """

        spark_service.execute_pg_statement(fix_query)
        logger.info(f"Exito! Permisos otorgados a {my_user} sobre {output_table}")
    except Exception as e:
        logger.warning(f"No se pudieron auto-asignar permisos: {str(e)}")

    logger.info(f"✓ Created audited table {output_table}")

# Main diagnosis execution function
def execute_diagnosis(
    run_id: str,
    config: Any,
    spark_service: SparkService,
    tenant: str,
) -> Dict[str, Any]:
    """Execute the complete diagnosis process."""
    global _prom_metrics
    _t_total = time.perf_counter()
    _pushgateway_url = os.getenv("PROMETHEUS_PUSHGATEWAY_URL")
    if _pushgateway_url:
        _prom_metrics = _PrometheusMetrics(_pushgateway_url, run_id=run_id, tenant=tenant)
        logger.info(f"Prometheus PushGateway configured: {_pushgateway_url}")
    _emit_metric("diagnosis_start", run_id=run_id)

    session = spark_service.get_spark_session()
    register_address_udfs(session)
    
    # Create DataFrames
    rules_df, sources_df, fields_df, imported_rules_df = create_dataframes(session, config)
    
    logger.info(
        f"Configuration loaded: Rules={rules_df.count()}, "
        f"Sources={sources_df.count()}, Fields={fields_df.count()}"
    )
    
    # Determine rule types present in config (Python-side, no Spark action)
    has_ai_rules = any(r.applicationType == "AI_FUN" for r in config.rules)

    # Create execution plans
    field_plan, imported_plan, source_plan, python_fun_plan, ai_fun_plan = create_execution_plans(
        fields_df, rules_df, sources_df, imported_rules_df, has_ai_rules=has_ai_rules
    )
    
    # Initialize Soda scan
    scan = Scan()
    scan.disable_telemetry()
    scan.add_spark_session(session, data_source_name=f"bq_{tenant}")
    scan.set_data_source_name(f"bq_{tenant}")

    # Disable Soda sample storage — we query failed rows directly via check_conditions.
    # samples limit: 1 (truthy) forces Soda to LIMIT 1 on its sample query;
    # NoOpSampler discards even that 1 row so nothing is stored in memory.
    try:
        from soda.sampler.sampler import Sampler
        from soda.sampler.sample_context import SampleContext

        class _NoOpSampler(Sampler):
            def store_sample(self, sample_context: SampleContext) -> None:  # noqa: ARG002
                pass

        scan.sampler = _NoOpSampler()
        logger.info("Soda NoOpSampler configured — sample storage disabled")
    except Exception as _e:
        logger.warning(f"Could not configure NoOpSampler: {_e}")
    
    # Metadata dictionaries
    metadata = {}
    sources_metadata = {}
    table_mappings = {}
    all_check_conditions: Dict[str, str] = {}  # "{view_name}||{check_name}" -> fail_condition
    cached_dfs = {}  # table_name -> cached DataFrame

    for source_row in sources_df.select("sourceTable", "id").collect():
        source_table = source_row['sourceTable']
        source_id = source_row['id']
        
        # Resolve fully-qualified table name and view name
        if '.' in source_table:
            table_name = source_table
            view_name = source_table.split('.')[-1]
        else:
            table_name = f"tenant_data.{source_table}"
            view_name = source_table
        
        table_mappings[view_name] = table_name
        SQLValidator.validate_identifier(table_name, allow_dots=True)
        
        # Find source config
        source_config = next(
            (s for s in config.sources if s.id == source_id), 
            None
        )
        
        # Read table data — cache so Soda rule evaluations don't re-open JDBC connections
        _t_read = time.perf_counter()
        data = spark_service.read_table(table_name)
        data.cache()
        row_count = data.count()  # materializes the cache
        cached_dfs[table_name] = data
        metadata[view_name] = {"row_count": row_count}
        _emit_metric("read_table", table=table_name, rows=row_count, duration_s=f"{time.perf_counter()-_t_read:.2f}")
        
        # Extract ID field name
        if source_config and source_config.fields:
            id_field_name = source_config.fields[0].name
            
            if id_field_name in data.columns:
                sources_metadata[view_name] = id_field_name
                logger.debug(f"✓ ID field for {view_name}: {id_field_name}")
            else:
                logger.error(
                    f"ID field '{id_field_name}' not found in {view_name}. "
                    f"Available columns: {data.columns}"
                )
        else:
            logger.warning(
                f"No source config or fields found for {view_name}, "
                f"failed_records_audit will skip this source"
            )
        
        # Create temp view
        data.createOrReplaceTempView(view_name)
        
        # Build checks
        user_checks, imported_checks, source_checks, check_conditions = build_checks_for_source(
            source_id,
            field_plan,
            imported_plan,
            source_plan,
            fields_df,
            view_name
        )
        all_check_conditions.update(check_conditions)
        
        if not user_checks and not imported_checks and not source_checks:
            logger.warning(f"No rules for source: {source_table}")
            continue
        
        # Apply checks to scan
        if user_checks:
            logger.info(f"Applying {len(user_checks)} user checks for {view_name}")
            config_dict = {f"checks for {view_name}": user_checks}
            yaml_str = yaml.dump(config_dict, sort_keys=False)
            scan.add_sodacl_yaml_str(yaml_str, f"{view_name}_user_checks")
        
        if imported_checks:
            logger.info(f"Applying {len(imported_checks)} imported checks for {view_name}")
            config_dict = {f"checks for {view_name}": imported_checks}
            yaml_str = yaml.dump(config_dict, sort_keys=False)
            scan.add_sodacl_yaml_str(yaml_str, f"{view_name}_imported_checks")
        
        if source_checks:
            logger.info(f"Applying {len(source_checks)} source checks for {view_name}")
            config_dict = {f"checks for {view_name}": source_checks}
            yaml_str = yaml.dump(config_dict, sort_keys=False)
            scan.add_sodacl_yaml_str(yaml_str, f"{view_name}_source_checks")
    
    # Execute scan
    logger.info("Executing Soda scan...")
    _t_scan = time.perf_counter()
    scan.execute()
    _emit_metric("soda_scan", duration_s=f"{time.perf_counter()-_t_scan:.2f}")

    results = scan.get_scan_results()

    # Execute custom Python checks (e.g., duplicate detection)
    if python_fun_plan and python_fun_plan.count() > 0:
        logger.info("Executing custom Python checks...")
        _t_py = time.perf_counter()
        custom_results = {}

        for row in python_fun_plan.collect():
            source_id = row["source"]
            field_name = row["name"]
            rule_id = row["rule_id"]
            expression = row["expression"]

            # Find the corresponding source table
            source_table = next(
                (s.sourceTable for s in config.sources if s.id == source_id),
                None
            )

            if not source_table:
                logger.warning(f"Source table not found for source_id {source_id}")
                continue

            # Resolve fully-qualified table name
            if '.' in source_table:
                table_name = source_table
            else:
                table_name = f"tenant_data.{source_table}"

            # Reuse cached DataFrame to avoid reopening JDBC connections
            df = cached_dfs.get(table_name) or spark_service.read_table(table_name)

            # Normalize to view_name so check_key matches Soda check source names
            # and correctly aligns with metadata keys and create_audited_table filters
            view_name_key = source_table.split('.')[-1] if '.' in source_table else source_table

            # Call the appropriate custom function based on expression
            if expression == "check_field_duplicates":
                result = CustomFunctions.check_field_duplicates(df, field_name)

                if result["has_duplicates"]:
                    logger.warning(
                        f"Custom check failed: {source_table}.{field_name} - "
                        f"Rule {rule_id} - {result['unique_duplicated_values']} duplicate values found"
                    )
                else:
                    logger.info(f"Custom check passed: {source_table}.{field_name} - Rule {rule_id}")

                # Store results
                check_key = f"{view_name_key}.{field_name}.rule_{rule_id}"
                custom_results[check_key] = result

            # Call the appropriate custom function based on expression
            if expression == "check_composite_key_duplicates":
                result = CustomFunctions.check_composite_key_duplicates(df, field_name)

                if result["has_duplicates"]:
                    logger.warning(
                        f"Custom check failed: {source_table}.{field_name} - "
                        f"Rule {rule_id} - {result['unique_duplicated_values']} duplicate values found"
                    )
                else:
                    logger.info(f"Custom check passed: {source_table}.{field_name} - Rule {rule_id}")

                # Store results
                check_key = f"{view_name_key}.{field_name}.rule_{rule_id}"
                custom_results[check_key] = result

        # Add custom results to overall results
        if not results.get("python_fun_checks"):
            results["python_fun_checks"] = {}
        results["python_fun_checks"] = custom_results

        # Update summary flags based on custom check results
        custom_failures = sum(1 for r in custom_results.values() if r.get("has_duplicates", False))
        _emit_metric("python_checks", checks=len(custom_results), failures=custom_failures, duration_s=f"{time.perf_counter()-_t_py:.2f}")
        if custom_failures > 0:
            results["hasWarnings"] = True
            logger.info(f"✓ Completed {len(custom_results)} custom Python checks ({custom_failures} with issues)")
        else:
            logger.info(f"✓ Completed {len(custom_results)} custom Python checks (all passed)")

    # Execute AI-powered checks (applicationType="AI_FUN")
    if ai_fun_plan and ai_fun_plan.count() > 0:
        logger.info("Executing AI-powered checks...")
        _t_ai = time.perf_counter()
        ai_results = {}

        for row in ai_fun_plan.collect():
            source_id = row["source"]
            field_name = row["name"]
            rule_id = row["rule_id"]
            prompt_template = row["expression"]
            model_name = row["model"]
            field_type = row["internalType"]
            context_columns = row["contextColumns"] or []

            # Find the corresponding source table
            source_table = next(
                (s.sourceTable for s in config.sources if s.id == source_id),
                None
            )

            if not source_table:
                logger.warning(f"Source table not found for source_id {source_id}")
                continue

            # Resolve fully-qualified table name
            if '.' not in source_table:
                table_name = f"tenant_data.{source_table}"
            else:
                table_name = source_table

            # Read the table data
            df = spark_service.read_table(table_name)

            # Normalize to view_name so check_key matches Soda check source names
            view_name_key = source_table.split('.')[-1] if '.' in source_table else source_table

            result = AIFunctions.execute_ai_rule(
                df=df,
                field_name=field_name,
                prompt_template=prompt_template,
                model_name=model_name,
                field_type=field_type or "string",
                context_columns=context_columns if context_columns else None,
                spark_session=session,
                dry_run=config.dry_run
            )

            if result.get("dry_run"):
                logger.info(
                    f"[DRY RUN] Rule {rule_id} | {source_table}.{field_name} | "
                    f"{result['sample_count']} samples | model: {result['model']}\n"
                    f"--- PROMPT ---\n{result['prompt']}\n--------------"
                )
                ai_results[f"{view_name_key}.{field_name}.rule_{rule_id}"] = result
                continue

            if result["has_duplicates"]:
                logger.warning(
                    f"AI check failed: {source_table}.{field_name} - "
                    f"Rule {rule_id} - {result['unique_duplicated_values']} invalid values found. "
                    f"Summary: {result.get('ai_summary', '')}"
                )
            else:
                logger.info(f"AI check passed: {source_table}.{field_name} - Rule {rule_id}")

            check_key = f"{view_name_key}.{field_name}.rule_{rule_id}"
            ai_results[check_key] = result

        # Merge AI results into python_fun_checks for compatibility with ResultsWriter
        if not results.get("python_fun_checks"):
            results["python_fun_checks"] = {}
        results["python_fun_checks"].update(ai_results)

        ai_failures = sum(1 for r in ai_results.values() if r.get("has_duplicates", False))
        _emit_metric("ai_checks", checks=len(ai_results), failures=ai_failures, duration_s=f"{time.perf_counter()-_t_ai:.2f}")
        if ai_failures > 0:
            results["hasWarnings"] = True
            logger.info(f"✓ Completed {len(ai_results)} AI checks ({ai_failures} with issues)")
        else:
            logger.info(f"✓ Completed {len(ai_results)} AI checks (all passed)")

    # Save results to file
    with open("output.json", "w") as file:
        json.dump(results, file, indent=2)
    logger.info("✓ Diagnosis results saved to output.json")

    # Upload output.json to GCS
    try:
        from google.cloud import storage as gcs
        gcs_client = gcs.Client()
        bucket = gcs_client.bucket("internal-infrab")
        blob = bucket.blob(f"quality/process-output/{run_id}/output.json")
        blob.upload_from_filename("output.json", content_type="application/json")
        logger.info(f"✓ output.json uploaded to gs://internal-infrab/quality/process-output/{run_id}/output.json")
    except Exception as e:
        logger.warning(f"⚠ Could not upload output.json to GCS: {e}")

    # Check if there are any checks to write (Soda checks or custom Python checks)
    has_soda_checks = results.get("checks") and len(results.get("checks", [])) > 0
    has_custom_checks = results.get("python_fun_checks") and len(results.get("python_fun_checks", {})) > 0

    if not has_soda_checks and not has_custom_checks:
        logger.warning("No checks executed, skipping write of result tables")
        return {"status": "no_checks", "results": results}
    
    # Write all result tables
    _t_write = time.perf_counter()
    results_writer = ResultsWriter(spark_service, session, run_id)
    results_writer.write_all_results(
        results, metadata, scan, tenant, sources_metadata, table_mappings, all_check_conditions
    )
    _emit_metric("write_results", duration_s=f"{time.perf_counter()-_t_write:.2f}")
    logger.info("✓ Diagnosis results written to tables")

    # Create consolidated audited tables for each source
    logger.info("Creating consolidated audited tables...")
    _t_audit = time.perf_counter()
    for source in config.sources:
        source_table = source.sourceTable
        try:
            create_audited_table(
                spark_service=spark_service,
                session=session,
                source_table=source_table,
                run_id=run_id
            )
        except Exception as e:
            import traceback
            logger.error(f"Failed to create audited table for {source_table}: {e}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            # Continue with other sources even if one fails
    _emit_metric("create_audited_tables", sources=len(config.sources), duration_s=f"{time.perf_counter()-_t_audit:.2f}")

    # Refresh dashboard consolidated tables (trigger-free, explicit call)
    _t_dash = time.perf_counter()
    try:
        spark_service.execute_pg_statement(
            f"SELECT bq_dashboards.refresh_all('{run_id}'::uuid)"
        )
        logger.info("✓ Dashboard consolidated tables refreshed via bq_dashboards.refresh_all")
    except Exception as e:
        logger.warning(f"⚠ Could not refresh dashboard tables: {e}")
    _emit_metric("dashboard_refresh", duration_s=f"{time.perf_counter()-_t_dash:.2f}")

    _emit_metric("diagnosis_end", run_id=run_id, total_duration_s=f"{time.perf_counter()-_t_total:.2f}", status="success")
    logger.info(f"Diagnosis {run_id} completed successfully")

    return {"status": "success", "results": results}
