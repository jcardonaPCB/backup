# BlooQuality Remediation — Architecture Reference

> **Generated:** 2026-05-22T00:00:00  
> **Last updated:** 2026-06-23 — O(f) remediation flow, single-scan read, GCS Diagnosis Registry, Exposure A upsert write path.  
> **Scanned files:** 23 files
> **Generator:** /drawthis — Claude Code

## Project Overview

BlooQuality Remediation is a PySpark-based batch job that diagnoses and fixes data quality issues in PostgreSQL databases. The system reads a declarative JSON rules configuration, loads source tables via Spark JDBC, applies configurable diagnostic predicates to identify non-conformant records, and then applies remediation rules (SQL expressions, custom Python functions, or generative AI calls) to produce corrected values. Each run produces a versioned remediated table alongside audit and metrics records written back to PostgreSQL. The application is packaged as a Docker image and deployed on GCP, invoked as a Spark job via `spark-submit`.

## High-Level System Architecture

```mermaid
graph TB
    subgraph Inputs
        CLI["CLI / spark-submit\n--path, --tenant\n--source-schema, --target-schema"]
        CFG["Rules Config\nrules.json (local)\ngs://bucket/rules.json (GCS)"]
    end

    subgraph "Config Sources"
        ETCD["etcd3\nport: 2379\n/blooquality/config_db/{tenant}"]
        GCS["Google Cloud Storage\ngs://internal-infrab/..."]
    end

    subgraph "Application (PySpark)"
        MAIN["main.py\nOrchestrator"]
        DI["DI Container\n(injector)"]
        SPARK["SparkService\nJDBC read/write"]
        REMEDIATOR["DataRemediator"]
        METRICS["MetricsCalculator"]
        VERSIONING["TableVersionManager"]
        AI["AIFunctions\n(Vertex AI)"]
        PYTHON["CustomFunctions\n(PYTHON_FUN)"]
        UDF["UDF: AddressValidator\n(es_direccion_valida\nremediar_direccion)"]
    end

    subgraph "External Services"
        VERTEX["Vertex AI\ngemini-2.0-flash"]
        PG_SRC["PostgreSQL Source DB\n(tenant_data schema)"]
        PG_TGT["PostgreSQL Target DB\n(bq_results schema)"]
        AR["GCP Artifact Registry\nus-east1-docker.pkg.dev"]
    end

    subgraph "Output Tables (bq_results)"
        RC["r_control\n(run summary)"]
        REM["remediation\n(audit trail)"]
        RMD["r_metrics_detail\n(metrics by rule/column/source)"]
        VER["bq_versioned_tables\n.{table}_fixed\n(canonical upsert — O(f))"]
        AI_REM["ai_remediation\n(AI suggestions)"]
    end

    subgraph "GCS Diagnosis Registry"
        DIAG_DATA["gs://internal-infrab/quality/\ndiagnosis-findings/{table}/data/\n(df_bad Parquet — f rows)"]
        DIAG_MFT["gs://internal-infrab/quality/\ndiagnosis-findings/{table}/_manifest.json\n(status: pending → remediated)"]
    end

    subgraph "CI/CD"
        GH["GitHub Actions\nci.yaml"]
    end

    CLI --> MAIN
    CFG --> DI
    DI -- "auto-detect gs:// or local" --> MAIN
    GCS -- "download rules.json" --> DI
    ETCD -- "DB credentials JSON" --> SPARK
    MAIN --> DI
    DI --> SPARK
    DI --> REMEDIATOR
    REMEDIATOR --> SPARK
    REMEDIATOR --> METRICS
    REMEDIATOR --> VERSIONING
    REMEDIATOR --> AI
    REMEDIATOR --> PYTHON
    REMEDIATOR --> UDF
    AI -- "HTTP / gRPC" --> VERTEX
    SPARK -- "JDBC read" --> PG_SRC
    SPARK -- "JDBC write" --> PG_TGT
    METRICS --> RC
    METRICS --> RMD
    REMEDIATOR --> REM
    VERSIONING --> VER
    AI --> AI_REM
    MAIN -- "upload output.json" --> GCS
    MAIN -- "flag manifest remediated" --> DIAG_MFT
    REMEDIATOR -- "write df_bad + manifest (pending)" --> DIAG_DATA
    REMEDIATOR -- "read df_bad on resume" --> DIAG_DATA
    GH -- "docker build+push" --> AR
```

## Data Flow Diagram

```mermaid
sequenceDiagram
    participant CLI as spark-submit CLI
    participant DI as DI Container
    participant ETCD as etcd3
    participant GCS as Google Cloud Storage
    participant SPARK as SparkService (JDBC)
    participant PG_SRC as PostgreSQL Source
    participant REM as DataRemediator
    participant AI as Vertex AI
    participant PG_TGT as PostgreSQL Target

    CLI->>DI: parse args (--path, --tenant, ...)
    DI->>ETCD: GET /blooquality/config_db/{tenant}
    ETCD-->>DI: DatabaseConfig JSON (host, port, db, user, pass)
    DI->>GCS: download rules.json (if gs:// path)
    GCS-->>DI: AppConfig (rules, sources, imported)
    Note over DI: Injector wires SparkService, ConfigProvider, CLIArgs

    loop For each source in config.sources
        CLI->>REM: run_complete_remediation(source_id, run_id)

        Note over REM,GCS: Step 1 — pre-check GCS diagnosis registry
        REM->>GCS: GET diagnosis-findings/{table}/_manifest.json
        alt manifest status == "pending" (resume interrupted run)
            GCS-->>REM: df_bad loaded from Parquet (skip JDBC scan)
        else fresh diagnosis
            REM->>SPARK: read_table_single_scan(source_table) [lazy — 1 JDBC scan]
            Note over REM: apply_diagnostic_rules → SQL WHERE clause (lazy)
            REM->>SPARK: spark.sql(WHERE diagnostic predicates) → df_bad
            Note over REM: df_bad.persist() + count() — triggers the single JDBC scan
            SPARK->>PG_SRC: 1× full sequential scan (not N hash-bucket scans)
            PG_SRC-->>SPARK: f non-compliant rows cached as df_bad
            REM->>GCS: write df_bad Parquet + _manifest.json (status=pending)
        end
        Note over REM: Source lineage dropped — peak memory = O(f), not O(N)

        Note over REM: apply_remediation_rules on df_bad (f rows) → df_audit
        REM->>SPARK: spark.sql(SELECT pk, col, old_val, new_val FROM df_bad)
        SPARK-->>REM: df_audit (f × rules rows)

        opt PYTHON_FUN rules exist
            REM->>REM: CustomFunctions.check_field_duplicates(df_bad)
        end

        opt AI_FUN rules exist
            REM->>SPARK: read_table(bq_audited_tables.{table}_audited)
            SPARK->>PG_SRC: JDBC SELECT invalid values
            PG_SRC-->>SPARK: invalid value rows
            REM->>AI: Vertex AI generate_content(prompt + invalid values)
            AI-->>REM: JSON {remediations:[{original, corrected, reason}]}
        end

        Note over REM: _build_corrected_df(df_bad, df_audit) → df_corr (f rows, lazy)
        Note over REM: df_audit.persist() — pin before writes
        Note over REM: upsert_remediated_table(df_corr) — triggers df_corr → reads df_bad
        REM->>SPARK: write df_corr to {table}_fixed_staging (overwrite)
        SPARK->>PG_TGT: JDBC overwrite staging (f rows)
        REM->>PG_TGT: INSERT INTO {table}_fixed … ON CONFLICT (pk) DO UPDATE
        REM->>PG_TGT: DROP TABLE {table}_fixed_staging
        Note over REM: df_bad.unpersist() — df_corr materialized; f-row subset freed

        REM->>SPARK: write r_control, remediation, r_metrics_detail (from df_audit)
        SPARK->>PG_TGT: JDBC append audit + metrics rows
        Note over REM: df_audit.unpersist() — all writes done; executors freed
    end

    REM-->>CLI: results[] with success_rate, counts
    CLI->>GCS: upload output.json to gs://internal-infrab/quality/process-output/{run_id}/
    CLI->>GCS: update diagnosis-findings/{table}/_manifest.json (status=remediated)
```

## Module / Package Dependency Graph

```mermaid
graph LR
    subgraph "Entry Point"
        MAIN["main.py"]
    end

    subgraph "DI / Config"
        DI["app/di/container.py\nAppModule"]
        SETTINGS["app/config/settings.py\nAppSettings / CLIArgs"]
        DTO["app/dto/app_dto.py\nAppConfig / Rule / Source / Field"]
    end

    subgraph "Interfaces"
        ICFG["app/interfaces/config_provider.py"]
        IDBCFG["app/interfaces/database_config_provider.py"]
    end

    subgraph "Services"
        SPARK["app/service/spark.py\nSparkService"]
        ETCD["app/service/etcd_service.py\nEtcdService"]
        GCS_P["app/service/gcs_config_provider.py\nGCSConfigProvider"]
        LOCAL_P["app/service/local_config_provider.py\nLocalConfigProvider"]
        DBCFG["app/config/database_config.py\nDatabaseConfig"]
    end

    subgraph "Core Engine"
        REM["app/remediation.py\nDataRemediator"]
        METRICS["app/metrics.py\nMetricsCalculator"]
        VER["app/versioning.py\nTableVersionManager"]
    end

    subgraph "Functions"
        AI["app/services/ai_functions.py\nAIFunctions"]
        CUSTOM["app/services/custom_functions.py\nCustomFunctions"]
        UDF["app/services/udf_functions.py\nUdfValidator"]
        ADDR["app/address_validator.py\nAddressValidator"]
    end

    subgraph "Utilities"
        LOG["app/utils/app_logger.py\nlogger"]
    end

    subgraph "External Libraries"
        PYSPARK["pyspark>=4.0"]
        INJECTOR["injector"]
        PYDANTIC["pydantic-settings"]
        ETCD3["etcd3"]
        GCS_LIB["google-cloud-storage"]
        VERTEX["google-cloud-aiplatform\n(vertexai)"]
        PSYCOPG2["psycopg2-binary"]
        LOGURU["loguru"]
    end

    MAIN --> DI
    MAIN --> REM
    MAIN --> SPARK
    MAIN --> ICFG
    MAIN --> SETTINGS
    MAIN --> LOG

    DI --> SETTINGS
    DI --> ICFG
    DI --> IDBCFG
    DI --> ETCD
    DI --> GCS_P
    DI --> LOCAL_P

    ETCD --> IDBCFG
    ETCD --> DBCFG
    ETCD --> SETTINGS
    ETCD --> ETCD3

    GCS_P --> ICFG
    GCS_P --> DTO
    GCS_P --> GCS_LIB


    SPARK --> IDBCFG
    SPARK --> SETTINGS
    SPARK --> PYSPARK
    SPARK --> PSYCOPG2

    REM --> SPARK
    REM --> DTO
    REM --> METRICS
    REM --> VER
    REM --> AI
    REM --> CUSTOM
    REM --> UDF

    METRICS --> SPARK
    VER --> SPARK

    AI --> VERTEX
    UDF --> ADDR

    SETTINGS --> PYDANTIC
    DI --> INJECTOR
    LOG --> LOGURU
```

## Database / Data Model

```mermaid
erDiagram
    r_control {
        UUID run_id PK
        TIMESTAMP timestamp
        TEXT source_table
        TEXT versioned_table
        INT total_records
        INT records_needing_remediation
        INT total_transformed
        INT total_failed
        DECIMAL success_rate
        INT missing_values_count
        DECIMAL missing_values_percent
        INT duplicate_count
        DECIMAL duplicate_percent
        JSONB numeric_stats
        DECIMAL sample_fraction
        INT execution_time_seconds
    }

    remediation {
        SERIAL id PK
        UUID run_id FK
        TEXT rule_id
        TEXT column_name
        TEXT source
        TEXT original_pk
        TEXT old_value
        TEXT new_value
    }

    r_metrics_detail {
        SERIAL id PK
        UUID run_id FK
        TEXT metric_type
        TEXT dimension_value
        INT total_records
        INT total_success
        INT total_failed
        DECIMAL success_rate
        JSONB additional_metrics
    }

    r_control ||--o{ remediation : "run_id"
    r_control ||--o{ r_metrics_detail : "run_id"
```

## Infrastructure & Deployment

```mermaid
graph TB
    subgraph "GitHub"
        CODE["Source Code\n(master / develop)"]
        GHA["GitHub Actions\n.github/workflows/ci.yaml"]
    end

    subgraph "GCP - Development (bloodev-proci)"
        AR_DEV["Artifact Registry\nus-east1-docker.pkg.dev/bloodev-proci/blooquality/remediation:{sha7}"]
    end

    subgraph "GCP - Production (blooprod)"
        AR_PROD["Artifact Registry\nus-east1-docker.pkg.dev/blooprod/blooquality/remediation:{sha7}"]
    end

    subgraph "Docker Image"
        BASE["spark:4.0.1-java21-python3"]
        IVY["ivy.xml → JARs pre-fetched\n(postgres-socket-factory, postgresql, commons-logging)"]
        APP["app/ + main.py"]
    end

    subgraph "Runtime"
        SPARK_RUNTIME["Spark Runtime\n(spark-submit invocation)"]
        K8S["Kubernetes Executor\n(spark.kubernetes.executor.deleteOnTermination=true)"]
    end

    subgraph "GCP Services"
        GCS_STORE["GCS Bucket\ninternal-infrab\n/quality/process-output/{run_id}/output.json"]
        ETCD_SVC["etcd3 cluster\nport 2379\n(DB config store)"]
        VERTEX_AI["Vertex AI\nGemini 2.0 Flash"]
        CLOUD_SQL["Cloud SQL (PostgreSQL)\n(via Cloud SQL Socket Factory)"]
        WIF["Workload Identity Federation\nprojects/491988234394/..."]
    end

    CODE -- "push to master/develop" --> GHA
    GHA -- "Workload Identity Federation" --> WIF
    WIF --> AR_DEV
    WIF --> AR_PROD
    GHA -- "develop branch" --> AR_DEV
    GHA -- "master branch" --> AR_PROD
    BASE --> IVY
    IVY --> APP
    APP --> SPARK_RUNTIME
    SPARK_RUNTIME --> K8S
    SPARK_RUNTIME --> ETCD_SVC
    SPARK_RUNTIME --> GCS_STORE
    SPARK_RUNTIME --> VERTEX_AI
    SPARK_RUNTIME --> CLOUD_SQL
```

## Environment Variables Reference

| Variable | Component | Default | Description |
|---|---|---|---|
| `ETCD_HOST` | `AppSettings` / `EtcdService` | *(required)* | Hostname of the etcd3 server |
| `ETCD_PORT` | `AppSettings` / `EtcdService` | `2379` | Port of the etcd3 server |
| `ETCD_USER` | `AppSettings` / `EtcdService` | `None` | etcd authentication username (optional) |
| `ETCD_PASS` | `AppSettings` / `EtcdService` | `None` | etcd authentication password (optional) |
| `DB_IAM_USER` | `AppSettings` / `SparkService` | `None` | GCP IAM service-account email for Cloud SQL IAM auth |
| `CONFIG_SOURCE` | `AppModule` (DI) | *(auto-detect)* | Force config provider: `"gcs"` or `"local"` |
| `diagnosis_failed_records_bucket` | `DataRemediator` / `main.py` | `gs://internal-infrab/quality/diagnosis-findings` | GCS prefix for diagnosis findings Parquet + `_manifest.json`. Override to isolate environments. |
| `OUTPUT_BUCKET` | `main.py` | *(optional)* | GCS bucket prefix for `output.json` upload. If unset, skips GCS upload and `_flag_diagnosis_remediated`. |
| `READ_PARTITION_SIZE` | `SparkService` | `10000` | Target rows per partition for `read_table_partitioned` (legacy hash-bucket path). Not used by `read_table_single_scan`. |
| `WRITE_PARTITIONS` | `SparkService` | `16` | Number of Spark partitions for `read_table_single_scan` and `write_table` (parallel JDBC connections). |
| `SHUFFLE_PARTITIONS` | `SparkService` | `64` | `spark.sql.shuffle.partitions` — AQE further coalesces small partitions. |
| `JAVA_HOME` | Runtime | *(required)* | Path to JDK 17 |
| `HADOOP_HOME` | Runtime (Windows) | *(required on Windows)* | Path to Hadoop folder with `winutils.exe` |
| `SPARK_HOME` | Runtime | *(auto-detected)* | Path to PySpark installation |

## Component Descriptions

### main.py — Orchestrator

The top-level entry point launched via `spark-submit`. Initialises the DI container, resolves all singletons (Spark session, config provider, CLI args), loads `AppConfig` from the rules file, then iterates over each `Source` calling `DataRemediator.run_complete_remediation()`. After all sources are processed:

1. Prints a compact summary (`_print_summary`).
2. Exports `output.json` locally and uploads to GCS (`_export_detailed_log_to_json` — returns `True` on successful GCS upload).
3. **If the GCS upload succeeded**, calls `_flag_diagnosis_remediated(results)` *(added 2026-06-23)*: for each successfully remediated source, reads its `_manifest.json` from the GCS diagnosis registry and updates `status: "pending"` → `status: "remediated"` with a `remediated_at` timestamp. Non-fatal per-source; job exit code is unaffected.
4. Reports job metrics to the profiling API if no sources failed.

**Inputs:** CLI args (`--path`, `--tenant`, `--source-schema`, `--target-schema`, `--sample-fraction`)  
**Outputs:** `output.json` (local + GCS), diagnosis manifest updates (GCS), log stream, exit code 0/1

### app/di/container.py — DI Container

Uses the `injector` library to wire singletons. `AppModule` parses CLI arguments and decides which `ConfigProvider` implementation to bind (GCS or local) based on either `CONFIG_SOURCE` env var or auto-detecting a `gs://` path prefix. Always binds `EtcdService` as the `DatabaseConfigProvider`.

### app/service/spark.py — SparkService

Initialises a `SparkSession` with the PostgreSQL JDBC driver and the Cloud SQL Socket Factory JAR (pre-fetched via `ivy.xml` in Docker). Fetches `DatabaseConfig` from the injected `DatabaseConfigProvider` (etcd) and builds either a standard JDBC URL or a Cloud SQL IAM URL. Exposes:
- `read_table` — raw JDBC read (optional predicate list for hash-bucket partitioning).
- **`read_table_single_scan`** *(added 2026-06-23)* — **one** JDBC scan + Spark-side `.repartition(N)`. Replaces the N-scan `read_table_partitioned` on the main remediation path. Returns a lazy DataFrame; no Spark action until the caller calls `.count()` or writes.
- `read_table_partitioned` — retained for callers that still need hash-bucket partitioned reads.
- `write_table`, `execute_pg_statement` (psycopg2 direct, for DDL and upserts).

**Key config:** `spark.sql.adaptive.enabled=true`, `spark.sql.shuffle.partitions=64` (AQE auto-coalesces), `spark.kubernetes.executor.deleteOnTermination=true`.

### app/service/etcd_service.py — EtcdService

Connects to etcd3 and fetches the database configuration for a given tenant from key `/blooquality/config_db/{tenant}`. Returns a `DatabaseConfig` Pydantic model. No caching — the app runs once and shuts down.

### app/remediation.py — DataRemediator

Core engine. Implements an **O(f) memory lifecycle** — only the f non-compliant rows are cached in executor memory; the full N-row source is never pinned. For each source:

1. **Pre-check GCS diagnosis registry** (`_load_existing_diagnosis`): if a `_manifest.json` with `status: "pending"` exists for this table, load `df_bad` from the cached GCS Parquet and skip the JDBC scan. Otherwise run fresh diagnosis.
2. **Lazy load** via `read_table_single_scan` (1 JDBC scan, lazy DataFrame). No Spark action yet.
3. **Diagnose**: apply SQL `WHERE` clauses from `DIAGNOSTIC` rules → `df_bad` (f rows). `df_bad.persist(); filtered_count = df_bad.count()` triggers the single JDBC scan and pins only the f non-compliant rows.
4. **Write GCS diagnosis findings**: Parquet at `diagnosis-findings/{table}/data/` + `_manifest.json` (`status: "pending"`). Non-fatal.
5. **Remediate on df_bad only**: build audit DataFrame from `REMEDIATION` rules (`old_value`, `new_value` per column per pk); deduplicate by highest `rule_id`; build `df_corr` via `_build_corrected_df`.
6. **Run FUN rules on df_bad**: `PYTHON_FUN` (duplicate detection), `AI_FUN` (Vertex AI suggestions), `AI_ENRICHMENT` — all scoped to the f-row subset.
7. **Upsert**: `df_audit.persist()` → `upsert_remediated_table(df_corr)` → `df_bad.unpersist()`.
8. **Write audit/metrics**: `r_control`, `remediation`, `r_metrics_detail` → `df_audit.unpersist()`.

**Key methods:** `load_source_data`, `apply_diagnostic_rules`, `apply_remediation_rules`, `_load_existing_diagnosis`, `run_complete_remediation`.

Registers two Spark SQL UDFs: `es_direccion_valida` and `remediar_direccion` (DIAN address rules).

### app/metrics.py — MetricsCalculator

Calculates per-rule, per-column, per-source, and optionally per-distribution metrics from the audit DataFrame. Writes `r_control` (with success rate, missing-value counts, duplicate counts, numeric stats, execution time) and `r_metrics_detail` (multidimensional detail rows). Handles type coercion between Spark and PostgreSQL schemas explicitly to avoid inference issues with `DecimalType`.

### app/versioning.py — TableVersionManager

Manages versioned remediated tables. Contains both the legacy full-copy path and the new O(f) incremental path:

- **`_build_corrected_df(df_bad, df_remediation, source_table, run_id, pk_name)`** *(added 2026-06-23)*: deduplicates the audit (highest `rule_id` per `(pk, column)`), registers `df_bad` and the pivot as temp views (`_corr_source`, `_corr_remediation`), builds a COALESCE SELECT scoped to the f-row subset via `spark.sql(...)`, adds `_remediation_run_id` and `_remediation_timestamp` metadata columns. Returns a **lazy** `df_corr` — no write, no materialization.
- **`upsert_remediated_table(df_corr, source_table, pk_name)`** *(added 2026-06-23)*: writes `df_corr` (f rows) to `{base}_fixed_staging` (overwrite — idempotent on retry), executes `INSERT INTO {base}_fixed … ON CONFLICT (pk) DO UPDATE`, drops staging. Returns `(canonical_table_name, record_count)`. Requires one-time DDL (see 5.4) to seed `{base}_fixed` and its PK constraint.
- **`create_remediated_table`** *(legacy)*: full-copy `_fixed_vN` writer, retained for compare/history use but no longer called on the main remediation path.
- **`parse_table_name`, `print_version_history`**: unchanged utilities.

### app/services/ai_functions.py — AIFunctions

Calls Vertex AI (`vertexai.generative_models.GenerativeModel`) to either diagnose invalid values or suggest corrections. Prompt templates use placeholders (`_FIELD_`, `_TYPE_`, `_SAMPLE_`, `_INVALID_`). Responses are expected as strict JSON; a markdown-block stripper handles common model output variations. Max prompt length: 4000 chars; max sample size: 50 values. Default model: `gemini-2.0-flash`.

### app/services/custom_functions.py — CustomFunctions

Python-native DataFrame operations that cannot be expressed as Spark SQL. Currently implements `check_field_duplicates` — counts unique values that appear more than once in a field, returning a sample of duplicate values for downstream AI remediation.

### app/address_validator.py — AddressValidator

Validates and normalises Colombian postal addresses against DIAN abbreviation standards. Registered as Spark SQL UDFs (`es_direccion_valida`, `remediar_direccion`). Used by `DIAGNOSTIC` and `REMEDIATION` rules with `applicationType="FIELD"`.

### app/config/settings.py — AppSettings / CLIArgs

`AppSettings` uses `pydantic-settings` to read `ETCD_HOST`, `ETCD_PORT`, `ETCD_USER`, `ETCD_PASS`, and `DB_IAM_USER` from `.env` or environment. `CLIArgs` is a plain Pydantic model populated from `argparse` output.

## Optional / Conditional Features

| Feature | Trigger | Notes |
|---|---|---|
| GCS config loading | `--path gs://...` or `CONFIG_SOURCE=gcs` | Requires `google-cloud-storage` and GCP credentials |
| Cloud SQL IAM auth | `db_config.user is None` + `DB_IAM_USER` set | Uses Cloud SQL Socket Factory; disables direct psycopg2 calls |
| AI remediation (`AI_FUN`) | Rule with `applicationType="AI_FUN"` in config | Requires `google-cloud-aiplatform`, Vertex AI API enabled, and `bq_audited_tables.{table}_audited` present in source DB |
| Python custom checks (`PYTHON_FUN`) | Rule with `applicationType="PYTHON_FUN"` | Only `check_field_duplicates` currently implemented |
| Data sampling | `--sample-fraction < 1.0` | Uses `TABLESAMPLE BERNOULLI` — for testing/development only |
| Distribution metrics | `include_distribution=True` in `MetricsCalculator` | Off by default; computes top-10 value frequency and length stats |
| GCS output upload | Always attempted after local `output.json` write | Falls back gracefully if GCS is unavailable |
| GCS Diagnosis Registry | Always attempted; non-fatal on failure | Writes `df_bad` Parquet + `_manifest.json` (`status: "pending"`) after fresh diagnosis. On resume, loads `df_bad` from Parquet, skipping the JDBC scan. Requires `diagnosis_failed_records_bucket` or uses the default bucket. |
| Diagnosis resume | `_manifest.json` with `status: "pending"` found in GCS | Interrupted runs resume from the cached f-row subset without re-scanning the source DB. |
| Diagnosis remediated flag | `output.json` GCS upload succeeds | `_manifest.json` updated to `status: "remediated"`. Subsequent runs trigger fresh diagnosis. |
| Canonical upsert (`{table}_fixed`) | Always (replaces `create_remediated_table` on main path) | Requires one-time DDL per source table (create `{base}_fixed` with PK constraint, seed from source). |
| Address UDFs | Registered on every run; used only when rules reference `es_direccion_valida` / `remediar_direccion` | DIAN Colombia address normalisation |

## Build & Runtime Notes

- **Base image:** `spark:4.0.1-java21-python3` — pre-includes Java 21 and PySpark 4.0.1.
- **Dependency management:** `uv` is used locally; in Docker, `uv pip compile pyproject.toml > requirement.txt` + `pip install` is used instead of `uv sync` (no venv inside the container).
- **JAR pre-fetch:** `ivy.xml` declares three JARs (`postgres-socket-factory:1.27.0`, `postgresql:42.7.7`, `commons-logging:1.3.5`). The Dockerfile downloads them into `/opt/spark/jars/` at build time via the bundled Ivy CLI to avoid network access at job submission.
- **No CMD in Dockerfile:** The container is not self-executing; `spark-submit` is called externally by the Spark/Kubernetes operator.
- **protobuf pin:** `>=3.19.0,<3.21.0` is required for `etcd3` compatibility; protobuf 4.x breaks `etcd3` with `TypeError: Descriptors cannot be created directly`.
- **Python version:** 3.9–3.11 only; 3.12+ breaks `soda-core` (removed `distutils`).
- **Shuffle partitions:** Reduced from Spark default 200 to 4 to match small Kubernetes executor configurations and avoid excessive scheduling overhead.

## Scan Metadata

```
Files scanned : main.py, app/__init__.py, app/address_validator.py,
                app/config/database_config.py, app/config/settings.py,
                app/di/container.py, app/dto/app_dto.py,
                app/interfaces/config_provider.py,
                app/interfaces/database_config_provider.py,
                app/metrics.py, app/remediation.py,
                app/service/etcd_service.py,
                app/service/gcs_config_provider.py,
                app/service/local_config_provider.py,
                app/service/spark.py, app/service/__init__.py,
                app/services/__init__.py, app/services/ai_functions.py,
                app/services/custom_functions.py,
                app/services/udf_functions.py,
                app/utils/app_logger.py, app/versioning.py,
                tests/job/test_ai_remediation.py,
                tests/test_gcs_config_reader.py,
                tests/test_spark_cloud_connection.py,
                schema.sql, bq_dashboards.sql,
                pyproject.toml, Dockerfile, ivy.xml,
                .github/workflows/ci.yaml, README.md
Scan timestamp: 2026-05-22T00:00:00
Project type  : PySpark batch job (Python monorepo)
Primary lang  : Python 3.11
```
