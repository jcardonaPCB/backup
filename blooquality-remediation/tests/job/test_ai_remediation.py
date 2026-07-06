"""
Tests for AI-powered remediation functions.

Run with:
    PYSPARK_PYTHON=".venv/Scripts/python.exe" pytest tests/job/test_ai_remediation.py -v --noconftest
"""

import json
import pytest
from unittest.mock import patch, MagicMock

from app.services.ai_functions import (
    AIFunctions,
    _prepare_prompt,
    _parse_remediation_response,
)


# execute_ai_remediation does not use the df parameter — a MagicMock is enough.
@pytest.fixture
def mock_df():
    return MagicMock()


# --- Test 1: Unit test of execute_ai_remediation ---

def test_ai_remediation_unit(mock_df):
    """Test the full AI remediation flow with a mock Vertex AI response."""
    mock_response = json.dumps({
        "remediations": [
            {"original": "Sindy", "corrected": "Cindy", "reason": "Typo comun"}
        ],
        "summary": "Corregido 1 valor",
        "confidence": 0.9,
    })

    with patch("app.services.ai_functions._call_vertex_ai", return_value=mock_response):
        result = AIFunctions.execute_ai_remediation(
            df=mock_df,
            field_name="name",
            prompt_template="Corrige los valores invalidos del campo _FIELD_ de tipo _TYPE_. Valores: _INVALID_",
            invalid_values=["Sindy"],
            model_name="gemini-2.0-flash",
            field_type="text",
        )

    assert result["has_remediations"] is True
    assert result["total_remediated"] == 1
    assert len(result["remediations"]) == 1
    assert result["remediations"][0]["original"] == "Sindy"
    assert result["remediations"][0]["corrected"] == "Cindy"
    assert result["remediations"][0]["reason"] == "Typo comun"
    assert result["ai_summary"] == "Corregido 1 valor"
    assert result["ai_confidence"] == 0.9


# --- Test 2: No invalid values → no API call ---

def test_ai_remediation_no_invalid_values(mock_df):
    """When no invalid values are provided, Vertex AI should NOT be called."""
    with patch("app.services.ai_functions._call_vertex_ai") as mock_call:
        result = AIFunctions.execute_ai_remediation(
            df=mock_df,
            field_name="name",
            prompt_template="Corrige _INVALID_",
            invalid_values=[],
            model_name="gemini-2.0-flash",
        )

    mock_call.assert_not_called()
    assert result["has_remediations"] is False
    assert result["total_remediated"] == 0
    assert result["remediations"] == []


# --- Test 3: Vertex AI error → graceful handling ---

def test_ai_remediation_vertex_ai_error(mock_df):
    """When Vertex AI raises an error, handle it gracefully."""
    with patch(
        "app.services.ai_functions._call_vertex_ai",
        side_effect=Exception("API error"),
    ):
        result = AIFunctions.execute_ai_remediation(
            df=mock_df,
            field_name="name",
            prompt_template="Corrige _INVALID_",
            invalid_values=["Sindy"],
            model_name="gemini-2.0-flash",
        )

    assert result["has_remediations"] is False
    assert "failed" in result["ai_summary"].lower()
    assert result["ai_confidence"] == 0.0


# --- Test 4: _INVALID_ placeholder replacement ---

def test_ai_remediation_prompt_includes_invalid_placeholder():
    """Test that _INVALID_ placeholder is replaced correctly in _prepare_prompt."""
    prompt = _prepare_prompt(
        prompt_template="Corrige los valores invalidos del campo _FIELD_ de tipo _TYPE_. Valores: _INVALID_",
        field_name="email",
        field_type="text",
        invalid_values=["bad@", "also-bad"],
    )

    assert "_INVALID_" not in prompt
    assert "_FIELD_" not in prompt
    assert "_TYPE_" not in prompt
    assert "email" in prompt
    assert "text" in prompt
    assert "bad@" in prompt
    assert "also-bad" in prompt


# --- Test 5: _parse_remediation_response ---

def test_parse_remediation_response():
    """Test parsing of various response formats."""

    # Valid JSON
    valid_json = json.dumps({
        "remediations": [
            {"original": "Sindy", "corrected": "Cindy", "reason": "Typo"},
            {"original": "Jhon", "corrected": "John", "reason": "Typo"},
        ],
        "summary": "Corregidos 2 valores",
        "confidence": 0.85,
    })
    result = _parse_remediation_response(valid_json)
    assert len(result["remediations"]) == 2
    assert result["remediations"][0]["original"] == "Sindy"
    assert result["remediations"][1]["corrected"] == "John"
    assert result["confidence"] == 0.85

    # JSON wrapped in markdown code blocks
    markdown_json = '```json\n' + valid_json + '\n```'
    result_md = _parse_remediation_response(markdown_json)
    assert len(result_md["remediations"]) == 2
    assert result_md["summary"] == "Corregidos 2 valores"

    # Invalid JSON → empty result, no crash
    result_invalid = _parse_remediation_response("this is not json at all")
    assert result_invalid["remediations"] == []
    assert result_invalid["confidence"] == 0.0

    # Remediation with missing 'corrected' field → filtered out
    partial_json = json.dumps({
        "remediations": [
            {"original": "Sindy"},
            {"original": "Jhon", "corrected": "John", "reason": "Typo"},
        ],
        "summary": "Partial",
        "confidence": 0.5,
    })
    result_partial = _parse_remediation_response(partial_json)
    assert len(result_partial["remediations"]) == 1
    assert result_partial["remediations"][0]["original"] == "Jhon"


# --- Test 6: _prepare_prompt with all placeholders ---

def test_prepare_prompt_with_invalid_values():
    """Test _prepare_prompt correctly handles _INVALID_ alongside other placeholders."""
    prompt = _prepare_prompt(
        prompt_template="Campo: _FIELD_, Tipo: _TYPE_, Muestra: _SAMPLE_, Invalidos: _INVALID_",
        field_name="address",
        field_type="varchar",
        sample_values=["Calle 1", "Carrera 2"],
        invalid_values=["bad_addr_1", "bad_addr_2"],
    )

    assert "address" in prompt
    assert "varchar" in prompt
    assert "Calle 1" in prompt
    assert "bad_addr_1" in prompt
    assert "_FIELD_" not in prompt
    assert "_TYPE_" not in prompt
    assert "_SAMPLE_" not in prompt
    assert "_INVALID_" not in prompt
