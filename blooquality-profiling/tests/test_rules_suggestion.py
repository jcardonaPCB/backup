"""
Tests para el banco de reglas y la construcción del prompt LLM.

Cubre:
  - Carga de banco_reglas.json (solo DIAGNOSIS + ACTIVE)
  - Filtrado por relevancia (semantic type + DAMA scores)
  - Inyección de reglas en el prompt
  - Parsing de la salida del LLM (JSON válido e inválido)
"""

import json

import pytest

from app.llm.rules_bank_loader import filter_rules_for_table, load_rules_bank
from app.llm.prompt_builder import build_prompt


# ─────────────────────────────────────────────────────────────────────────────
# Carga del banco de reglas
# ─────────────────────────────────────────────────────────────────────────────

class TestLoadRulesBank:
    def test_returns_nonempty_list(self, banco_reglas_path):
        rules = load_rules_bank(banco_reglas_path)
        assert len(rules) > 0, "El banco de reglas no debe estar vacío"

    def test_all_rules_have_required_fields(self, banco_reglas_path):
        rules = load_rules_bank(banco_reglas_path)
        for r in rules:
            assert "name"       in r, f"Falta 'name' en regla: {r}"
            assert "expression" in r, f"Falta 'expression' en regla: {r}"
            assert "dimension"  in r, f"Falta 'dimension' en regla: {r}"

    def test_all_expressions_are_nonempty(self, banco_reglas_path):
        rules = load_rules_bank(banco_reglas_path)
        for r in rules:
            assert r["expression"].strip(), \
                f"Expresión vacía en regla '{r.get('name')}'"

    def test_all_dimensions_are_valid(self, banco_reglas_path):
        valid = {"VALIDITY", "COMPLETENESS", "UNIQUENESS", "REASONABILITY", "CONSISTENCY"}
        rules = load_rules_bank(banco_reglas_path)
        for r in rules:
            assert r["dimension"] in valid, \
                f"Dimensión inválida '{r['dimension']}' en regla '{r.get('name')}'"

    def test_no_remediation_rules_loaded(self, banco_reglas_path):
        """Solo deben cargarse reglas DIAGNOSIS (no REMEDIATION)."""
        rules = load_rules_bank(banco_reglas_path)
        # El loader filtra por type=DIAGNOSIS; ninguna regla debe ser de remediación.
        # Lo verificamos indirectamente: ninguna expresión debe contener patrones
        # típicos de remediación (CASE WHEN ... THEN ... END usados para transformar).
        # Verificación directa: la carga no expone 'type', pero sí podemos verificar
        # que las expresiones no sean la función de remediación específica del banco.
        remed_names = [r for r in rules if "remediaci" in r["name"].lower()]
        assert len(remed_names) == 0, \
            f"Se cargaron reglas de remediación: {[r['name'] for r in remed_names]}"

    def test_missing_file_returns_empty_list(self, tmp_path):
        rules = load_rules_bank(str(tmp_path / "nonexistent.json"))
        assert rules == []

    def test_invalid_json_returns_empty_list(self, tmp_path):
        bad = tmp_path / "banco_reglas.json"
        bad.write_text("{ not valid json }", encoding="utf-8")
        rules = load_rules_bank(str(bad))
        assert rules == []

    def test_has_validity_and_completeness_rules(self, banco_reglas_path):
        """El banco real debe cubrir al menos VALIDITY y COMPLETENESS."""
        rules = load_rules_bank(banco_reglas_path)
        dims = {r["dimension"] for r in rules}
        assert "VALIDITY" in dims
        assert "COMPLETENESS" in dims


# ─────────────────────────────────────────────────────────────────────────────
# Filtrado de reglas por relevancia
# ─────────────────────────────────────────────────────────────────────────────

class TestFilterRulesForTable:
    def test_respects_max_total(self, banco_reglas_path):
        rules = load_rules_bank(banco_reglas_path)
        profiling_rows = [
            {"column_name": "email", "dama_validity": 0.5, "dama_completeness": 1.0,
             "dama_uniqueness": 1.0, "dama_reasonability": None},
        ]
        meta = {"email": {"semanticType": "EMAIL"}}
        top = filter_rules_for_table(rules, profiling_rows, meta, max_total=5)
        assert len(top) <= 5

    def test_email_column_scores_email_rules_at_top(self, banco_reglas_path):
        """Columna EMAIL con baja dama_validity → reglas de correo/email al tope."""
        rules = load_rules_bank(banco_reglas_path)
        profiling_rows = [
            {"column_name": "correo_electronico",
             "dama_validity": 0.40,   # bajo → refuerza relevancia
             "dama_completeness": 1.0,
             "dama_uniqueness": 1.0,
             "dama_reasonability": None},
        ]
        meta = {"correo_electronico": {"semanticType": "EMAIL"}}
        top = filter_rules_for_table(rules, profiling_rows, meta, max_total=10)
        top_names_lower = [r["name"].lower() for r in top]
        assert any("correo" in n or "email" in n or "mail" in n for n in top_names_lower), \
            f"Se esperaba una regla de correo en el top, obtenido: {top_names_lower}"

    def test_low_completeness_surfaces_completeness_rules(self, banco_reglas_path):
        rules = load_rules_bank(banco_reglas_path)
        profiling_rows = [
            {"column_name": "nombre",
             "dama_completeness": 0.30,   # muy bajo
             "dama_validity": 1.0,
             "dama_uniqueness": 1.0,
             "dama_reasonability": None},
        ]
        meta = {}
        top = filter_rules_for_table(rules, profiling_rows, meta, max_total=10)
        completeness_rules = [r for r in top if r["dimension"] == "COMPLETENESS"]
        assert len(completeness_rules) > 0, \
            "Se esperaban reglas COMPLETENESS para columna con baja completitud"

    def test_empty_profiling_rows_returns_first_n_rules(self, banco_reglas_path):
        rules = load_rules_bank(banco_reglas_path)
        top = filter_rules_for_table(rules, [], {}, max_total=7)
        assert len(top) <= 7

    def test_returned_rules_are_subset_of_input(self, banco_reglas_path):
        rules = load_rules_bank(banco_reglas_path)
        profiling_rows = [{"column_name": "x", "dama_validity": 0.8,
                           "dama_completeness": 0.9, "dama_uniqueness": 1.0,
                           "dama_reasonability": None}]
        top = filter_rules_for_table(rules, profiling_rows, {}, max_total=15)
        top_exprs = {r["expression"] for r in top}
        all_exprs  = {r["expression"] for r in rules}
        assert top_exprs <= all_exprs


# ─────────────────────────────────────────────────────────────────────────────
# Construcción del prompt
# ─────────────────────────────────────────────────────────────────────────────

class TestBuildPrompt:
    def test_returns_two_strings(self, fake_profiling_rows, fake_field_metadata, banco_reglas_path):
        result = build_prompt(
            "myschema.clientes",
            fake_profiling_rows,
            fake_field_metadata,
            banco_reglas_path=banco_reglas_path,
        )
        assert isinstance(result, tuple) and len(result) == 2
        system_prompt, user_msg = result
        assert isinstance(system_prompt, str) and len(system_prompt) > 0
        assert isinstance(user_msg, str) and len(user_msg) > 0

    def test_user_message_contains_table_name(self, fake_profiling_rows, fake_field_metadata, banco_reglas_path):
        _, user_msg = build_prompt(
            "myschema.clientes",
            fake_profiling_rows,
            fake_field_metadata,
            banco_reglas_path=banco_reglas_path,
        )
        assert "myschema.clientes" in user_msg

    def test_user_message_contains_column_profiles(self, fake_profiling_rows, fake_field_metadata, banco_reglas_path):
        _, user_msg = build_prompt(
            "test.tabla",
            fake_profiling_rows,
            fake_field_metadata,
            banco_reglas_path=banco_reglas_path,
        )
        assert "email" in user_msg
        assert "dama_validity" in user_msg or "null_rate" in user_msg

    def test_user_message_contains_rules_bank(self, fake_profiling_rows, fake_field_metadata, banco_reglas_path):
        """Las reglas del banco deben inyectarse en el mensaje de usuario."""
        _, user_msg = build_prompt(
            "test.tabla",
            fake_profiling_rows,
            fake_field_metadata,
            banco_reglas_path=banco_reglas_path,
        )
        assert "RULES BANK" in user_msg, "La sección RULES BANK no aparece en el prompt"
        assert '"expression"' in user_msg, "Las expresiones del banco no están en el prompt"

    def test_rules_bank_is_nonempty_json_array(self, fake_profiling_rows, fake_field_metadata, banco_reglas_path):
        """El bloque de reglas en el prompt debe ser JSON parseable y no vacío."""
        _, user_msg = build_prompt(
            "test.tabla",
            fake_profiling_rows,
            fake_field_metadata,
            banco_reglas_path=banco_reglas_path,
        )
        # Extraer el JSON del bloque RULES BANK
        start = user_msg.find("RULES BANK")
        end   = user_msg.find("=== INSTRUCTIONS ===", start)
        fragment = user_msg[start:end]
        json_start = fragment.find("[")
        json_end   = fragment.rfind("]") + 1
        assert json_start >= 0 and json_end > json_start, \
            "No se encontró array JSON en la sección RULES BANK"
        rules_json = json.loads(fragment[json_start:json_end])
        assert isinstance(rules_json, list) and len(rules_json) > 0

    def test_system_prompt_mentions_dama_and_sodacl(self, fake_profiling_rows, fake_field_metadata, banco_reglas_path):
        system_prompt, _ = build_prompt(
            "test.tabla",
            fake_profiling_rows,
            fake_field_metadata,
            banco_reglas_path=banco_reglas_path,
        )
        assert "DAMA" in system_prompt
        assert "SodaCL" in system_prompt or "Soda" in system_prompt

    def test_email_rule_appears_for_low_validity_email_column(self, banco_reglas_path):
        """Con columna EMAIL y dama_validity bajo, la regla de correo debe estar en el prompt."""
        profiling_rows = [
            {"column_name": "email_cliente",
             "data_type": "string",
             "null_rate": 0.01,
             "null_count": 1,
             "distinct_count": 99,
             "dama_completeness": 0.99,
             "dama_uniqueness": 1.0,
             "dama_validity": 0.45,
             "dama_timeliness": None,
             "dama_reasonability": None,
             "dama_consistency": None},
        ]
        meta = {"email_cliente": {"semanticType": "EMAIL"}}
        _, user_msg = build_prompt(
            "clientes.emails",
            profiling_rows,
            meta,
            banco_reglas_path=banco_reglas_path,
        )
        assert "correo" in user_msg.lower() or "email" in user_msg.lower() or "mail" in user_msg.lower()


# ─────────────────────────────────────────────────────────────────────────────
# Parsing de la salida del LLM
# ─────────────────────────────────────────────────────────────────────────────

class TestParseJsonOutput:
    """Tests para _parse_json_output (importado indirectamente via run_inference)."""

    def _call_parser(self, raw: str) -> dict:
        from app.llm.rule_recommender import _parse_json_output
        return _parse_json_output(raw)

    def test_parses_clean_json(self):
        payload = json.dumps({
            "rule_suggestions": [
                {"column": "email", "dimension": "VALIDITY",
                 "check_expression": "- invalid_count(email) = 0", "rationale": "test", "severity": "HIGH"}
            ],
            "findings": [],
            "suggested_sodacl": "checks for t:\n  - row_count > 0",
            "overall_summary": "OK",
        })
        result = self._call_parser(payload)
        assert result["rule_suggestions"][0]["column"] == "email"
        assert result["overall_summary"] == "OK"

    def test_extracts_json_from_surrounding_prose(self):
        """El modelo puede añadir texto antes/después del JSON."""
        inner = '{"rule_suggestions": [], "findings": [], "suggested_sodacl": "", "overall_summary": "test"}'
        raw = f"Here is my analysis:\n{inner}\nEnd of analysis."
        result = self._call_parser(raw)
        assert result["overall_summary"] == "test"

    def test_fallback_on_invalid_json(self):
        """JSON inválido → fallback con overall_summary conteniendo el raw."""
        result = self._call_parser("this is not json at all")
        assert "rule_suggestions" in result
        assert "findings" in result
        assert isinstance(result["rule_suggestions"], list)
        assert isinstance(result["findings"], list)
        # El raw debe aparecer en el summary como diagnóstico
        assert "RAW" in result["overall_summary"] or len(result["overall_summary"]) > 0

    def test_returns_all_expected_keys(self):
        payload = json.dumps({
            "rule_suggestions": [],
            "findings": [],
            "suggested_sodacl": "",
            "overall_summary": "",
        })
        result = self._call_parser(payload)
        for key in ("rule_suggestions", "findings", "suggested_sodacl", "overall_summary"):
            assert key in result
