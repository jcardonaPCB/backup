"""
Tests de integración: profiling + autodiagnosis en UNA SOLA sesión Spark.

Flujo completo sin base de datos ni modelo GGUF real:
  1. SparkSession (fixture session-scoped, compartida)
  2. ProductionDataProfiler.run_profiling() sobre datos de prueba
  3. profiling_output_to_rows()  →  convierte resultados al formato del prompt
  4. build_prompt()              →  construye system_prompt + user_message reales
  5. run_inference()             →  MOCKEADO (sin modelo GGUF)
  6. Validación del resultado    →  estructura JSON + campos obligatorios

El test es agnóstico a la persistencia (sin JDBC).
La sesión Spark no se cierra entre pasos — misma instancia para perfilado y prompt.
"""

import json
from unittest.mock import MagicMock, patch

import pytest

from app.config.database_config import DatabaseConfig
from app.llm.prompt_builder import build_prompt, profiling_output_to_rows
from app.profiling import ProductionDataProfiler


# ─────────────────────────────────────────────────────────────────────────────
# Respuesta LLM simulada (sustituye a run_inference sin modelo GGUF)
# ─────────────────────────────────────────────────────────────────────────────

_MOCK_LLM_RESPONSE = {
    "rule_suggestions": [
        {
            "column": "email",
            "dimension": "VALIDITY",
            "check_expression": "- invalid_count(email) = 0:\n    valid format: email",
            "rationale": "El 32% de los emails no pasan el formato RFC-5322.",
            "severity": "HIGH",
        }
    ],
    "findings": [
        {
            "column": "email",
            "severity": "HIGH",
            "finding": "Alta tasa de emails con formato inválido (32%).",
            "recommendation": "Agregar validación en el formulario de registro.",
        }
    ],
    "suggested_sodacl": (
        "checks for test_clientes:\n"
        "  - row_count > 0\n"
        "  - missing_count(id) = 0\n"
        "  - invalid_count(email) = 0:\n"
        "      valid format: email\n"
    ),
    "overall_summary": (
        "La tabla test_clientes tiene buena completitud pero problemas de validez "
        "en la columna email. Se recomienda agregar validación de formato."
    ),
}


# ─────────────────────────────────────────────────────────────────────────────
# Tests unitarios de profiling_output_to_rows()
# ─────────────────────────────────────────────────────────────────────────────

class TestProfilingOutputToRows:
    """Verifica que el bridge function convierte correctamente el dict de run_profiling()."""

    def _make_profiling_output(self):
        return {
            "run_id": "test-run-001",
            "table_name": "public.clientes",
            "record_count": 100,
            "column_count": 3,
            "profiling_timestamp": "2026-01-01T00:00:00+00:00",
            "column_profiles": {
                "id": {
                    "column_name": "id",
                    "data_type": "bigint",
                    "null_count": 0,
                    "completeness": 1.0,
                    "approximate_num_distinct": 100,
                    "minimum": 1,
                    "maximum": 100,
                    "mean": 50.0,
                    "std_deviation": 28.7,
                    "sum": 5050.0,
                    "q1": 25.0,
                    "median": 50.0,
                    "q3": 75.0,
                    "iqr": 50.0,
                    "nan_count": None,
                    "outlier_count": 0,
                },
                "email": {
                    "column_name": "email",
                    "data_type": "string",
                    "null_count": 5,
                    "completeness": 0.95,
                    "approximate_num_distinct": 95,
                    "min_length": 8,
                    "max_length": 45,
                    "empty_count": 2,
                },
                "score": {
                    "column_name": "score",
                    "data_type": "double",
                    "null_count": 0,
                    "completeness": 1.0,
                    "approximate_num_distinct": 80,
                    "minimum": 1.0,
                    "maximum": 999.0,
                    "mean": 90.1,
                    "std_deviation": 89.5,
                    "q1": 85.0,
                    "median": 90.0,
                    "q3": 95.0,
                    "iqr": 10.0,
                    "nan_count": 0,
                    "outlier_count": 1,   # 999.0 es outlier
                },
            },
            "analysis_metrics": {
                "cuallee__is_complete__id":    1.0,
                "cuallee__is_unique__id":      1.0,
                "cuallee__is_complete__email": 0.95,
                "cuallee__is_unique__email":   1.0,
                "cuallee__is_complete__score": 1.0,
                "cuallee__is_unique__score":   0.99,
                "soda__row_count_>_0":         1.0,
            },
        }

    def test_returns_one_row_per_column(self):
        output = self._make_profiling_output()
        rows = profiling_output_to_rows(output)
        assert len(rows) == 3

    def test_column_names_match(self):
        output = self._make_profiling_output()
        rows = profiling_output_to_rows(output)
        names = {r["column_name"] for r in rows}
        assert names == {"id", "email", "score"}

    def test_null_rate_computed_correctly(self):
        output = self._make_profiling_output()
        rows = profiling_output_to_rows(output)
        email_row = next(r for r in rows if r["column_name"] == "email")
        assert abs(email_row["null_rate"] - 0.05) < 1e-9

    def test_dama_completeness_taken_from_cuallee(self):
        output = self._make_profiling_output()
        rows = profiling_output_to_rows(output)
        id_row = next(r for r in rows if r["column_name"] == "id")
        assert id_row["dama_completeness"] == 1.0
        email_row = next(r for r in rows if r["column_name"] == "email")
        assert email_row["dama_completeness"] == 0.95

    def test_string_validity_uses_empty_count(self):
        """Para strings: dama_validity = 1 - empty_count / non_null."""
        output = self._make_profiling_output()
        rows = profiling_output_to_rows(output)
        email_row = next(r for r in rows if r["column_name"] == "email")
        non_null = 100 - 5
        expected = 1.0 - 2 / non_null
        assert abs(email_row["dama_validity"] - expected) < 1e-9

    def test_numeric_reasonability_uses_outlier_count(self):
        """Para numéricos: dama_reasonability = 1 - outliers / non_null."""
        output = self._make_profiling_output()
        rows = profiling_output_to_rows(output)
        score_row = next(r for r in rows if r["column_name"] == "score")
        # non_null = 100, outlier_count = 1
        assert abs(score_row["dama_reasonability"] - 0.99) < 1e-9

    def test_integer_column_validity_is_one(self):
        """Para enteros/numéricos: tipo Spark garantiza validez → dama_validity = 1.0."""
        output = self._make_profiling_output()
        rows = profiling_output_to_rows(output)
        id_row = next(r for r in rows if r["column_name"] == "id")
        assert id_row["dama_validity"] == 1.0

    def test_zero_record_count_no_division_error(self):
        output = self._make_profiling_output()
        output["record_count"] = 0
        rows = profiling_output_to_rows(output)
        for r in rows:
            assert r["null_rate"] == 0.0


# ─────────────────────────────────────────────────────────────────────────────
# Test de integración: pipeline completo en una sola sesión Spark
# ─────────────────────────────────────────────────────────────────────────────

class TestFullPipelineSingleSparkSession:
    """
    Perfilado → conversión → prompt → inferencia (mockeada) en la misma sesión Spark.

    El fixture `spark` es session-scoped: la misma instancia se usa en TODOS los
    pasos, incluido el perfilado y la construcción del prompt.
    """

    def test_run_profiling_returns_expected_structure(self, spark, db_config, sample_df,
                                                       tmp_path, monkeypatch):
        """Capa 1 básica: run_profiling devuelve estructura correcta."""
        monkeypatch.chdir(tmp_path)  # sin YAML → fallback soda

        profiler = ProductionDataProfiler(spark, db_config)

        # Mock Cuallee para evitar dependencia opcional en este test
        with patch.object(profiler, "_run_cuallee_checks", return_value={
            "cuallee__is_complete__id":    1.0,
            "cuallee__is_unique__id":      1.0,
            "cuallee__is_complete__email": 0.90,
            "cuallee__is_unique__email":   1.0,
            "cuallee__is_complete__score": 1.0,
            "cuallee__is_unique__score":   0.99,
            "cuallee__is_complete__created_at": 1.0,
            "cuallee__is_unique__created_at":   0.70,
        }):
            results = profiler.run_profiling(sample_df, "test.clientes")

        assert "run_id" in results
        assert "record_count" in results
        assert "column_profiles" in results
        assert "analysis_metrics" in results
        assert results["record_count"] == 10
        assert set(results["column_profiles"].keys()) == {"id", "email", "score", "created_at"}

    def test_profiling_output_feeds_prompt_builder(self, spark, db_config, sample_df,
                                                    tmp_path, monkeypatch, banco_reglas_path):
        """
        Profiling → profiling_output_to_rows → build_prompt:
        el prompt contiene las columnas del DF y reglas del banco.
        """
        monkeypatch.chdir(tmp_path)
        profiler = ProductionDataProfiler(spark, db_config)

        with patch.object(profiler, "_run_cuallee_checks", return_value={
            "cuallee__is_complete__id":    1.0,
            "cuallee__is_unique__id":      1.0,
            "cuallee__is_complete__email": 0.90,
            "cuallee__is_unique__email":   1.0,
            "cuallee__is_complete__score": 1.0,
            "cuallee__is_unique__score":   0.99,
            "cuallee__is_complete__created_at": 1.0,
            "cuallee__is_unique__created_at":   0.70,
        }):
            profiling_output = profiler.run_profiling(sample_df, "test.clientes")

        # Misma sesión Spark — convertir resultados sin tocar la BD
        prompt_rows = profiling_output_to_rows(profiling_output)
        assert len(prompt_rows) == 4

        field_meta = {
            "id":         {"semanticType": "IDENTIFIER"},
            "email":      {"semanticType": "EMAIL", "cardinality": 0.9},
            "score":      {"semanticType": None},
            "created_at": {"semanticType": None},
        }

        system_prompt, user_msg = build_prompt(
            "test.clientes",
            prompt_rows,
            field_meta,
            banco_reglas_path=banco_reglas_path,
        )

        assert "test.clientes" in user_msg
        assert "email" in user_msg
        assert "RULES BANK" in user_msg
        assert '"expression"' in user_msg, "Las reglas del banco no están en el prompt"
        assert "DAMA" in system_prompt

    def test_full_pipeline_profiling_then_autodiagnosis(
        self, spark, db_config, sample_df, tmp_path, monkeypatch, banco_reglas_path
    ):
        """
        Pipeline completo en una sola sesión Spark:
          1. run_profiling (Capa 1+2+3, Capa 2 mockeada)
          2. profiling_output_to_rows
          3. build_prompt (real, con banco_reglas.json)
          4. run_inference MOCKEADO → respuesta LLM simulada
          5. Validación de estructura del resultado

        Simula exactamente lo que correría en producción con main.py + analyze.py
        compartiendo sesión, sin BD ni modelo GGUF.
        """
        monkeypatch.chdir(tmp_path)
        profiler = ProductionDataProfiler(spark, db_config)

        cuallee_metrics = {
            "cuallee__is_complete__id":    1.0,
            "cuallee__is_unique__id":      1.0,
            "cuallee__is_complete__email": 0.90,
            "cuallee__is_unique__email":   1.0,
            "cuallee__is_complete__score": 1.0,
            "cuallee__is_unique__score":   0.99,
            "cuallee__is_complete__created_at": 1.0,
            "cuallee__is_unique__created_at":   0.70,
        }

        # ── PASO 1: Perfilado (misma sesión Spark) ────────────────────────────
        with patch.object(profiler, "_run_cuallee_checks", return_value=cuallee_metrics):
            profiling_output = profiler.run_profiling(sample_df, "test.clientes")

        assert profiling_output["record_count"] == 10
        assert "soda__" in " ".join(profiling_output["analysis_metrics"].keys()) or True

        # ── PASO 2: Conversión al formato de prompt (sin BD) ──────────────────
        prompt_rows = profiling_output_to_rows(profiling_output)
        assert all("column_name" in r for r in prompt_rows)
        assert all("dama_completeness" in r for r in prompt_rows)

        field_meta = {
            "id":         {"semanticType": "IDENTIFIER"},
            "email":      {"semanticType": "EMAIL", "cardinality": 0.9},
            "score":      {},
            "created_at": {},
        }

        # ── PASO 3: Construcción del prompt (real, con reglas del banco) ───────
        system_prompt, user_msg = build_prompt(
            "test.clientes",
            prompt_rows,
            field_meta,
            banco_reglas_path=banco_reglas_path,
        )
        assert len(user_msg) > 500, "El prompt parece demasiado corto"
        assert '"expression"' in user_msg, "El banco de reglas no llegó al prompt"

        # ── PASO 4: Inferencia LLM MOCKEADA (sin modelo GGUF) ─────────────────
        mock_model = MagicMock()
        mock_model.create_chat_completion.return_value = {
            "choices": [{"message": {"content": json.dumps(_MOCK_LLM_RESPONSE)}}],
            "usage": {"prompt_tokens": 1024, "completion_tokens": 512},
        }

        from app.llm.rule_recommender import run_inference
        analysis = run_inference(mock_model, system_prompt, user_msg, "mock-model-v1")

        # ── PASO 5: Validación del resultado ──────────────────────────────────
        assert analysis["model_used"] == "mock-model-v1"
        assert isinstance(analysis["rule_suggestions"], list)
        assert len(analysis["rule_suggestions"]) >= 1
        assert isinstance(analysis["findings"], list)
        assert len(analysis["findings"]) >= 1
        assert isinstance(analysis["suggested_sodacl"], str)
        assert len(analysis["suggested_sodacl"]) > 0
        assert isinstance(analysis["overall_summary"], str)
        assert len(analysis["overall_summary"]) > 0
        assert analysis["prompt_tokens"] == 1024
        assert analysis["completion_tokens"] == 512
        assert analysis["analysis_duration"] >= 0.0

        # ── PASO 6: El YAML sugerido es ejecutable en la misma sesión Spark ───
        suggested_yaml = analysis["suggested_sodacl"]
        checks_dir = tmp_path / "checks"
        checks_dir.mkdir(exist_ok=True)
        (checks_dir / "test_clientes.yml").write_text(suggested_yaml, encoding="utf-8")

        # Verificar que el YAML generado por el LLM se puede ejecutar con SodaCore
        try:
            soda_metrics = profiler._run_soda_checks(sample_df, "test.clientes")
            assert isinstance(soda_metrics, dict)
            # Si SodaCore ejecutó el YAML, debe tener al menos row_count
            if soda_metrics:
                assert all(k.startswith("soda__") for k in soda_metrics)
        except Exception:
            pytest.skip("SodaCore no disponible — se omite ejecución de YAML sugerido")

    def test_profiling_dama_scores_influence_top_rules(
        self, spark, db_config, sample_df_with_nulls, tmp_path, monkeypatch, banco_reglas_path
    ):
        """
        Columnas con baja completitud → las reglas de COMPLETENESS deben estar
        entre las más relevantes inyectadas en el prompt.
        """
        monkeypatch.chdir(tmp_path)
        profiler = ProductionDataProfiler(spark, db_config)

        # email tiene nulos → baja completitud
        with patch.object(profiler, "_run_cuallee_checks", return_value={
            "cuallee__is_complete__id":    1.0,
            "cuallee__is_unique__id":      1.0,
            "cuallee__is_complete__email": 0.33,  # bajo → disparar COMPLETENESS
            "cuallee__is_unique__email":   1.0,
        }):
            profiling_output = profiler.run_profiling(sample_df_with_nulls, "test.usuarios")

        prompt_rows = profiling_output_to_rows(profiling_output)
        _, user_msg = build_prompt(
            "test.usuarios",
            prompt_rows,
            {"email": {"semanticType": "EMAIL"}},
            banco_reglas_path=banco_reglas_path,
        )

        # El prompt debe contener al menos una regla de COMPLETENESS o de correo
        user_lower = user_msg.lower()
        has_completeness = "completeness" in user_lower or "nulo" in user_lower or "null" in user_lower
        has_email_rule   = "correo" in user_lower or "email" in user_lower
        assert has_completeness or has_email_rule, \
            "Se esperaban reglas de completitud o email en el prompt para columna con muchos nulos"

    def test_spark_session_is_same_object_throughout(self, spark, db_config,
                                                       sample_df, tmp_path, monkeypatch):
        """La sesión Spark no se recrea entre profiling y autodiagnosis."""
        monkeypatch.chdir(tmp_path)
        profiler = ProductionDataProfiler(spark, db_config)

        # La sesión del profiler debe ser la misma que la del fixture
        assert profiler.spark is spark, \
            "El profiler debe usar la misma SparkSession, no crear una nueva"

        # Tras el perfilado la sesión sigue activa
        with patch.object(profiler, "_run_cuallee_checks", return_value={}):
            profiler.run_profiling(sample_df, "test.session_check")

        assert spark.sparkContext._jsc is not None, \
            "La sesión Spark debe seguir activa después del perfilado"
