#Test for diagnosis utils functions that doesn´t depend on spark or complex configurations like safe_divide, normalize_column_name, and SQLValidator methods.
import pytest
from app.diagnosis import parse_check_metadata, safe_divide, normalize_column_name, SQLValidator, SOURCE_LEVEL_SENTINEL

class TestDiagnosisUtils:
    
    def test_safe_divide_basic(self):
        """Test that safe_divide returns correct results and handles division by zero."""
        assert safe_divide(10, 2) == 5.0
        assert safe_divide(10, 0) == 0.0  # default is 0.0
        assert safe_divide(10, 0, default=1.0) == 1.0

    def test_normalize_column_name_with_string(self):
        """If you pass it a string, it should return the same string (it doesn't have .name)."""
        assert normalize_column_name("User Name") == "User Name"

    def test_normalize_column_name_with_object(self):
        """If you pass it an object with a .name attribute, it should extract it."""
        # We created a quick class to simulate a Spark column
        class MockColumn:
            def __init__(self, name):
                self.name = name
        
        obj = MockColumn("columna_test")
        assert normalize_column_name(obj) == "columna_test"

class TestSQLValidator:

    @pytest.fixture
    def validator(self):
        return SQLValidator()

    # --- Tests for validate_identifier ---

    def test_validate_identifier_normal(self, validator):
        """accepts normal column names"""
        assert validator.validate_identifier("my_column") == "my_column"

    def test_validate_identifier_strip_underscores(self, validator):
        """strips wrapping underscores"""
        assert validator.validate_identifier("__secret_col__") == "secret_col"

    def test_validate_identifier_invalid_types(self, validator):
        """rejects empty / non-string"""
        with pytest.raises(ValueError, match="cannot be empty"):
            validator.validate_identifier("")
        with pytest.raises(ValueError):
            validator.validate_identifier(None)

    def test_validate_identifier_starts_with_number(self, validator):
        """rejects identifiers starting with number"""
        with pytest.raises(ValueError, match="Invalid identifier format"):
            validator.validate_identifier("123column")

    def test_validate_identifier_keywords(self, validator):
        """rejects SQL keywords like DROP"""
        with pytest.raises(ValueError, match="cannot be SQL keyword"):
            validator.validate_identifier("DROP")

    def test_validate_identifier_dots_allowed(self, validator):
        """accepts schema.table when allow_dots=True"""
        assert validator.validate_identifier("my_schema.my_table", allow_dots=True) == "my_schema.my_table"

    def test_validate_identifier_too_many_dots(self, validator):
        """rejects too many dotted parts (max 3: catalog.schema.table)"""
        with pytest.raises(ValueError, match="Too many parts"):
            validator.validate_identifier("a.b.c.d", allow_dots=True)

    def test_validate_identifier_dots_forbidden(self, validator):
        """rejects dots when allow_dots=False"""
        # Since allow_dots=False by default, it should fail due to the regex ^[a-zA-Z][a-zA-Z0-9_]*$
        with pytest.raises(ValueError):
            validator.validate_identifier("schema.table", allow_dots=False)

    # --- Tests for validate_expression ---

    def test_validate_expression_basic(self, validator):
        """accepts normal Spark expression"""
        expr = "count(*) > 0"
        # if there are no exceptions, the test passes
        validator.validate_expression(expr)

    def test_validate_expression_sql_injection(self, validator):
        """rejects ; DROP"""
        with pytest.raises(ValueError):
            validator.validate_expression("SELECT * FROM table; DROP TABLE users")

    def test_validate_expression_comments(self, validator):
        """rejects comments -- and block comments /* */"""
        with pytest.raises(ValueError):
            validator.validate_expression("id = 1 -- comment")
        with pytest.raises(ValueError):
            validator.validate_expression("id = 1 /* block comment */")

    def test_validate_expression_parentheses(self, validator):
        """rejects unbalanced parentheses"""
        with pytest.raises(ValueError):
            validator.validate_expression("(id = 1")

    # --- Tests for is_spark_format ---

    def test_is_spark_format_detection(self, validator):
        """detects RLIKE and rejects PostgreSQL ~"""
        # Spark use RLIKE for regex
        assert validator.is_spark_format("col RLIKE '^[0-9]'") is True
        # PostgreSQL uses ~ for regex, Spark does not (in this validation context)
        assert validator.is_spark_format("col ~ '^[0-9]'") is False

class TestParseMetadata:

    def test_parse_valid_field_check(self):
        """valid field check: email||12||FIELD"""
        result = parse_check_metadata("email||12||FIELD")
        assert result['column_name'] == "email"
        assert result['rule_id'] == "12"
        assert result['check_type'] == "FIELD"

    def test_parse_source_level_sentinel(self):
        """source-level sentinel: __SOURCE__||9||SOURCE"""
        raw_name = f"{SOURCE_LEVEL_SENTINEL}||9||SOURCE"
        result = parse_check_metadata(raw_name)
        
        # If it's the source-level sentinel, column_name should be None and check_type should be SOURCE
        assert result['column_name'] is None
        assert result['rule_id'] == "9"
        assert result['check_type'] == "SOURCE"

    def test_parse_invalid_format_returns_unknown(self):
        """invalid format returns UNKNOWN"""
        # Case when there are less than 3 parts, it should return UNKNOWN
        result_short = parse_check_metadata("solo_un_nombre")
        assert result_short['check_type'] == "UNKNOWN"
        assert result_short['column_name'] is None
        
        # case when there are more than 3 parts, it should also return UNKNOWN
        result_long = parse_check_metadata("parte1||parte2||parte3||parte4")
        assert result_long['check_type'] == "UNKNOWN"

    def test_rule_id_preserved_as_string(self):
        """rule id preserved as string"""
        # Even if rule_id looks like a number, it should be preserved as string
        result = parse_check_metadata("col||100||TYPE")
        assert result['rule_id'] == "100"
        assert isinstance(result['rule_id'], str)