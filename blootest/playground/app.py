import json
import re
import traceback
from pathlib import Path

import psycopg2
import psycopg2.extras
from psycopg2 import sql
from flask import Flask, jsonify, render_template, request

RULES_FILE = Path(__file__).parent / "banco_reglas.json"
_rules_cache: list[dict] | None = None

def _load_rules() -> list[dict]:
    global _rules_cache
    if _rules_cache is None:
        with open(RULES_FILE, encoding="utf-8") as f:
            data = json.load(f)
        _rules_cache = data.get("rules", [])
    return _rules_cache

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5432,
    "dbname": "db_test",
    "user": "playground",
    "password": "playground",
}
SAMPLE_LIMIT = 10
MAX_SAMPLE = 100

# Denylist de DDL/DML y funciones peligrosas de PostgreSQL.
# NOTA DE SEGURIDAD: esta herramienta es un REPL de SQL por diseño — acepta expresiones
# arbitrarias. La defensa principal es que el usuario de BD sea read-only (GRANT SELECT).
# Este denylist es una capa adicional, no el control principal.
_DANGEROUS_PATTERN = re.compile(
    r'\b('
    # DDL / DML
    r'INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE|GRANT|REVOKE|COPY|EXECUTE'
    r'|'
    # Funciones peligrosas de PostgreSQL
    r'pg_sleep|pg_cancel_backend|pg_terminate_backend'
    r'|lo_import|lo_export|lo_create|lo_unlink'
    r'|pg_read_file|pg_write_file|pg_read_binary_file'
    r'|pg_ls_dir|pg_stat_file'
    r'|dblink|dblink_exec'
    r'|PERFORM|CALL'
    r')\b',
    re.IGNORECASE,
)

app = Flask(__name__)


def _translate_spark_to_pg(expression: str) -> str:
    """Traduce diferencias comunes Spark SQL → PostgreSQL SQL."""
    result = expression
    result = re.sub(r'\bRLIKE\b', '~', result, flags=re.IGNORECASE)
    result = re.sub(r'\bNOT\s+~\b', '!~', result, flags=re.IGNORECASE)
    result = re.sub(r"CAST\(([^)]+)\s+AS\s+STRING\)", r"CAST(\1 AS TEXT)", result, flags=re.IGNORECASE)
    result = re.sub(r'\bIFNULL\s*\(', 'COALESCE(', result, flags=re.IGNORECASE)
    result = re.sub(r'\bNVL\s*\(', 'COALESCE(', result, flags=re.IGNORECASE)
    result = re.sub(r'\bCONCAT_WS\s*\(', 'concat_ws(', result, flags=re.IGNORECASE)
    result = re.sub(r'\bDATE_FORMAT\s*\(', 'to_char(', result, flags=re.IGNORECASE)
    result = re.sub(r'\bDATEDIFF\s*\(CURRENT_DATE\s*,', 'EXTRACT(day FROM CURRENT_DATE - ', result, flags=re.IGNORECASE)
    return result


def _apply_field(expression: str, column: str) -> str:
    """Reemplaza _FIELD_ con el nombre de columna entre comillas dobles."""
    cleaned = re.sub(r"[\r\n]+", " ", expression)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if column:
        cleaned = cleaned.replace("_FIELD_", sql.Identifier(column).as_string(psycopg2.connect(**DB_CONFIG)))
    return cleaned


def _escape_pct(expression: str) -> str:
    """Escapa % → %% para que psycopg2 no lo interprete como placeholder."""
    return expression.replace("%", "%%")


def _validate_expression(expression: str) -> None:
    """Rechaza expresiones con DDL o múltiples sentencias."""
    if ";" in expression:
        raise ValueError("La expresión no puede contener ';' (una sola sentencia permitida)")
    m = _DANGEROUS_PATTERN.search(expression)
    if m:
        raise ValueError(f"Palabra reservada no permitida en la expresión: {m.group().upper()}")


def _resolve_table(conn, table_full: str) -> tuple[str, str]:
    """Valida que la tabla exista en information_schema y retorna (schema, name)."""
    parts = table_full.split(".", 1)
    schema = parts[0] if len(parts) == 2 else "public"
    tname = parts[1] if len(parts) == 2 else parts[0]
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = %s AND table_name = %s AND table_type = 'BASE TABLE'",
            (schema, tname),
        )
        if cur.fetchone() is None:
            raise ValueError(f"Tabla '{table_full}' no encontrada en la base de datos")
    return schema, tname


def _get_conn():
    return psycopg2.connect(**DB_CONFIG)


def _table_identifier(schema: str, tname: str) -> sql.Composed:
    return sql.Identifier(schema, tname)


def _build_pg_expr(expression: str, column: str) -> str:
    pg_expr = _translate_spark_to_pg(expression)
    if column:
        pg_expr = pg_expr.replace("_FIELD_", f'"{column}"')
    return pg_expr


def run_diagnosis(table: str, column: str, expression: str, limit: int = SAMPLE_LIMIT) -> dict:
    _validate_expression(expression)
    limit = min(max(1, limit), MAX_SAMPLE)
    pg_expr = _build_pg_expr(expression, column)
    safe_expr = sql.SQL(_escape_pct(pg_expr))

    with _get_conn() as conn:
        schema, tname = _resolve_table(conn, table)
        tbl = _table_identifier(schema, tname)
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql.SQL('SELECT COUNT(*) AS total FROM {}').format(tbl))
            total = cur.fetchone()["total"]

            cur.execute(sql.SQL('SELECT COUNT(*) AS failing FROM {} WHERE {}').format(tbl, safe_expr))
            failing = cur.fetchone()["failing"]

            cur.execute(sql.SQL(
                'SELECT * FROM {} WHERE {} ORDER BY RANDOM() LIMIT {}'
            ).format(tbl, safe_expr, sql.Literal(limit)))
            samples = [dict(r) for r in cur.fetchall()]

    return {
        "total": int(total),
        "failing": int(failing),
        "pct": round(int(failing) / int(total) * 100, 2) if total > 0 else 0,
        "samples": _serialize(samples),
        "expression_used": pg_expr,
    }


def run_remediation(table: str, column: str, expression: str, limit: int = SAMPLE_LIMIT) -> dict:
    _validate_expression(expression)
    limit = min(max(1, limit), MAX_SAMPLE)
    pg_expr = _build_pg_expr(expression, column)

    with _get_conn() as conn:
        schema, tname = _resolve_table(conn, table)
        tbl = _table_identifier(schema, tname)
        col_id = sql.Identifier(column) if column else sql.SQL("NULL")
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql.SQL('SELECT COUNT(*) AS total FROM {}').format(tbl))
            total = cur.fetchone()["total"]

            cur.execute(sql.SQL(
                'SELECT {} AS original, {} AS remediated FROM {} ORDER BY RANDOM() LIMIT {}'
            ).format(col_id, sql.SQL(_escape_pct(pg_expr)), tbl, sql.Literal(limit)))
            samples = [dict(r) for r in cur.fetchall()]

    return {
        "total": int(total),
        "samples": _serialize(samples),
        "expression_used": pg_expr,
    }


def _serialize(rows: list[dict]) -> list[dict]:
    result = []
    for row in rows:
        result.append({k: (str(v) if v is not None else None) for k, v in row.items()})
    return result


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/tables", methods=["GET"])
def list_tables():
    try:
        with _get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT table_schema || '.' || table_name AS full_name
                    FROM information_schema.tables
                    WHERE table_type = 'BASE TABLE'
                      AND table_schema NOT IN ('pg_catalog', 'information_schema')
                    ORDER BY table_schema, table_name
                """)
                tables = [r[0] for r in cur.fetchall()]
        return jsonify({"ok": True, "tables": tables})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/columns", methods=["GET"])
def list_columns():
    table_full = request.args.get("table", "")
    parts = table_full.split(".", 1)
    schema = parts[0] if len(parts) == 2 else "public"
    tname = parts[1] if len(parts) == 2 else parts[0]
    try:
        with _get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT column_name, data_type
                    FROM information_schema.columns
                    WHERE table_schema = %s AND table_name = %s
                    ORDER BY ordinal_position
                """, (schema, tname))
                cols = [{"name": r[0], "type": r[1]} for r in cur.fetchall()]
        return jsonify({"ok": True, "columns": cols})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/test-rule", methods=["POST"])
def test_rule():
    data = request.get_json(force=True)
    table = (data.get("table") or "").strip()
    column = (data.get("column") or "").strip()
    rule_type = (data.get("rule_type") or "DIAGNOSIS").upper()
    expression = (data.get("expression") or "").strip()

    limit = int(data.get("limit") or SAMPLE_LIMIT)

    if not table or not expression:
        return jsonify({"ok": False, "error": "tabla y expresión son requeridas"}), 400
    if not column and "_FIELD_" in expression:
        return jsonify({"ok": False, "error": "la expresión usa _FIELD_ pero no se indicó un campo"}), 400

    try:
        if rule_type == "REMEDIATION":
            result = run_remediation(table, column, expression, limit)
        else:
            result = run_diagnosis(table, column, expression, limit)
        return jsonify({"ok": True, **result})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except psycopg2.Error as e:
        return jsonify({"ok": False, "error": f"SQL error: {e.pgerror or str(e)}"}), 500
    except Exception as e:
        return jsonify({"ok": False, "error": traceback.format_exc()}), 500


@app.route("/validate", methods=["POST"])
def validate_rule():
    data = request.get_json(force=True)
    table = (data.get("table") or "").strip()
    column = (data.get("column") or "").strip()
    rule_type = (data.get("rule_type") or "DIAGNOSIS").upper()
    expression = (data.get("expression") or "").strip()

    if not expression:
        return jsonify({"ok": True, "message": ""})

    try:
        _validate_expression(expression)
        pg_expr = _build_pg_expr(expression, column)
        safe_expr = sql.SQL(_escape_pct(pg_expr))

        with _get_conn() as conn:
            with conn.cursor() as cur:
                if table:
                    schema, tname = _resolve_table(conn, table)
                    tbl = _table_identifier(schema, tname)
                    if rule_type == "REMEDIATION":
                        cur.execute(sql.SQL("EXPLAIN SELECT {} FROM {} LIMIT 1").format(safe_expr, tbl))
                    else:
                        cur.execute(sql.SQL("EXPLAIN SELECT 1 FROM {} WHERE ({}) LIMIT 1").format(tbl, safe_expr))
                else:
                    if rule_type == "REMEDIATION":
                        cur.execute(sql.SQL("EXPLAIN SELECT {}").format(safe_expr))
                    else:
                        cur.execute(sql.SQL("EXPLAIN SELECT 1 WHERE ({})").format(safe_expr))

        return jsonify({"ok": True, "expression_used": pg_expr})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)})
    except psycopg2.Error as e:
        msg = (e.pgerror or str(e)).strip()
        return jsonify({"ok": False, "error": msg})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)})


@app.route("/rules", methods=["GET"])
def list_rules():
    rule_type = request.args.get("type", "").upper()   # DIAGNOSIS | REMEDIATION | (vacío = todos)
    search = request.args.get("q", "").lower()
    try:
        rules = _load_rules()
        result = []
        for r in rules:
            if rule_type and r.get("type", "").upper() != rule_type:
                continue
            if search and search not in (r.get("name", "") + r.get("description", "")).lower():
                continue
            result.append({
                "id": r.get("id"),
                "name": r.get("name", ""),
                "description": r.get("description", ""),
                "expression": r.get("expression", ""),
                "type": r.get("type", ""),
                "dimension": r.get("dimension", ""),
                "status": r.get("status", ""),
                "application_type": r.get("application_type", ""),
            })
        return jsonify({"ok": True, "rules": result})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


if __name__ == "__main__":
    print("Conectando a PostgreSQL...")
    try:
        with _get_conn() as c:
            print("Conexión OK — listo en http://localhost:5000")
    except Exception as e:
        print(f"ADVERTENCIA: No se pudo conectar a PostgreSQL: {e}")
        print("Inicia PostgreSQL con: sudo systemctl start postgresql")
    # Bind solo a localhost — herramienta personal, no exponer en red
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
