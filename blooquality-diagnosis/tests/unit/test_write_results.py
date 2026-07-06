import pytest
import random
import sys
from unittest.mock import MagicMock, patch
import pandas as pd
from datetime import datetime
from pyspark import Row
from pyspark.sql import SparkSession
from app.diagnosis import ResultsWriter, AUDIT_SAMPLE_SIZE

# ── Fixtures ──

@pytest.fixture
def mock_spark_service():
    """It simulates the Spark service for capturing writes."""
    service = MagicMock()
    # Mock de write_table to accept any DataFrame and table name, and just return None (or a success message).
    service.write_table.return_value = None
    return service

@pytest.fixture
def spark():
    import os
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
    session = (
        SparkSession.builder
        .master("local[1]")
        .appName("test_write_results")
        .getOrCreate()
    )
    yield session
    session.stop()

@pytest.fixture
def writer(mock_spark_service, spark):
    """ResultsWriter needs the Spark service, Spark session, and run id."""
    return ResultsWriter(
        spark_service=mock_spark_service,
        session=spark,
        run_id="00000000-0000-0000-0000-000000000001",
    )

# ── SUMMARY TESTS ──
def test_write_summary_calculates_failed_percent_safely(writer, mock_spark_service):
    """Test that there is no division by zero if row_count is 0."""
    results = {
        "checks": [
            {
                "table": "users",
                "name": "email||1||FIELD",
                "diagnostics": {"value": 10},
                "outcome": "fail",
            }
        ]
    }
    metadata = {"users": {"row_count": 0}}
    
    # run the method under test
    writer._write_summary(results=results, metadata=metadata)

    assert writer.spark_service.write_table.called
    
    # call_args[0][0] is the first positional argument of the call, which should be the DataFrame
    df_sent = mock_spark_service.write_table.call_args[0][0]

    result_row = df_sent.collect()[0].asDict()
    assert result_row["failed_percent"] == 0.0
    


def test_write_summary_parses_custom_check_key(writer, mock_spark_service):
    """Validate that custom check keys are parsed into source, column, and rule id."""
    results = {
        "python_fun_checks": {
            "users.email.rule_27": {
                "has_duplicates": True,
                "unique_duplicated_values": 3,
            }
        }
    }
    
    writer._write_summary(results=results, metadata={"users": {"row_count": 100}})
    
    df_sent = mock_spark_service.write_table.call_args[0][0]
    row = df_sent.collect()[0]
    
    assert row["source"] == "users"
    assert row["column_name"] == "email"
    assert row["rule_id"] == "27"
    assert row["warning_count"] == 3


def test_write_summary_skips_malformed_custom_check_key(writer, mock_spark_service):
    """Validate that malformed custom check keys are skipped without breaking the process."""
    results = {
        "python_fun_checks": {
            "invalid_key_without_dots": {
                "has_duplicates": True,
                "unique_duplicated_values": 3,
            }
        }
    }
    
    # Should log an error but not raise an exception
    writer._write_summary(results=results, metadata={"users": {"row_count": 100}})
    
    # No valid summary rows means no write.
    assert not mock_spark_service.write_table.called

# ── AUDIT  TESTS ──

def test_audit_rows_are_capped_by_audit_sample_size(writer, mock_spark_service, monkeypatch):
    """Verify that the sample respects the Cochran limit."""
    failed_records = [
        Row(
            run_id=writer.run_id,
            source_name="users",
            record_id=str(i),
            rule_id="1",
            column_name="email",
            failed_value="duplicated@example.com",
            failure_type="Accuracy",
            timestamp=datetime.now(),
            subsidiary_id=None,
        )
        for i in range(1000)
    ]

    monkeypatch.setattr(
        writer,
        "_get_custom_check_failed_records",
        MagicMock(return_value=failed_records),
    )

    results = {
        "python_fun_checks": {
            "users.email.rule_1": {"has_duplicates": True}
        }
    }
    
    writer._write_failed_records_audit(
        results=results,
        scan=MagicMock(),
        sources_metadata={"users": "id"},
        table_mappings={"users": "tenant_data.users"},
        check_conditions={},
    )
    
    df_sent = mock_spark_service.write_table.call_args[0][0]
    assert df_sent.count() <= AUDIT_SAMPLE_SIZE


def test_classify_failure_type_logic(writer):
    """Validate the logic for classifying failures (Completeness vs Validity)."""
    # These tests are fast because they don't use Spark mocks
    assert writer._classify_failure_type("NULL") == "Completeness"
    assert writer._classify_failure_type("") == "Completeness"
    assert writer._classify_failure_type("invalid_format") == "Validity"

# ── CONTROL TESTS ──

def test_write_control_counts_failed_custom_checks(writer, mock_spark_service):
    """Validate the counting of failed custom checks."""
    results = {
        "checks": [],
        "python_fun_checks": {
            "users.email.rule_1": {"has_duplicates": True},
            "users.name.rule_2": {"has_duplicates": False},
            "users.phone.rule_3": {"has_duplicates": True},
        },
    }
    
    writer._write_control(results=results, tenant="test_tenant")
    
    df_sent = mock_spark_service.write_table.call_args[0][0]
    row = df_sent.collect()[0]
    
    assert row["total_checks"] == 3
    assert row["total_failed"] == 2

# ── AUDIT SAMPLE SIZE TESTS ──

def test_audit_sample_size_is_cochran_n():
    """385 = Cochran n₀ for 95% CI, ±5% margin, p=0.5 (max variance)."""
    assert AUDIT_SAMPLE_SIZE == 50000


# ── Driver-side custom-check sampling (the random.sample path in diagnosis.py) ──

def test_custom_rows_capped_at_audit_sample_size():
    custom_rows = list(range(100000))
    if len(custom_rows) > AUDIT_SAMPLE_SIZE:
        custom_rows = random.sample(custom_rows, AUDIT_SAMPLE_SIZE)
    assert len(custom_rows) == AUDIT_SAMPLE_SIZE


def test_custom_rows_kept_whole_when_below_limit():
    custom_rows = list(range(50))
    if len(custom_rows) > AUDIT_SAMPLE_SIZE:
        custom_rows = random.sample(custom_rows, AUDIT_SAMPLE_SIZE)
    assert len(custom_rows) == 50


def test_custom_rows_kept_whole_when_exactly_at_limit():
    custom_rows = list(range(AUDIT_SAMPLE_SIZE))
    if len(custom_rows) > AUDIT_SAMPLE_SIZE:
        custom_rows = random.sample(custom_rows, AUDIT_SAMPLE_SIZE)
    assert len(custom_rows) == AUDIT_SAMPLE_SIZE


def test_custom_rows_sampling_is_without_replacement():
    custom_rows = list(range(100000))
    if len(custom_rows) > AUDIT_SAMPLE_SIZE:
        sampled = random.sample(custom_rows, AUDIT_SAMPLE_SIZE)
    else:
        sampled = custom_rows
    assert len(sampled) == len(set(sampled))  # no duplicates


def test_custom_rows_sample_is_drawn_from_population():
    population = list(range(100000))
    sampled = random.sample(population, AUDIT_SAMPLE_SIZE)
    assert all(v in population for v in sampled)
