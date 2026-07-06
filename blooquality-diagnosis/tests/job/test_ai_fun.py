"""
Tests for AI_FUN rule type integration.

Tests the full flow: config → execution plan → AI function call → results,
with Vertex AI mocked to avoid real API calls.
"""
import json
import pytest
from unittest.mock import patch, MagicMock

from tests.testinjection import MockAIAppModule


# Simulated Vertex AI response
MOCK_AI_RESPONSE = json.dumps({
    "invalid_values": ["Sindy"],
    "summary": "El valor 'Sindy' parece ser un error de digitacion comun del nombre 'Cindy'.",
    "confidence": 0.85
})


@pytest.fixture(scope="module")
def spark():
    """Shared SparkSession for all tests in this module."""
    from pyspark.sql import SparkSession
    session = SparkSession.builder.master("local[1]").appName("test_ai_fun").getOrCreate()
    yield session
    session.stop()


# ============================================================================
# Integration tests (require Docker for postgres/etcd)
# ============================================================================

def test_ai_fun_diagnosis(postgres_container):
    """
    Test that AI_FUN rules execute correctly in the full diagnosis flow.
    Mocks the Vertex AI call to return a controlled response.
    """
    mock_model_instance = MagicMock()
    mock_model_instance.generate_content.return_value = MagicMock(text=MOCK_AI_RESPONSE)

    with patch("main.AppModule", MockAIAppModule), \
         patch("app.services.ai_functions._call_vertex_ai", return_value=MOCK_AI_RESPONSE):
        import main
        main.main()


def test_ai_fun_execution_plan(postgres_container, spark):
    """
    Test that AI_FUN rules are correctly separated into their own execution plan.
    """
    from app.diagnosis import create_dataframes, create_execution_plans
    from tests.testinjection import MockAIConfigProvider

    config = MockAIConfigProvider().get_config("test")
    rules_df, sources_df, fields_df, imported_rules_df = create_dataframes(spark, config)

    field_plan, imported_plan, source_plan, python_fun_plan, ai_fun_plan = \
        create_execution_plans(fields_df, rules_df, sources_df, imported_rules_df)

    # AI_FUN plan should have 1 combination: field "name" with rule 2
    ai_rows = ai_fun_plan.collect()
    assert len(ai_rows) == 1, f"Expected 1 AI_FUN plan row, got {len(ai_rows)}"
    assert ai_rows[0]["name"] == "name"
    assert ai_rows[0]["rule_id"] == 2
    assert ai_rows[0]["model"] == "gemini-2.0-flash"
    assert ai_rows[0]["internalType"] == "text"

    # Field plan should only have FIELD rules (rule 1), not AI_FUN (rule 2)
    field_rows = field_plan.collect()
    field_rule_ids = {r["rule_id"] for r in field_rows}
    assert 2 not in field_rule_ids, "AI_FUN rule should not appear in field_plan"
    assert 1 in field_rule_ids, "FIELD rule should appear in field_plan"

    # Python fun plan should be empty (no PYTHON_FUN rules in config)
    assert python_fun_plan.count() == 0


# ============================================================================
# Unit tests (no Docker needed)
# ============================================================================

def test_ai_functions_unit(spark):
    """
    Unit test for AIFunctions.execute_ai_rule with a mocked Spark DataFrame
    and mocked Vertex AI call.
    """
    from app.services.ai_functions import AIFunctions

    data = [
        ("Miguel",), ("Angel",), ("Sindy",), ("Andres",), (None,)
    ]
    df = spark.createDataFrame(data, ["name"])

    prompt_template = (
        "Analiza los valores del campo _FIELD_ de tipo _TYPE_ "
        "y detecta cuales son invalidos. Valores: _SAMPLE_"
    )

    mock_response = json.dumps({
        "invalid_values": ["Sindy"],
        "summary": "Sindy parece error de digitacion de Cindy",
        "confidence": 0.9
    })

    with patch("app.services.ai_functions._call_vertex_ai", return_value=mock_response):
        result = AIFunctions.execute_ai_rule(
            df=df,
            field_name="name",
            prompt_template=prompt_template,
            model_name="gemini-2.0-flash",
            field_type="text"
        )

    assert result["has_duplicates"] is True
    assert result["unique_duplicated_values"] == 1
    assert "Sindy" in result["sample_duplicate_values"]
    assert result["ai_summary"] == "Sindy parece error de digitacion de Cindy"
    assert result["ai_confidence"] == 0.9


def test_ai_functions_no_issues(spark):
    """
    Test AIFunctions when the AI model finds no issues.
    """
    from app.services.ai_functions import AIFunctions

    data = [("Miguel",), ("Angel",), ("Andres",)]
    df = spark.createDataFrame(data, ["name"])

    mock_response = json.dumps({
        "invalid_values": [],
        "summary": "Todos los valores son nombres validos",
        "confidence": 0.95
    })

    with patch("app.services.ai_functions._call_vertex_ai", return_value=mock_response):
        result = AIFunctions.execute_ai_rule(
            df=df,
            field_name="name",
            prompt_template="Analiza _FIELD_ de tipo _TYPE_: _SAMPLE_",
            model_name="gemini-2.0-flash",
            field_type="text"
        )

    assert result["has_duplicates"] is False
    assert result["unique_duplicated_values"] == 0
    assert result["sample_duplicate_values"] == []
    assert result["ai_confidence"] == 0.95


def test_ai_functions_field_not_found(spark):
    """
    Test AIFunctions when the specified field doesn't exist in the DataFrame.
    """
    from app.services.ai_functions import AIFunctions

    data = [("Miguel",)]
    df = spark.createDataFrame(data, ["name"])

    with patch("app.services.ai_functions._call_vertex_ai") as mock_call:
        result = AIFunctions.execute_ai_rule(
            df=df,
            field_name="nonexistent_column",
            prompt_template="Analiza _FIELD_",
            model_name="gemini-2.0-flash"
        )

    mock_call.assert_not_called()
    assert result["has_duplicates"] is False
    assert "not found" in result["ai_summary"]


def test_ai_functions_vertex_ai_error(spark):
    """
    Test AIFunctions graceful handling when Vertex AI call fails.
    """
    from app.services.ai_functions import AIFunctions

    data = [("Miguel",), ("Angel",)]
    df = spark.createDataFrame(data, ["name"])

    with patch(
        "app.services.ai_functions._call_vertex_ai",
        side_effect=Exception("API quota exceeded")
    ):
        result = AIFunctions.execute_ai_rule(
            df=df,
            field_name="name",
            prompt_template="Analiza _FIELD_: _SAMPLE_",
            model_name="gemini-2.0-flash"
        )

    assert result["has_duplicates"] is False
    assert "AI call failed" in result["ai_summary"]
    assert result["ai_confidence"] == 0.0


def test_ai_prompt_placeholder_replacement():
    """
    Test that prompt placeholders are correctly replaced.
    """
    from app.services.ai_functions import _prepare_prompt

    prompt_template = (
        "Campo: _FIELD_, Tipo: _TYPE_, Datos: _SAMPLE_"
    )

    result = _prepare_prompt(
        prompt_template,
        field_name="email",
        field_type="string",
        sample_values=["test@mail.com", "invalid-email", "foo@bar.com"]
    )

    assert "_FIELD_" not in result
    assert "_TYPE_" not in result
    assert "_SAMPLE_" not in result
    assert "email" in result
    assert "string" in result
    assert "test@mail.com" in result
    assert "invalid-email" in result


def test_ai_prompt_max_length():
    """
    Test that overly long prompts are rejected.
    """
    from app.services.ai_functions import _prepare_prompt, MAX_PROMPT_LENGTH

    long_prompt = "x" * (MAX_PROMPT_LENGTH + 1)

    with pytest.raises(ValueError, match="exceeds maximum length"):
        _prepare_prompt(long_prompt, "field", "string", ["val"])


def test_rule_dto_ai_fun_fields():
    """
    Test that the Rule DTO correctly handles AI_FUN fields.
    """
    from app.dto.app_dtos import Rule

    # AI_FUN rule with model
    rule = Rule(
        id=10,
        expression="Analiza _FIELD_ y detecta anomalias en _SAMPLE_",
        type="DIAGNOSIS",
        applicationType="AI_FUN",
        model="gemini-2.0-flash"
    )

    assert rule.applicationType == "AI_FUN"
    assert rule.model == "gemini-2.0-flash"
    assert "_FIELD_" in rule.expression

    # Regular rule without model (backwards compatible)
    regular_rule = Rule(id=11, expression="_FIELD_ IS NOT NULL")
    assert regular_rule.model is None
    assert regular_rule.applicationType == "FIELD"
    assert regular_rule.type == "DIAGNOSIS"


# ============================================================================
# Cross-table reference tests
# ============================================================================

def test_extract_ref_placeholders():
    """
    Test extraction of _REF:table.field_ placeholders from prompt.
    """
    from app.services.ai_functions import _extract_ref_placeholders

    prompt = (
        "Valida _FIELD_ contra _REF:tabla1.campo1_ y _REF:tabla2.campo2_ "
        "usando tipo _TYPE_"
    )

    refs = _extract_ref_placeholders(prompt)

    assert len(refs) == 2
    assert refs[0] == ("_REF:tabla1.campo1_", "tabla1", "campo1")
    assert refs[1] == ("_REF:tabla2.campo2_", "tabla2", "campo2")


def test_extract_ref_placeholders_none():
    """
    Test that prompts without _REF: return empty list.
    """
    from app.services.ai_functions import _extract_ref_placeholders

    prompt = "Analiza _FIELD_ de tipo _TYPE_: _SAMPLE_"
    refs = _extract_ref_placeholders(prompt)
    assert refs == []


def test_cross_table_ai_validation(spark):
    """
    Test AI validation with cross-table references resolved from temp views.
    """
    from app.services.ai_functions import AIFunctions

    # Main table
    main_data = [("BOFAUS3N",), ("CHASUS33",), ("INVALID1",), ("CITIUS33",)]
    main_df = spark.createDataFrame(main_data, ["codigo_swift"])

    # Reference catalog table registered as temp view
    catalog_data = [
        ("BOFAUS3N", "Bank of America"),
        ("CHASUS33", "JP Morgan Chase"),
        ("CITIUS33", "Citibank"),
    ]
    catalog_df = spark.createDataFrame(catalog_data, ["codigo", "banco"])
    catalog_df.createOrReplaceTempView("catalogo_swift")

    prompt_template = (
        "Valida que el codigo SWIFT _FIELD_ sea valido. "
        "Codigos validos: _REF:catalogo_swift.codigo_. "
        "Bancos asociados: _REF:catalogo_swift.banco_"
    )

    mock_response = json.dumps({
        "invalid_values": ["INVALID1"],
        "summary": "INVALID1 no es un codigo SWIFT valido",
        "confidence": 0.95
    })

    with patch("app.services.ai_functions._call_vertex_ai", return_value=mock_response):
        result = AIFunctions.execute_ai_rule(
            df=main_df,
            field_name="codigo_swift",
            prompt_template=prompt_template,
            model_name="gemini-2.0-flash",
            field_type="string",
            spark_session=spark
        )

    assert result["has_duplicates"] is True
    assert result["unique_duplicated_values"] == 1
    assert "INVALID1" in result["sample_duplicate_values"]
    assert result["ai_confidence"] == 0.95


def test_cross_table_ref_not_found(spark):
    """
    Test graceful handling when reference table doesn't exist.
    """
    from app.services.ai_functions import AIFunctions

    main_data = [("TEST1",), ("TEST2",)]
    main_df = spark.createDataFrame(main_data, ["field1"])

    prompt_template = (
        "Valida _FIELD_ contra referencia: _REF:tabla_inexistente.campo_"
    )

    mock_response = json.dumps({
        "invalid_values": [],
        "summary": "Sin contexto de referencia",
        "confidence": 0.5
    })

    with patch("app.services.ai_functions._call_vertex_ai", return_value=mock_response):
        result = AIFunctions.execute_ai_rule(
            df=main_df,
            field_name="field1",
            prompt_template=prompt_template,
            model_name="gemini-2.0-flash",
            spark_session=spark
        )

    # Should complete without crashing
    assert result["has_duplicates"] is False
    assert result["ai_confidence"] == 0.5


def test_cross_table_ref_field_not_found(spark):
    """
    Test graceful handling when reference field doesn't exist in table.
    """
    from app.services.ai_functions import AIFunctions

    main_data = [("VAL1",), ("VAL2",)]
    main_df = spark.createDataFrame(main_data, ["main_field"])

    # Table exists but without the referenced field
    ref_data = [("A",), ("B",)]
    ref_df = spark.createDataFrame(ref_data, ["otro_campo"])
    ref_df.createOrReplaceTempView("ref_table")

    prompt_template = (
        "Valida _FIELD_ usando: _REF:ref_table.campo_inexistente_"
    )

    mock_response = json.dumps({
        "invalid_values": [],
        "summary": "Validacion sin contexto completo",
        "confidence": 0.6
    })

    with patch("app.services.ai_functions._call_vertex_ai", return_value=mock_response):
        result = AIFunctions.execute_ai_rule(
            df=main_df,
            field_name="main_field",
            prompt_template=prompt_template,
            model_name="gemini-2.0-flash",
            spark_session=spark
        )

    assert result["has_duplicates"] is False


def test_multiple_cross_table_references(spark):
    """
    Test AI validation with multiple cross-table references.
    """
    from app.services.ai_functions import AIFunctions

    # Main table
    main_data = [("EMP001",), ("EMP999",)]
    main_df = spark.createDataFrame(main_data, ["emp_id"])

    # Reference table 1
    dept_data = [("DEPT1", "Engineering"), ("DEPT2", "Sales")]
    dept_df = spark.createDataFrame(dept_data, ["id", "name"])
    dept_df.createOrReplaceTempView("departments")

    # Reference table 2
    emp_data = [("EMP001", "John"), ("EMP002", "Jane")]
    emp_df = spark.createDataFrame(emp_data, ["id", "name"])
    emp_df.createOrReplaceTempView("employees")

    prompt_template = (
        "Valida que _FIELD_ exista en la tabla de empleados. "
        "Empleados validos: _REF:employees.id_. "
        "Departamentos conocidos: _REF:departments.id_"
    )

    mock_response = json.dumps({
        "invalid_values": ["EMP999"],
        "summary": "EMP999 no existe en employees",
        "confidence": 0.9
    })

    with patch("app.services.ai_functions._call_vertex_ai", return_value=mock_response):
        result = AIFunctions.execute_ai_rule(
            df=main_df,
            field_name="emp_id",
            prompt_template=prompt_template,
            model_name="gemini-2.0-flash",
            spark_session=spark
        )

    assert result["has_duplicates"] is True
    assert "EMP999" in result["sample_duplicate_values"]


def test_no_spark_session_with_references(spark):
    """
    Test that missing spark_session logs warning but doesn't crash
    when _REF: placeholders are present.
    """
    from app.services.ai_functions import AIFunctions

    main_data = [("VAL1",), ("VAL2",)]
    main_df = spark.createDataFrame(main_data, ["field1"])

    prompt_template = "Valida _FIELD_ contra _REF:ref_table.ref_field_"

    mock_response = json.dumps({
        "invalid_values": [],
        "summary": "Sin referencias resueltas",
        "confidence": 0.5
    })

    with patch("app.services.ai_functions._call_vertex_ai", return_value=mock_response):
        # Call WITHOUT spark_session
        result = AIFunctions.execute_ai_rule(
            df=main_df,
            field_name="field1",
            prompt_template=prompt_template,
            model_name="gemini-2.0-flash"
        )

    # Should complete, references stay unresolved in prompt
    assert result is not None
    assert result["has_duplicates"] is False


def test_prompt_with_resolved_refs_contains_data(spark):
    """
    Test that the prompt actually contains the reference data after resolution.
    """
    from app.services.ai_functions import _prepare_prompt

    # Create reference table
    ref_data = [("codigo_1",), ("codigo_2",), ("codigo_3",)]
    ref_df = spark.createDataFrame(ref_data, ["codigo"])
    ref_df.createOrReplaceTempView("catalogo_codigos")

    prompt_template = (
        "Campo: _FIELD_, Tipo: _TYPE_, "
        "Codigos validos: _REF:catalogo_codigos.codigo_"
    )

    result = _prepare_prompt(
        prompt_template,
        field_name="mi_campo",
        field_type="string",
        sample_values=["val1", "val2"],
        spark_session=spark
    )

    assert "_REF:" not in result
    assert "mi_campo" in result
    assert "codigo_1" in result
    assert "codigo_2" in result
    assert "codigo_3" in result
