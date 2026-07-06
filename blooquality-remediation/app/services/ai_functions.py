"""
AI-powered functions for data quality diagnosis and remediation.

These functions are called when rules have applicationType="AI_FUN" in the configuration.
They use Vertex AI generative models to analyze and correct data quality issues.
"""

import json
import logging
import re
from typing import Any, Dict, List

from pyspark.sql import DataFrame

logger = logging.getLogger(__name__)

# --- Placeholders ---
FIELD_PLACEHOLDER = "_FIELD_"
TYPE_PLACEHOLDER = "_TYPE_"
SAMPLE_PLACEHOLDER = "_SAMPLE_"
INVALID_PLACEHOLDER = "_INVALID_"
TABLE_PLACEHOLDER = "_TABLE_"

MAX_PROMPT_LENGTH = 4000
MAX_SAMPLE_VALUE_LENGTH = 200
MAX_SAMPLE_SIZE = 50

# --- System Prompts ---
SYSTEM_PROMPT = (
    "You are a data quality analyst. Analyze the provided data samples and respond "
    "ONLY with valid JSON in this exact format, no other text:\n"
    '{"invalid_values": ["val1", "val2"], "summary": "brief explanation", "confidence": 0.95}\n'
)

REMEDIATION_SYSTEM_PROMPT = (
    "You are a data quality remediation specialist. For each invalid value provided, "
    "suggest a corrected value. Respond ONLY with valid JSON in this exact format:\n"
    '{"remediations": [{"original": "val1", "corrected": "corrected_val1", "reason": "brief reason"}], '
    '"summary": "brief explanation", "confidence": 0.95}\n'
    "- remediations: list of objects with original value, corrected value, and reason\n"
    "- summary: brief explanation of the remediation approach\n"
    "- confidence: float 0-1 indicating confidence in the corrections"
)


_INJECTION_PATTERNS = re.compile(
    r'(ignore\s+(previous|above|all)|system\s+prompt|you\s+are\s+now|act\s+as|disregard)',
    re.IGNORECASE,
)


def _sanitize_sample_values(values: list) -> list:
    """Truncate and redact values to prevent prompt injection while keeping prompt size manageable."""
    sanitized = []
    for val in values[:MAX_SAMPLE_SIZE]:
        str_val = str(val) if val is not None else ""
        if len(str_val) > MAX_SAMPLE_VALUE_LENGTH:
            str_val = str_val[:MAX_SAMPLE_VALUE_LENGTH] + "..."
        str_val = _INJECTION_PATTERNS.sub("[redacted]", str_val)
        sanitized.append(str_val)
    return sanitized


def _prepare_prompt(
    prompt_template: str,
    field_name: str,
    field_type: str,
    sample_values: list | None = None,
    invalid_values: list | None = None,
) -> str:
    """
    Replace placeholders in the prompt template.

    Supported placeholders:
    - _FIELD_ -> field name
    - _TYPE_ -> field data type
    - _SAMPLE_ -> JSON array of sampled values
    - _INVALID_ -> JSON array of invalid values to remediate
    """
    prompt = prompt_template.replace(FIELD_PLACEHOLDER, field_name)
    prompt = prompt.replace(TYPE_PLACEHOLDER, field_type)

    if sample_values is not None:
        sanitized = _sanitize_sample_values(sample_values)
        prompt = prompt.replace(SAMPLE_PLACEHOLDER, json.dumps(sanitized, ensure_ascii=False))

    if invalid_values is not None:
        sanitized = _sanitize_sample_values(invalid_values)
        prompt = prompt.replace(INVALID_PLACEHOLDER, json.dumps(sanitized, ensure_ascii=False))

    if len(prompt) > MAX_PROMPT_LENGTH:
        raise ValueError(
            f"Prepared prompt exceeds maximum length ({len(prompt)} > {MAX_PROMPT_LENGTH}). "
            "Reduce sample size or simplify the prompt template."
        )

    return prompt


def _strip_markdown_code_blocks(text: str) -> str:
    """Strip markdown code block wrappers (```json ... ```) from response text."""
    text = text.strip()
    pattern = r"^```(?:json)?\s*\n?(.*?)\n?\s*```$"
    match = re.match(pattern, text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text


def _parse_ai_response(response_text: str) -> Dict[str, Any]:
    """Parse JSON response from AI model for diagnosis."""
    try:
        cleaned = _strip_markdown_code_blocks(response_text)
        data = json.loads(cleaned)
        return {
            "invalid_values": data.get("invalid_values", []),
            "summary": data.get("summary", ""),
            "confidence": float(data.get("confidence", 0.0)),
        }
    except (json.JSONDecodeError, ValueError, TypeError) as e:
        logger.warning(f"Failed to parse AI diagnosis response: {e}")
        return {"invalid_values": [], "summary": "Failed to parse response", "confidence": 0.0}


def _parse_remediation_response(response_text: str) -> Dict[str, Any]:
    """Parse JSON response from AI model for remediation."""
    try:
        cleaned = _strip_markdown_code_blocks(response_text)
        data = json.loads(cleaned)

        remediations = data.get("remediations", [])
        # Validate remediation structure
        valid_remediations = []
        for rem in remediations:
            if isinstance(rem, dict) and "original" in rem and "corrected" in rem:
                valid_remediations.append({
                    "original": str(rem["original"]),
                    "corrected": str(rem["corrected"]),
                    "reason": str(rem.get("reason", "")),
                })

        return {
            "remediations": valid_remediations,
            "summary": data.get("summary", ""),
            "confidence": float(data.get("confidence", 0.0)),
        }
    except (json.JSONDecodeError, ValueError, TypeError) as e:
        logger.warning(f"Failed to parse AI remediation response: {e}")
        return {"remediations": [], "summary": "Failed to parse response", "confidence": 0.0}


def _call_vertex_ai(prompt: str, model_name: str, system_prompt: str = SYSTEM_PROMPT) -> str:
    """
    Call Vertex AI generative model.

    This is a separate function to facilitate mocking in tests.
    Patch 'app.services.ai_functions._call_vertex_ai' in tests.
    """
    from vertexai.generative_models import GenerativeModel
    logger.info(f"[AI_CALL] Vertex AI model={model_name} prompt_len={len(prompt)}")
    logger.debug(f"[AI_CALL] prompt: {prompt}")

    model = GenerativeModel(model_name)
    response = model.generate_content([system_prompt, prompt])
    result_text = response.text

    logger.info(f"[AI_RESPONSE] model={model_name} resp_len={len(result_text)}")
    logger.debug(f"[AI_RESPONSE] response: {result_text}")
    return result_text


class AIFunctions:
    """
    Collection of AI-powered data quality functions.

    These functions are designed to be called from the remediation configuration
    using applicationType="AI_FUN".
    """

    @staticmethod
    def execute_ai_rule(
        df: DataFrame,
        field_name: str,
        prompt_template: str,
        model_name: str | None = None,
        field_type: str = "string",
    ) -> Dict[str, Any]:
        """
        Execute an AI-powered diagnosis rule on a DataFrame field.

        Samples data from the field, sends it to a generative model, and returns
        a result compatible with the PYTHON_FUN check format.

        Args:
            df: Source DataFrame
            field_name: Column name to analyze
            prompt_template: Prompt with placeholders (_FIELD_, _TYPE_, _SAMPLE_)
            model_name: Vertex AI model name (e.g. "gemini-2.0-flash")
            field_type: Data type of the field

        Returns:
            Dict with keys: has_duplicates, unique_duplicated_values,
            sample_duplicate_values, ai_summary, ai_confidence
        """
        model_name = model_name or "gemini-2.0-flash"

        try:
            # Sample values from the field
            sample_rows = (
                df.select(field_name)
                .filter(f"{field_name} IS NOT NULL")
                .distinct()
                .limit(MAX_SAMPLE_SIZE)
                .collect()
            )
            sample_values = [row[field_name] for row in sample_rows]

            if not sample_values:
                logger.info(f"No non-null values found for field '{field_name}', skipping AI rule")
                return {
                    "has_duplicates": False,
                    "unique_duplicated_values": 0,
                    "sample_duplicate_values": [],
                    "ai_summary": "No data to analyze",
                    "ai_confidence": 0.0,
                }

            # Prepare and send prompt
            prompt = _prepare_prompt(prompt_template, field_name, field_type, sample_values=sample_values)
            response_text = _call_vertex_ai(prompt, model_name, system_prompt=SYSTEM_PROMPT)
            parsed = _parse_ai_response(response_text)

            invalid_values = parsed["invalid_values"]

            return {
                "has_duplicates": len(invalid_values) > 0,
                "unique_duplicated_values": len(invalid_values),
                "sample_duplicate_values": invalid_values,
                "ai_summary": parsed["summary"],
                "ai_confidence": parsed["confidence"],
            }

        except Exception as e:
            logger.error(f"Error executing AI rule on field '{field_name}': {e}")
            return {
                "has_duplicates": False,
                "unique_duplicated_values": 0,
                "sample_duplicate_values": [],
                "ai_summary": f"AI diagnosis failed: {str(e)}",
                "ai_confidence": 0.0,
            }

    @staticmethod
    def execute_ai_remediation(
        df: DataFrame,
        field_name: str,
        prompt_template: str,
        invalid_values: List[str],
        model_name: str | None = None,
        field_type: str = "string",
    ) -> Dict[str, Any]:
        """
        Execute an AI-powered remediation rule to correct invalid values.

        Args:
            df: Source DataFrame
            field_name: Column name being remediated
            prompt_template: Prompt with placeholders (_FIELD_, _TYPE_, _INVALID_)
            invalid_values: List of invalid values detected by prior diagnosis
            model_name: Vertex AI model name (e.g. "gemini-2.0-flash")
            field_type: Data type of the field

        Returns:
            Dict with keys: has_remediations, total_remediated, remediations,
            ai_summary, ai_confidence
        """
        model_name = model_name or "gemini-2.0-flash"
        
        if not invalid_values:
            logger.info(f"No invalid values provided for field '{field_name}', skipping AI remediation")
            return {
                "has_remediations": False,
                "total_remediated": 0,
                "remediations": [],
                "ai_summary": "No invalid values to remediate",
                "ai_confidence": 0.0,
            }

        try:
            # Prepare and send prompt
            prompt = _prepare_prompt(
                prompt_template, field_name, field_type, invalid_values=invalid_values
            )
            response_text = _call_vertex_ai(
                prompt, model_name, system_prompt=REMEDIATION_SYSTEM_PROMPT
            )
            parsed = _parse_remediation_response(response_text)

            remediations = parsed["remediations"]

            return {
                "has_remediations": len(remediations) > 0,
                "total_remediated": len(remediations),
                "remediations": remediations,
                "ai_summary": parsed["summary"],
                "ai_confidence": parsed["confidence"],
            }

        except Exception as e:
            logger.error(f"Error executing AI remediation on field '{field_name}': {e}")
            return {
                "has_remediations": False,
                "total_remediated": 0,
                "remediations": [],
                "ai_summary": f"AI remediation failed: {str(e)}",
                "ai_confidence": 0.0,
            }
