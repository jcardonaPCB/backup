"""
Carga el banco de reglas de diagnóstico desde banco_reglas.json y selecciona
las reglas más relevantes para inyectar en el prompt del LLM.

El LLM selecciona y adapta expresiones del banco (reemplazando _FIELD_ por el
nombre real de la columna) en lugar de inventar expresiones desde cero.
Esto garantiza que las expresiones sean válidas — ya están probadas en producción.

Fuente única: banco_reglas.json en la raíz del proyecto.
  Esquema: { "rules": [{id, name, description, expression, dimension, type, status, ...}] }
"""

import json
from pathlib import Path
from typing import Any

# Señales de semantic type → keywords de reglas relacionadas
_SEMANTIC_HINTS: dict[str, list[str]] = {
    "EMAIL":        ["correo", "email", "mail"],
    "PHONE":        ["teléfono", "telefono", "phone", "celular", "móvil"],
    "UUID":         ["unicidad", "unique", "duplicado", "id"],
    "IDENTIFIER":   ["unicidad", "unique", "duplicado", "id"],
    "BOOLEAN_FLAG": ["valores 0 o 1", "verdadero", "falso", "boolean"],
    "IBAN":         ["registro fiscal", "nit", "iban"],
    "FREE_TEXT":    ["tipografía", "caracteres especiales", "minúsculas"],
}

# Dimensión DAMA → keywords de reglas relacionadas
_DIMENSION_HINTS: dict[str, list[str]] = {
    "COMPLETENESS": ["completitud", "obligatorio", "nulo", "null", "vacío", "vacio", "empty"],
    "VALIDITY":     ["formato", "validar", "válido", "valido", "caracteres", "tipografía"],
    "UNIQUENESS":   ["unicidad", "unique", "duplicado"],
    "REASONABILITY": ["rango", "mínimo", "máximo", "outlier"],
}

_DEFAULT_BANCO_PATH = "banco_reglas.json"


def load_rules_bank(banco_reglas_path: str = _DEFAULT_BANCO_PATH) -> list[dict[str, Any]]:
    """
    Carga reglas de diagnóstico activas desde banco_reglas.json.
    Devuelve lista de: {name, expression, dimension, description, id}
    Solo incluye reglas DIAGNOSIS + ACTIVE.
    """
    filepath = Path(banco_reglas_path)
    if not filepath.exists():
        return []

    try:
        with open(filepath, encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError:
        return []

    items = data.get("rules", []) if isinstance(data, dict) else data
    rules: list[dict[str, Any]] = []

    for item in items:
        if item.get("type", "").upper() != "DIAGNOSIS":
            continue
        if item.get("status", "ACTIVE").upper() != "ACTIVE":
            continue
        if str(item.get("deleted", "false")).lower() == "true":
            continue

        name = (item.get("name") or "").strip()
        expr = (item.get("expression") or "").strip()
        if not expr:
            continue

        dimension = (item.get("dimension") or "").upper()
        if dimension not in ("VALIDITY", "COMPLETENESS", "UNIQUENESS", "REASONABILITY", "CONSISTENCY"):
            dimension = _infer_dimension(name, expr)

        rules.append({
            "id":          item.get("id"),
            "name":        name,
            "description": (item.get("description") or "").strip(),
            "expression":  expr,
            "dimension":   dimension,
        })

    return rules


def filter_rules_for_table(
    rules: list[dict[str, Any]],
    profiling_rows: list[dict[str, Any]],
    field_metadata_by_column: dict[str, dict[str, Any]],
    max_total: int = 10,
) -> list[dict[str, Any]]:
    """
    Selecciona las reglas más relevantes para incluir en el prompt.
    Considera semantic types y dimensiones DAMA bajas de todas las columnas.
    Devuelve máximo `max_total` reglas para no inflar el prompt.
    """
    score: dict[str, float] = {}  # expression → relevance score

    for rule in rules:
        rule_name  = (rule.get("name") or "").lower()
        rule_dim   = (rule.get("dimension") or "").upper()
        rule_expr  = rule.get("expression", "")
        base_score = 0.0

        for row in profiling_rows:
            col_name = row.get("column_name", "")
            meta     = field_metadata_by_column.get(col_name) or {}
            sem_type = (meta.get("semanticType") or "").upper()

            # +3 si la regla es específica para el semantic type de esta columna
            if sem_type and sem_type in _SEMANTIC_HINTS:
                for keyword in _SEMANTIC_HINTS[sem_type]:
                    if keyword in rule_name:
                        base_score += 3.0
                        break

            # +2 si la regla cubre una dimensión DAMA baja en esta columna
            for dama_field, dim_name in [
                ("dama_completeness",  "COMPLETENESS"),
                ("dama_validity",      "VALIDITY"),
                ("dama_uniqueness",    "UNIQUENESS"),
                ("dama_reasonability", "REASONABILITY"),
            ]:
                score_val = row.get(dama_field)
                if score_val is not None and float(score_val) < 0.9 and rule_dim == dim_name:
                    base_score += 2.0

            # +1 por keywords de dimensión en nombre de la regla
            for dim, keywords in _DIMENSION_HINTS.items():
                if rule_dim == dim or dim == "VALIDITY":
                    for kw in keywords:
                        if kw in rule_name:
                            base_score += 1.0
                            break

        key = _normalize_expression(rule_expr)
        score[key] = score.get(key, 0.0) + base_score

    # Ordenar por score descendente, tomar top max_total
    sorted_rules = sorted(
        rules,
        key=lambda r: score.get(_normalize_expression(r.get("expression", "")), 0.0),
        reverse=True,
    )
    return sorted_rules[:max_total]


def filter_rules_for_column(
    rules: list[dict[str, Any]],
    semantic_type: str,
    dama_scores: dict[str, float | None],
    max_rules: int = 5,
) -> list[dict[str, Any]]:
    """
    Filtra las reglas más relevantes para una sola columna.
    Usado en tests — en producción se usa filter_rules_for_table.
    """
    sem_upper  = (semantic_type or "").upper()
    scored: list[tuple[float, dict]] = []

    for rule in rules:
        rule_name = (rule.get("name") or "").lower()
        rule_dim  = (rule.get("dimension") or "").upper()
        s = 0.0

        # Semantic type match
        if sem_upper in _SEMANTIC_HINTS:
            for kw in _SEMANTIC_HINTS[sem_upper]:
                if kw in rule_name:
                    s += 3.0
                    break

        # DAMA dimension match en scores bajos
        for dama_key, dim in [
            ("dama_completeness",  "COMPLETENESS"),
            ("dama_validity",      "VALIDITY"),
            ("dama_uniqueness",    "UNIQUENESS"),
            ("dama_reasonability", "REASONABILITY"),
        ]:
            val = dama_scores.get(dama_key)
            if val is not None and float(val) < 0.9 and rule_dim == dim:
                s += 2.0

        if s > 0:
            scored.append((s, rule))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [r for _, r in scored[:max_rules]]


# ─────────────────────────────────────────────────────────────────────────────
# Helpers privados
# ─────────────────────────────────────────────────────────────────────────────

def _infer_dimension(name: str, expression: str) -> str:
    """Infiere dimensión DAMA desde nombre/expresión cuando no está explícita."""
    text = (name + " " + expression).lower()
    if any(k in text for k in ("null", "nulo", "vacío", "vacio", "obligatorio", "completitud", "empty")):
        return "COMPLETENESS"
    if any(k in text for k in ("unicidad", "duplicado", "unique")):
        return "UNIQUENESS"
    if any(k in text for k in ("rango", "mínimo", "máximo", "outlier", "range")):
        return "REASONABILITY"
    return "VALIDITY"


def _normalize_expression(expr: str) -> str:
    """Normaliza una expresión para deduplicación."""
    return " ".join(expr.lower().split())
