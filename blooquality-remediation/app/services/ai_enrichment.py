"""
AI-powered functions for data enrichment using PySpark and Vertex AI.

These functions are called when rules have applicationType="AI_ENRICHMENT" in the configuration.
They use Vertex AI generative models to create new columns derived from existing field values.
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

MAX_PROMPT_LENGTH = 200000   # Gemini 2.x supports 1M tokens; 4000 was too restrictive
MAX_SAMPLE_VALUE_LENGTH = 500
MAX_SAMPLE_SIZE = 50

# --- System Prompt ---
ENRICHMENT_SYSTEM_PROMPT = (
    "You are a data enrichment specialist. Analyze the provided list of values from the column "
    "and apply the user's specific instruction to generate a new enriched value for each input. "
    "Respond ONLY with valid JSON in this exact format, with no other text, markdown, or code blocks:\n"
    '{"enrichments": [{"original": "val1", "enriched": "enriched_val1"}]}\n'
    "- enrichments: list of objects mapping the original value to the new enriched value.\n"
    "Ensure every unique input value from the sample has a corresponding mapping."
)


def _sanitize_sample_values(values: list) -> list:
    """Truncate long values to prevent prompt injection and keep prompt size manageable."""
    sanitized = []
    for val in values[:MAX_SAMPLE_SIZE]:
        str_val = str(val) if val is not None else ""
        if len(str_val) > MAX_SAMPLE_VALUE_LENGTH:
            str_val = str_val[:MAX_SAMPLE_VALUE_LENGTH] + "..."
        sanitized.append(str_val)
    return sanitized


def _prepare_prompt(
    prompt_template: str,
    field_name: str,
    field_type: str,
    sample_values: list | None = None,
) -> str:
    """
    Replace placeholders in the prompt template.

    Supported placeholders:
    - _FIELD_ -> field name
    - _TYPE_  -> field data type
    - _SAMPLE_ -> JSON array of sampled values
    """
    prompt = prompt_template.replace(FIELD_PLACEHOLDER, field_name)
    prompt = prompt.replace(TYPE_PLACEHOLDER, field_type)

    if sample_values is not None:
        sanitized = _sanitize_sample_values(sample_values)
        prompt = prompt.replace(SAMPLE_PLACEHOLDER, json.dumps(sanitized, ensure_ascii=False))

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


def _parse_enrichment_response(response_text: str) -> Dict[str, List[Dict[str, str]]]:
    """Parse JSON response from AI model for data enrichment."""
    try:
        cleaned = _strip_markdown_code_blocks(response_text)
        data = json.loads(cleaned)
        enrichments = data.get("enrichments", [])

        valid_enrichments = []
        for item in enrichments:
            if isinstance(item, dict) and "original" in item and "enriched" in item:
                valid_enrichments.append({
                    "original": str(item["original"]),
                    "enriched": str(item["enriched"]),
                })
        return {"enrichments": valid_enrichments}
    except (json.JSONDecodeError, ValueError, TypeError) as e:
        logger.warning(f"Failed to parse AI enrichment response: {e}")
        return {"enrichments": []}


def _call_vertex_ai(prompt: str, model_name: str, system_prompt: str = ENRICHMENT_SYSTEM_PROMPT) -> str:
    """
    Call Vertex AI generative model.

    This is a separate function to facilitate mocking in tests.
    Patch 'app.services.ai_enrichment._call_vertex_ai' in tests.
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


class AIEnrichment:
    """
    Collection of AI-powered data enrichment functions.

    These functions are designed to be called from the remediation configuration
    using applicationType="AI_ENRICHMENT".
    """

    @staticmethod
    def execute_ai_enrichment(
        df: DataFrame,
        field_name: str,
        new_column_name: str,
        prompt_template: str,
        model_name: str | None = None,
        field_type: str = "string",
    ) -> Dict[str, Any]:
        """
        Enrich a DataFrame by deriving a new column from an existing field via Vertex AI.

        Samples distinct values from the source field, sends them in batches to a generative
        model following the prompt instruction, and adds the resulting mappings as a new column.

        Example: field_name="nombre", new_column_name="genero",
                 prompt_template="For each name in _SAMPLE_, determine if it is 'masculino' or 'femenino'."

        Args:
            df: Source PySpark DataFrame
            field_name: Source column to analyze (e.g. "nombre")
            new_column_name: Name of the new column to create (e.g. "genero")
            prompt_template: Instruction with _FIELD_, _TYPE_, and _SAMPLE_ placeholders
            model_name: Vertex AI model name (e.g. "gemini-2.0-flash")
            field_type: Data type of the source field

        Returns:
            Dict with keys:
              has_enrichment  – bool, True when at least one mapping was produced
              enriched_df     – DataFrame with new_column_name added/updated
              new_column      – str, name of the new column
              total_enriched  – int, number of distinct values mapped
        """
        from pyspark.sql import functions as F
        from pyspark.sql.types import StringType, StructField, StructType

        model_name = model_name or "gemini-2.0-flash"

        def _empty_result(reason: str) -> Dict[str, Any]:
            empty_df = df if new_column_name in df.columns else df.withColumn(
                new_column_name, F.lit(None).cast(StringType())
            )
            logger.info(f"[AI_ENRICHMENT] Skipping '{field_name}' -> '{new_column_name}': {reason}")
            return {
                "has_enrichment": False,
                "enriched_df": empty_df,
                "new_column": new_column_name,
                "total_enriched": 0,
                "mappings": [],
            }

        try:
            # 1. Collect distinct non-null values to avoid reprocessing duplicates
            distinct_rows = (
                df.select(field_name)
                .filter(F.col(field_name).isNotNull())
                .distinct()
                .collect()
            )
            unique_values = [str(row[field_name]) for row in distinct_rows]
            logger.debug(f"[AI_ENRICHMENT] field='{field_name}' distinct_values={len(unique_values)}")

            if not unique_values:
                return _empty_result("no non-null values found")

            # 2. Process in batches and accumulate the original -> enriched mapping
            mapping_dict: Dict[str, str] = {}
            for i in range(0, len(unique_values), MAX_SAMPLE_SIZE):
                batch = unique_values[i : i + MAX_SAMPLE_SIZE]

                prompt = _prepare_prompt(
                    prompt_template, field_name, field_type, sample_values=batch
                )
                response_text = _call_vertex_ai(prompt, model_name)
                parsed = _parse_enrichment_response(response_text)
                logger.debug(
                    f"[AI_ENRICHMENT] batch {i // MAX_SAMPLE_SIZE + 1}: "
                    f"{len(parsed['enrichments'])} enrichments"
                )

                for item in parsed["enrichments"]:
                    mapping_dict[item["original"]] = item["enriched"]

            logger.debug(f"[AI_ENRICHMENT] {len(mapping_dict)} mappings built for field='{field_name}'")
            if not mapping_dict:
                logger.warning("[AI_ENRICHMENT] AI returned no valid enrichments.")
                return _empty_result("AI returned no valid enrichments")

            # 3. Build a small lookup DataFrame and left-join onto the source
            spark = df.sparkSession
            schema = StructType([
                StructField("_orig_val", StringType(), True),
                StructField("_enr_val", StringType(), True),
            ])
            mapping_df = spark.createDataFrame(
                [(k, v) for k, v in mapping_dict.items()], schema
            )

            enriched_df = df.join(
                mapping_df,
                df[field_name].cast(StringType()) == mapping_df["_orig_val"],
                "left",
            )

            # Preserve existing content in the column when re-enriching, otherwise add it
            if new_column_name in df.columns:
                enriched_df = enriched_df.withColumn(
                    new_column_name,
                    F.coalesce(F.col("_enr_val"), F.col(new_column_name)),
                )
            else:
                enriched_df = enriched_df.withColumn(new_column_name, F.col("_enr_val"))

            enriched_df = enriched_df.drop("_orig_val", "_enr_val")

            return {
                "has_enrichment": True,
                "enriched_df": enriched_df,
                "new_column": new_column_name,
                "total_enriched": len(mapping_dict),
                "mappings": [{"original": k, "enriched": v} for k, v in mapping_dict.items()],
            }

        except Exception as e:
            logger.error(
                f"Error executing AI enrichment on field '{field_name}' -> '{new_column_name}': {e}",
                exc_info=True,
            )
            fallback_df = df if new_column_name in df.columns else df.withColumn(
                new_column_name, F.lit(None).cast(StringType())
            )
            return {
                "has_enrichment": False,
                "enriched_df": fallback_df,
                "new_column": new_column_name,
                "total_enriched": 0,
                "mappings": [],
            }
