import pytest

from app.diagnosis import (
    FIELD_PLACEHOLDER,
    TABLE_PLACEHOLDER,
    prepare_spark_expression,
)


def test_replaces_field_placeholder_with_backticked_column():
    result = prepare_spark_expression(
        f"{FIELD_PLACEHOLDER} IS NULL",
        column_name="email",
    )

    assert result == "`email` IS NULL"


def test_replaces_table_placeholder_with_valid_table_name():
    result = prepare_spark_expression(
        f"EXISTS (SELECT 1 FROM {TABLE_PLACEHOLDER})",
        table_name="tenant_data.users",
    )

    assert result == "EXISTS (SELECT 1 FROM tenant_data.users)"


def test_replaces_field_and_table_placeholders_together():
    result = prepare_spark_expression(
        f"{FIELD_PLACEHOLDER} IN (SELECT {FIELD_PLACEHOLDER} FROM {TABLE_PLACEHOLDER})",
        column_name="user_id",
        table_name="tenant_data.users",
    )

    assert result == "`user_id` IN (SELECT `user_id` FROM tenant_data.users)"


def test_raises_when_field_placeholder_has_no_column_name():
    with pytest.raises(ValueError, match="_FIELD_"):
        prepare_spark_expression(f"{FIELD_PLACEHOLDER} IS NOT NULL")


def test_raises_when_table_placeholder_has_no_table_name():
    with pytest.raises(ValueError, match="_TABLE_"):
        prepare_spark_expression(f"EXISTS (SELECT 1 FROM {TABLE_PLACEHOLDER})")


def test_replaces_cross_table_reference_placeholder():
    result = prepare_spark_expression(
        f"{FIELD_PLACEHOLDER} NOT IN (SELECT _REF_FIELD:catalog.users.code_)",
        column_name="country_code",
    )

    assert result == "`country_code` NOT IN (SELECT `code` FROM catalog.users)"


def test_normalizes_newlines_and_extra_whitespace():
    result = prepare_spark_expression(
        f"\n  {FIELD_PLACEHOLDER}   RLIKE   '^[0-9]+$'  \r\n",
        column_name="document_number",
    )

    assert result == "`document_number` RLIKE '^[0-9]+$'"


def test_rejects_sql_injection_after_placeholder_replacement():
    with pytest.raises(ValueError, match="forbidden pattern"):
        prepare_spark_expression(
            f"{FIELD_PLACEHOLDER} IS NULL; DROP TABLE users",
            column_name="email",
        )


def test_rejects_invalid_column_identifier():
    with pytest.raises(ValueError, match="Invalid identifier format"):
        prepare_spark_expression(
            f"{FIELD_PLACEHOLDER} IS NULL",
            column_name="1email",
        )


def test_keeps_valid_spark_sql_without_placeholders():
    result = prepare_spark_expression("email RLIKE '^[^@]+@[^@]+$'")

    assert result == "email RLIKE '^[^@]+@[^@]+$'"
