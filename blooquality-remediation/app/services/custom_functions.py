"""
Custom Python functions for remediation validation.

These functions are called when rules have applicationType="PYTHON_FUN" in the configuration.
They operate on entire DataFrames and cannot be used as Spark SQL UDFs.
"""

import logging
from typing import Dict, Any
from pyspark.sql import DataFrame
from pyspark.sql.functions import col, count
from pyspark.sql.window import Window

logger = logging.getLogger(__name__)

def count_duplicated_values(df: DataFrame, field_name: str) -> int:
    """
    Count how many unique values have duplicates in the specified field.

    Args:
        df: DataFrame to check
        field_name: Name of the field to check for duplicates
    Returns:
        int: Number of unique values that appear more than once
    """
    if field_name not in df.columns:
        logger.warning(f"Field '{field_name}' not found in DataFrame")
        return 0

    duplicate_count = (
        df.groupBy(col(field_name))
        .count()
        .filter(col("count") > 1)
        .count()
    )
    return duplicate_count


class CustomFunctions:
    """
    Collection of custom Python validation functions.

    These functions are designed to be called from the remediation configuration
    using applicationType="PYTHON_FUN".
    """

    @staticmethod
    def check_field_duplicates(
        df: DataFrame,
        field_name: str
    ) -> Dict[str, Any]:
        """
        Check for duplicate values in a single field.

        Args:
            df: DataFrame to check
            field_name: Name of the field to check for duplicates

        Returns:
            Dictionary with duplicate detection results for the field:
            {
                "has_duplicates": bool,
                "unique_duplicated_values": int,
                "sample_duplicate_values": list
            }
        """
        result = {
            "has_duplicates": False,
            "unique_duplicated_values": 0,
            "sample_duplicate_values": []
        }

        if field_name not in df.columns:
            logger.warning(f"Field '{field_name}' not found in DataFrame")
            return result

        # Count how many unique values are duplicated
        dup_count = count_duplicated_values(df, field_name)

        if dup_count > 0:
            result["has_duplicates"] = True
            result["unique_duplicated_values"] = dup_count

            # Get sample duplicate values using window function
            duplicate_rows = (
                df.withColumn("_dup_count", count("*").over(Window.partitionBy(field_name)))
                .filter(col("_dup_count") > 1)
                .select(field_name)
                .distinct()
                .limit(10)
                .collect()
            )

            sample_values = [row[field_name] for row in duplicate_rows]
            result["sample_duplicate_values"] = sample_values

            logger.warning(
                f"Duplicate values detected in '{field_name}': "
                f"{dup_count} unique values have duplicates"
            )

        return result
