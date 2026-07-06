# blooquality-diagnosis — Architecture Reference

> **Generated:** 2026-05-22T00:00:00Z
> **Scanned files:** 35 files
> **Generator:** /drawthis — Claude Code

---

## Project Overview

BlooQuality Diagnosis is a PySpark-based data quality engine that runs as a batch Spark job (via `spark-submit`) on Kubernetes / GKE. It accepts a JSON configuration file that lists source database tables, reusable quality rules, and target fields, then executes those rules against a PostgreSQL (Cloud SQL) tenant database using three check strategies: SQL expressions evaluated by Soda Core, custom Python functions (duplicate detection), and AI-powered validation via Vertex AI (Gemini). Results are written back to dedicated PostgreSQL schemas (`bq_results`, `bq_audited_tables`) and a raw JSON artifact is uploaded to GCS. A companion `token_platform` subsystem scrapes Kubernetes pod metrics, prices resource consumption in USD, and maintains a credit-ledger in a separate `spark_tokens` PostgreSQL database.

---

## High-Level System Architecture

```mermaid
graph TB
    subgraph Trigger["Job Invocation"]
        CLI["spark-submit CLI\n--path config.json\n--tenant demo"]
        GCS_CFG["GCS Bucket\ngs://bucket/config.json"]
        LOCAL_CFG["Local JSON file"]
    end

    subgraph App["Spark Driver — blooquality-diagnosis"]
        MAIN["main.py\nOrchestrator"]
        DI["DI Container\n(injector)"]
        SETTINGS["AppSettings\n(pydantic-settings / .env)"]
        SPARK_SVC["SparkService\nJDBC r/w + DDL"]
        DIAG["diagnosis.py\nExecute + Write"]
        SODA["Soda Core Scan\n(SQL checks)"]
        PY_FUN["CustomFunctions\n(duplicate detection)"]
        AI_FUN["AIFunctions\n(Vertex AI checks)"]
        UDF["UdfValidator\n(DIAN address UDFs)"]
        WRITER["ResultsWriter\nPG write + audit"]
    end

    subgraph ConfigSrc["Config Sources"]
        ETCD["etcd3\nDB credentials per tenant"]
        GCS_PROV["GCSConfigProvider"]
        LOCAL_PROV["LocalConfigProvider"]
    end

    subgraph ExternalServices["External Services"]
        CLOUDSQL["Cloud SQL PostgreSQL\nTenant DB\n(tenant_data.*)"]
        VERTEX["Vertex AI\nGemini 2.0 Flash"]
        GCS_OUT["GCS Bucket\ninternal-infrab\noutput.json artifacts"]
        PROMETHEUS["Prometheus\nPushGateway\nport: 9091"]
    end

    subgraph ResultsDB["PostgreSQL — Results Schemas"]
        BQ_RESULTS["bq_results schema\nd_control\ndiagnosis\nfailed_records_audit"]
        BQ_AUDITED["bq_audited_tables schema\n{table}_audited"]
        BQ_INTERNAL["bq_internal schema\nrule / source / source_field\nfinding / fix_plan"]
        BQ_DASHBOARDS["bq_dashboards\nrefresh_all()"]
    end

    subgraph TokenPlatform["Token Platform (side-car process)"]
        SCRAPER["cost_scraper.py\nKubectl + Prometheus scraper"]
        TOKEN_ENG["token_engine.py\nLedger writer"]
        SPARK_TOKENS_DB["spark_tokens DB\ntenants / subscriptions\ntoken_transactions"]
        COST_CSV["cost_history.csv\nintermediate"]
    end

    CLI -- "--path / --tenant" --> MAIN
    MAIN --> DI
    DI --> SETTINGS
    DI --> SPARK_SVC
    DI --> DIAG
    SETTINGS -- "reads .env" --> SETTINGS

    DI -- "CONFIG_SOURCE=gcs" --> GCS_PROV
    DI -- "CONFIG_SOURCE=local (default)" --> LOCAL_PROV
    DI -- "DB credentials" --> ETCD

    GCS_PROV -- "gs:// download" --> GCS_CFG
    LOCAL_PROV -- "file read" --> LOCAL_CFG

    SPARK_SVC -- "JDBC read\nCloud SQL connector" --> CLOUDSQL
    SPARK_SVC -- "JDBC write" --> BQ_RESULTS
    SPARK_SVC -- "JDBC write overwrite" --> BQ_AUDITED
    SPARK_SVC -- "psycopg2 / JVM SQL" --> BQ_DASHBOARDS

    DIAG --> SODA
    DIAG --> PY_FUN
    DIAG --> AI_FUN
    DIAG --> UDF
    DIAG --> WRITER

    AI_FUN -- "generate_content()" --> VERTEX
    DIAG -- "upload output.json" --> GCS_OUT
    DIAG -- "push metrics" --> PROMETHEUS

    WRITER -- "write_table()" --> SPARK_SVC
    WRITER -- "bq_internal.rule lookup" --> BQ_INTERNAL

    SCRAPER -- "kubectl top pods" --> SCRAPER
    SCRAPER -- "Prometheus query" --> PROMETHEUS
    SCRAPER -- "append rows" --> COST_CSV
    COST_CSV --> TOKEN_ENG
    TOKEN_ENG -- "INSERT token_transactions" --> SPARK_TOKENS_DB
```

---

## Data Flow Diagram

```mermaid
sequenceDiagram
    participant Caller as Caller (k8s Job / CLI)
    participant Main as main.py
    participant DI as DI Container
    participant CfgProv as Config Provider
    participant Etcd as etcd3
    participant Spark as SparkService (JDBC)
    participant Soda as Soda Core
    participant AI as Vertex AI
    participant PG as PostgreSQL (bq_results)
    participant GCS as GCS Bucket

    Caller->>Main: spark-submit --path config.json --tenant demo
    Main->>DI: Injector([AppModule])
    DI->>Etcd: get /blooquality/config_db/demo
    Etcd-->>DI: DatabaseConfig (host, port, name, creds)
    DI->>CfgProv: get_config(path)
    CfgProv-->>Main: AppConfig (rules, sources, fields)

    Note over Main,Spark: For each source table in config
    Main->>Spark: read_table(tenant_data.table_name)
    Spark->>PG: JDBC SELECT (partitioned)
    PG-->>Spark: DataFrame cached in Spark memory
    Spark-->>Main: DataFrame ref + row_count

    Main->>Soda: add_sodacl_yaml_str(checks)
    Main->>Soda: scan.execute()
    Soda->>Spark: evaluate fail_condition expressions
    Spark-->>Soda: aggregated counts

    alt PYTHON_FUN rules present
        Main->>Main: CustomFunctions.check_field_duplicates()
    end

    alt AI_FUN rules present
        Main->>AI: generate_content(prompt + data sample)
        AI-->>Main: JSON {invalid_values, summary, confidence}
    end

    Main->>GCS: upload output.json
    Note over Main,PG: ResultsWriter.write_all_results()
    Main->>PG: JDBC write bq_results.d_control
    Main->>PG: JDBC write bq_results.diagnosis
    Main->>PG: JDBC write bq_results.failed_records_audit

    Note over Main,PG: create_audited_table() per source
    Main->>PG: JDBC write bq_audited_tables.{table}_audited

    Main->>PG: SELECT bq_dashboards.refresh_all(run_id)
    Main-->>Caller: exit_code 0/1
```

---

## Module / Package Dependency Graph

```mermaid
graph LR
    subgraph Entry["Entry Points"]
        MAIN["main.py"]
        SCRAPER["cost_scraper.py"]
        TOKEN_ENG["token_platform/token_engine.py"]
    end

    subgraph Core["app/ — Core Application"]
        DI["app/di/container.py"]
        DIAG["app/diagnosis.py"]
        SETTINGS["app/config/settings.py"]
        DB_CFG["app/config/database_config.py"]
        DTO["app/dto/app_dtos.py"]
        SPARK_SVC["app/services/spark.py"]
        ETCD["app/services/etcd_service.py"]
        GCS_PROV["app/services/gcs_config_provider.py"]
        LOCAL_PROV["app/services/local_config_provider.py"]
        LOCAL_DB["app/services/local_db_config_provider.py"]
        AI_FUN["app/services/ai_functions.py"]
        CUSTOM_FUN["app/services/custom_functions.py"]
        UDF_FUN["app/services/udf_functions.py"]
        LOGGER["app/utils/app_logger.py"]
        IF_CFG["app/interfaces/config_provider.py"]
        IF_DBCFG["app/interfaces/database_config_provider.py"]
    end

    subgraph TokenPkg["token_platform/"]
        TK_CFG["token_platform/config.py"]
        TK_DB["token_platform/db.py"]
        TK_INIT["token_platform/__init__.py"]
    end

    subgraph ExtLibs["External Libraries"]
        PYSPARK["pyspark"]
        SODA["soda-core-spark-df"]
        INJECTOR["injector"]
        PYDANTIC["pydantic-settings"]
        ETCD3["etcd3"]
        GCSSDK["google-cloud-storage"]
        VERTEX_SDK["google-cloud-aiplatform\n(vertexai)"]
        PSUTIL["psutil"]
        PROM["prometheus-client"]
        PSYCOPG2["psycopg2-binary"]
        SQLGLOT["sqlglot"]
        LOGURU["loguru"]
        PANDAS["pandas"]
    end

    MAIN --> DI
    MAIN --> DIAG
    MAIN --> SETTINGS
    MAIN --> SPARK_SVC
    MAIN --> LOGGER

    DI --> SETTINGS
    DI --> ETCD
    DI --> GCS_PROV
    DI --> LOCAL_PROV
    DI --> IF_CFG
    DI --> IF_DBCFG

    DIAG --> SPARK_SVC
    DIAG --> AI_FUN
    DIAG --> CUSTOM_FUN
    DIAG --> UDF_FUN
    DIAG --> DTO
    DIAG --> LOGGER

    SPARK_SVC --> SETTINGS
    SPARK_SVC --> DB_CFG
    SPARK_SVC --> IF_DBCFG

    ETCD --> ETCD3
    GCS_PROV --> GCSSDK
    AI_FUN --> VERTEX_SDK

    TOKEN_ENG --> TK_CFG
    TOKEN_ENG --> TK_DB
    TOKEN_ENG --> PANDAS

    MAIN --> PYSPARK
    DIAG --> SODA
    DI --> INJECTOR
    SETTINGS --> PYDANTIC
    DIAG --> PSUTIL
    DIAG --> PROM
    SPARK_SVC --> PSYCOPG2
    DIAG --> SQLGLOT
    LOGGER --> LOGURU
```

---

## Database / Data Model

```mermaid
erDiagram
    d_control {
        uuid run_id PK
        timestamp timestamp
        text data_source_name
        jsonb scan_results
        boolean has_errors
        boolean has_warnings
        boolean has_failures
        int total_checks
        int total_failed
    }

    diagnosis {
        uuid run_id FK
        text column_name
        varchar rule_id
        int passed_count
        int failed_count
        int invalid_count
        int warning_count
        bigint row_count
        float failed_percent
        text source
        text outcome
    }

    failed_records_audit {
        text run_id
        text source_name
        text record_id
        text rule_id
        text column_name
        text failed_value
        text failure_type
        timestamp timestamp
        text subsidiary_id
    }

    tenants {
        text id PK
        text name
        text email
        boolean is_active
        jsonb metadata
    }

    plans {
        text id PK
        text name
        int tokens_per_month
        numeric price_usd_per_month
        text overage_policy
    }

    subscriptions {
        uuid id PK
        text tenant_id FK
        text plan_id FK
        text status
        timestamptz starts_at
    }

    token_transactions {
        uuid id PK
        text tenant_id FK
        text type
        numeric tokens
        numeric usd_equivalent
        text job_selector
        date period_month
        uuid subscription_id FK
    }

    tenant_monthly_balance {
        text tenant_id
        date period_month
        numeric tokens_balance
        numeric opex_usd
        int n_jobs
    }

    d_control ||--o{ diagnosis : "run_id"
    tenants ||--o{ subscriptions : "tenant_id"
    plans ||--o{ subscriptions : "plan_id"
    tenants ||--o{ token_transactions : "tenant_id"
    subscriptions ||--o{ token_transactions : "subscription_id"
```

---

## Infrastructure & Deployment

```mermaid
graph TB
    subgraph CI["GitHub Actions CI (.github/workflows/ci.yaml)"]
        GH_PUSH["push to master / develop"]
        UNIT_TESTS["pytest unit tests"]
        GCP_AUTH["OIDC Workload Identity\ngithub@bloodev-proci.iam"]
        DOCKER_BUILD["docker build"]
        DOCKER_PUSH["docker push"]
    end

    subgraph Registry["Artifact Registry (us-east1)"]
        DEV_IMG["us-east1-docker.pkg.dev/\nbloodev-proci/blooquality/\ndiagnosis:{sha7}"]
        PROD_IMG["us-east1-docker.pkg.dev/\nblooprod/blooquality/\ndiagnosis:{sha7}"]
    end

    subgraph K8s["GKE Kubernetes Cluster"]
        SPARK_JOB["SparkApplication / K8s Job\nblooquality-diagnosis"]
        DRIVER_POD["Driver Pod\nport 4040 (Spark UI + Prometheus)"]
        EXECUTOR_PODS["Executor Pod(s)\nGKE node pool (SPARK_NODE_POOL)"]
        PROM_SD["Prometheus auto-discovery\nvia pod annotations"]
    end

    subgraph GCP["Google Cloud Platform"]
        CLOUD_SQL["Cloud SQL PostgreSQL\nCloud SQL IAM auth\nor user/pass"]
        GCS_BUCKET["GCS: internal-infrab\nquality/process-output/{run_id}/output.json"]
        VERTEX_AI["Vertex AI\ngemini-2.0-flash"]
    end

    subgraph Monitoring["Observability"]
        PROMETHEUS_SERVER["Prometheus Server\nport 9090"]
        PUSHGATEWAY["Prometheus PushGateway\nport 9091"]
    end

    GH_PUSH --> UNIT_TESTS
    UNIT_TESTS --> GCP_AUTH
    GCP_AUTH --> DOCKER_BUILD
    DOCKER_BUILD --> DOCKER_PUSH
    DOCKER_PUSH -- "master branch" --> PROD_IMG
    DOCKER_PUSH -- "develop branch" --> DEV_IMG

    PROD_IMG --> SPARK_JOB
    SPARK_JOB --> DRIVER_POD
    DRIVER_POD --> EXECUTOR_PODS
    DRIVER_POD -- "JDBC" --> CLOUD_SQL
    DRIVER_POD -- "GCS SDK" --> GCS_BUCKET
    DRIVER_POD -- "generate_content()" --> VERTEX_AI
    DRIVER_POD -- "push_to_gateway()" --> PUSHGATEWAY
    DRIVER_POD -- "Prometheus scrape :4040" --> PROM_SD
    PROM_SD --> PROMETHEUS_SERVER
    PUSHGATEWAY --> PROMETHEUS_SERVER
```

---

## Environment Variables Reference

| Variable | Component | Default | Description |
|---|---|---|---|
| `ETCD_HOST` | AppSettings / EtcdService | `None` (required) | etcd server hostname for DB credential lookup |
| `ETCD_PORT` | AppSettings / EtcdService | `2379` | etcd server port |
| `ETCD_USER` | AppSettings / EtcdService | `None` | etcd username (optional auth) |
| `ETCD_PASS` | AppSettings / EtcdService | `None` | etcd password (optional auth) |
| `SERVICE_ACCOUNT` | AppSettings / SparkService | `None` | GCP service account for Cloud SQL IAM auth (`sa@project.iam`) |
| `DB_IAM_USER` | AppSettings / SparkService | `None` | Alias for `SERVICE_ACCOUNT` (Kubernetes pod label) |
| `CONFIG_SOURCE` | DI container | `local` | Set to `gcs` to read config from GCS instead of local filesystem |
| `SPARK_NODE_POOL` | AppSettings | `None` | GKE node pool label to pin Spark driver/executor pods |
| `JDBC_PARTITION_ROWS` | AppSettings | `500000` | Target rows per JDBC partition (controls read parallelism) |
| `JDBC_MAX_PARTITIONS` | AppSettings | `16` | Hard cap on JDBC partition count |
| `PROMETHEUS_PUSHGATEWAY_URL` | diagnosis.py | `None` | Full URL of Prometheus PushGateway; metrics are skipped if unset |
| `TOKEN_DB_HOST` | token_platform/config.py | `127.0.0.1` | Hostname of the `spark_tokens` PostgreSQL database |
| `TOKEN_DB_PORT` | token_platform/config.py | `5432` | Port of the `spark_tokens` database |
| `TOKEN_DB_NAME` | token_platform/config.py | `spark_tokens` | Database name for the token ledger |
| `TOKEN_DB_USER` | token_platform/config.py | *(required)* | Username for the `spark_tokens` database |
| `TOKEN_DB_PASSWORD` | token_platform/config.py | *(required)* | Password for the `spark_tokens` database |
| `TOKEN_VALUE_USD` | token_platform/config.py, cost_scraper.py | `0.011` | USD cost per one token unit (calibrate monthly) |
| `COST_CSV_PATH` | token_platform/config.py | `cost_history.csv` | Path to the CSV produced by `cost_scraper.py` |
| `SPARK_NAMESPACE` | cost_scraper.py | `bloo-test` | Kubernetes namespace containing Spark pods |
| `SCRAPE_INTERVAL` | cost_scraper.py | `10` | Polling interval in seconds |
| `PROMETHEUS_URL` | cost_scraper.py | `http://localhost:9090` | Prometheus server URL for querying job metrics |
| `PROMETHEUS_PUSHGATEWAY_URL` | cost_scraper.py | `localhost:9091` | PushGateway URL for scraper metrics |
| `PRICE_CPU_PER_SEC` | cost_scraper.py | `0.000011` | USD per CPU-second (GKE n2-standard-4 pricing) |
| `PRICE_RAM_PER_GB_SEC` | cost_scraper.py | `0.0000025` | USD per GB-second of RAM usage |
| `COST_OUTPUT_FILE` | cost_scraper.py | `cost_history.csv` | Output path for scraped cost CSV |

---

## Component Descriptions

### main.py — Job Orchestrator

Entry point invoked by `spark-submit`. Parses `--path` and `--tenant` CLI args, bootstraps the dependency injection container (`AppModule`), resolves `SparkService` and `ConfigProvider`, calls `execute_diagnosis()`, and forces a clean JVM exit via `os._exit()` to bypass non-daemon threads left by the Cloud SQL JDBC connector on Kubernetes.

**Inputs:** CLI args (`--path`, `--tenant`), `.env` file  
**Outputs:** exit code 0 (success/no-checks) or 1 (failure/exception)  
**Key dep:** `injector`, `app.di.container.AppModule`

---

### app/di/container.py — Dependency Injection Container

Wires all singletons via the `injector` library. Chooses `GCSConfigProvider` when `CONFIG_SOURCE=gcs`, otherwise `LocalConfigProvider`. Always binds `DatabaseConfigProvider` to `EtcdService`. Parses CLI args into `CLIArgs` at startup.

---

### app/diagnosis.py — Diagnosis Engine

Core processing module (~2000 lines). Responsibilities:

1. **create_dataframes()** — converts `AppConfig` into Spark DataFrames (`rules_df`, `sources_df`, `fields_df`, `imported_rules_df`).
2. **create_execution_plans()** — joins fields × rules to produce typed execution plans (`field_plan`, `python_fun_plan`, `ai_fun_plan`, `source_plan`, `imported_plan`).
3. **build_checks_for_source()** — translates each plan row into a Soda SodaCL YAML check definition, replacing `_FIELD_` and `_TABLE_` placeholders.
4. **Soda scan execution** — all SQL checks run inside a single `Scan.execute()` call against Spark temp views.
5. **CustomFunctions dispatch** — executes Python-native duplicate checks (`check_field_duplicates`, `check_composite_key_duplicates`) on the cached DataFrames.
6. **AIFunctions dispatch** — samples field values, constructs a Gemini prompt, calls Vertex AI, and parses the JSON response.
7. **ResultsWriter** — writes `bq_results.d_control`, `bq_results.diagnosis`, `bq_results.failed_records_audit`.
8. **create_audited_table()** — for each source, produces a `bq_audited_tables.{table}_audited` view joining source rows with their audit findings.
9. **Dashboard refresh** — calls `bq_dashboards.refresh_all(run_id)` via direct SQL.

**SQL injection prevention:** `SQLValidator` whitelist-blocks dangerous SQL patterns; `validate_identifier()` enforces alphanumeric identifiers. `prepare_spark_expression()` handles placeholder replacement without auto-quoting.

---

### app/services/spark.py — SparkService

Wraps `SparkSession` creation and all JDBC I/O. Supports two authentication modes:
- **Cloud SQL IAM auth** — uses `com.google.cloud.sql:postgres-socket-factory` with IAM service account; psycopg2 unavailable.
- **User/password** — standard JDBC; psycopg2 available for `execute_pg_statement()` and partition auto-discovery.

Auto-partitioning queries the target table's integer column min/max/count via psycopg2 before the Spark read to determine optimal JDBC partition count. `coalesce(1)` on writes prevents connection pool exhaustion on Cloud SQL.

---

### app/services/etcd_service.py — EtcdService

Fetches per-tenant `DatabaseConfig` from etcd key `/blooquality/config_db/{tenant}`. Single-use: the app runs once and shuts down, so no caching is needed.

---

### app/services/ai_functions.py — AIFunctions

Implements `AI_FUN` rule type. Samples up to 200 distinct field values (single-column) or grouped frequency counts (multi-column with `contextColumns`). Resolves `_REF:table.field_` cross-table placeholders by sampling Spark temp views. Calls `vertexai.GenerativeModel.generate_content()` with a structured JSON system prompt. Returns a result dict compatible with the `python_fun_checks` results flow.

**Model default:** `gemini-2.0-flash`  
**dry_run mode:** returns prompt + sample without calling Vertex AI (enabled via `AppConfig.dry_run`).

---

### app/services/custom_functions.py — CustomFunctions

Implements `PYTHON_FUN` rule type. Two functions:
- `check_field_duplicates` — counts unique values that appear more than once in a single column.
- `check_composite_key_duplicates` — detects inconsistencies across 3 composite key fields (same first field with different second/third, etc.).

---

### app/services/udf_functions.py — UdfValidator

Registers Spark SQL UDFs for DIAN (Colombian tax authority) address format validation (`es_direccion_valida`). Registered on every scan execution regardless of whether any rule uses it.

---

### token_platform/ — Token Ledger Subsystem

A standalone Python subsystem that runs independently of the Spark job:

- **cost_scraper.py** — polls `kubectl top pods` in the Spark namespace, queries Prometheus for job-duration and resource metrics, and appends rows to `cost_history.csv`. Also pushes cost gauges to the Prometheus PushGateway.
- **token_engine.py** — reads pending rows from `cost_history.csv`, converts USD cost to tokens (`usd / TOKEN_VALUE_USD`), and inserts idempotent `debit_job` rows into `token_transactions`. Refreshes the `tenant_monthly_balance` materialized view after each write.

---

## Optional / Conditional Features

| Feature | Gate | Notes |
|---|---|---|
| **GCS config loading** | `CONFIG_SOURCE=gcs` env var | When unset, config is read from local filesystem |
| **Cloud SQL IAM auth** | `SERVICE_ACCOUNT` or `DB_IAM_USER` env var set, and `db_config.user is None` | Uses `com.google.cloud.sql:postgres-socket-factory`; disables psycopg2 direct calls |
| **Prometheus metrics push** | `PROMETHEUS_PUSHGATEWAY_URL` env var set | `_PrometheusMetrics` initialized only if URL present |
| **GKE node pool pinning** | `SPARK_NODE_POOL` env var set | Adds `nodeSelector` to driver and executor pod specs |
| **AI-powered checks** | Rule has `applicationType="AI_FUN"` | Vertex AI SDK imported lazily; requires GCP credentials |
| **JDBC auto-partitioning** | psycopg2 DSN available (non-IAM mode) | Runs a pre-query to discover bounds; falls back to single partition |
| **Dry-run AI mode** | `AppConfig.dry_run = True` | Returns prompt+sample without calling Vertex AI |
| **Imported rules** | `config.imported` non-empty | Adds a fourth DataFrame join plan for UUID-identified external rules |

---

## Build & Runtime Notes

- **Base image:** `spark:4.0.1-java21-python3` — official Apache Spark image with Java 21 and Python 3.
- **Python deps:** `uv pip compile pyproject.toml > requirement.txt` then `pip install`; `uv` is the lock-file manager.
- **Java Maven deps (Ivy):** Pre-downloaded at image build time via `ivy.xml` into `/opt/spark/jars/` using the bundled `ivy-2.5.3.jar`. Packages: `org.postgresql:postgresql:42.7.7`, `com.google.cloud.sql:postgres-socket-factory:1.27.0`, `commons-logging:commons-logging:1.3.5`.
- **No `CMD`:** The Docker image has no entrypoint — it is invoked by the Kubernetes Spark operator / SparkApplication CRD which injects the `spark-submit` command.
- **Python version constraint:** `>=3.11,<3.12` — `soda-core` has a hard dependency on `distutils` which was removed in Python 3.12.
- **Spark shuffle partitions:** Hard-coded to 4 (`spark.sql.shuffle.partitions=4`) to match typical 2-executor-core deployments and avoid 200-task scheduling overhead.
- **Driver Prometheus endpoint:** Spark UI Prometheus endpoint enabled at `:4040/metrics/executors/prometheus/` with Kubernetes pod annotations for auto-discovery.
- **CI/CD branch strategy:** `develop` → `bloodev-proci` registry; `master` → `blooprod` registry. Image tag is the first 7 characters of the Git commit SHA.

---

## Scan Metadata

```
Files scanned : main.py, pyproject.toml, README.md, app/__init__.py,
                app/config/database_config.py, app/config/settings.py,
                app/di/container.py, app/diagnosis.py, app/dto/app_dtos.py,
                app/interfaces/config_provider.py, app/interfaces/database_config_provider.py,
                app/services/ai_functions.py, app/services/custom_functions.py,
                app/services/etcd_service.py, app/services/gcs_config_provider.py,
                app/services/local_config_provider.py, app/services/local_db_config_provider.py,
                app/services/spark.py, app/services/udf_functions.py,
                app/utils/app_logger.py, cost_scraper.py,
                token_platform/config.py, token_platform/db.py,
                token_platform/__init__.py, token_platform/token_engine.py,
                token_platform/migrations/V1__initial_schema.sql,
                token_platform/migrations/V2__idempotency_and_credits.sql,
                SQL/bq_results_schema.sql, SQL/blooprod_demo_bq_internal_schema.sql,
                SQL/bq_dashboards.sql, SQL/refresh_diagnosis_tables.sql,
                SQL/audited table_1.sql, SQL/audited table_2.sql,
                Dockerfile, .github/workflows/ci.yaml
Scan timestamp: 2026-05-22T00:00:00Z
Project type  : PySpark batch job (Kubernetes / GKE)
Primary lang  : Python 3.11
```
