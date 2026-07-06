# Lessons Learned

## [pipeline] #13 — Undefined variables in f-string SQL queries are silently swallowed
When `create_audited_table` builds an SQL f-string with `{subsidiary_join}` but the variable was never assigned, Python raises `NameError`. The surrounding `try/except` in `execute_diagnosis` catches it, logs the error, and continues — leaving the audited table with stale data from a prior run. Always ensure every variable referenced in an SQL f-string is explicitly assigned before the branch that uses it.

## [pipeline] #14 — PostgreSQL-specific `regexp_replace` flags crash Spark SQL
`regexp_replace(col, pattern, replace, 'g')` is a 4-argument PostgreSQL form. Spark SQL's `regexp_replace` treats the 4th argument as an integer position, not a string flag — causing `CAST_INVALID_INPUT` at runtime. In Soda, one failing aggregation check aborts ALL checks for that source, producing 0 scan results with `hasErrors=true`. The `'g'` flag is the default behavior in Spark anyway — just drop it.

## [pipeline] #15 — Column name case mismatch fails Soda aggregation queries
Soda builds a single SQL `Aggregate` query grouping all `failed rows` checks together. If any check's `fail condition` references a column with wrong capitalization (e.g., `Tipo_Documento` vs `tipo_de_documento`), Spark resolves it as an unresolved column and the entire aggregation fails — 0 Soda results across ALL checks for that source. Fix: ensure column names in rule expressions exactly match the target table's column names (lowercase for all columns in this project).

## [sql] #16 — Per-source run_id resolution required for multi-source pipelines
`do_refresh_audited_*` functions that resolve `run_id` from the globally latest `d_control` entry fail when different sources were processed in different runs. The global latest run may belong to a different source, so no matching records exist in `failed_records_audit` → all records join as NULL → all CONFORME. Fix: resolve run_id per-source via `failed_records_audit JOIN d_control WHERE fra.source_name = v_source_name`.

## [data-quality] #17 — Soda `hasErrors=true` suppresses all check results in `scan.get_scan_results()`
When the Soda scan encounters any query execution error, `results.get("checks")` returns `[]` even if some checks succeeded. Diagnose by reading `results.get("logs")` filtered by level `error` — the actual SQL error is logged there. Always inspect `d_control.scan_results::jsonb -> 'logs'` when `has_errors = true` and `total_checks` is lower than expected.
