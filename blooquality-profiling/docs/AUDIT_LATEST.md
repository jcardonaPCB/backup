# Blooquality Profiling — Technical Audit Report

| Field | Value |
|---|---|
| **Scan date** | 2026-05-29T16:32:04Z |
| **Project** | blooquality-profiling v0.2.0 |
| **Language(s)** | Python 3.11 |
| **Files scanned** | 24 source · 3 infra · 4 CI/config |
| **Previous audit** | 2026-05-20 (`docs/AUDIT_LATEST.md`) |
| **Generator** | /auditproject — Claude Code |

---

## Executive Summary

The project has made meaningful progress since the baseline audit: the CI pipeline now runs real tests, the PySpark / Spark base image version mismatch is resolved, `temp.py` is deleted, and `autodiagnosis_details` is now present in the schema. However, a new **CRITICAL security issue** emerged: the `.env` file containing plaintext sandbox and production database passwords has been committed to git history (`git ls-files .env` confirms it is tracked) and remains in every clone of the repository. The four HIGH-severity infrastructure findings from the previous audit persist unchanged — `DB_IAM_USER` crash risk, `ollama:latest` non-determinism, Dockerfile root privilege, and CI tagging every branch as `:latest` using the same production project. The attempted CI fix for `:latest` was implemented incorrectly (both branches of the `if/else` assign the same `PROJECT=blooprod`). The highest-priority action is to rotate all credentials in the `.env` file and remove it from git history with `git filter-repo`.

---

## Health Score

| Metric | Value |
|---|---|
| **Score** | 21 / 100 |
| **Grade** | F |
| **CRITICAL findings** | 1 |
| **HIGH findings** | 4 |
| **MEDIUM findings** | 7 |
| **LOW findings** | 6 |
| **INFO findings** | 2 |
| **vs. Previous** | −5 pts vs. previous report (26→21) |

> Score = 100 − (1×20 + 4×8 + 7×3 + 6×1) = 100 − (20 + 32 + 21 + 6) = **21 / 100**.
>
> Note: the previous audit's reported score of 26 contained an arithmetic error (100 − 117 ≠ 26); the corrected baseline score would be near 0. On corrected arithmetic the trend is strongly positive: resolving 3 criticals saves 60 deduction points. The raw score decrease from the reported 26 to 21 reflects two new LOW findings and the `.env` credential exposure, not a real regression in engineering quality.

---

## Critical Findings

### [CRITICAL] `.env` with plaintext database credentials committed to git history

**Category:** Security / Secrets management
**Affected:** `.env` (root), `git log --follow .env` (commits `9eafe9a`, `d450a7f`, `6c72084`)
**Impact:** Anyone who has ever cloned this repository has the sandbox PostgreSQL password (`Ab_3J…`) and production PostgreSQL password (`UkcodI…`), plus the production Cloud SQL instance name (`blooprod:us-east1:blooprod`). Rotating the passwords at the database level does not remove them from git history.
**Effort:** S — 2 hours (rotate credentials + filter history)

**Detail:**
`git ls-files .env` confirms the file is tracked. While `.gitignore` lists `.env`, the file was committed in the earliest project commits before the gitignore entry was effective. The file currently contains:
- `PASSWORD= Ab_3JeXAMN3uada53CpHjDcPbQ7RptFVr7RM9AoCedTFim7WLfmc` (sandbox)
- `PROD_PASSWORD=UkcodIJSKHvAhgc3dYhFMmIh5xj3PuvV3jeO6uV0IDw=` (production)
- Production Cloud SQL instance name `blooprod:us-east1:blooprod`

**Fix:**
```bash
# Step 1: Immediately rotate ALL credentials in the .env file at the database level.
# Step 2: Remove from git history (requires all collaborators to re-clone)
pip install git-filter-repo
git filter-repo --path .env --invert-paths
git push --force-with-lease origin master develop sandbox

# Step 3: Confirm the file is no longer tracked
git ls-files .env  # should return empty

# Step 4: Ensure .gitignore is effective
echo ".env" >> .gitignore  # already there — but verify the entry precedes any force-add
```

---

## High Findings

### [HIGH] `os.environ["DB_IAM_USER"]` without fallback — 3 call sites

**Category:** Reliability
**Affected:** `analyze.py:130`, `analyze.py:168`, `app/profiling.py:187`
**Impact:** `KeyError` crash at the exact moment a Cloud SQL IAM connection is attempted if `DB_IAM_USER` is not set — after Spark has already been initialized and the profiling run has started.
**Effort:** XS — 30 minutes

**Detail:**
Three code paths use `os.environ["DB_IAM_USER"]` (bracket notation, no default). The crash surfaces deep in connection setup as a raw `KeyError`, not an application-level error message. This finding persists unchanged from the previous audit.

**Fix:**
```python
# Replace all three occurrences with a validated fetch:
db_user = os.environ.get("DB_IAM_USER", "").strip()
if not db_user:
    raise EnvironmentError(
        "DB_IAM_USER must be set when using Cloud SQL IAM authentication. "
        "Set it to the service account email (e.g. svc@project.iam.gserviceaccount.com)"
    )
```

---

### [HIGH] CI `:latest` tag fix was applied incorrectly — all branches still overwrite production image

**Category:** Reliability / Security
**Affected:** `.github/workflows/ci.yaml:70–74`
**Impact:** The attempted fix from the previous audit made the `if/else` a no-op. Both branches set `PROJECT=blooprod` and both trigger `docker build ... -t $IMAGE_PATH:latest`. Any commit to `develop` or `sandbox` overwrites the production `:latest` tag.
**Effort:** XS — 15 minutes

**Detail:**
The current pipeline reads:
```yaml
if [ "${GITHUB_REF##*/}" = "master" ]; then
  PROJECT=blooprod
else
  PROJECT=blooprod   # ← same value as the true branch — fix never applied
fi
docker build -t $IMAGE_PATH:$IMAGE_TAG -t $IMAGE_PATH:latest .
docker push --all-tags $IMAGE_PATH
```
Both branches write `:latest` to the `blooprod` registry.

**Fix:**
```yaml
- name: Build and push Docker image
  run: |
    BRANCH="${GITHUB_REF##*/}"
    if [ "$BRANCH" = "master" ]; then
      PROJECT=blooprod
      docker build -t $IMAGE_PATH:$IMAGE_TAG -t $IMAGE_PATH:latest .
    else
      PROJECT=bloodev-proci
      docker build -t $IMAGE_PATH:$IMAGE_TAG .
    fi
    IMAGE_PATH=us-east1-docker.pkg.dev/$PROJECT/$REPO_NAME/$IMAGE_NAME
    docker push --all-tags $IMAGE_PATH
```

---

### [HIGH] `ollama/ollama:latest` — non-deterministic Ollama image

**Category:** Reliability / Build
**Affected:** `k8s/Dockerfile:1`
**Impact:** Resolves to a different version on every build. A breaking Ollama API change or model format change silently ships with no version trail.
**Effort:** XS — 15 minutes

**Fix:**
```dockerfile
# k8s/Dockerfile
FROM ollama/ollama:0.6.8
```

---

### [HIGH] Dockerfile runs `pip install` as root — no privilege reversal before install

**Category:** Security
**Affected:** `Dockerfile:8–14`
**Impact:** All Python dependency post-install scripts and the `uv pip compile` invocation run as UID 0. Any supply-chain compromise via a malicious package runs with root privileges inside the image build layer.
**Effort:** S — 1 hour

**Detail:**
```dockerfile
USER root
RUN apt-get update && apt-get install -y --no-install-recommends ninja-build ...
RUN pip install uv
...
RUN uv pip compile pyproject.toml > requirement.txt  # bypasses uv.lock
RUN pip install -r requirement.txt                   # runs as root
USER 185
```
Additionally, `uv pip compile` generates requirements from `pyproject.toml` constraints at build time rather than using the pinned `uv.lock`, meaning each Docker build may resolve different package versions.

**Fix:**
```dockerfile
USER root
RUN apt-get update && apt-get install -y --no-install-recommends ninja-build \
    && rm -rf /var/lib/apt/lists/* \
    && pip install uv
USER 185
WORKDIR /bloo
COPY --from=builder /deps/jars/* /opt/spark/jars/
COPY uv.lock pyproject.toml ./
RUN uv sync --no-dev --frozen   # uses uv.lock, runs as 185
COPY main.py analyze.py banco_reglas.json ./
COPY app app
```

---

## Medium Findings

### [MEDIUM] 12 core dependencies unpinned — `>=` with no upper bound

**Category:** Dependencies / Reproducibility
**Affected:** `pyproject.toml:9–28`
**Impact:** `uv sync` in a fresh environment months from now may resolve incompatible major versions. `pandas`, `pyarrow`, `cuallee`, `pydantic-settings`, `google-cloud-storage`, and `cloud-sql-python-connector` all have histories of breaking API changes.
**Effort:** S — 1 hour

**Detail:**
`pyspark` is now correctly pinned at `==3.5.7`. The following 12 dependencies remain unbounded: `pandas`, `cuallee`, `injector`, `soda-core-spark-df`, `llama-cpp-python`, `loguru`, `pydantic-settings`, `pyarrow`, `google-cloud-storage`, `google-auth`, `requests`, `cloud-sql-python-connector`, `pg8000`, `psutil`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-grpc`, `opentelemetry-instrumentation-requests`.

**Fix:**
```toml
"pandas>=2.0.0,<3.0.0",
"cuallee>=0.9.0,<1.0.0",
"pyarrow>=22.0.0,<23.0.0",
"pydantic-settings>=2.11.0,<3.0.0",
"google-cloud-storage>=2.0,<3.0",
"cloud-sql-python-connector[pg8000]>=1.0,<2.0",
```

---

### [MEDIUM] 18+ source modules have no corresponding test file

**Category:** Test Coverage
**Affected:** `main.py`, `analyze.py`, `app/profiling.py`, `app/config/settings.py`, `app/config/database_config.py`, `app/di/container.py`, `app/service/etcd_service.py`, `app/interfaces/`, `app/utils/logger.py`, `app/telemetry.py`, `app/llm/rules_bank_loader.py`
**Impact:** Regressions in the profiling engine, credential resolution, database connection, and CLI parsing go undetected. The profiling layer (`app/profiling.py` at 1040 lines) is the largest and most complex module and has no unit tests.
**Effort:** L — 3–5 days

| Untested module | Risk |
|---|---|
| `app/profiling.py` | HIGH — core 1040-line DAMA pipeline |
| `analyze.py` | HIGH — DB write path, LLM integration |
| `main.py` | MEDIUM — integration tests in `test_job_reporter.py` cover wiring only |
| `app/service/etcd_service.py` | MEDIUM — credential resolution |
| `app/di/container.py` | MEDIUM — DI wiring |
| `app/telemetry.py` | LOW — OTEL wrapper |
| `app/config/settings.py` | LOW — Pydantic model |
| `app/llm/rules_bank_loader.py` | LOW — JSON loader |

> Note: The new `app/reporting/` module is well-tested. `test_backlog_metrics.py` (652 lines) substantially increases coverage of the analyze/DB write paths.

---

### [MEDIUM] `sample_fraction` CLI argument has no range validation

**Category:** Reliability
**Affected:** `app/di/container.py:44`, `app/config/settings.py:59`
**Impact:** `--sample_fraction 0` silently produces an empty DataFrame and meaningless profiling results. `--sample_fraction 2.0` is accepted but triggers undefined Spark behavior.
**Effort:** XS — 20 minutes

**Fix:**
```python
# In CLIArgs (app/config/settings.py):
from pydantic import field_validator

class CLIArgs(BaseModel):
    sample_fraction: float

    @field_validator("sample_fraction")
    @classmethod
    def validate_fraction(cls, v: float) -> float:
        if not (0.0 < v <= 1.0):
            raise ValueError(f"sample_fraction must be in (0.0, 1.0], got {v}")
        return v
```

---

### [MEDIUM] Circular import acknowledged but unresolved — type constants duplicated

**Category:** Architecture
**Affected:** `app/llm/prompt_builder.py:22`, `app/profiling.py:43–46`
**Impact:** `_NUMERIC_TYPES`, `_FLOAT_TYPES`, `_DATE_TYPES`, `_STRING_TYPES` are copy-pasted across two files. Any change to the type set must be made in two places; a drift between the two definitions would cause silent classification mismatches between the profiling and the LLM prompt.
**Effort:** S — 1 hour

**Fix:**
```python
# Create app/profiling_types.py:
NUMERIC_TYPES = {"int", "bigint", "long", "double", "float", "decimal", "integer", "short", "tinyint"}
FLOAT_TYPES   = {"float", "double"}
DATE_TYPES    = {"date", "timestamp"}
STRING_TYPES  = {"string"}
# Both profiling.py and prompt_builder.py import from app/profiling_types
```

---

### [MEDIUM] `k8s/Dockerfile` is a duplicate of the Ollama image definition

**Category:** Maintainability / Debt
**Affected:** `k8s/Dockerfile`, historically `Dockerfile` (Ollama stage removed in recent refactor)
**Impact:** The `k8s/Dockerfile` is now the sole owner of the Ollama image definition but is not referenced by the CI pipeline — the CI only builds the root `Dockerfile`. Any version pin or ENV change must be tracked separately outside of CI.
**Effort:** XS — 30 minutes (consolidate or add to CI)

---

### [MEDIUM] `[tool.uv.dev-dependencies]` is deprecated — uv warns on every command

**Category:** Dependencies / Debt
**Affected:** `pyproject.toml:30–36`
**Impact:** Every `uv run`, `uv sync`, and `uv lock` invocation emits a deprecation warning polluting CI logs.
**Effort:** XS — 10 minutes

**Fix:**
```toml
# Replace:
[tool.uv]
dev-dependencies = [...]

# With:
[dependency-groups]
dev = [
    "pytest>=7.0.0",
    "pytest-cov>=4.0.0",
    "black>=23.0.0",
    "flake8>=6.0.0",
]
```

---

### [MEDIUM] Old class definitions commented out at top of `settings.py`

**Category:** Debt / Code quality
**Affected:** `app/config/settings.py:1–19`
**Impact:** The first 19 lines of the file are an entirely commented-out version of `AppSettings` and `CLIArgs` from an earlier iteration. New contributors will be confused about which definition is active.
**Effort:** XS — 2 minutes

**Fix:**
```python
# Delete lines 1–19 (the entire commented-out block):
"""from datetime import date, datetime
...
    tenant: str"""
```

---

## Low Findings

### [LOW] 5 public functions missing return type annotations

**Category:** Code quality
**Affected:** `app/di/container.py:10` (`parse_arguments`), `main.py:263` (`main`), `analyze.py:112` (`_make_connection`), `scripts/fix_banco_reglas.py:155` (`main`), `app/llm/rule_recommender.py:222` (`load_model`)
**Impact:** Reduces IDE assistance and static analysis effectiveness.
**Effort:** XS — 20 minutes

**Fix:**
```python
def parse_arguments() -> argparse.Namespace: ...
def main() -> int: ...
def _make_connection(db_config) -> pg8000.native.Connection: ...
def load_model(model_path: str) -> "Llama | None": ...
```

---

### [LOW] `requires-python = ">=3.11,<3.12"` overly restrictive

**Category:** Dependencies
**Affected:** `pyproject.toml:6`
**Impact:** Blocks Python 3.12 and 3.13. No 3.11-specific API is used in the codebase.
**Effort:** XS — 10 minutes (relax to `>=3.11,<4.0`)

---

### [LOW] Scripts use `print()` inconsistently — `loguru` logger available

**Category:** Code quality
**Affected:** `scripts/fix_banco_reglas.py` (16 calls), `scripts/check_db.py` (5 calls)
**Impact:** Script output bypasses the structured log format and level configuration.
**Effort:** XS — per file

---

### [LOW] Hardcoded GCP numeric project ID in CI YAML

**Category:** Config / Portability
**Affected:** `.github/workflows/ci.yaml:55`
**Impact:** `projects/491988234394/...` — fails silently in forks or environment copies.
**Effort:** XS — 15 minutes (move to GitHub environment variable)

---

### [LOW] `tests/t.txt` scratch file accidentally committed

**Category:** Hygiene
**Affected:** `tests/t.txt`
**Impact:** Contains a shell command (`uv run pytest tests/ -v ...`) suggesting it was a developer scratch file. Noise for contributors.
**Effort:** XS — 2 minutes

**Fix:**
```bash
git rm tests/t.txt
```

---

### [LOW] `container.py` help text still references deprecated `deequ` library

**Category:** Documentation / Debt
**Affected:** `app/di/container.py:19–33`
**Impact:** The `--epilog` help block references `com.amazon.deequ:deequ:2.0.3-spark-3.3` and `data_profiling_production.py`, both replaced by Cuallee and the current `main.py`. Confuses new users running `--help`.
**Effort:** XS — 10 minutes (rewrite epilog to reflect current usage)

---

## Technical Debt Register

| # | Title | Severity | Category | File | Effort | Sprint |
|---|---|---|---|---|---|---|
| 1 | `.env` credentials in git history | CRITICAL | Security | `.env` | S | **Immediate** |
| 2 | `DB_IAM_USER` no-fallback crash | HIGH | Reliability | `analyze.py:130,168`, `profiling.py:187` | XS | **Immediate** |
| 3 | CI `:latest` fix is a no-op | HIGH | Reliability | `.github/workflows/ci.yaml:70` | XS | **Immediate** |
| 4 | `ollama:latest` non-deterministic | HIGH | Build | `k8s/Dockerfile:1` | XS | **Immediate** |
| 5 | `USER root` + `pip` in Dockerfile | HIGH | Security | `Dockerfile:8–14` | S | Current sprint |
| 6 | 12 unpinned core dependencies | MEDIUM | Dependencies | `pyproject.toml` | S | Current sprint |
| 7 | 18+ untested modules | MEDIUM | Coverage | `app/profiling.py`, `analyze.py`, etc. | L | Next sprint |
| 8 | `sample_fraction` no validation | MEDIUM | Reliability | `app/di/container.py:44` | XS | Current sprint |
| 9 | Circular import / type constants | MEDIUM | Architecture | `app/llm/prompt_builder.py:22` | S | Next sprint |
| 10 | `k8s/Dockerfile` unmanaged duplicate | MEDIUM | Maintainability | `k8s/Dockerfile` | XS | Current sprint |
| 11 | Deprecated `uv.dev-dependencies` | MEDIUM | Dependencies | `pyproject.toml:30` | XS | Current sprint |
| 12 | Commented-out code in settings.py | MEDIUM | Debt | `app/config/settings.py:1–19` | XS | Current sprint |
| 13 | Missing return type annotations | LOW | Code quality | multiple | XS | Backlog |
| 14 | Python `<3.12` constraint | LOW | Dependencies | `pyproject.toml:6` | XS | Backlog |
| 15 | Scripts using `print()` | LOW | Code quality | `scripts/*.py` | XS | Backlog |
| 16 | Hardcoded GCP project number in CI | LOW | Config | `.github/workflows/ci.yaml:55` | XS | Backlog |
| 17 | `tests/t.txt` committed | LOW | Hygiene | `tests/t.txt` | XS | **Immediate** |
| 18 | `container.py` outdated help text | LOW | Documentation | `app/di/container.py:19` | XS | Backlog |

---

## Security Findings Summary

### Authentication & Secrets
- **`.env` with production credentials committed to git history** — **CRITICAL** — See finding above. Rotate all passwords immediately.
- `DB_IAM_USER` used via `os.environ[]` (no default) — crash risk but not a secret exposure. **HIGH**
- GCP Workload Identity Federation used in CI (no long-lived service account keys). ✅
- No hardcoded credentials in Python source code. ✅

### Container Security
- `USER root` during `pip install` build stage — supply-chain risk. **HIGH**
- `ollama/ollama:latest` — non-deterministic, supply chain risk. **HIGH**

### CI/CD Security
- Real test gate added since previous audit — tests now run before build. ✅
- CI `:latest` tag overwritten from all branches (fix attempted but still broken). **HIGH**
- GCP numeric project ID hardcoded in CI YAML. **LOW**

### Injection Risks
- `load_source_data()` interpolates `source_table` (from CLI) directly into a JDBC query string (`f"(SELECT * FROM {source_table} TABLESAMPLE ...)`). This is an internal trusted tool, but the input is user-controlled. For a CLI tool used only internally, risk is LOW; document the trust boundary.
- `_query_partition_bounds()` quotes identifiers with `"..."` in the f-string SQL — mitigates SQL injection for identifiers. ✅
- No `eval()`, `exec()`, or `pickle.loads()` in application code. ✅
- No template injection or SSRF risks detected. ✅

### Dependency Security
- `etcd3==0.12.0` is pinned — last release was 2019; the library is unmaintained. **INFO** — consider `python-etcd3` or `etcd3gw`.

---

## Test Coverage Analysis

| Metric | Value |
|---|---|
| Source files | 22 (app/ + entry points + scripts) |
| Test files | 7 |
| Source:test ratio | 3.1:1 |
| Untested modules | 18 |
| Test framework | pytest + pytest-cov |
| Spark fixture | session-scoped (conftest.py) |

| Module | Has Tests | Risk if Untested |
|---|---|---|
| `app/profiling.py` | ⚠️ partial (`test_profiling_autodiagnosis_session.py`) | HIGH |
| `analyze.py` | ⚠️ partial (`test_autodiagnosis_write_e2e.py`, `test_backlog_metrics.py`) | MEDIUM |
| `main.py` | ⚠️ wiring only (`test_job_reporter.py:TestMainIntegration`) | MEDIUM |
| `app/reporting/auth.py` | ✅ `test_job_reporter.py` | — |
| `app/reporting/client.py` | ✅ `test_job_reporter.py` | — |
| `app/reporting/reporter.py` | ✅ `test_job_reporter.py` | — |
| `app/llm/rule_recommender.py` | ✅ `test_llm_server.py` | — |
| `app/llm/prompt_builder.py` | ✅ `test_rules_suggestion.py` | — |
| `app/llm/rules_bank_loader.py` | ⚠️ indirect | LOW |
| `app/service/etcd_service.py` | ❌ | MEDIUM |
| `app/di/container.py` | ❌ | MEDIUM |
| `app/telemetry.py` | ❌ | LOW |
| `app/config/settings.py` | ❌ | LOW |
| `app/config/database_config.py` | ❌ | LOW |
| `app/utils/logger.py` | ❌ | INFO |

---

## Dependency Audit

### `pyproject.toml`

| Package | Constraint | Status | Notes |
|---|---|---|---|
| `pyspark` | `==3.5.7` | ✅ Pinned | Matches Dockerfile base `spark:3.5.7` — mismatch resolved |
| `pandas` | `>=2.0.0` | ⚠️ Unpinned | Add `<3.0.0` ceiling |
| `cuallee` | `>=0.9.0` | ⚠️ Unpinned | Add `<1.0.0` ceiling |
| `etcd3` | `==0.12.0` | 🔴 Outdated | Last release 2019; consider `python-etcd3` |
| `injector` | `>=0.22.0` | ⚠️ Unpinned | Stable; pin `<1.0.0` |
| `loguru` | `>=0.7.3` | ⚠️ Unpinned | Stable; pin `<1.0.0` |
| `pydantic-settings` | `>=2.11.0` | ⚠️ Unpinned | Active development; pin minor |
| `pyarrow` | `>=22.0.0` | ⚠️ Unpinned | Major version changes frequently |
| `google-cloud-storage` | `>=2.0` | ⚠️ Unpinned | Pin minor |
| `cloud-sql-python-connector[pg8000]` | `>=1.0` | ⚠️ Unpinned | Pin minor |
| `pg8000` | `>=1.31.0` | ⚠️ Unpinned | Pin minor |
| `psutil` | `>=5.9.0` | ⚠️ Unpinned | Pin minor |
| `llama-cpp-python` | `>=0.3.0` | 🔒 Optional | Requires C++ compiler; conditionally needed |
| `soda-core-spark-df` | `>=3.5.0` | 🔒 Optional | May have compatibility issues with newer pyspark |
| `opentelemetry-*` | `>=1.25.0` | ⚠️ Unpinned | Stable API; pin to minor |

---

## Architecture Assessment

**Coupling:** The type constants duplication between `prompt_builder.py` and `profiling.py` remains the sole coupling smell. The comment at `prompt_builder.py:22` correctly identifies the root cause (circular import); extracting `app/profiling_types.py` resolves it cleanly.

**Cohesion:** `analyze.py` (616 lines, 10 functions) remains slightly overloaded — DB connection, credential resolution, query execution, and result persistence all live there — but it is a standalone script, not a library module, so the coupling is acceptable at current scale.

**Abstraction gaps:** Business logic is well separated from infrastructure. The new `app/reporting/` module (auth, client, reporter) is an excellent example of clean layering: three focused classes, injected at the boundary, with comprehensive mocks in tests.

**Pattern consistency:** The DI container (`injector`) is used in `main.py` but `analyze.py` still manually wires dependencies via `argparse` + `Injector` hybrid. This is a minor inconsistency.

**Scalability:** `banco_reglas.json` is loaded and filtered on every `build_prompt()` call (a file read on the hot path). At low frequency this is fine; for batch or high-frequency use, cache it at startup.

**Operational:** `_ResourceTracker` in `main.py` provides excellent pod sizing telemetry. The new `TokenManager` + `app/reporting/reporter.py` pipeline for job cost reporting is well-designed and non-fatal on error. Missing: structured log fields (`run_id`, `source_id`) on every log line would improve tracing.

---

## Infrastructure & Config Risks

### `Dockerfile`

| Risk | Severity | Detail |
|---|---|---|
| `USER root` during `pip install` | HIGH | Packages install and run post-install scripts as UID 0 |
| `uv pip compile` bypasses `uv.lock` | MEDIUM | Each build resolves fresh versions instead of using pinned lock |
| No `HEALTHCHECK` instruction | INFO | Add `HEALTHCHECK` for use in docker-compose and compose-based dev |

### `k8s/Dockerfile`

| Risk | Severity | Detail |
|---|---|---|
| `FROM ollama/ollama:latest` | HIGH | Non-deterministic, supply chain risk |
| Not built by CI | MEDIUM | Version updates require manual build outside CI pipeline |

### `.github/workflows/ci.yaml`

| Risk | Severity | Detail |
|---|---|---|
| CI `:latest` fix is a no-op — both branches use `blooprod` | HIGH | Any branch can overwrite production image |
| Hardcoded project number `491988234394` | LOW | Move to GitHub environment variable |
| `ubuntu-latest` runner | INFO | Pin to `ubuntu-24.04` for reproducibility |

### `k8s/deployment.yaml`

| Risk | Severity | Detail |
|---|---|---|
| `readinessProbe` greps for `gemma4` in `/api/ps` | INFO | Will fail if model name changes |
| Spot node toleration | INFO | GPU pods may be preempted; OLLAMA_KEEP_ALIVE=-1 mitigates |
| Resource limits defined (CPU/memory/GPU) | ✅ | Well-configured resource bounds |

---

## Documentation Gaps

| Component | Gap |
|---|---|
| `app/di/container.py` | `--epilog` help text references removed `deequ` library and old script name |
| `app/config/settings.py` | Lines 1–19 are dead commented-out code |
| `README.md` | Still absent — no documented setup, env vars, or k8s deployment guide |
| `analyze.py` | `_failed_count_from_profiling`, `_fetch_failed_samples` have no docstrings |
| `app/profiling.py` | `_compute_statistics` (245 lines) has minimal inline documentation for its 4-action Spark pattern |

> **README absence remains a significant gap.** There is no documented way to run the project locally, configure environment variables, or understand the k8s deployment model.

---

## Regression Report

### Resolved since 2026-05-20
1. **[CRITICAL]** CI pipeline deployed without running tests → real tests now run (`uv run pytest tests/ -m "not e2e"`)
2. **[CRITICAL]** Dockerfile PySpark/Spark version mismatch → `pyspark==3.5.7` now matches `spark:3.5.7-java17-python3`
3. **[CRITICAL]** `autodiagnosis_details` table missing from schema → fully defined in `db/schema.sql` with indexes and FK constraint
4. **[MEDIUM]** `temp.py` orphaned artifact → deleted

### New since 2026-05-20
1. **[CRITICAL]** `.env` file with plaintext DB credentials confirmed tracked in git history
2. **[HIGH]** CI `:latest` tag fix attempted but implemented incorrectly (both branches now use `blooprod` and tag `:latest`)
3. **[MEDIUM]** Commented-out old class definitions at top of `settings.py`
4. **[LOW]** `tests/t.txt` scratch file committed
5. **[LOW]** `container.py` help text references deprecated `deequ` library

### Persistent (unchanged since 2026-05-20)
1. **[HIGH]** `DB_IAM_USER` no-fallback crash
2. **[HIGH]** `ollama/ollama:latest` non-deterministic image
3. **[HIGH]** `USER root` during Dockerfile build
4. **[MEDIUM]** 12+ unpinned core dependencies
5. **[MEDIUM]** Low test coverage on core modules
6. **[MEDIUM]** `sample_fraction` no range validation
7. **[MEDIUM]** Circular import / type constants duplication
8. **[MEDIUM]** `k8s/Dockerfile` unmanaged duplicate
9. **[MEDIUM]** `[tool.uv.dev-dependencies]` deprecated syntax
10. **[LOW]** Missing return type annotations
11. **[LOW]** Python `<3.12` constraint
12. **[LOW]** Scripts using `print()`
13. **[LOW]** Hardcoded GCP project number

---

## Remediation Roadmap

### 🚨 Immediate (before next commit to any branch)
1. **Rotate all DB credentials in `.env`** — the sandbox and production passwords are in git history
2. **Remove `.env` from git history** — `git filter-repo --path .env --invert-paths` then force-push
3. **Fix CI `:latest` no-op** — `.github/workflows/ci.yaml:70` — XS (the else branch must use `bloodev-proci`)
4. **Delete `tests/t.txt`** — `git rm tests/t.txt` — XS
5. **Fix `DB_IAM_USER` fallback** — `analyze.py:130,168`, `profiling.py:187` — XS

### 📅 This sprint
6. **Pin `ollama/ollama` to explicit version** — `k8s/Dockerfile:1` — XS
7. **Fix Dockerfile: drop root + use `uv sync --frozen`** — `Dockerfile:8–16` — S
8. **Add upper bounds to 12 unpinned core dependencies** — `pyproject.toml` — S
9. **Add `sample_fraction` validator** — `app/config/settings.py` — XS
10. **Delete commented-out code in `settings.py`** — `app/config/settings.py:1–19` — XS
11. **Migrate `[tool.uv.dev-dependencies]` to `[dependency-groups]`** — `pyproject.toml:30` — XS
12. **Add `k8s/Dockerfile` build to CI or remove the file** — XS

### 🗓️ Next sprint
13. **Write tests for `app/profiling.py`** Layer 1–3 statistics pipeline — L
14. **Write tests for `app/service/etcd_service.py`** and `app/di/container.py` — M
15. **Extract `app/profiling_types.py`** to resolve circular import — S
16. **Create `README.md`** with setup, env vars, and k8s deployment guide — M
17. **Update `container.py` help text** to reference current Cuallee/main.py — XS

### 🔮 Backlog
18. Add return type annotations to 5 untyped functions — XS
19. Relax Python version constraint to `>=3.11,<4.0` — XS
20. Cache `banco_reglas.json` at startup — S
21. Add structured log fields (`run_id`, `source_id`) to all log lines — M
22. Evaluate replacing `etcd3==0.12.0` (unmaintained since 2019) — M
23. Replace `print()` in scripts with `loguru` logger — XS
24. Move GCP project ID to GitHub environment variable — XS

---

## INFO Findings

### [INFO] New `app/reporting/` module is well-tested

The `app/reporting/` module (auth, client, reporter) added since the last audit has 19 test cases covering the happy path, error propagation, retry logic, token validation, and the REPORTING_ENABLED kill switch. This is a model of how the rest of the codebase should be tested.

### [INFO] `test_backlog_metrics.py` (652 lines) substantially improves DB write path coverage

The new backlog metrics test file tests SQL write paths that were previously completely uncovered. This is meaningful progress toward the test coverage goal.

---

## Scan Metadata

| Field | Value |
|---|---|
| Scan timestamp | 2026-05-29T16:32:04Z |
| Source files scanned | 22 Python files (app/ + entry points + scripts) |
| Infra files scanned | `Dockerfile`, `k8s/Dockerfile`, `k8s/deployment.yaml`, `k8s/argo.yaml`, `k8s/service.yaml` |
| Config files scanned | `.github/workflows/ci.yaml`, `pyproject.toml`, `.gitignore`, `db/schema.sql` |
| Patterns searched | Secrets/credentials, `os.environ[`, bare `except:`, debug prints, commented code, untyped functions, `latest` tags, `USER root`, unpinned deps, SQL injection patterns, tracked `.env` files |
| Previous audit | `docs/AUDIT_LATEST.md` (2026-05-20) |
| Audit tool | /auditproject — Claude Code |
