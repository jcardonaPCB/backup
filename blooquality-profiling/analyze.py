#!/usr/bin/env python3
"""
analyze.py — Job de análisis LLM post-profiling (Blooquality)

Flujo:
  1. Lee credenciales desde etcd (mismo patrón que main.py)
  2. Lee bq_results.profiling_results para el run_id dado
  3. Lee bq_internal.source_field.metadata para el source_id dado
  4. Construye prompt (PromptBuilder)
  5. Ejecuta inferencia (llama-cpp-python con modelo GGUF)
  6. Guarda resultado en bq_results.autodiagnosis_results

Args obligatorios:
  --run_id     UUID del run de profiling a analizar
  --source_id  ID de bq_internal.source (para leer metadata de columnas)
  --tenant     Nombre del tenant para leer config desde etcd

Vars de entorno relevantes:
  ETCD_HOST, ETCD_PORT     — conexión a etcd
  LLM_SERVER_URL           — URL del pod llama-server (ej: http://llama-service:8080)
  LLM_TIMEOUT              — timeout inferencia en segundos (default: 180)
  LLM_MAX_TOKENS           — tokens de completion (default: 2048)
  DB_IAM_USER              — usuario IAM para Cloud SQL (si no hay user/pass en etcd)
"""

import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


from dotenv import load_dotenv
load_dotenv()

import re

import pg8000.native
from injector import Injector

from app.config.settings import CLIArgs, AppSettings
from app.di.container import AppModule
from app.interfaces.database_config_provider import DatabaseConfigProvider
from app.llm.prompt_builder import build_prompt
from app.llm.rule_recommender import correct_column_names, load_model, run_inference
from app.utils.logger import logger
from google.cloud.sql.connector import Connector

TARGET_SCHEMA = "bq_results"
INTERNAL_SCHEMA = "bq_internal"


# ─────────────────────────────────────────────────────────────────────────────
# Argumentos CLI
# ─────────────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Blooquality LLM Rule Recommender")
    parser.add_argument("--run_id",     required=True,  help="UUID del run de profiling")
    parser.add_argument("--source_id",  required=True,  type=int, help="ID de bq_internal.source")
    parser.add_argument("--tenant",     required=True,  help="Tenant para leer config desde etcd")
    return parser.parse_args()


# ─────────────────────────────────────────────────────────────────────────────
# Conexión PostgreSQL
# ─────────────────────────────────────────────────────────────────────────────

class _Pg8000NativeShim:
    """
    Wraps a pg8000 DBAPI2 connection (from Cloud SQL Connector) to expose the
    pg8000.native-style interface used throughout analyze.py:
      conn.run(sql, **kwargs)  — executes SQL with named :param placeholders
      conn.columns             — list of {"name": col_name} after run()
      conn.close()
    """

    _NAMED_PARAM_RE = re.compile(r":([A-Za-z_][A-Za-z0-9_]*)")

    def __init__(self, dbapi_conn):
        self._conn = dbapi_conn
        self._conn.autocommit = True   # match pg8000.native behaviour: no implicit transaction
        self._cursor = dbapi_conn.cursor()
        self.columns: list[dict] = []

    def run(self, sql: str, **kwargs):
        # pg8000 DBAPI2 uses `format` paramstyle (%s positional, NOT %(name)s).
        # Collect param values in the order each :name placeholder appears in the SQL,
        # then replace each placeholder with %s.
        param_values: list = []

        def _replace(match):
            param_values.append(kwargs[match.group(1)])
            return "%s"

        query = self._NAMED_PARAM_RE.sub(_replace, sql)
        self._cursor.execute(query, param_values if param_values else None)
        if self._cursor.description:
            self.columns = [{"name": d[0]} for d in self._cursor.description]
            return self._cursor.fetchall()
        self.columns = []
        return []

    def close(self):
        try:
            self._cursor.close()
        finally:
            self._conn.close()


def _make_connection(db_config):
    """
    Returns a connection object with a pg8000.native-compatible interface.

    - If db_config.host looks like a Cloud SQL instance name (contains ':'),
      uses google-cloud-sql-connector so K8s/GKE pods can reach Cloud SQL
      without a proxy sidecar.
    - Otherwise falls back to a direct pg8000.native.Connection (local / VPC).
    """
    host = db_config.host or ""
    is_cloud_sql = ":" in host  # Cloud SQL instance names are "project:region:instance"

    if is_cloud_sql:

        instance_connection_name = host
        db_user = (
            db_config.user
            if (db_config.user and db_config.password)
            else os.environ["DB_IAM_USER"]
        )
        use_iam = not (db_config.user and db_config.password)

        connector = Connector()

        def _getconn():
            if use_iam:
                return connector.connect(
                    instance_connection_name,
                    "pg8000",
                    user=db_user,
                    db=db_config.name,
                    enable_iam_auth=True,
                )
            return connector.connect(
                instance_connection_name,
                "pg8000",
                user=db_user,
                password=db_config.password,
                db=db_config.name,
            )

        dbapi_conn = _getconn()
        logger.info(f"Conectado via Cloud SQL Connector: {instance_connection_name}/{db_config.name}")
        return _Pg8000NativeShim(dbapi_conn)

    # Direct TCP (local dev, Cloud SQL Auth Proxy, or VPC peering)
    conn_params: dict = {
        "host":        host,
        "database":    db_config.name,
        "ssl_context": True,
    }
    if db_config.user and db_config.password:
        conn_params["port"]     = db_config.port
        conn_params["user"]     = db_config.user
        conn_params["password"] = db_config.password
    else:
        conn_params["user"] = os.environ["DB_IAM_USER"]

    return pg8000.native.Connection(**conn_params)


# ─────────────────────────────────────────────────────────────────────────────
# Lecturas de BD
# ─────────────────────────────────────────────────────────────────────────────

def _rows_to_dicts(columns: list[str], rows: list) -> list[dict]:
    """Convierte filas de pg8000 (tuplas) a lista de dicts usando los nombres de columna."""
    return [dict(zip(columns, row)) for row in rows]


def fetch_profiling_results(conn, run_id: str) -> list[dict]:
    """Lee todas las filas de profiling_results para el run_id dado."""
    rows = conn.run(
        f"""
        SELECT
            pr.*,
            CASE WHEN pc.row_count > 0
                 THEN pr.null_count::double precision / pc.row_count
                 ELSE 0
            END AS null_rate
        FROM {TARGET_SCHEMA}.profiling_results pr
        JOIN {TARGET_SCHEMA}.p_control pc ON pr.run_id = pc.run_id
        WHERE pr.run_id = :run_id
        ORDER BY pr.column_name
        """,
        run_id=run_id,
    )
    columns = [col["name"] for col in conn.columns]
    result = _rows_to_dicts(columns, rows)
    if not result:
        raise ValueError(f"No se encontraron resultados de perfilado para run_id={run_id}")
    logger.info(f"Leídas {len(result)} columnas de profiling_results")
    return result


def fetch_table_name(conn, run_id: str) -> str:
    """Lee el nombre de la tabla desde p_control."""
    rows = conn.run(
        f"SELECT table_name FROM {TARGET_SCHEMA}.p_control WHERE run_id = :run_id",
        run_id=run_id,
    )
    if not rows:
        raise ValueError(f"run_id no encontrado en p_control: {run_id}")
    return rows[0][0]


def fetch_field_metadata(conn, source_id: int) -> dict[str, dict]:
    """
    Lee source_field para el source dado.
    Devuelve dict: column_name → metadata dict compatible con build_prompt()
    """
    rows = conn.run(
        f"""
        SELECT sf.name, sf.internal_type, sf.friendly_name
        FROM {INTERNAL_SCHEMA}.source_field sf
        WHERE sf.source_id = :source_id
        """,
        source_id=source_id,
    )
    result: dict[str, dict] = {}
    for name, internal_type, friendly_name in rows:
        result[name] = {
            k: v for k, v in {
                "semanticType": internal_type,
                "friendlyName": friendly_name,
            }.items() if v is not None
        }

    logger.info(f"Leída metadata de {len(result)} campos de source_field")
    return result


# ─────────────────────────────────────────────────────────────────────────────
# Enriquecimiento de hallazgos
# ─────────────────────────────────────────────────────────────────────────────

_BLOOQUALITY_CTA = (
    " Para un análisis exhaustivo de registros fallidos y un flujo de remediación "
    "completo, utiliza la aplicación especializada Blooquality Data Quality."
)


def _enrich_findings_with_blooquality(analysis: dict) -> dict:
    """Añade CTA de Blooquality a cada recommendation de findings."""
    for finding in analysis.get("findings", []):
        rec = finding.get("recommendation", "")
        finding["recommendation"] = rec.rstrip() + _BLOOQUALITY_CTA
    return analysis


def _failed_count_from_profiling(row: dict, dimension: str, row_count: int) -> int:
    """Estima failed_count desde profiling stats según dimensión DAMA."""
    if dimension == "COMPLETENESS":
        return int(row.get("null_count") or 0)
    if dimension == "UNIQUENESS":
        distinct = int(row.get("distinct_count") or 0)
        return max(0, row_count - distinct)
    if dimension in ("REASONABILITY", "ACCURACY"):
        return int(row.get("outlier_count") or 0)
    if dimension == "VALIDITY":
        dama = row.get("dama_validity")
        if dama is not None:
            non_null = row_count - int(row.get("null_count") or 0)
            return max(0, int((1.0 - float(dama)) * non_null))
    return 0


# ─────────────────────────────────────────────────────────────────────────────
# Escritura de resultado
# ─────────────────────────────────────────────────────────────────────────────

def save_result(
    conn,
    run_id: str,
    source_id: int,
    analysis: dict,
    column_count: int | None = None,
    row_count: int | None = None,
    data_count: int | None = None,
) -> None:
    """Inserta una fila en bq_results.autodiagnosis_results."""
    data_count = row_count * column_count if (row_count and column_count) else None
    table_name = fetch_table_name(conn, run_id)
    conn.run(
        f"""
        INSERT INTO {TARGET_SCHEMA}.autodiagnosis_results
            (run_id, source_id, source_name, analysis_date, model_used,
             rule_name, rule_description,
             column_count, row_count, data_count,
             suggested_sodacl, overall_summary,
             prompt_tokens, completion_tokens, analysis_duration)
        VALUES (:run_id, :source_id, :source_name, :analysis_date, :model_used,
                :rule_name, :rule_description,
                :column_count, :row_count, :data_count,
                :suggested_sodacl, :overall_summary,
                :prompt_tokens, :completion_tokens, :analysis_duration)
        """,
        run_id=run_id,
        source_id=source_id,
        source_name=table_name,
        analysis_date=datetime.now(timezone.utc),
        model_used=analysis.get("model_used"),
        rule_name=analysis.get("rule_name") or None,
        rule_description=analysis.get("rule_description") or None,
        column_count=column_count,
        row_count=row_count,
        data_count=data_count,
        suggested_sodacl=analysis.get("suggested_sodacl", ""),
        overall_summary=analysis.get("overall_summary",  ""),
        prompt_tokens=analysis.get("prompt_tokens"),
        completion_tokens=analysis.get("completion_tokens"),
        analysis_duration=analysis.get("analysis_duration"),
    )
    logger.info("Resultado guardado en autodiagnosis_results")


def save_findings(
    conn,
    run_id: str,
    source_id: int,
    analysis: dict,
    table_name: str,
) -> None:
    """Inserta cada finding del LLM como fila en bq_results.autodiagnosis_findings."""
    findings = analysis.get("findings", [])
    if not findings:
        return
    for finding in findings:
        conn.run(
            f"""
            INSERT INTO {TARGET_SCHEMA}.autodiagnosis_findings
                (run_id, source_id, source_name, column_name, severity, finding, recommendation)
            VALUES (:run_id, :source_id, :source_name, :column_name, :severity, :finding, :recommendation)
            """,
            run_id=run_id,
            source_id=source_id,
            source_name=table_name,
            column_name=finding.get("column"),
            severity=(finding.get("severity") or "LOW").upper(),
            finding=finding.get("finding", ""),
            recommendation=finding.get("recommendation", ""),
        )
    logger.info(f"{len(findings)} hallazgos guardados en autodiagnosis_findings")


def _fetch_failed_samples(
    conn,
    table_name: str,
    column_name: str,
    dimension: str,
    profiling_row: dict,
    limit: int = 10,
) -> list[str] | None:
    """
    Queries the source table to extract sample failed values for the given dimension.

    - COMPLETENESS : returns ["NULL ×{count}"] — no full scan, count from profiling stats.
    - UNIQUENESS   : finds duplicate values with their repeat counts.
    - REASONABILITY: finds outliers using IQR bounds (q1/q3 from profiling).
    - VALIDITY     : finds empty/whitespace strings (string columns).

    Returns a list of sample strings (max `limit` items), or None if nothing to report.
    """
    safe_col = f'"{column_name}"'

    try:
        if dimension == "COMPLETENESS":
            null_count = int(profiling_row.get("null_count") or 0)
            if null_count == 0:
                return None
            return [f"NULL ×{null_count}"]

        if dimension == "UNIQUENESS":
            rows = conn.run(
                f"SELECT {safe_col}, COUNT(*) AS cnt "
                f"FROM {table_name} "
                f"GROUP BY {safe_col} HAVING COUNT(*) > 1 "
                f"ORDER BY cnt DESC LIMIT {limit}"
            )
            if not rows:
                return None
            return [f"{r[0]}(×{r[1]})" for r in rows]

        if dimension in ("REASONABILITY", "ACCURACY"):
            q1      = profiling_row.get("q1")
            q3      = profiling_row.get("q3")
            iqr_val = profiling_row.get("iqr")
            if q1 is None or q3 is None or not iqr_val:
                return None
            lower = q1 - 1.5 * iqr_val
            upper = q3 + 1.5 * iqr_val
            rows = conn.run(
                f"SELECT {safe_col} FROM {table_name} "
                f"WHERE {safe_col}::NUMERIC < {lower} OR {safe_col}::NUMERIC > {upper} "
                f"LIMIT {limit}"
            )
            if not rows:
                return None
            return [str(r[0]) for r in rows]

        if dimension == "VALIDITY":
            data_type = (profiling_row.get("data_type") or "").lower()
            is_string = any(t in data_type for t in ("string", "text", "char", "varchar"))
            if not is_string:
                return None
            rows = conn.run(
                f"SELECT {safe_col} FROM {table_name} "
                f"WHERE {safe_col} IS NOT NULL AND TRIM({safe_col}::TEXT) = '' "
                f"LIMIT {limit}"
            )
            if not rows:
                return None
            return [repr(r[0]) for r in rows]

    except Exception as exc:
        logger.debug(f"_fetch_failed_samples({column_name}/{dimension}): {exc}")

    return None


def save_details(
    conn,
    run_id: str,
    source_id: int | None,
    table_name: str,
    analysis: dict,
    profiling_rows: list[dict],
    row_count: int,
) -> None:
    """Explota rule_suggestions del LLM en bq_results.autodiagnosis_details.

    Una fila por sugerencia de regla. Los sample values se persisten en
    autodiagnosis_failed_samples via _fetch_failed_samples().
    """
    _DIMENSION_TO_FAILURE_TYPE = {
        "COMPLETENESS":  "Completeness",
        "UNIQUENESS":    "Uniqueness",
        "VALIDITY":      "Validity",
        "CONSISTENCY":   "Consistency",
        "TIMELINESS":    "Validity",
        "REASONABILITY": "Accuracy",
        "INTEGRITY":     "Consistency",
    }
    _SEVERITY_TO_CONFIDENCE = {"HIGH": "high", "MEDIUM": "medium", "LOW": "low"}

    profiling_by_col = {r["column_name"]: r for r in profiling_rows}
    findings_by_col: dict[str, str] = {}
    for f in analysis.get("findings", []):
        col = f.get("column", "__table__")
        findings_by_col[col] = f.get("finding", "")

    inserted = 0

    for suggestion in analysis.get("rule_suggestions", []):
        col        = suggestion.get("column", "__table__")
        dim        = (suggestion.get("dimension") or "").upper()
        severity   = (suggestion.get("severity") or "LOW").upper()
        check_expr = suggestion.get("check_expression", "")
        rule_id    = check_expr[:80].replace(" ", "_").replace("\n", "")

        pr           = profiling_by_col.get(col, {})
        failed_count = _failed_count_from_profiling(pr, dim, row_count)
        failed_pct   = (failed_count / row_count * 100) if row_count else 0.0
        sample_values = (
            _fetch_failed_samples(conn, table_name, col, dim, pr)
            if col != "__table__" else None
        )

        rows = conn.run(
            f"""
            INSERT INTO {TARGET_SCHEMA}.autodiagnosis_details
                (run_id, source_id, source_name,
                 column_name, rule_name, rule_id, failed_count, failed_percent,
                 outcome, failure_type, dimension, severity,
                 check_expression, rationale, ai_summary, ai_confidence)
            VALUES
                (:run_id, :source_id, :source_name,
                 :column_name, :rule_name, :rule_id, :failed_count, :failed_percent,
                 :outcome, :failure_type, :dimension, :severity,
                 :check_expression, :rationale, :ai_summary, :ai_confidence)
            RETURNING id
            """,
            run_id=run_id,
            source_id=source_id,
            source_name=table_name,
            column_name=col,
            rule_name=suggestion.get("rule_name"),
            rule_id=rule_id,
            failed_count=failed_count,
            failed_percent=round(failed_pct, 4),
            outcome="AI_DETECTED",
            failure_type=_DIMENSION_TO_FAILURE_TYPE.get(dim),
            dimension=dim or None,
            severity=severity,
            check_expression=check_expr,
            rationale=suggestion.get("rationale"),
            ai_summary=findings_by_col.get(col) or findings_by_col.get("__table__"),
            ai_confidence=_SEVERITY_TO_CONFIDENCE.get(severity),
        )
        detail_id = rows[0][0] if rows else None
        inserted += 1

        if detail_id and sample_values:
            for val in sample_values:
                conn.run(
                    f"""
                    INSERT INTO {TARGET_SCHEMA}.autodiagnosis_failed_samples
                        (detail_id, run_id, sample_value)
                    VALUES (:detail_id, :run_id, :sample_value)
                    """,
                    detail_id=detail_id,
                    run_id=run_id,
                    sample_value=val,
                )

    logger.info(f"{inserted} filas insertadas en autodiagnosis_details")


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main() -> int:
    args = parse_args()
    logger.info("=" * 60)
    logger.info("Iniciando análisis LLM de calidad de datos")
    logger.info(f"  run_id:     {args.run_id}")
    logger.info(f"  source_id:  {args.source_id}")
    logger.info(f"  tenant:     {args.tenant}")
    logger.info("=" * 60)

    start = time.time()

    # 1. Credenciales via etcd (mismo patrón que main.py)
    injector = Injector([AppModule])
    db_config_provider = injector.get(DatabaseConfigProvider)
    db_config = db_config_provider.get_db_config(args.tenant)

    # 2. Conexión PostgreSQL — Cloud SQL Connector o pg8000 directo según el host
    logger.info(f"Conectando a PostgreSQL: {db_config.host}/{db_config.name}")
    conn = _make_connection(db_config)

    try:
        # 3. Leer datos
        table_name      = fetch_table_name(conn, args.run_id)
        profiling_rows  = fetch_profiling_results(conn, args.run_id)
        field_metadata  = fetch_field_metadata(conn, args.source_id)

        logger.info(f"Tabla fuente: {table_name} ({len(profiling_rows)} columnas)")

        # 4. Construir prompt
        system_prompt, user_message = build_prompt(table_name, profiling_rows, field_metadata)
        logger.info(f"Prompt construido ({len(user_message)} caracteres)")

        # 5. Cargar modelo y ejecutar inferencia
        llama_server = os.getenv("LLM_SERVER_URL", "http://gemma4-e2b-service.ml.svc.cluster.local").strip()
        model_name   = "llama-server"
        model        = load_model("")       # returns None when LLM_SERVER_URL is set
        analysis     = run_inference(model, system_prompt, user_message, model_name)

        valid_columns = [r["column_name"] for r in profiling_rows]
        analysis = correct_column_names(analysis, valid_columns)

        logger.info(f"Sugerencias de reglas: {len(analysis.get('rule_suggestions', []))}")
        logger.info(f"Hallazgos: {len(analysis.get('findings', []))}")

        # 6. Enriquecer findings con CTA Blooquality y persistir
        analysis = _enrich_findings_with_blooquality(analysis)

        ctrl_rows = conn.run(
            f"SELECT column_count, row_count, data_count FROM {TARGET_SCHEMA}.p_control WHERE run_id = :run_id",
            run_id=args.run_id,
        )
        ctrl = ctrl_rows[0] if ctrl_rows else (None, None, None)
        column_count, row_count, data_count = ctrl[0], ctrl[1], ctrl[2]

        save_result(conn, args.run_id, args.source_id, analysis,
                    column_count=column_count, row_count=row_count, data_count=data_count)

        # 7. Explotar findings en autodiagnosis_findings
        save_findings(conn, args.run_id, args.source_id, analysis, table_name)

        # 8. Explotar rule_suggestions en autodiagnosis_details
        save_details(conn, args.run_id, args.source_id, table_name,
                     analysis, profiling_rows, row_count or 0)

        total = time.time() - start
        logger.info("=" * 60)
        logger.info("ANÁLISIS LLM COMPLETADO EXITOSAMENTE")
        logger.info(f"  Tiempo total: {total:.1f}s")
        logger.info(f"  Modelo: {model_name}")
        logger.info(f"  Tokens prompt/completion: {analysis.get('prompt_tokens')}/{analysis.get('completion_tokens')}")
        logger.info("=" * 60)
        return 0

    except Exception as e:
        logger.error(f"ERROR en análisis LLM: {e}")
        return 1

    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
