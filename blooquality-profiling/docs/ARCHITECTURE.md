# blooquality-profiling — Architecture Reference

> **Generated:** 2026-06-04T00:00:00Z
> **Scanned files:** 29 files
> **Generator:** /drawthis — Claude Code

---

## Project Overview

`blooquality-profiling` is a DAMA-DMBOK2 Chapter 13 aligned data-quality profiling job. It reads a PostgreSQL table via PySpark JDBC, evaluates up to 7 data-quality dimensions per column (Completeness, Uniqueness, Validity, Timeliness, Reasonability, Consistency, Integrity) across three stacked layers (PySpark native, Cuallee, SodaCore), and writes the results back to a PostgreSQL results schema. In sandbox environments an optional LLM autodiagnosis phase follows, calling an Ollama-hosted Gemma 4 model to generate SodaCL rule suggestions and narrative findings. The job runs as a Kubernetes batch pod in GKE, is packaged as a multi-stage Docker image (Gradle JAR builder + Spark 3.5.7 base), and is published to GCP Artifact Registry via GitHub Actions CI.

---

## High-Level System Architecture

```mermaid
graph TB
    subgraph GKE_spark ["GKE — bloo-spark namespace"]
        JOB["Profiling Pod\nmain.py\nPython 3.11 + PySpark 3.5.7"]
    end

    subgraph GKE_ml ["GKE — ml namespace"]
        OLLAMA["Ollama Gemma4\ngemma4-e2b-service\nport: 11434"]
    end

    subgraph GKE_infra ["GKE — blooinfra namespace"]
        ETCD["etcd\nport: 2379\n/blooquality/config_db/{tenant}"]
    end

    subgraph GKE_bloo ["GKE — bloo namespace"]
        BLOO_API["blooquality-api\nport: 8080\n/internal/jobs/complete"]
    end

    subgraph GKE_otel ["GKE — bq-monitoring namespace"]
        OTEL["OTel Collector\nport: 4317 gRPC"]
    end

    subgraph CloudSQL ["GCP Cloud SQL / PostgreSQL"]
        SRCDB["Source Database\nschema.table (read)"]
        RESDB["Results Database\nbq_results schema (write)"]
        INTDB["bq_internal schema\nsource_field metadata (read)"]
    end

    subgraph GCS ["Google Cloud Storage"]
        GGUF["GGUF model\ngs://bucket/*.gguf\n(optional fallback)"]
    end

    subgraph Registry ["GCP Artifact Registry"]
        IMG["us-east1-docker.pkg.dev\n/bloodev-proci/blooquality/profiling"]
    end

    subgraph CI ["GitHub Actions CI"]
        PYTEST["pytest (unit)"]
        DOCKER["Docker build + push"]
    end

    JOB -- "etcd3 gRPC\nget /blooquality/config_db/{tenant}" --> ETCD
    JOB -- "JDBC + Cloud SQL Connector\nSELECT / TABLESAMPLE" --> SRCDB
    JOB -- "JDBC append mode\np_control, profiling_results,\ncorrelation_results" --> RESDB
    JOB -- "pg8000 native\nSELECT source_field" --> INTDB
    JOB -- "HTTP POST /api/chat\nOpenAI-compatible" --> OLLAMA
    JOB -- "HTTP POST\nX-Google-Id-Token Bearer" --> BLOO_API
    JOB -- "OTLP gRPC\ntraces + metrics" --> OTEL
    JOB -. "gs download\nonly if LLM_SERVER_URL unset" .-> GGUF
    CI --> PYTEST
    CI --> DOCKER
    DOCKER -- "docker push" --> Registry
    Registry -- "pod image pull" --> JOB
```

---

## Data Flow Diagram

```mermaid
sequenceDiagram
    participant CLI as CLI / K8s Job
    participant DI as DI + etcd
    participant Spark as PySpark
    participant PG as PostgreSQL
    participant Layers as Profiling Layers
    participant LLM as Ollama LLM
    participant API as Reporting API
    participant OTEL as OTel Collector

    CLI->>DI: parse args (source_table, tenant, sample_fraction)
    DI->>DI: etcd.get /blooquality/config_db/{tenant}
    DI-->>CLI: DatabaseConfig (host, name, user/IAM)

    CLI->>OTEL: init_tracer() — register TracerProvider
    CLI->>Spark: create_spark_session_production()
    Note over Spark: local[1], Kryo, AQE, JDBC JARs loaded

    CLI->>Spark: load_source_data(source_table, sample_fraction)
    Spark->>PG: pg8000 pre-query — partition bounds (min/max integer col)
    Spark->>PG: JDBC read — SELECT * or TABLESAMPLE BERNOULLI
    PG-->>Spark: DataFrame cached in memory

    CLI->>Layers: run_profiling(df, table_name, record_count)
    Note over Layers: Layer 1 — 5 PySpark actions: nulls+distinct, numeric+date stats,<br/>string stats+outliers, consistency patterns, entropy+correlations
    Note over Layers: Layer 2 — Cuallee: completeness+uniqueness derived in-memory (0 extra actions)
    Layers->>Spark: SodaCore — createOrReplaceTempView + scan.execute()
    Spark-->>Layers: SodaCore check outcomes

    Layers-->>CLI: results dict (run_id, column_profiles, metrics, correlations)

    CLI->>Spark: save_profiling_results()
    Spark->>PG: JDBC append — p_control (1 row)
    Spark->>PG: JDBC append — profiling_results (N rows per column)
    Spark->>PG: JDBC append — profiling_correlation_results

    CLI->>Spark: spark.stop() — free JVM before LLM

    alt BLOOQUALITY_ENV=sandbox AND --source_id provided
        CLI->>PG: pg8000 — SELECT profiling_results + source_field metadata
        CLI->>LLM: HTTP POST /api/chat (system_prompt + column_profiles_json)
        LLM-->>CLI: JSON — rule_suggestions, findings, suggested_sodacl
        CLI->>PG: pg8000 INSERT autodiagnosis_results / findings / details / samples
    end

    CLI->>API: POST /internal/jobs/complete (CPU/mem/duration)
    API-->>CLI: 2xx OK
    CLI->>OTEL: shutdown_telemetry() — flush spans + metrics
```

---

## Module / Package Dependency Graph

```mermaid
graph LR
    subgraph Entrypoints
        MAIN["main.py"]
        ANALYZE["analyze.py"]
    end

    subgraph app_config ["app/config"]
        SETTINGS["settings.py\nAppSettings · CLIArgs"]
        DBCFG["database_config.py\nDatabaseConfig"]
    end

    subgraph app_di ["app/di"]
        CONTAINER["container.py\nAppModule · parse_arguments"]
    end

    subgraph app_service ["app/service"]
        ETCD["etcd_service.py\nEtcdService"]
    end

    subgraph app_profiling ["app (core)"]
        PROFILER["profiling.py\nProductionDataProfiler\nTokenManager"]
        TELEMETRY["telemetry.py\ninit_tracer · job_span"]
    end

    subgraph app_llm ["app/llm"]
        PROMPT["prompt_builder.py\nbuild_prompt"]
        RECOMM["rule_recommender.py\nload_model · run_inference"]
        BANK["rules_bank_loader.py\nload_rules_bank"]
    end

    subgraph app_reporting ["app/reporting"]
        REPORTER["reporter.py\nreport_job_complete"]
        CLIENT["client.py\nProfilingApiClient"]
    end

    subgraph ExternalLibs ["External Libraries"]
        PYSPARK["pyspark 3.5.7"]
        CUALLEE["cuallee >= 0.9.0"]
        SODACORE["soda-core-spark-df >= 3.5.0"]
        LLAMACPP["llama-cpp-python >= 0.3.0"]
        ETCD3LIB["etcd3 0.12.0"]
        INJECTOR["injector >= 0.22.0"]
        PG8000["pg8000 >= 1.31.0"]
        CLOUDSQL["cloud-sql-python-connector"]
        OTELSDKS["opentelemetry-sdk"]
        REQUESTS["requests >= 2.28"]
        GCSSDK["google-cloud-storage"]
    end

    MAIN --> CONTAINER
    MAIN --> PROFILER
    MAIN --> PROMPT
    MAIN --> RECOMM
    MAIN --> TELEMETRY
    MAIN --> REPORTER
    ANALYZE --> CONTAINER
    ANALYZE --> PROMPT
    ANALYZE --> RECOMM

    CONTAINER --> SETTINGS
    CONTAINER --> ETCD
    ETCD --> SETTINGS
    ETCD --> DBCFG

    PROFILER --> DBCFG
    REPORTER --> CLIENT
    CLIENT --> SETTINGS

    PROMPT --> BANK
    RECOMM -. "remote mode only" .-> LLAMACPP
    RECOMM -. "fallback model dl" .-> GCSSDK

    PROFILER --> PYSPARK
    PROFILER --> CUALLEE
    PROFILER --> SODACORE
    ETCD --> ETCD3LIB
    CONTAINER --> INJECTOR
    PROFILER --> PG8000
    ANALYZE --> PG8000
    ANALYZE --> CLOUDSQL
    CLIENT --> REQUESTS
    TELEMETRY --> OTELSDKS
```

---

## Database / Data Model

```mermaid
erDiagram
    p_control {
        varchar run_id PK
        timestamptz profiling_date
        varchar table_name
        double profiling_time
        varchar spark_app_id
        integer column_count
        bigint row_count
        bigint data_count
        integer soda_checks_passed
        integer soda_checks_total
        double general_quality
    }

    profiling_results {
        varchar run_id FK
        varchar column_name
        varchar data_type
        bigint null_count
        bigint distinct_count
        varchar min_value
        varchar max_value
        double mean
        double std_deviation
        double q1
        double median
        double q3
        double iqr
        bigint nan_count
        bigint outlier_count
        bigint legit_count
        bigint nulllike_count
        double legit_ratio
        double weekday_ratio
        double entropy_score
        double dama_completeness
        double dama_uniqueness
        double dama_validity
        double dama_timeliness
        double dama_reasonability
        double dama_consistency
    }

    profiling_correlation_results {
        varchar run_id FK
        varchar column_a
        varchar column_b
        double pearson_r
        double abs_r
    }

    autodiagnosis_results {
        bigserial id PK
        varchar run_id FK
        bigint source_id
        timestamptz analysis_date
        varchar model_used
        text suggested_sodacl
        text overall_summary
        text rule_name
        text rule_description
        integer prompt_tokens
        integer completion_tokens
        double analysis_duration
    }

    autodiagnosis_findings {
        bigserial id PK
        varchar run_id FK
        bigint source_id
        varchar column_name
        varchar severity
        text finding
        text recommendation
    }

    autodiagnosis_details {
        bigserial id PK
        varchar run_id FK
        bigint source_id
        varchar column_name
        varchar rule_name
        text rule_id
        varchar dimension
        varchar severity
        bigint failed_count
        double failed_percent
        text check_expression
        text rationale
        varchar ai_confidence
    }

    autodiagnosis_failed_samples {
        bigserial id PK
        bigint detail_id FK
        varchar run_id
        text sample_value
    }

    p_control ||--o{ profiling_results : "run_id"
    p_control ||--o{ profiling_correlation_results : "run_id"
    p_control ||--o{ autodiagnosis_results : "run_id"
    p_control ||--o{ autodiagnosis_findings : "run_id"
    p_control ||--o{ autodiagnosis_details : "run_id"
    autodiagnosis_details ||--o{ autodiagnosis_failed_samples : "detail_id"
```

---

## Infrastructure & Deployment

```mermaid
graph TB
    subgraph CI ["GitHub Actions — CI Pipeline"]
        GH_PUSH["push master / develop / sandbox"]
        STEP_TEST["Job: test\npytest -m 'not e2e'"]
        STEP_AUTH["google-github-actions/auth\nWorkload Identity Federation"]
        STEP_BUILD["docker build\n-t IMAGE:SHA -t IMAGE:latest"]
        STEP_PUSH["docker push --all-tags"]
        GH_PUSH --> STEP_TEST --> STEP_AUTH --> STEP_BUILD --> STEP_PUSH
    end

    subgraph DockerBuild ["Profiling Image — multi-stage Dockerfile"]
        STAGE1["Stage 1: gradle:9.2.0-jdk17\ngradle bundleJars\npostgresql-42.7.7.jar\ncloudsql-connector-shaded.jar"]
        STAGE2["Stage 2: spark:3.5.7-java17-python3\npip install uv + requirements\nCOPY JARs to /opt/spark/jars\nCOPY main.py analyze.py app/"]
        STAGE1 --> STAGE2
    end

    subgraph GAR ["GCP Artifact Registry — us-east1-docker.pkg.dev/bloodev-proci"]
        PROFIMG["blooquality/profiling:{SHA} + :latest"]
        OLLAMAIMG["models/gemma4-e2b:v1\nOllama + gemma4:e2b baked in"]
    end

    subgraph GKE_ml ["GKE — ml namespace"]
        ARGOCD["ArgoCD Application: gemma4-e2b\nbloo-gitops/ml/gemma4-e2b"]
        OLLAMA_DEP["Deployment: gemma4-e2b\nreplicas: 1\nnode: bloodev-pool-2 GPU\n2-4 CPU / 8-12Gi / 1 GPU\nreadiness: /api/ps grepping gemma4"]
        OLLAMA_SVC["Service: gemma4-e2b-service\nClusterIP 80 -> 11434"]
        ARGOCD --> OLLAMA_DEP --> OLLAMA_SVC
    end

    subgraph GKE_spark ["GKE — bloo-spark namespace"]
        SPARK_POD["SparkApplication / K8s Job\nDriver pod runs main.py\nK8s sizing via _ResourceTracker logs"]
    end

    STEP_PUSH --> PROFIMG
    PROFIMG --> SPARK_POD
    OLLAMAIMG --> OLLAMA_DEP
    SPARK_POD -- "HTTP /api/chat" --> OLLAMA_SVC
```

---

## Environment Variables Reference

| Variable | Component | Default | Description |
|---|---|---|---|
| `ETCD_HOST` | AppSettings / EtcdService | `etcd.blooinfra.svc` | etcd hostname |
| `ETCD_PORT` | AppSettings / EtcdService | `2379` | etcd port |
| `ETCD_USER` | AppSettings / EtcdService | `None` | etcd username (optional) |
| `ETCD_PASS` | AppSettings / EtcdService | `None` | etcd password (optional) |
| `DB_IAM_USER` | profiling.py / analyze.py | *(required if no user/pass in etcd)* | Cloud SQL IAM service account email |
| `BLOOQUALITY_ENV` | main.py / AppSettings | `production` | Set `sandbox` to enable LLM autodiagnosis |
| `LLM_SERVER_URL` | rule_recommender.py / AppSettings | `http://gemma4-e2b-service.ml.svc.cluster.local` | Ollama server URL; empty = load GGUF locally |
| `LLM_MODEL_NAME` | rule_recommender.py | `gemma4:e2b` | Model ID sent to Ollama API |
| `LLM_TIMEOUT` | rule_recommender.py | `180` | Inference timeout in seconds |
| `LLM_MAX_TOKENS` | rule_recommender.py | `8192` | Max completion tokens |
| `LLM_TEMPERATURE` | rule_recommender.py | `0.1` | Sampling temperature |
| `LLM_CTX_SIZE` | rule_recommender.py | `32768` | Context window tokens |
| `LLM_THREADS` | rule_recommender.py | `4` | CPU threads for local llama.cpp |
| `LLM_REPEAT_PENALTY` | rule_recommender.py | `1.0` | Repeat penalty for local inference |
| `URL_CHAT_COMPLETIONS` | rule_recommender.py | `/api/chat` | Ollama chat endpoint path |
| `TIMEDELTA` | profiling.py | `48` | Timeliness freshness window in hours |
| `JDBC_PARTITION_ROWS` | profiling.py / AppSettings | `500000` | Target rows per JDBC partition |
| `JDBC_MAX_PARTITIONS` | profiling.py / AppSettings | `16` | Hard cap on JDBC partitions |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | telemetry.py | `""` | OTLP gRPC endpoint (empty = disabled) |
| `OTEL_EXPORTER_OTLP_TIMEOUT` | telemetry.py | `5000` | OTLP export timeout in milliseconds |
| `SPARK_NAMESPACE` | telemetry.py | `bloo-spark` | K8s namespace on OTel resource |
| `K8S_CLUSTER_NAME` | telemetry.py | `local` | Cluster name on OTel resource |
| `DEPLOYMENT_ENV` | telemetry.py | `development` | Environment label on OTel resource |
| `IMAGE_TAG` | telemetry.py | `dev` | Docker image SHA tag on OTel resource |
| `API_SCHEME` | client.py / AppSettings | `http` | Reporting API scheme |
| `API_HOST` | client.py / AppSettings | `blooquality-api.bloo.svc` | Reporting API K8s hostname |
| `API_PORT` | client.py / AppSettings | `8080` | Reporting API port |
| `API_JOBS_COMPLETE_PATH` | client.py / AppSettings | `/internal/jobs/complete` | Reporting endpoint path |
| `API_TIMEOUT_S` | client.py / AppSettings | `10` | Per-request timeout in seconds |
| `API_RETRIES` | client.py / AppSettings | `3` | Max retry attempts on 5xx/429 |
| `API_SKIP_AUTH` | client.py / AppSettings | `false` | Set `true` to skip GCP ID token fetch in local dev |
| `REPORTING_ENABLED` | reporter.py | `true` | Set `false` to skip job cost reporting |
| `HOSTNAME` | main.py | *(K8s pod name)* | Used as `job_name` in cost reporting payload |

---

## Component Descriptions

### main.py — Orchestrator

Entry point for the profiling job. Bootstraps the DI container, resolves CLI args and DB config via etcd, manages the Spark session lifecycle, calls `ProductionDataProfiler`, optionally triggers `_run_autodiagnosis()` in-process, reports job cost, and emits OTel spans. Includes `_ResourceTracker` which captures RSS/CPU snapshots via psutil at labelled checkpoints and prints recommended `SparkPodSpec.memory` + `memoryOverhead` values at the end.

**Key design decision:** Spark is stopped (`spark.stop()`) before the LLM phase. Loading the GGUF KV cache (~750 MB) while the Spark JVM (~512 MB+) is still resident would exceed the pod cgroup memory limit and cause a silent OOM kill.

---

### app/profiling.py — Profiling Engine

`ProductionDataProfiler` executes the three-layer DAMA pipeline:

**Layer 1 — PySpark native (5 Spark actions + 1 for correlations):**
- Action 1: null counts + distinct counts (all columns, merged)
- Action 2: numeric stats (min/max/mean/stddev/sum/q1/median/q3/nan_count) + date stats (min/max/q1/q3/fresh_count/weekday_count), merged
- Action 3: string stats (min/max_length, empty_count, legit_count, nulllike_count) + Tukey outlier counts for numeric and date columns, merged via `stack()`
- Action 4: structural consistency — dominant character-pattern ratio per string column via `stack()`
- Action 5: Shannon entropy (normalized) for columns with 1 < distinct_count ≤ 10,000
- Action +1: Pearson correlation for all numeric column pairs; only |r| ≥ 0.5 retained

**Layer 2 — Cuallee (0 Spark actions):** completeness and uniqueness metrics derived from Layer 1 outputs.

**Layer 3 — SodaCore:** loads `checks/{schema}_{table}.yml`; falls back to `row_count > 0`. Registers the DataFrame as a Spark temp view for reference checks.

JDBC uses Cloud SQL Connector (IAM) when `db_config.host` contains `:` (GCP instance name format), otherwise direct TCP. Auto-partitioning queries the cheapest integer column's min/max via pg8000 before the JDBC read to set `numPartitions`.

---

### analyze.py — LLM Autodiagnosis

Standalone CLI and importable module. Can run independently (`--run_id`, `--source_id`, `--tenant`) or be called inline from `main.py` via `_run_autodiagnosis()`, which bypasses the DB read by passing profiling results already in memory. Reads `bq_internal.source_field` for semantic type metadata, builds a structured LLM prompt, calls Ollama, fuzzy-corrects hallucinated column names with `difflib.get_close_matches`, then writes to `autodiagnosis_results`, `autodiagnosis_findings`, `autodiagnosis_details`, and `autodiagnosis_failed_samples`. Each `autodiagnosis_details` row includes `failed_count` estimated from profiling stats plus up to 10 sample failed values queried directly from the source table.

---

### app/llm/rule_recommender.py — LLM Client

`load_model()` returns `None` when `LLM_SERVER_URL` is set — no local file is loaded in production. `run_inference()` normalizes Ollama's `message`/`thinking` response format into the OpenAI `choices` structure. `_parse_json_output()` has three fallback levels: direct parse → outer-brace regex → partial object extraction from truncated arrays (handles `max_tokens` cutoffs). Thinking blocks (`<think>…</think>`) from Gemma 4 are stripped before JSON parsing.

---

### app/llm/prompt_builder.py — Prompt Construction

Selects the top 15 most problematic columns ranked by a priority score (null_rate × 3 + DAMA deficits + outlier_count) to stay within the model context window. Injects: valid column names CSV (hallucination guard), column profile JSON, Pearson correlation pairs, and up to 10 rules from `banco_reglas.json` filtered by semantic type and DAMA dimension relevance. The LLM substitutes `_FIELD_` placeholders from the bank rather than inventing SodaCL expressions.

---

### app/service/etcd_service.py — Config Provider

Reads DB credentials from etcd at `/blooquality/config_db/{tenant}` and deserializes them into `DatabaseConfig`. Supports optional etcd authentication. Credentials never come from environment variables — only `DB_IAM_USER` for Cloud SQL IAM mode.

---

### app/telemetry.py — OpenTelemetry

Registers global `TracerProvider` and `MeterProvider`. No-ops when `OTEL_EXPORTER_OTLP_ENDPOINT` is unset. Prefers gRPC exporter; falls back to HTTP if `grpcio` conflicts with PySpark's bundled gRPC. `job_span()` is a context manager that records exceptions and sets `ERROR` status without suppressing them.

---

### app/reporting/ — Job Cost Reporting

`TokenManager` reads CPU millicore-seconds from cgroup v2 (`cpu.stat`), v1 (`cpuacct.usage`), or psutil fallback; and peak RSS from `memory.current` / `memory.usage_in_bytes` / psutil. `ProfilingApiClient` POSTs the cost payload to `blooquality-api` using a GCP OIDC ID token from the GCP metadata server. Uses `urllib3.Retry` on 429/5xx with backoff_factor=0.5. All reporting errors are non-fatal.

---

### k8s/Dockerfile — Ollama LLM Server Image

Based on `ollama/ollama:latest`. Pre-bakes `gemma4:e2b` during image build (`ollama pull`). Sets `OLLAMA_KEEP_ALIVE=-1` to never unload the model. Deployed to GKE `ml` namespace on a GPU node pool via ArgoCD from `bloo-gitops/ml/gemma4-e2b`.

---

## Optional / Conditional Features

| Feature | Gate | Behavior when disabled |
|---|---|---|
| LLM Autodiagnosis | `BLOOQUALITY_ENV=sandbox` AND `--source_id` provided | Skipped; only profiling results written |
| Local GGUF inference | `LLM_SERVER_URL=""` (empty string) | Loads `.gguf` file locally via llama-cpp-python |
| GCS model download | `LLM_SERVER_URL=""` AND GCS URI provided | Downloads GGUF to `/tmp/models/` cache; skipped in remote mode |
| JDBC auto-partitioning | Table has an integer column AND pg8000 DSN available | Falls back to single-partition read (Cloud SQL IAM mode always falls back) |
| OTel telemetry | `OTEL_EXPORTER_OTLP_ENDPOINT` set | No-op noop provider; no observability |
| Job cost reporting | `REPORTING_ENABLED=true` (default) | Set `false` to skip; errors always non-fatal |
| SodaCore business rules | `checks/{schema}_{table}.yml` exists | Falls back to `row_count > 0` only |
| psutil resource tracking | `psutil` installed | `_ResourceTracker` becomes a no-op; no K8s sizing recommendations |

---

## Build & Runtime Notes

**Multi-stage Docker build:**
- Stage 1 (`gradle:9.2.0-jdk17`): Downloads `postgresql-42.7.7.jar` and builds a shaded Cloud SQL connector JAR that relocates Guava to avoid conflicts with Spark's bundled Guava.
- Stage 2 (`spark:3.5.7-java17-python3`): Installs `ninja-build` for llama-cpp compilation, installs Python deps via `uv pip compile` + `pip`, copies JARs to `/opt/spark/jars/`, copies application files.

**Spark configuration:** Runs `local[1]` (single executor thread) to avoid Python worker churn in a K8s pod. AQE enabled. Kryo serializer. Network timeout 600s for slow JDBC reads.

**Java 17 required.** PostgreSQL JDBC driver and Cloud SQL connector require JDK on the classpath.

**IVY fallback:** If `deps/jars/` is missing at runtime, Spark downloads JARs from Maven via IVY (`spark.jars.packages`). Used in local dev without a Gradle build.

**uv** is the Python package manager in both CI (`uv sync --dev`) and the Docker build (`uv pip compile`). Lock file: `uv.lock`.

---

## Scan Metadata

```
Files scanned  : main.py · analyze.py · app/profiling.py · app/config/settings.py
                 app/config/database_config.py · app/di/container.py
                 app/interfaces/database_config_provider.py · app/service/etcd_service.py
                 app/llm/prompt_builder.py · app/llm/rule_recommender.py
                 app/llm/rules_bank_loader.py · app/reporting/reporter.py
                 app/reporting/client.py · app/telemetry.py · db/schema.sql
                 Dockerfile · k8s/Dockerfile · k8s/deployment.yaml · k8s/service.yaml
                 k8s/argo.yaml · pyproject.toml · deps/build.gradle.kts
                 .github/workflows/ci.yaml · README.md · checks/_template.yml
Scan timestamp : 2026-06-04T00:00:00Z
Project type   : Python CLI / Kubernetes Batch Job
Primary lang   : Python 3.11
```
