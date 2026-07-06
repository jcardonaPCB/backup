"""
Tests para la creación y ejecución de SodaCore checks (Capa 3 del perfilador).

Cubre:
  - Fallback automático (row_count > 0) cuando no hay YAML
  - Carga y ejecución de YAML explícito con checks de DAMA
  - Formato de claves de resultado (soda__*)
  - Ejecución de YAML generado por LLM (suggested_sodacl → checks/tabla.yml)
  - Manejo de errores: SodaCore no disponible → dict vacío, no excepción
"""

import pytest

# Saltar todo el módulo si soda-core no está instalado
soda = pytest.importorskip("soda.scan", reason="soda-core no instalado")

from app.config.database_config import DatabaseConfig
from app.profiling import ProductionDataProfiler


# ─────────────────────────────────────────────────────────────────────────────
# Fixture: profiler sin JDBC (los tests no necesitan DB)
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def profiler(spark, db_config) -> ProductionDataProfiler:
    return ProductionDataProfiler(spark, db_config)


# ─────────────────────────────────────────────────────────────────────────────
# Fallback automático (sin YAML)
# ─────────────────────────────────────────────────────────────────────────────

class TestSodaFallback:
    def test_fallback_returns_at_least_one_metric(self, profiler, sample_df, tmp_path, monkeypatch):
        """Sin YAML explícito → fallback row_count > 0 → al menos una métrica soda__."""
        monkeypatch.chdir(tmp_path)   # checks/ no existe → activa fallback
        metrics = profiler._run_soda_checks(sample_df, "test.clientes")
        assert isinstance(metrics, dict)
        soda_keys = [k for k in metrics if k.startswith("soda__")]
        assert len(soda_keys) >= 1, \
            f"Se esperaba al menos una clave soda__*, se obtuvo: {list(metrics.keys())}"

    def test_fallback_passes_for_nonempty_table(self, profiler, sample_df, tmp_path, monkeypatch):
        """Tabla con filas → row_count > 0 debe pasar (1.0)."""
        monkeypatch.chdir(tmp_path)
        metrics = profiler._run_soda_checks(sample_df, "test.ventas")
        passing = [v for v in metrics.values() if v == 1.0]
        assert len(passing) >= 1, \
            f"Se esperaba al menos un check en PASS, obtenido: {metrics}"

    def test_all_metric_keys_start_with_soda_prefix(self, profiler, sample_df, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        metrics = profiler._run_soda_checks(sample_df, "test.ordenes")
        for key in metrics:
            assert key.startswith("soda__"), \
                f"Clave sin prefijo soda__: '{key}'"

    def test_metric_values_are_float_zero_or_one(self, profiler, sample_df, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        metrics = profiler._run_soda_checks(sample_df, "test.productos")
        for key, val in metrics.items():
            assert val in (0.0, 1.0), \
                f"Valor inesperado para '{key}': {val} (esperado 0.0 o 1.0)"


# ─────────────────────────────────────────────────────────────────────────────
# YAML explícito con checks de DAMA
# ─────────────────────────────────────────────────────────────────────────────

class TestSodaWithYaml:
    def _write_yaml(self, checks_dir, safe_name: str, yaml_content: str):
        checks_dir.mkdir(parents=True, exist_ok=True)
        (checks_dir / f"{safe_name}.yml").write_text(yaml_content, encoding="utf-8")

    def test_row_count_check_passes(self, profiler, sample_df, tmp_path, monkeypatch):
        """YAML con row_count > 0 debe pasar con tabla no vacía."""
        monkeypatch.chdir(tmp_path)
        safe = "test_clientes"
        self._write_yaml(tmp_path / "checks", safe,
                         f"checks for {safe}:\n  - row_count > 0\n")
        metrics = profiler._run_soda_checks(sample_df, "test.clientes")
        soda_keys = [k for k in metrics if k.startswith("soda__")]
        assert len(soda_keys) >= 1

    def test_missing_count_check_with_nulls(self, profiler, sample_df_with_nulls,
                                            tmp_path, monkeypatch):
        """missing_count(email) = 0 debe fallar cuando hay nulos en email."""
        monkeypatch.chdir(tmp_path)
        safe = "test_usuarios"
        self._write_yaml(tmp_path / "checks", safe,
                         f"checks for {safe}:\n  - missing_count(email) = 0\n")
        metrics = profiler._run_soda_checks(sample_df_with_nulls, "test.usuarios")
        # El check de missing_count debe existir
        soda_keys = [k for k in metrics if k.startswith("soda__")]
        assert len(soda_keys) >= 1
        # Al menos uno debe fallar (0.0) porque hay nulos
        assert any(v == 0.0 for v in metrics.values()), \
            f"Se esperaba al menos un FAIL por nulos en email, obtenido: {metrics}"

    def test_multiple_checks_in_yaml(self, profiler, sample_df, tmp_path, monkeypatch):
        """Varios checks en el mismo YAML → varios registros en metrics."""
        monkeypatch.chdir(tmp_path)
        safe = "test_multi"
        yaml_content = (
            f"checks for {safe}:\n"
            f"  - row_count > 0\n"
            f"  - missing_count(id) = 0\n"
        )
        self._write_yaml(tmp_path / "checks", safe, yaml_content)
        metrics = profiler._run_soda_checks(sample_df, "test.multi")
        soda_keys = [k for k in metrics if k.startswith("soda__")]
        assert len(soda_keys) >= 2, \
            f"Se esperaban ≥2 métricas soda__, obtenido: {soda_keys}"

    def test_invalid_column_check_handled_gracefully(self, profiler, sample_df,
                                                      tmp_path, monkeypatch):
        """Check sobre columna inexistente → no debe lanzar excepción, devuelve dict."""
        monkeypatch.chdir(tmp_path)
        safe = "test_invalido"
        self._write_yaml(tmp_path / "checks", safe,
                         f"checks for {safe}:\n  - missing_count(columna_inexistente) = 0\n")
        result = profiler._run_soda_checks(sample_df, "test.invalido")
        assert isinstance(result, dict)   # no exception


# ─────────────────────────────────────────────────────────────────────────────
# Ejecución de YAML generado por LLM (simula suggested_sodacl → checks/)
# ─────────────────────────────────────────────────────────────────────────────

class TestSodaFromLLMOutput:
    """
    El LLM genera suggested_sodacl como YAML string.
    Estos tests simulan guardar ese YAML en checks/ y ejecutarlo en el siguiente
    ciclo de perfilado — cerrando el loop banco_reglas → LLM → SodaCore.
    """

    _LLM_SUGGESTED_YAML = """\
checks for test_pipeline:
  - row_count > 0
  - missing_count(id) = 0
  - missing_count(email) = 0
"""

    def test_llm_yaml_is_valid_sodacl(self, profiler, sample_df, tmp_path, monkeypatch):
        """El YAML sugerido por el LLM se ejecuta sin errores."""
        monkeypatch.chdir(tmp_path)
        safe = "test_pipeline"
        checks_dir = tmp_path / "checks"
        checks_dir.mkdir()
        (checks_dir / f"{safe}.yml").write_text(self._LLM_SUGGESTED_YAML, encoding="utf-8")

        metrics = profiler._run_soda_checks(sample_df, "test.pipeline")
        assert isinstance(metrics, dict)
        soda_keys = [k for k in metrics if k.startswith("soda__")]
        assert len(soda_keys) >= 1

    def test_llm_yaml_row_count_passes(self, profiler, sample_df, tmp_path, monkeypatch):
        """Con datos reales el check row_count > 0 del LLM debe pasar."""
        monkeypatch.chdir(tmp_path)
        safe = "test_pipeline"
        checks_dir = tmp_path / "checks"
        checks_dir.mkdir()
        (checks_dir / f"{safe}.yml").write_text(self._LLM_SUGGESTED_YAML, encoding="utf-8")

        metrics = profiler._run_soda_checks(sample_df, "test.pipeline")
        passing = [v for v in metrics.values() if v == 1.0]
        assert len(passing) >= 1

    def test_suggested_yaml_with_email_format_check(self, profiler, spark,
                                                      db_config, tmp_path, monkeypatch):
        """
        YAML con invalid_count y formato email — simula lo que el LLM generaría
        para una columna con baja dama_validity de tipo EMAIL.
        """
        monkeypatch.chdir(tmp_path)
        safe = "test_email_format"
        yaml_content = (
            f"checks for {safe}:\n"
            f"  - row_count > 0\n"
            f"  - invalid_count(email) = 0:\n"
            f"      valid format: email\n"
        )
        checks_dir = tmp_path / "checks"
        checks_dir.mkdir()
        (checks_dir / f"{safe}.yml").write_text(yaml_content, encoding="utf-8")

        # DataFrame con emails válidos e inválidos
        from pyspark.sql.types import LongType, StringType, StructField, StructType
        schema = StructType([
            StructField("id",    LongType(),   True),
            StructField("email", StringType(), True),
        ])
        data = [
            (1, "valid@example.com"),
            (2, "also.valid+tag@domain.org"),
            (3, "not-an-email"),          # inválido
            (4, None),                   # nulo — no cuenta como inválido para SodaCore
        ]
        df = spark.createDataFrame(data, schema)
        profiler_instance = ProductionDataProfiler(spark, db_config)

        metrics = profiler_instance._run_soda_checks(df, "test.email_format")
        assert isinstance(metrics, dict)
        # El check de formato debe detectar el email inválido → FAIL (0.0)
        format_fails = [v for v in metrics.values() if v == 0.0]
        assert len(format_fails) >= 1, \
            f"Se esperaba FAIL por email inválido, obtenido: {metrics}"
