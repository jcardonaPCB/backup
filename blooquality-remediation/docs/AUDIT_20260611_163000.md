# BlooQuality Remediation — Technical Audit Report

| Field | Value |
|---|---|
| **Scan date** | 2026-06-11T16:30:00 |
| **Project** | spark-remediation-app (BlooQuality Remediation) |
| **Language(s)** | Python 3.11 (PySpark 4.0) |
| **Files scanned** | 28 source + 1 infra (Dockerfile) + 2 config (pyproject.toml, ci.yaml) |
| **Previous audit** | 2026-06-11T14:16:26 (AUDIT_20260611_141626.md) |
| **Generator** | /auditproject — Claude Code |

---

## Executive Summary

The BlooQuality Remediation job has made its largest single-session score jump: from 52/100 (D) to 80/100 (B), resolving all three HIGH security findings and the MEDIUM mixed-logging finding in one sprint. The SQL injection surface is now guarded by module-level `_validate_expression()` and `_validate_ident()` validators; AI prompt injection is filtered by `_INJECTION_PATTERNS` in `ai_functions.py`; and the Docker build now uses `uv export --frozen` to produce fully deterministic images from `uv.lock`. The logging pipeline was fully unified under a single loguru sink with stdlib interception, eliminating format inconsistency and the `basicConfig` re-initialization bug. The project now has 109 unit tests passing (up from 65), Spark read/write parallelism is properly wired (AQE, hash-bucket partitioning, parallel JDBC), and cache hygiene is handled with `df_source.unpersist()`. The remaining gap is test coverage on the core engine — `DataRemediator`, `MetricsCalculator`, and `TableVersionManager` still have no unit tests — plus the persistent low-severity items from previous audits. An injection-pattern gap was discovered: `ai_enrichment.py` has `_sanitize_sample_values` but does not apply `_INJECTION_PATTERNS` unlike its sibling `ai_functions.py`.

---

## Health Score

| Metric | Value |
|---|---|
| **Score** | 80/100 |
| **Grade** | B |
| **CRITICAL findings** | 0 |
| **HIGH findings** | 0 |
| **MEDIUM findings** | 5 |
| **LOW findings** | 5 |
| **INFO findings** | 1 |
| **vs. Previous** | +28 improved (was 52/100 D) |

The B grade reflects a production-suitable baseline: no critical or high-severity security gaps remain, the build is deterministic, and the logging pipeline is clean. The 5 remaining MEDIUM items are structural debt — missing core test coverage, an auth implementation divergence, an uninitialized telemetry subsystem, untracked git artifacts, and a 300-line mega-method — none of which block a release but all represent meaningful reliability risk over time. Resolving the core test coverage alone would push the score to approximately 89/100 (high B, near A).

---

## Critical Findings

No critical findings detected in this scan.

---

## High Findings

No high findings detected in this scan. All three HIGH items from the previous audit have been resolved.

---

## Medium Findings

### [MEDIUM] Core engine has near-zero unit test coverage

**Category:** Coverage
**Affected:** `app/remediation.py`, `app/metrics.py`, `app/versioning.py`, `app/service/spark.py`
**Impact:** Regressions in diagnostic filtering, remediation deduplication, metric calculation, and versioned table creation go undetected until they reach production.
**Effort:** XL — 3–5 days

**Detail:**
28 source files; 7 test files exist (up from 5 last audit — `test_app_logger.py` and `test_optimizations.py` were added). The four critical untested modules represent the entire core remediation pipeline. `test_optimizations.py` now covers the new validators and `read_table_partitioned`, which partially addresses `spark.py`. However, `DataRemediator.apply_diagnostic_rules`, `.apply_remediation_rules`, `MetricsCalculator.calcular_metricas_control`, and `TableVersionManager.create_remediated_table` still have zero unit test coverage. The e2e tests cover the full flow but require Docker + PostgreSQL and are gated behind the `e2e` marker.

---

### [MEDIUM] `app/reporting/auth.py` (GoogleSAAuth) is bypassed in production

**Category:** Architecture
**Affected:** `app/reporting/auth.py`, `app/reporting/client.py:31-39`
**Impact:** The auth tests in `test_job_reporter.py` verify `GoogleSAAuth`, which is never called in production. The actual production auth path (`_fetch_id_token` via GCP metadata server) is untested and only works in GKE. Local development with `GOOGLE_APPLICATION_CREDENTIALS` will fail silently.
**Effort:** S — 2–4 hours

**Fix:**
```python
# In app/reporting/client.py — replace _fetch_id_token with GoogleSAAuth:
from app.reporting.auth import GoogleSAAuth

class ProfilingApiClient:
    def post_job_complete(self, payload):
        if not self._skip_auth:
            auth = GoogleSAAuth(audience=self._url)
            id_token = auth.get_id_token()
            # ... rest unchanged
```

---

### [MEDIUM] `run_complete_remediation` is 300+ lines — too complex to maintain safely

**Category:** Debt
**Affected:** `app/remediation.py:755–1252`
**Impact:** The method handles loading, filtering, rule application, deduplication, PYTHON_FUN execution, AI_FUN execution, AI_ENRICHMENT, versioning, metric writing, and result assembly. Any change to one concern risks breaking another; control flow is difficult to trace in error scenarios.
**Effort:** L — 1–2 days

**Detail:**
The AI-match loop was vectorized (replacing N per-field filter+count Spark jobs with a single join), which improved performance but did not reduce structural complexity. The method still mixes I/O (JDBC reads/writes), business logic (deduplication, aggregation), orchestration (sub-service calls), and result marshalling across ~500 lines. Extracting `_apply_python_fun_rules`, `_apply_ai_remediation`, `_apply_ai_enrichment`, `_write_metrics`, and `_write_versioned_table` as private methods would reduce this to ~80 lines.

---

### [MEDIUM] `telemetry.py` fully implemented but never initialized

**Category:** Architecture
**Affected:** `app/telemetry.py`, `main.py`
**Impact:** Distributed traces and custom metrics are never emitted; `OTEL_EXPORTER_OTLP_ENDPOINT` has no effect at runtime even when configured.
**Effort:** S — 2–4 hours

**Fix:**
```python
# In main.py, after run_id is created:
from app.telemetry import init_tracer, shutdown_telemetry
tracer = init_tracer("blooquality-remediation", args.tenant, "REMEDIATION")
# ... existing code ...
# In the finally block:
shutdown_telemetry()
```

---

### [MEDIUM] Dev and data files still tracked in git

**Category:** Config
**Affected:** `SANDFORD PROVEEDORES.json`, `output.json`, `for_me.txt`, `me.txt`
**Impact:** `SANDFORD PROVEEDORES.json` contains production supplier data. Both files are in `.gitignore` but remain tracked by git, so they appear in `git status` and are visible in the repo history.
**Effort:** XS — 30 minutes

**Fix:**
```bash
git rm --cached "SANDFORD PROVEEDORES.json" output.json for_me.txt me.txt
git commit -m "chore: untrack dev/output files already in .gitignore"
# If PII must be purged from history:
git filter-repo --invert-paths --path "SANDFORD PROVEEDORES.json"
```

---

## Low Findings

### [LOW] `ai_enrichment.py` missing injection-pattern filtering in `_sanitize_sample_values`

**Category:** Security
**Affected:** `app/services/ai_enrichment.py:37-50`
**Impact:** Sample values passed to Vertex AI via the AI_ENRICHMENT path are truncated but not filtered for prompt-injection patterns, leaving the enrichment model potentially steerable by malicious data in source tables.
**Effort:** XS — 15 minutes

**Detail:**
`ai_functions.py` was fixed in the previous session — it imports `_INJECTION_PATTERNS` and applies `.sub("[redacted]", str_val)` in its `_sanitize_sample_values`. The sibling `ai_enrichment.py` defines its own `_sanitize_sample_values` at line 37 which only truncates strings but does not apply the same regex filter. The fix is a two-line addition.

**Fix:**
```python
# At top of ai_enrichment.py, import the shared constant:
from app.services.ai_functions import _INJECTION_PATTERNS

# In _sanitize_sample_values (line ~45):
str_val = _INJECTION_PATTERNS.sub("[redacted]", str_val)
```

---

### [LOW] No linting or type-checking step in CI

**Category:** Config
**Affected:** `.github/workflows/ci.yaml`
**Impact:** Type errors and lint violations only surface in production or during manual review.
**Effort:** S — 1–2 hours

**Fix:**
```yaml
- name: Type check
  run: uv run mypy app/ --ignore-missing-imports

- name: Lint
  run: uv run ruff check app/ tests/
```

---

### [LOW] Missing return-type annotations on public functions

**Category:** Debt
**Affected:** `main.py:29` (`main()`), `app/di/container.py:16` (`parse_arguments()`), `app/remediation.py:117` (`register_udfs()`), `app/versioning.py:377` (`print_version_history()`)
**Impact:** Reduces IDE support and makes static analysis less effective.
**Effort:** XS — 30 minutes

---

### [LOW] Windows developer `spark-submit` path in `main.py` module docstring

**Category:** Debt
**Affected:** `main.py:1-9`
**Impact:** Exposes a developer's local Windows path, clutters the module with platform-specific dev notes.
**Effort:** XS — 5 minutes

---

### [LOW] `remediar_correo` UDF registered but untested and undocumented

**Category:** Coverage
**Affected:** `app/remediation.py:132-137`, `app/services/udf_functions.py:466`
**Impact:** No tests verify the email normalization behavior; a future refactor could silently break email correction.
**Effort:** S — 2–4 hours

---

## INFO

### [INFO] `etcd3` protobuf DeprecationWarning at test time

**Category:** Dependencies
**Affected:** `app/service/etcd_service.py`
**Impact:** No functional impact. `etcd3`'s generated protobuf stubs use deprecated descriptor APIs. Will become an error in a future protobuf release.
**Effort:** XS — check if a newer `etcd3` version resolves it

---

## Technical Debt Register

| # | Title | Severity | Category | File | Effort | Recommended Sprint |
|---|---|---|---|---|---|---|
| 1 | Core engine untested (DataRemediator, MetricsCalculator, etc.) | MEDIUM | Coverage | `app/remediation.py`, `app/metrics.py`, `app/versioning.py` | XL | Current sprint |
| 2 | `auth.py` (GoogleSAAuth) bypassed in production | MEDIUM | Architecture | `app/reporting/client.py`, `app/reporting/auth.py` | S | Current sprint |
| 3 | `run_complete_remediation` 300+ line mega-method | MEDIUM | Debt | `app/remediation.py:755` | L | Next sprint |
| 4 | `telemetry.py` never initialized | MEDIUM | Architecture | `app/telemetry.py`, `main.py` | S | Next sprint |
| 5 | Dev/data files tracked in git (PII risk) | MEDIUM | Config | `SANDFORD PROVEEDORES.json`, `output.json` | XS | **Immediate** |
| 6 | `ai_enrichment.py` missing injection-pattern filter | LOW | Security | `app/services/ai_enrichment.py:37` | XS | Current sprint |
| 7 | `remediar_correo` UDF untested | LOW | Coverage | `app/services/udf_functions.py:466` | S | Next sprint |
| 8 | No linting/type-checking in CI | LOW | Config | `.github/workflows/ci.yaml` | S | Next sprint |
| 9 | Missing return-type annotations | LOW | Debt | `main.py`, `app/di/container.py`, `app/remediation.py`, `app/versioning.py` | XS | Backlog |
| 10 | Windows developer docstring in `main.py` | LOW | Debt | `main.py:1-9` | XS | Backlog |

---

## Security Findings Summary

### SQL Injection — RESOLVED
`_validate_expression()` (allowlist regex + `;`/`--` block) and `_validate_ident()` (identifier allowlist `^[A-Za-z_][A-Za-z0-9_]*$`) are now applied at `app/remediation.py:27-35`. All rule expressions pass through `_validate_expression` before entering Spark SQL `WHERE`/`SELECT` clauses. Schema/table/column names pass through `_validate_ident` in both `app/remediation.py:277,292` and `app/versioning.py:74,75,238,240,325,326`. `tests/test_optimizations.py` includes 18 tests covering both validators including adversarial inputs. **Status: Resolved.**

### AI Prompt Injection — Partially Resolved
`_INJECTION_PATTERNS` regex is applied in `app/services/ai_functions.py:59` (AI_FUN path). The sister function in `app/services/ai_enrichment.py:37` sanitizes by truncation only — `_INJECTION_PATTERNS` has not been applied there. Low-effort fix (2 lines). **Status: Partially resolved — gap remains in ai_enrichment.py.**

### Secrets Management
No hardcoded secrets detected. Credentials read from etcd (runtime) and GCP ADC (workload identity). `.env` not committed.

### Dependency CVEs
No CVEs directly detected. All production dependencies are now consumed from `uv.lock` via `uv export --frozen`, making the supply chain deterministic. Unpinned `>=` constraints remain in `pyproject.toml` for human readability; the lock file governs actual installed versions.

### Data Exposure
`SANDFORD PROVEEDORES.json` (production supplier data) and `output.json` remain tracked by git. `.gitignore` was added in a previous audit cycle but `git rm --cached` has not been run. **Status: Unchanged.**

### Infrastructure Security
Dockerfile drops root (`USER 185`). No secrets in CI YAML. GCP credentials use Workload Identity Federation. Base image is version-tagged (`spark:4.0.1-java21-python3`). No new infrastructure security issues.

---

## Test Coverage Analysis

| Metric | Value |
|---|---|
| Source files | 28 |
| Test files | 7 |
| Source/test ratio | 4:1 (improved from 5.4:1) |
| Total tests | 109 passing (up from 65) |
| Untested modules (HIGH risk) | `app/remediation.py`, `app/metrics.py`, `app/versioning.py` |
| Untested modules (MEDIUM risk) | `app/services/ai_enrichment.py`, `app/services/custom_functions.py`, `app/services/udf_functions.py`, `app/address_validator.py` |
| Untested modules (LOW risk) | `app/config/`, `app/di/`, `app/dto/`, `app/interfaces/`, `app/telemetry.py` |
| Test framework(s) | pytest 8.4+ with testcontainers (E2E), unittest.mock (unit) |

**New coverage since last audit:**
- `tests/test_app_logger.py` — 5 tests: `configure_logging` idempotency, `InterceptHandler` installation, stdlib routing, tenant binding, noisy-library silencing.
- `tests/test_optimizations.py` — 39 tests: `_validate_expression` (10 cases including adversarial), `_validate_ident` (8 cases), `_sanitize_sample_values` in ai_functions (8 cases), `read_table_partitioned` partitioning logic (5 cases) + various integration validations.

The core business pipeline (`DataRemediator`, `MetricsCalculator`, `TableVersionManager`) has no unit tests. This remains the single largest reliability gap.

---

## Dependency Audit

### pyproject.toml + uv.lock

| Package | Version constraint | Lock status | Notes |
|---|---|---|---|
| `pyspark` | `>=4.0.0` | ✅ Locked via uv.lock | Docker build now uses `uv export --frozen` |
| `etcd3` | `==0.12.0` | ✅ Pinned | protobuf DeprecationWarning at test time (non-blocking) |
| `injector` | `>=0.22.0` | ✅ Locked via uv.lock | — |
| `loguru` | `>=0.7.3` | ✅ Locked via uv.lock | Now properly configured as sole sink |
| `pydantic-settings` | `>=2.10.1` | ✅ Locked via uv.lock | — |
| `google-cloud-aiplatform` | `>=1.38.0` | ✅ Locked via uv.lock | — |
| `soda-core-spark-df` | `>=3.5.4` | ✅ Locked via uv.lock | — |
| `google-cloud-storage` | `>=2.10.0,<3.0.0` | ✅ Locked via uv.lock | Upper bound retained |
| `protobuf` | `>=3.19.0,<3.21.0` | ✅ Bounded | Required for etcd3 compat |
| `opentelemetry-*` | `>=1.25.0` / `>=0.46b0` | ✅ Locked via uv.lock | Still unused at runtime (telemetry.py uninitialized) |
| `pyspark` (dev) | removed | ✅ Fixed | Duplicate removed from `[dependency-groups].dev` |

**Critical note:** `uv export --frozen --no-dev --no-hashes` in `Dockerfile` now correctly exports the exact versions from `uv.lock` at build time. The previous re-resolution from `pyproject.toml` is gone. Docker builds are now reproducible.

---

## Architecture Assessment

**Coupling:** `DataRemediator` depends on `SparkService`, `MetricsCalculator`, `TableVersionManager`, `AIFunctions`, `CustomFunctions`, and `UdfValidator`. Dependency direction is clear and unidirectional. `DataRemediator` still directly instantiates `MetricsCalculator` and `TableVersionManager` rather than receiving them via DI injection, which complicates unit testing.

**Cohesion:** `DataRemediator` remains low-cohesion — orchestration, SQL generation, AI integration, versioning, and metrics coexist. The reporting module and config module are well-cohesive. `app_logger.py` is now a proper single-responsibility module: one sink, one configuration function.

**Abstraction gaps:** The auth divergence in `reporting/` (tested `GoogleSAAuth` vs. production `_fetch_id_token`) remains. `DataRemediator` continues to access private members of `MetricsCalculator`.

**Pattern consistency:** Logging is now fully consistent — single format, single sink, all modules (loguru and stdlib alike) funnel through `InterceptHandler`. The auth divergence in reporting remains the only multi-implementation inconsistency.

**Scalability:** Spark read parallelism is now properly wired: `read_table_partitioned` computes hash-bucket predicates (`abs(hashtextextended(CAST(id AS text), 0)) % n = k`) for ~10k-row chunks, enabling true parallel JDBC reads. `write_table` defaults to `repartition(16)` with `batchsize=5000` for 16 concurrent JDBC write connections. AQE is enabled (`spark.sql.adaptive.enabled=true`). The AI-match loop was vectorized from N per-field `filter().count()` calls into a single join, eliminating O(fields × rules) Spark jobs. `df_source.unpersist()` was added (line 1252), closing the previously noted Spark memory leak in multi-source runs.

**Operational concerns:** `execute_ai_fun_rules` falls back silently if the audited table is missing. An operator looking at a run where AI remediation did nothing won't know whether AI was skipped or correctly found no issues.

---

## Infrastructure & Config Risks

### Dockerfile

- **`uv export --frozen --no-dev --no-hashes`** — lock file now governs the build. Reproducible. ✅ Fixed.
- **Root during build, drops to `USER 185`** — correct pattern. ✅
- **Base image `spark:4.0.1-java21-python3`** — version-tagged. ✅
- **No `HEALTHCHECK`** — not applicable (not a long-running container).

### .github/workflows/ci.yaml

- **No linting, type-checking, or security scanning** before build — unchanged.
- **No PR gate** — CI runs on push to `master`/`develop`; no branch protection requiring passing tests before merge — unchanged.
- **Docker push to production (`blooprod`) on push to `master`** — no human approval gate — unchanged.
- **GCP credentials via Workload Identity Federation** — correctly configured. ✅

---

## Documentation Gaps

- `app/services/udf_functions.py` — `remediar_correo` has no docstring explaining what email normalization it applies. Unchanged from previous audit.
- `app/remediation.py` — `_build_predicate` has no docstring on the PostgreSQL→Spark-SQL operator translation (`~` → `RLIKE`). Unchanged from baseline.
- `app/reporting/client.py` — `_fetch_id_token` vs `GoogleSAAuth` divergence is undocumented.
- `app/utils/app_logger.py` — now well-documented with a module docstring explaining the architecture. ✅

---

## Regression Report

**Previous audit date:** 2026-06-11T14:16:26

### Resolved since 2026-06-11T14:16:26

| # | Finding | Resolution |
|---|---|---|
| 1 | **HIGH: Spark SQL injection via unescaped rule expressions** | `_validate_expression()` + `_validate_ident()` added at `app/remediation.py:27-35`. Applied at all rule-expression and identifier interpolation sites in `remediation.py` and `versioning.py`. 18 tests added. |
| 2 | **HIGH: AI prompt injection via unvalidated values** | `_INJECTION_PATTERNS` regex added to `app/services/ai_functions.py:46-59`. Applied in `_sanitize_sample_values` for AI_FUN path. 8 tests added. Partial — gap remains in `ai_enrichment.py`. |
| 3 | **HIGH: All production deps unpinned; Docker ignores uv.lock** | `Dockerfile` now uses `uv export --frozen --no-dev --no-hashes -o requirements.txt`. Docker builds are reproducible. |
| 4 | **MEDIUM: Mixed logging (loguru + stdlib + basicConfig)** | `app/utils/app_logger.py` rewritten as full logging configuration: single loguru sink, `InterceptHandler` for stdlib routing, `configure_logging(tenant)` called once from `main.py`. `logging.basicConfig` removed from `DataRemediator._setup_logger`. 5 tests added. |
| 5 | **LOW: Debug `print()` statements (12 instances)** | All 12 converted to `logger.debug()` or `logger.error(..., exc_info=True)`. 0 `print()` calls remain in production code. |
| 6 | **LOW: pyspark declared twice with conflicting constraints** | `pyspark>=4.0.1` removed from `[dependency-groups].dev`. Only `pyspark>=4.0.0` in main dependencies. |
| 7 | **Architecture: df_source never unpersisted** | `df_source.unpersist()` added at `app/remediation.py:1252`. Memory leak in multi-source runs resolved. |

### New issues since 2026-06-11T14:16:26

| # | Finding | Severity |
|---|---|---|
| 1 | `ai_enrichment.py` `_sanitize_sample_values` missing `_INJECTION_PATTERNS` filter | LOW |

### Persistent issues (unchanged)

| # | Finding | Severity |
|---|---|---|
| 1 | Core engine has near-zero unit test coverage | MEDIUM |
| 2 | `app/reporting/auth.py` (GoogleSAAuth) bypassed in production | MEDIUM |
| 3 | `run_complete_remediation` 300+ line mega-method | MEDIUM |
| 4 | `telemetry.py` never initialized | MEDIUM |
| 5 | Dev/data files tracked in git (PII risk) | MEDIUM |
| 6 | No linting/type-checking in CI | LOW |
| 7 | Missing return-type annotations | LOW |
| 8 | Windows developer docstring in `main.py` | LOW |
| 9 | `remediar_correo` UDF untested and undocumented | LOW |

---

## Remediation Roadmap

### 🚨 Immediate (before next deployment)

1. **Untrack data files from git** — `git rm --cached "SANDFORD PROVEEDORES.json" output.json for_me.txt me.txt` — `root` — XS
2. **Fix injection gap in ai_enrichment.py** — import `_INJECTION_PATTERNS`, apply in `_sanitize_sample_values` — `app/services/ai_enrichment.py:37` — XS

### 📅 This sprint

3. **Fix auth path divergence** — update `ProfilingApiClient` to use `GoogleSAAuth` from `auth.py` — `app/reporting/client.py:31-39` — S
4. **Write unit tests for `DataRemediator`** — `tests/test_remediation.py` — L
5. **Document and add tests for `remediar_correo` UDF** — `app/services/udf_functions.py:466` — S

### 🗓️ Next sprint

6. **Write unit tests for `MetricsCalculator`** — `tests/test_metrics.py` — M
7. **Write unit tests for `TableVersionManager`** — `tests/test_versioning.py` — M
8. **Wire `telemetry.py` into `main.py`** — `main.py` — S
9. **Add PR branch protection + linting/mypy step in CI** — `.github/workflows/ci.yaml` — S

### 🔮 Backlog (low urgency)

10. **Refactor `run_complete_remediation`** into sub-methods — `app/remediation.py:755` — L
11. **Add production approval gate in CI** before pushing to `blooprod` — `ci.yaml` — M
12. **Remove Windows developer docstring from `main.py`** — `main.py:1-9` — XS
13. **Add missing return-type annotations** on `main()`, `parse_arguments()`, `register_udfs()`, `print_version_history()` — XS
14. **Investigate `etcd3` protobuf DeprecationWarning** — check if a newer `etcd3` release resolves it — XS

---

## Scan Metadata

| Field | Value |
|---|---|
| Scan timestamp | 2026-06-11T16:30:00 |
| Tests | 109 passing, 15 deselected (e2e) |
| Files scanned | `main.py`, `app/__init__.py`, `app/address_validator.py`, `app/config/database_config.py`, `app/config/settings.py`, `app/di/container.py`, `app/dto/app_dto.py`, `app/interfaces/config_provider.py`, `app/interfaces/database_config_provider.py`, `app/metrics.py`, `app/remediation.py`, `app/reporting/auth.py`, `app/reporting/client.py`, `app/reporting/reporter.py`, `app/service/etcd_service.py`, `app/service/gcs_config_provider.py`, `app/service/local_config_provider.py`, `app/service/spark.py`, `app/services/ai_enrichment.py`, `app/services/ai_functions.py`, `app/services/custom_functions.py`, `app/services/udf_functions.py`, `app/telemetry.py`, `app/utils/app_logger.py`, `app/versioning.py`, `pyproject.toml`, `Dockerfile`, `.github/workflows/ci.yaml`, all test files |
| Patterns searched | TODO/FIXME/HACK, secrets, env vars, bare except, debug prints, injection patterns, logging pipeline, test coverage, dependency lock usage |
| Previous audit | `docs/AUDIT_20260611_141626.md` |
| Audit tool | /auditproject — Claude Code |
