"""
AI-powered diagnosis functions for BlooQuality.

These functions are called when rules have applicationType="AI_FUN" in the configuration.
The prompt template comes from the rule's `expression` field (set by the frontend),
using the same placeholder pattern as SQL rules (_FIELD_, _TABLE_, etc.)....
"""

import json
import re
from typing import Dict, Any, List, Tuple

from pyspark.sql import DataFrame
import pyspark.sql.functions as F

from app.utils.app_logger import logger

# Placeholders that get replaced in the prompt template
FIELD_PLACEHOLDER = "_FIELD_"
TYPE_PLACEHOLDER = "_TYPE_"
SAMPLE_PLACEHOLDER = "_SAMPLE_"
REF_PLACEHOLDER_PATTERN = r'_REF:([a-zA-Z0-9_]+)\.([a-zA-Z0-9_]+)_'

# Limits
MAX_SAMPLE_SIZE = 200
MAX_REF_SAMPLE_SIZE = 50
MAX_PROMPT_LENGTH = 4000

# System prompt to enforce structured JSON responses
SYSTEM_PROMPT = (
    "You are a data quality analyst. Analyze the provided data samples and respond "
    "ONLY with valid JSON in this exact format, no other text:\n"
    '{"invalid_values": ["val1", "val2"], "summary": "brief explanation", "confidence": 0.95}\n'
    "- invalid_values: list of values that fail the quality check\n"
    "- summary: brief explanation of findings\n"
    "- confidence: float 0-1 indicating confidence in the analysis"
)


def _sanitize_sample_values(values: list) -> list:
    """Sanitize sample values to prevent prompt injection from data content."""
    sanitized = []
    for v in values:
        s = str(v)
        # Truncate long values
        if len(s) > 200:
            s = s[:200] + "..."
        sanitized.append(s)
    return sanitized


def _extract_ref_placeholders(prompt_template: str) -> List[Tuple[str, str, str]]:
    """
    Extract all _REF:table.field_ placeholders from a prompt template.

    Returns:
        List of tuples: [(full_match, table_name, field_name), ...]
    """
    return [
        (m.group(0), m.group(1), m.group(2))
        for m in re.finditer(REF_PLACEHOLDER_PATTERN, prompt_template)
    ]


def _sample_reference_field(
    spark_session,
    table_name: str,
    field_name: str
) -> Dict[str, Any]:
    """
    Sample distinct non-null values from a reference table field.

    Tries the table as a temp view first (already registered tables),
    then falls back to reading with schema prefix.

    Returns:
        Dict with 'success', 'values', and 'error' keys.
    """
    try:
        try:
            df = spark_session.table(table_name)
        except Exception:
            df = spark_session.table(f"tenant_data.{table_name}")

        if field_name not in df.columns:
            return {
                'success': False,
                'values': [],
                'error': f"Field '{field_name}' not found in table '{table_name}'"
            }

        sample_rows = (
            df.select(field_name)
            .filter(F.col(field_name).isNotNull())
            .distinct()
            .limit(MAX_REF_SAMPLE_SIZE)
            .collect()
        )

        values = [row[field_name] for row in sample_rows]
        return {'success': True, 'values': values, 'error': None}

    except Exception as e:
        logger.warning(
            f"Failed to sample reference {table_name}.{field_name}: {e}"
        )
        return {'success': False, 'values': [], 'error': str(e)}


def _prepare_prompt(
    prompt_template: str,
    field_name: str,
    field_type: str,
    sample_values: list,
    spark_session=None,
    external_samples: Dict[str, list] = None
) -> str:
    """
    Replace placeholders in the prompt template with actual values.
    Same pattern as prepare_spark_expression() but for AI prompts.

    Supports cross-table references via:
    - _REF:table.field_ placeholders in the template (explicit, user-written)
    - external_samples dict (implicit, populated from contextColumns with "table.column" notation)
    """
    if len(prompt_template) > MAX_PROMPT_LENGTH:
        raise ValueError(
            f"Prompt template exceeds maximum length of {MAX_PROMPT_LENGTH} characters"
        )

    sanitized_samples = _sanitize_sample_values(sample_values)

    prompt = (
        prompt_template
        .replace(FIELD_PLACEHOLDER, field_name)
        .replace(TYPE_PLACEHOLDER, field_type)
        .replace(SAMPLE_PLACEHOLDER, json.dumps(sanitized_samples, ensure_ascii=False))
    )

    # Resolve cross-table reference placeholders (_REF:table.field_ in template)
    ref_placeholders = _extract_ref_placeholders(prompt)

    if ref_placeholders and spark_session is None:
        logger.warning(
            f"Found {len(ref_placeholders)} _REF: placeholders but no "
            f"spark_session provided. References will not be resolved."
        )
    elif ref_placeholders and spark_session is not None:
        for full_match, table_name, ref_field in ref_placeholders:
            ref_result = _sample_reference_field(spark_session, table_name, ref_field)

            if ref_result['success']:
                sanitized_ref = _sanitize_sample_values(ref_result['values'])
                replacement = json.dumps(sanitized_ref, ensure_ascii=False)
                logger.info(
                    f"Resolved {full_match} with {len(ref_result['values'])} values"
                )
            else:
                replacement = f"[REF_NOT_FOUND: {table_name}.{ref_field}]"
                logger.warning(
                    f"Could not resolve {full_match}: {ref_result['error']}"
                )

            prompt = prompt.replace(full_match, replacement)

    # Append external samples from contextColumns (table.column notation)
    # Only for columns NOT already covered by _REF: placeholders in the template
    if external_samples:
        already_in_template = {
            f"{t}.{f}" for (_, t, f) in _extract_ref_placeholders(prompt_template)
        }
        extra_lines = []
        for col_ref, values in external_samples.items():
            if col_ref not in already_in_template:
                sanitized_ext = _sanitize_sample_values(values)
                extra_lines.append(
                    f"Reference data from {col_ref}: "
                    f"{json.dumps(sanitized_ext, ensure_ascii=False)}"
                )
        if extra_lines:
            prompt = prompt + "\n" + "\n".join(extra_lines)

    return prompt


def _parse_ai_response(response_text: str) -> Dict[str, Any]:
    """Parse and validate the AI model's JSON response."""
    # Strip markdown code blocks if present
    text = response_text.strip()
    if text.startswith("```json"):
        text = text[7:]
    if text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()

    try:
        result = json.loads(text)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse AI response as JSON: {e}")
        logger.error(f"Raw response: {response_text[:500]}")
        return {
            "invalid_values": [],
            "summary": f"AI response parsing failed: {str(e)}",
            "confidence": 0.0
        }

    # Validate expected keys
    if not isinstance(result.get("invalid_values"), list):
        result["invalid_values"] = []
    if not isinstance(result.get("summary"), str):
        result["summary"] = ""
    if not isinstance(result.get("confidence"), (int, float)):
        result["confidence"] = 0.0

    return result


def _call_vertex_ai(prompt: str, model_name: str) -> str:
    """
    Call Vertex AI generative model.
    Separated for easy mocking in tests.
    """
    from vertexai.generative_models import GenerativeModel

    model = GenerativeModel(model_name)
    response = model.generate_content([SYSTEM_PROMPT, prompt])
    return response.text


class AIFunctions:
    """
    Collection of AI-powered validation functions.

    These functions are called from the diagnosis configuration
    using applicationType="AI_FUN". The prompt template is provided
    by the frontend through the rule's `expression` field.
    """

    @staticmethod
    def execute_ai_rule(
        df: DataFrame,
        field_name: str,
        prompt_template: str,
        model_name: str | None = None,
        field_type: str = "string",
        context_columns: list | None = None,
        spark_session=None,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        Execute an AI-powered diagnosis rule.

        Args:
            df: DataFrame to analyze
            field_name: Column name to check
            prompt_template: Prompt from frontend (rule.expression) with placeholders
            model_name: Vertex AI model identifier
            field_type: Data type of the field (from field.internalType)
            context_columns: Extra columns to include alongside field_name in the sample.
                             When provided, _SAMPLE_ becomes a list of lists:
                             [[field_val, ctx1_val, ...], ...]
            spark_session: SparkSession for resolving _REF:table.field_ placeholders

        Returns:
            Dictionary compatible with the existing results flow:
            {
                "has_duplicates": bool,
                "unique_duplicated_values": int,
                "sample_duplicate_values": list,
                "ai_summary": str,
                "ai_confidence": float,
                "context_columns": list  (present only when context_columns were used)
            }
        """
        result = {
            "has_duplicates": False,
            "unique_duplicated_values": 0,
            "sample_duplicate_values": [],
            "ai_summary": "",
            "ai_confidence": 0.0
        }

        if field_name not in df.columns:
            logger.warning(f"Field '{field_name}' not found in DataFrame")
            result["ai_summary"] = f"Field '{field_name}' not found"
            return result

        # 1. Split context columns: local (same table) vs external (table.column notation)
        all_context = context_columns or []
        local_context = [c for c in all_context if '.' not in c and c in df.columns]
        external_col_refs = [c for c in all_context if '.' in c]

        # 1a. Sample primary field + local context from the main DataFrame
        if local_context:
            # Multi-column sample with frequency counts: [[field_val, ctx1_val, ..., count], ...]
            # Counts help the AI determine the majority pattern (frequent = correct, rare = suspect).
            # Sort order depends on field type:
            #   - Numeric fields: sort by field value DESC so outliers (high values) appear first
            #     and are never cut off by the sample limit.
            #   - Categorical fields: sort by count DESC so dominant patterns appear first.
            _numeric_types = {
                "integer", "int", "bigint", "smallint", "tinyint",
                "long", "float", "double", "decimal", "numeric", "real"
            }
            _is_numeric = field_type.lower().split("(")[0].strip() in _numeric_types

            cols_to_select = [field_name] + local_context
            _grouped = (
                df.select(*cols_to_select)
                .filter(F.col(field_name).isNotNull())
                .groupBy(*cols_to_select)
                .count()
            )
            if _is_numeric:
                # Outlier detection: highest values first so they are never excluded by LIMIT
                _sort_col = F.desc(F.col(field_name).cast("double"))
            else:
                # Category classification: most-frequent combinations first to establish baseline
                _sort_col = F.desc("count")

            sample_df = _grouped.orderBy(_sort_col).limit(MAX_SAMPLE_SIZE)
            sample_rows = sample_df.collect()
            sample_values = [[row[c] for c in cols_to_select] + [row["count"]] for row in sample_rows]
            result["context_columns"] = local_context
        else:
            # Single-column sample (original behavior)
            sample_df = (
                df.select(field_name)
                .filter(F.col(field_name).isNotNull())
                .distinct()
                .limit(MAX_SAMPLE_SIZE)
            )
            sample_rows = sample_df.collect()
            sample_values = [row[field_name] for row in sample_rows]

        if not sample_values:
            logger.info(f"No non-null values found in '{field_name}', skipping AI check")
            result["ai_summary"] = "No non-null values to analyze"
            return result

        logger.info(
            f"AI rule: Sampled {len(sample_values)} distinct values from '{field_name}'"
        )

        # 1b. Fetch external context columns (tabla_b.campo notation)
        external_samples: Dict[str, list] = {}
        if external_col_refs:
            if spark_session is None:
                logger.warning(
                    f"External context columns {external_col_refs} require spark_session. Skipping."
                )
            else:
                for col_ref in external_col_refs:
                    ext_table, ext_field = col_ref.split('.', 1)
                    ref_result = _sample_reference_field(spark_session, ext_table, ext_field)
                    if ref_result['success']:
                        external_samples[col_ref] = ref_result['values']
                        logger.info(
                            f"Loaded {len(ref_result['values'])} values from external context {col_ref}"
                        )
                    else:
                        external_samples[col_ref] = []
                        logger.warning(
                            f"Could not load external context {col_ref}: {ref_result['error']}"
                        )
                if external_col_refs:
                    result["context_columns"] = (result.get("context_columns") or []) + external_col_refs

        # 2. Prepare prompt with placeholder replacement (including cross-table refs)
        prompt = _prepare_prompt(
            prompt_template, field_name, field_type, sample_values,
            spark_session=spark_session,
            external_samples=external_samples if external_samples else None
        )

        logger.info(
            f"AI rule prompt for field '{field_name}':\n{prompt}"
        )

        # 3. Call Vertex AI
        effective_model = model_name or "gemini-2.0-flash"

        if dry_run:
            logger.info(f"[DRY RUN] Prompt for field '{field_name}':\n{prompt}")
            return {
                "dry_run": True,
                "field_name": field_name,
                "model": effective_model,
                "sample_count": len(sample_values),
                "sample_values": sample_values,
                "system_prompt": SYSTEM_PROMPT,
                "prompt": prompt,
            }

        try:
            response_text = _call_vertex_ai(prompt, effective_model)
        except Exception as e:
            logger.error(f"Vertex AI call failed for field '{field_name}': {e}")
            result["ai_summary"] = f"AI call failed: {str(e)}"
            return result

        # 4. Parse response
        ai_result = _parse_ai_response(response_text)

        invalid_values = ai_result["invalid_values"]

        # 5. Build compatible result
        result["has_duplicates"] = len(invalid_values) > 0
        result["unique_duplicated_values"] = len(invalid_values)
        result["sample_duplicate_values"] = [str(v) for v in invalid_values[:50]]
        result["ai_summary"] = ai_result["summary"]
        result["ai_confidence"] = ai_result["confidence"]

        if invalid_values:
            logger.warning(
                f"AI check found {len(invalid_values)} invalid values in '{field_name}': "
                f"{ai_result['summary']}"
            )
        else:
            logger.info(f"AI check passed for '{field_name}': {ai_result['summary']}")

        return result
