"""
Construye el prompt estructurado para el LLM a partir de:
  - profiling_results (DAMA scores + estadísticos por columna)
  - source_field metadata (semanticType, nullRate, cardinality, topValues, patternSample)
  - rules_bank/ (catálogo de expresiones validadas en producción)

El prompt pide al modelo un JSON estricto con:
  - rule_suggestions: checks SodaCL recomendados por columna
  - findings: hallazgos de calidad con recomendaciones
  - suggested_sodacl: YAML SodaCL completo listo para usar
  - overall_summary: resumen narrativo

El LLM selecciona expresiones del banco de reglas (reemplazando _FIELD_ por el
nombre real de columna) en lugar de inventarlas desde cero.
"""

import json
from typing import Any

from app.llm.rules_bank_loader import filter_rules_for_table, load_rules_bank

# Clasificación de tipos Spark — espejo de app/profiling.py para evitar import circular
_NUMERIC_TYPES = {"int", "bigint", "long", "double", "float", "decimal", "integer", "short", "tinyint"}
_FLOAT_TYPES   = {"float", "double"}
_DATE_TYPES    = {"date", "timestamp"}
_STRING_TYPES  = {"string"}


_SYSTEM_PROMPT = """\
You are a data quality expert specializing in DAMA-DMBOK2 and SodaCL (Soda Core).
You analyze profiling results and column metadata to produce actionable data quality rules and findings.
Always respond with valid JSON only — no prose, no markdown, no code blocks. Only respond in spanish.  \
"""

_USER_TEMPLATE = """\
Analyze the following profiling results for table '{table_name}' and return a JSON object.

=== VALID COLUMN NAMES ===
Use ONLY these exact names in every "column" field. Do NOT alter spelling, abbreviate, or invent names.
{valid_column_names_csv}

=== COLUMN PROFILES ===
{column_profiles_json}
{correlations_section}
=== RULES BANK (use these as templates for check_expression) ===
{rules_bank_json}

=== INSTRUCTIONS ===
Based on the profiling data above, return ONLY a valid JSON object with this exact structure.
Remember: all human-readable text (names, descriptions, findings, recommendations, summaries, rationale) → Spanish.
Technical tokens (column names, SodaCL expressions, YAML, dimension/severity labels) → English.

{{
  "rule_name": "<short name (3-8 words) identifying the most critical rule or issue found in this dataset>",
  "rule_description": "<one or two sentences describing the most critical rule suggested, including the column, dimension, and why it matters>",
  "rule_suggestions": [
    {{
      "name": "<rule name in Spanish>",
      "description": "<Spanish description of what this rule validates and why>",
      "column": "<column_name>",
      "dimension": "<COMPLETENESS|UNIQUENESS|VALIDITY|TIMELINESS|REASONABILITY|CONSISTENCY|INTEGRITY>",
      "check_expression": "<single SodaCL check line, e.g.: - missing_count(col) = 0>",
      "rationale": "<one sentence in Spanish explaining why this check is needed based on the data>",
      "severity": "<HIGH|MEDIUM|LOW>"
    }}
  ],
  "findings": [
    {{
      "column": "<column_name or '__table__' for table-level findings>",
      "severity": "<HIGH|MEDIUM|LOW>",
      "finding": "<concise description in Spanish of the quality issue found>",
      "recommendation": "<actionable recommendation in Spanish to fix or monitor this issue>"
    }}
  ],
  "suggested_sodacl": "<complete SodaCL YAML string ready to save as checks/{safe_table_name}.yml>",
  "overall_summary": "<2-4 sentence narrative summary in Spanish of the dataset quality>"
}}

Rules for rule_name and rule_description:
- rule_name must reflect the highest-severity rule_suggestion (prefer HIGH > MEDIUM > LOW)
- rule_description must reference the same rule: include the column name, dimension, and the check_expression
- If multiple HIGH severity rules exist, pick the one with the lowest dama score

Rules for check_expression:
- PREFER expressions from the Rules Bank above — they are production-proven Spark SQL / SodaCL expressions.
- Replace _FIELD_ in bank expressions with the actual column name (e.g. _FIELD_ → email).
- Only write a custom SodaCL check if no bank rule fits the column's issue.

Rules for rule_suggestions:
- Return a MAXIMUM of 10 rule_suggestions total. Prioritize HIGH severity first, then MEDIUM, then LOW.
- Only suggest checks for columns with clear quality signals (null_rate > 0.01, low dama scores, high outlier_count, known semantic types)
- For EMAIL semantic type: prefer bank rules tagged as email/correo; fallback: invalid_count with valid format: email
- For UUID/IDENTIFIER semantic type: prefer bank rules tagged as unicidad/duplicado; fallback: duplicate_count = 0
- For numeric columns with outliers: suggest min/max range checks based on Q1/Q3
- For date/timestamp columns: suggest freshness checks if timeliness < 0.8
- For HIGH cardinality string columns (cardinality > 0.95): suggest duplicate_count = 0
- For LOW dama_completeness (< 0.95): suggest missing_count = 0 with severity HIGH
- Severity HIGH: dama score < 0.8 or null_rate > 0.2
- Severity MEDIUM: dama score 0.8-0.95 or null_rate 0.05-0.2
- Severity LOW: everything else worth noting

Rules for suggested_sodacl:
- Use the table name exactly as '{safe_table_name}'.
- Include only the most impactful checks (HIGH + MEDIUM severity).
- Format as valid YAML.
"""


def build_column_profile_entry(
    col_name: str,
    profiling_row: dict[str, Any],
    field_metadata: dict[str, Any] | None,
) -> dict[str, Any]:
    """Combina una fila de profiling_results con la metadata de source_field en un dict compacto."""
    entry: dict[str, Any] = {
        "column": col_name,
        "data_type": profiling_row.get("data_type"),
        "null_rate": _safe_round(profiling_row.get("null_rate")),
        "distinct_count": profiling_row.get("distinct_count"),
        "dama_completeness": _safe_round(profiling_row.get("dama_completeness")),
        "dama_uniqueness": _safe_round(profiling_row.get("dama_uniqueness")),
        "dama_validity": _safe_round(profiling_row.get("dama_validity")),
        "dama_timeliness": _safe_round(profiling_row.get("dama_timeliness")),
        "dama_reasonability": _safe_round(profiling_row.get("dama_reasonability")),
        "dama_consistency": _safe_round(profiling_row.get("dama_consistency")),
    }

    # Estadísticos numéricos (solo si aplican)
    for stat in ("min_value", "max_value", "mean", "std_deviation", "q1", "median", "q3", "iqr", "outlier_count"):
        val = profiling_row.get(stat)
        if val is not None:
            entry[stat] = val

    # Estadísticos de string
    for stat in ("min_length", "max_length", "nan_count"):
        val = profiling_row.get(stat)
        if val is not None:
            entry[stat] = val

    # Entropía (aplica a todas las columnas con distinct_count ≤ 10.000)
    entropy = profiling_row.get("entropy_score")
    if entropy is not None:
        entry["entropy_score"] = _safe_round(entropy)

    # Metadata semántica de source_field (opcional — puede ser None si no existe)
    if field_metadata:
        for key in ("semanticType", "cardinality", "patternSample", "topValues", "samples"):
            val = field_metadata.get(key)
            if val is not None:
                entry[key] = val

    return entry


def _priority_score(row: dict[str, Any]) -> float:
    """Puntaje de prioridad para seleccionar las columnas más problemáticas.
    Mayor score = mayor prioridad para incluir en el prompt."""
    score = 0.0
    null_rate = row.get("null_rate") or 0.0
    score += null_rate * 3  # null_rate alto pesa mucho

    for dim in ("dama_completeness", "dama_uniqueness", "dama_validity",
                "dama_timeliness", "dama_reasonability"):
        val = row.get(dim)
        if val is not None:
            score += max(0.0, 1.0 - float(val))  # score += (1 - dama_score)

    outlier = row.get("outlier_count")
    if outlier:
        score += min(float(outlier) / 1000, 1.0)

    return score


def build_prompt(
    table_name: str,
    profiling_rows: list[dict[str, Any]],
    field_metadata_by_column: dict[str, dict[str, Any]],
    banco_reglas_path: str = "banco_reglas.json",
    max_columns: int = 15,
    correlations: list[dict[str, Any]] | None = None,
) -> tuple[str, str]:
    """
    Construye (system_prompt, user_message) para el LLM.

    Args:
        table_name: nombre completo de la tabla (schema.tabla)
        profiling_rows: filas de bq_results.profiling_results para este run_id
        field_metadata_by_column: dict col_name → ColumnMetadata JSONB desde bq_internal.source_field
        banco_reglas_path: ruta a banco_reglas.json (override para tests)
        max_columns: máximo de columnas a incluir en el prompt (las más problemáticas primero)
        correlations: lista de pares correlacionados con |r| >= 0.5 (de profiling_correlation_results)

    Returns:
        (system_prompt, user_message)
    """
    safe_name = table_name.replace(".", "_").replace("-", "_")

    # Limitar a las columnas más problemáticas para no exceder el contexto del modelo
    sorted_rows = sorted(profiling_rows, key=_priority_score, reverse=True)
    selected_rows = sorted_rows[:max_columns]

    column_profiles = [
        build_column_profile_entry(
            row["column_name"],
            row,
            field_metadata_by_column.get(row["column_name"]),
        )
        for row in selected_rows
    ]

    all_rules = load_rules_bank(banco_reglas_path)
    top_rules = filter_rules_for_table(all_rules, profiling_rows, field_metadata_by_column)

    valid_names_csv = ", ".join(f'"{row["column_name"]}"' for row in selected_rows)

    # Sección de correlaciones (solo si hay pares significativos)
    if correlations:
        lines = "\n".join(
            f"  {c['column_a']} ↔ {c['column_b']}: r={c['pearson_r']:+.3f}"
            for c in correlations[:20]
        )
        correlations_section = f"=== CORRELACIONES PEARSON (|r| ≥ 0.5) ===\n{lines}\n"
    else:
        correlations_section = ""

    user_message = _USER_TEMPLATE.format(
        table_name=table_name,
        safe_table_name=safe_name,
        valid_column_names_csv=valid_names_csv,
        column_profiles_json=json.dumps(column_profiles, indent=2, default=str),
        rules_bank_json=json.dumps(top_rules, indent=2, ensure_ascii=False),
        correlations_section=correlations_section,
    )

    return _SYSTEM_PROMPT, user_message


def profiling_output_to_rows(run_output: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Convierte la salida de ProductionDataProfiler.run_profiling() al formato de
    filas que espera build_prompt() — equivale a lo que _save_profiling_results()
    escribe en PostgreSQL, más el campo null_rate calculado en fetch_profiling_results().

    Permite encadenar profiling → autodiagnosis en una sola sesión Spark
    sin pasar por la base de datos.
    """
    record_count = run_output["record_count"]
    analysis_metrics = run_output.get("analysis_metrics", {})
    rows: list[dict[str, Any]] = []

    for col_name, profile in run_output["column_profiles"].items():
        col_type = (profile.get("data_type") or "").lower().split("(")[0]
        is_numeric = col_type in _NUMERIC_TYPES
        is_float   = col_type in _FLOAT_TYPES
        is_date    = col_type in _DATE_TYPES
        is_string  = col_type in _STRING_TYPES

        null_count = int(profile.get("null_count") or 0)
        non_null   = record_count - null_count
        null_rate  = null_count / record_count if record_count > 0 else 0.0

        # ── Dimensiones DAMA (misma lógica que _save_profiling_results) ─────
        dama_completeness = analysis_metrics.get(f"cuallee__is_complete__{col_name}")
        dama_uniqueness   = analysis_metrics.get(f"cuallee__is_unique__{col_name}")

        if is_string:
            empty_count = profile.get("empty_count") or 0
            dama_validity: float | None = float(1.0 - empty_count / non_null) if non_null > 0 else None
        elif is_float and non_null > 0:
            nan_c = profile.get("nan_count") or 0
            dama_validity = float(1.0 - nan_c / non_null)
        elif is_numeric or is_date:
            dama_validity = 1.0
        else:
            dama_validity = None

        dama_timeliness = (
            analysis_metrics.get(f"cuallee__is_fresh__{col_name}") if is_date else None
        )

        outlier_count = profile.get("outlier_count")
        dama_reasonability: float | None = None
        if (is_numeric or is_date) and outlier_count is not None and non_null > 0:
            dama_reasonability = float(1.0 - outlier_count / non_null)

        rows.append({
            "column_name":        col_name,
            "data_type":          profile.get("data_type"),
            "null_count":         null_count,
            "null_rate":          null_rate,
            "distinct_count":     int(profile.get("approximate_num_distinct") or 0),
            "min_value":          str(profile["minimum"]) if profile.get("minimum") is not None else None,
            "max_value":          str(profile["maximum"]) if profile.get("maximum") is not None else None,
            "mean":               profile.get("mean") if is_numeric else None,
            "q1":                 profile.get("q1")   if is_numeric else None,
            "q3":                 profile.get("q3")   if is_numeric else None,
            "outlier_count":      outlier_count,
            "entropy_score":      profile.get("entropy_score"),
            "dama_completeness":  dama_completeness,
            "dama_uniqueness":    dama_uniqueness,
            "dama_validity":      dama_validity,
            "dama_timeliness":    dama_timeliness,
            "dama_reasonability": dama_reasonability,
            "dama_consistency":   None,
        })

    return rows


def _safe_round(val: Any, decimals: int = 4) -> float | None:
    if val is None:
        return None
    try:
        return round(float(val), decimals)
    except (TypeError, ValueError):
        return None
