#!/usr/bin/env python3
"""
Fix banco_reglas.json — el archivo tiene 4 documentos JSON concatenados.
Extrae todas las reglas, las deduplica y escribe un único {"rules": [...]} válido.

Esquema de salida normalizado por regla:
  {
    "id":               str | null,
    "name":             str,
    "description":      str,
    "expression":       str,
    "dimension":        "VALIDITY"|"COMPLETENESS"|"UNIQUENESS"|"REASONABILITY"|"CONSISTENCY",
    "type":             "DIAGNOSIS"|"REMEDIATION",
    "status":           "ACTIVE"|"INACTIVE",
    "application_type": "FieldRule"|"PythonFunRule"
  }

Reglas de deduplicación (prioridad sección 4 > 3 > 2 > 1):
  - Reglas con id:  se mantiene la del bloque de mayor prioridad.
  - Reglas sin id:  se mantiene si su expresión normalizada es única.

Uso:
  python scripts/fix_banco_reglas.py [ruta_archivo]
  (por defecto: banco_reglas.json en la raíz del proyecto)
"""

import json
import re
import sys
from pathlib import Path


# ─────────────────────────────────────────────────────────────────────────────

def _normalize_expr(expr: str) -> str:
    return " ".join((expr or "").lower().split())


def _infer_dimension(name: str, expression: str) -> str:
    text = (name + " " + expression).lower()
    if any(k in text for k in ("null", "nulo", "vacío", "vacio", "obligatorio", "completitud", "empty")):
        return "COMPLETENESS"
    if any(k in text for k in ("unicidad", "duplicado", "unique")):
        return "UNIQUENESS"
    if any(k in text for k in ("rango", "mínimo", "maximo", "outlier", "range")):
        return "REASONABILITY"
    return "VALIDITY"


def _normalize_rule(item: dict) -> dict:
    """Convierte cualquier formato de regla al esquema normalizado."""
    name = (item.get("name") or "").strip()
    expr = (item.get("expression") or "").strip()
    dimension = (item.get("dimension") or "").upper()
    if dimension not in ("VALIDITY", "COMPLETENESS", "UNIQUENESS", "REASONABILITY", "CONSISTENCY"):
        dimension = _infer_dimension(name, expr)

    return {
        "id":               item.get("id"),           # None si no tiene
        "name":             name,
        "description":      (item.get("description") or "").strip(),
        "expression":       expr,
        "dimension":        dimension,
        "type":             (item.get("type") or "DIAGNOSIS").upper(),
        "status":           (item.get("status") or "ACTIVE").upper(),
        "application_type": item.get("application_type") or "FieldRule",
    }


# ─────────────────────────────────────────────────────────────────────────────
# Extracción de secciones del archivo concatenado
# ─────────────────────────────────────────────────────────────────────────────

def _extract_sections(raw: str) -> list[list | dict]:
    """
    Extrae todos los documentos JSON del archivo concatenado.
    json.JSONDecoder.raw_decode() avanza el cursor y permite leer el siguiente.
    """
    decoder = json.JSONDecoder()
    sections = []
    pos = 0
    length = len(raw)

    while pos < length:
        # Saltar whitespace
        while pos < length and raw[pos] in " \t\n\r":
            pos += 1
        if pos >= length:
            break
        try:
            obj, end_pos = decoder.raw_decode(raw, pos)
            sections.append(obj)
            pos = end_pos
        except json.JSONDecodeError as e:
            # Si hay un caracter inesperado, avanzar un paso para no quedar en loop
            print(f"  [WARN] JSONDecodeError en pos {pos}: {e} — saltando carácter", file=sys.stderr)
            pos += 1

    return sections


def _get_rules_from_section(section) -> list[dict]:
    """Extrae la lista de reglas de un documento (puede ser list o dict)."""
    if isinstance(section, list):
        return section
    if isinstance(section, dict):
        # Formato {rules: [...], sources: [], imported: {...}}
        return section.get("rules", [])
    return []


# ─────────────────────────────────────────────────────────────────────────────
# Merge y deduplicación
# ─────────────────────────────────────────────────────────────────────────────

def merge_rules(sections: list) -> list[dict]:
    """
    Fusiona reglas de todas las secciones con deduplicación.
    Prioridad: última sección (más reciente) > secciones anteriores.
    """
    # Iterar en orden reverso para que las más recientes tengan prioridad
    seen_ids: dict[str, dict] = {}          # id → regla normalizada
    seen_exprs: dict[str, dict] = {}        # expr_norm → regla normalizada (para sin id)

    # Procesar de atrás hacia adelante: sección 4 primero (mayor prioridad)
    for section in reversed(sections):
        raw_rules = _get_rules_from_section(section)
        for item in raw_rules:
            rule = _normalize_rule(item)
            rule_id = str(rule["id"]).strip() if rule["id"] is not None else None
            expr_key = _normalize_expr(rule["expression"])

            if rule_id:
                # Regla con id: si ya vista, la de mayor prioridad (primera en reversed) gana
                if rule_id not in seen_ids:
                    seen_ids[rule_id] = rule
                    if expr_key:
                        seen_exprs[expr_key] = rule
            else:
                # Sin id: dedup por expresión
                if expr_key and expr_key not in seen_exprs:
                    seen_exprs[expr_key] = rule

    # Unir: primero las que tienen id (ordenadas numéricamente), luego las sin id
    with_id = sorted(seen_ids.values(), key=lambda r: int(r["id"]) if str(r["id"]).isdigit() else 0)
    without_id = [r for r in seen_exprs.values() if r["id"] is None]

    return with_id + without_id


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent.parent / "banco_reglas.json"

    if not target.exists():
        print(f"ERROR: no se encontró {target}", file=sys.stderr)
        sys.exit(1)

    print(f"Leyendo {target} ({target.stat().st_size // 1024} KB)...")
    raw = target.read_text(encoding="utf-8")

    print("Extrayendo secciones JSON...")
    sections = _extract_sections(raw)
    print(f"  Secciones encontradas: {len(sections)}")
    for i, s in enumerate(sections, 1):
        raw_rules = _get_rules_from_section(s)
        print(f"  Sección {i}: {len(raw_rules)} reglas")

    print("Fusionando y deduplicando...")
    merged = merge_rules(sections)
    print(f"  Total reglas únicas: {len(merged)}")

    diagnosis = [r for r in merged if r["type"] == "DIAGNOSIS"]
    remediation = [r for r in merged if r["type"] == "REMEDIATION"]
    active = [r for r in merged if r["status"] == "ACTIVE"]
    print(f"  DIAGNOSIS: {len(diagnosis)} | REMEDIATION: {len(remediation)}")
    print(f"  ACTIVE:    {len(active)}    | otras: {len(merged) - len(active)}")

    dims = {}
    for r in merged:
        dims[r["dimension"]] = dims.get(r["dimension"], 0) + 1
    for dim, cnt in sorted(dims.items()):
        print(f"  {dim}: {cnt}")

    output = {"rules": merged}
    target.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nArchivo escrito: {target}")

    # Verificación rápida
    reloaded = json.loads(target.read_text(encoding="utf-8"))
    assert isinstance(reloaded.get("rules"), list), "ERROR: estructura inválida"
    print(f"Verificación OK — {len(reloaded['rules'])} reglas en archivo final.")


if __name__ == "__main__":
    main()
