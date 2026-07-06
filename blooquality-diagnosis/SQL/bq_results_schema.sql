-- spark doesnt enforces constraints, create indexes or uniques so, is better to create a migration for this
CREATE SCHEMA bq_results;

CREATE TABLE bq_results.d_control(
  run_id UUID PRIMARY KEY NOT NULL,
  timestamp TIMESTAMP NOT NULL DEFAULT NOW(),
  data_source_name TEXT NOT NULL,
  scan_results JSONB NOT NULL,
  has_errors BOOLEAN NOT NULL,
  has_warnings BOOLEAN NOT NULL,
  has_failures BOOLEAN NOT NULL,
  total_checks INT NOT NULL,
  total_failed INT NOT NULL
);


"""
        run_id=run_id,
        timestamp=results.get("scanStartTime") or datetime.now().isoformat(),
        data_source_name=results.get("defaultDataSource") or args.tenant,
        scan_results=json.dumps(results),
        has_errors=bool(results.get("hasErrors", False)),
        has_warnings=bool(results.get("hasWarnings", False)),
        has_failures=bool(results.get("hasFailures", False)),
        total_checks=len(results.get("checks", [])),
        total_failed=len([c for c in results.get("checks", []) if c.get("outcome") == "fail"])

"""

CREATE TABLE bq_results.diagnosis(
  run_id UUID REFERENCES bq_results.d_control(run_id),
  column_name TEXT NOT NULL,
  rule_id VARCHAR(255) NOT NULL,
  passed_count INT NOT NULL,
  failed_count INT NOT NULL,
  invalid_count INT NOT NULL,
  warning_count INT NOT NULL,
  row_count BIGINT NOT NULL,
  failed_percent FLOAT NOT NULL,
  source TEXT NOT NULL,
  outcome TEXT NOT NULL
);

"""
            run_id=run_id,
            column_name=column_name if column_name else "__SOURCE__",
            rule_id=str(rule_id) if rule_id else None,
            passed_count=passed_count,
            failed_count=failed_count,
            invalid_count=invalid_count,
            warning_count=warning_count,
            row_count=row_count,
            failed_percent=str((failed_count / row_count) * 100) if row_count else "0.0",
            source=check.get("table"),
            outcome=check.get("outcome")
"""




CREATE INDEX idx_diagnosis_column_name ON bq_results.diagnosis(column_name);
CREATE INDEX idx_diagnosis_source ON bq_results.diagnosis(source);



-- failure_type values follow DAMA-DMBOK Chapter 13 data quality dimensions:
--   Completeness  → NULL or empty value
--   Validity      → value violates format/length rule
--   Consistency   → source-level constraint violation
--   Accuracy      → AI-detected value does not reflect real-world truth
CREATE TABLE bq_results.failed_records_audit (
    run_id         TEXT        NOT NULL,
    source_name    TEXT        NOT NULL,
    record_id      TEXT,
    rule_id        TEXT        NOT NULL,
    column_name    TEXT,
    failed_value   TEXT,
    failure_type   TEXT,  -- DAMA dimension: Completeness | Validity | Consistency | Accuracy
    "timestamp"    TIMESTAMP   NOT NULL,
    subsidiary_id  TEXT,
    ai_summary     TEXT,
    ai_confidence  TEXT
);







