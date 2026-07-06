# blooquality-catalog — Architecture Reference

> **Generated:** 2026-05-22T00:00:00
> **Scanned files:** 36 files
> **Generator:** /drawthis — Claude Code

---

## Project Overview

blooquality-catalog is a multi-tenant data catalog and ingestion service deployed as a Google Cloud Run container. It exposes a single HTTP POST endpoint where all operations are dispatched by an `operation_type` field in the JSON body. The service connects to external data sources (PostgreSQL, MySQL, MariaDB, MSSQL, Oracle, SQLite, MongoDB), catalogs their schemas, tracks field-level changes over time, and imports tables asynchronously into an internal PostgreSQL store. Connection credentials for external sources are never persisted in the database — they are stored exclusively in GCP Secret Manager with a 4-hour TTL. The system supports multi-tenancy via a `tenant_id` field that scopes all catalog operations and imported data to individual tenants.

---

## High-Level System Architecture

```mermaid
graph TB
    subgraph clients["Clients"]
        C1["API Consumer\n(HTTP POST /)"]
    end

    subgraph cloudrun["Google Cloud Run — us-east1"]
        MAIN["main.py\nblooquality_catalog()\nport: 8080"]
        DISP["Dispatcher\napp/api/dispatcher.py"]
        CONN_SVC["ConnectionService"]
        EXPLORE_SVC["ExplorationService"]
        META_SVC["MetadataService"]
        INGEST_SVC["IngestionService"]
        JOBS_REPO["JobsRepository"]
        FT["FieldTracker"]
        SM_CLIENT["SecretManagerClient"]
    end

    subgraph gcp["GCP — Internal"]
        CLOUDSQL["Cloud SQL\nPostgreSQL 17\nblooprod / bloo-dev"]
        SECRETMGR["Secret Manager\ncatalog-conn-{uuid}"]
        GCS["GCS Bucket\ninternal-infrab/quality\n(optional)"]
        AR["Artifact Registry\nus-east1-docker.pkg.dev"]
    end

    subgraph extdb["External Data Sources"]
        PG["PostgreSQL\nport: 5432"]
        MYSQL["MySQL / MariaDB\nport: 3306"]
        MSSQL["MS SQL Server\nport: 1433"]
        ORACLE["Oracle DB\nport: 1521"]
        SQLITE["SQLite\n(file path)"]
        MONGO["MongoDB\nport: 27017"]
    end

    subgraph cicd["CI/CD — GitHub Actions"]
        GHA["test → ci → cd"]
    end

    C1 -- "HTTP POST /\nX-API-Key header" --> MAIN
    MAIN -- "delegate" --> DISP
    DISP --> CONN_SVC
    DISP --> EXPLORE_SVC
    DISP --> META_SVC
    DISP --> INGEST_SVC
    INGEST_SVC --> JOBS_REPO
    META_SVC --> FT
    CONN_SVC --> SM_CLIENT
    SM_CLIENT -- "store / retrieve / delete\ngRPC" --> SECRETMGR
    CONN_SVC -- "SQLAlchemy\npg8000 / IAM auth" --> CLOUDSQL
    EXPLORE_SVC -- "SQLAlchemy / pymongo" --> PG
    EXPLORE_SVC -- "SQLAlchemy / pymongo" --> MYSQL
    EXPLORE_SVC -- "SQLAlchemy / pymongo" --> MSSQL
    EXPLORE_SVC -- "SQLAlchemy / pymongo" --> ORACLE
    EXPLORE_SVC -- "SQLAlchemy / pymongo" --> SQLITE
    EXPLORE_SVC -- "pymongo" --> MONGO
    META_SVC -- "SQLAlchemy" --> extdb
    INGEST_SVC -- "SQLAlchemy / pymongo" --> extdb
    INGEST_SVC -- "SQLAlchemy write" --> CLOUDSQL
    JOBS_REPO -- "SQLAlchemy" --> CLOUDSQL
    GHA -- "docker push" --> AR
    AR -- "image pull on deploy" --> cloudrun
    CLOUDSQL -. "optional versioning" .-> GCS
```

---

## Data Flow Diagram

```mermaid
sequenceDiagram
    participant Client
    participant Main as main.py
    participant Disp as Dispatcher
    participant ConnSvc as ConnectionService
    participant SM as Secret Manager
    participant ExtDB as External DB
    participant IngestSvc as IngestionService
    participant CloudSQL as Cloud SQL (bq_catalog)

    Note over Client,CloudSQL: Typical workflow: connect → explore/metadata → import → poll

    Client->>Main: POST / {op: "connect", source: {...}}
    Main->>Main: authenticate X-API-Key
    Main->>Disp: dispatch(payload)
    Disp->>ConnSvc: connect(engine, config, tenant_id)
    ConnSvc->>ExtDB: SELECT 1 (ping)
    ExtDB-->>ConnSvc: ok
    ConnSvc->>CloudSQL: INSERT bq_catalog.connections
    CloudSQL-->>ConnSvc: connection_id, expires_at
    ConnSvc->>SM: store(connection_id, creds)
    SM-->>ConnSvc: secret created
    ConnSvc-->>Client: {connection_id, expires_at}

    Client->>Main: POST / {op: "snapshot", connection_id, schema_name}
    Main->>Disp: dispatch(payload)
    Disp->>ConnSvc: resolve(engine, connection_id, tenant_id)
    ConnSvc->>CloudSQL: SELECT connections WHERE TTL > NOW()
    ConnSvc->>SM: retrieve(connection_id)
    SM-->>ConnSvc: ConnectionConfig
    Disp->>ExtDB: SELECT information_schema.columns
    ExtDB-->>Disp: column/type list
    Disp->>CloudSQL: INSERT bq_catalog.field_snapshots (versioned)
    Disp-->>Client: {snapshot_version, tables_processed}

    Client->>Main: POST / {op: "import", connection_id, source_table}
    Main->>Disp: dispatch(payload)
    Disp->>IngestSvc: create_import_job(...)
    IngestSvc->>CloudSQL: INSERT bq_catalog.import_jobs (pending)
    IngestSvc-->>Client: {job_id, status: pending} 202

    Note over IngestSvc,CloudSQL: Background thread executes
    IngestSvc->>CloudSQL: UPDATE import_jobs SET status=running
    IngestSvc->>ExtDB: SELECT * FROM source_table (batches of 500)
    ExtDB-->>IngestSvc: rows
    IngestSvc->>CloudSQL: INSERT tenant_data.{target_table}
    IngestSvc->>CloudSQL: UPSERT bq_catalog.table_registry
    IngestSvc->>CloudSQL: UPDATE import_jobs SET status=done

    Client->>Main: POST / {op: "job_status", job_id}
    Main->>Disp: dispatch(payload)
    Disp->>CloudSQL: SELECT bq_catalog.import_jobs
    CloudSQL-->>Client: {status: done, row_count}
```

---

## Module / Package Dependency Graph

```mermaid
graph LR
    subgraph entry["Entry Points"]
        MAIN["main.py"]
        SETTINGS["settings.py"]
    end

    subgraph api["app/api"]
        DISP["dispatcher.py"]
    end

    subgraph services["app/services"]
        CONN_SVC["connection_service.py"]
        EXPLORE_SVC["exploration_service.py"]
        META_SVC["metadata_service.py"]
        INGEST_SVC["ingestion_service.py"]
        CONNECTOR["connector.py"]
    end

    subgraph dto["app/dto"]
        REQ_MODELS["request_models.py"]
        CONN_MODELS["connection_models.py"]
        VALIDATORS["validators.py"]
    end

    subgraph repos["app/repositories"]
        JOBS_REPO["jobs_repo.py"]
    end

    subgraph utils["app/utils"]
        LOGGER["logger.py"]
        SM_CLIENT["secret_manager.py"]
    end

    subgraph domain["app"]
        FT["field_tracking.py"]
    end

    subgraph extlibs["External Libraries"]
        FF["functions-framework"]
        SA["SQLAlchemy 2.x"]
        PYD["pydantic-settings"]
        PD["pandas"]
        PG8["pg8000"]
        PYMYSQL["PyMySQL"]
        PYMONGO["pymongo"]
        ORADB["oracledb"]
        CLOUDSQL_C["cloud-sql-python-connector"]
        GCPSM["google-cloud-secret-manager"]
    end

    MAIN --> DISP
    MAIN --> SETTINGS
    MAIN --> FF
    MAIN --> SA
    DISP --> CONN_SVC
    DISP --> EXPLORE_SVC
    DISP --> META_SVC
    DISP --> INGEST_SVC
    DISP --> REQ_MODELS
    DISP --> SM_CLIENT
    DISP --> LOGGER
    CONN_SVC --> CONNECTOR
    CONN_SVC --> SM_CLIENT
    CONN_SVC --> CONN_MODELS
    EXPLORE_SVC --> CONNECTOR
    EXPLORE_SVC --> PD
    META_SVC --> CONNECTOR
    META_SVC --> FT
    INGEST_SVC --> CONNECTOR
    INGEST_SVC --> JOBS_REPO
    INGEST_SVC --> PD
    REQ_MODELS --> CONN_MODELS
    REQ_MODELS --> VALIDATORS
    CONN_MODELS --> VALIDATORS
    SM_CLIENT --> GCPSM
    SETTINGS --> CLOUDSQL_C
    SETTINGS --> PG8
    SA --> PG8
    SA --> PYMYSQL
    SA --> PYMONGO
    SA --> ORADB
```

---

## Database / Data Model

```mermaid
erDiagram
    connections {
        UUID connection_id PK
        TEXT engine_type
        TEXT host
        TEXT database
        TEXT schema_name
        TEXT tenant_id
        TIMESTAMP created_at
        TIMESTAMP expires_at
    }

    field_snapshots {
        SERIAL id PK
        TEXT table_name
        TEXT column_name
        TEXT data_type
        TIMESTAMP snapshot_date
        TEXT schema_name
        INT snapshot_version
        TEXT tenant_id
    }

    catalog_changes {
        SERIAL id PK
        TEXT table_name
        TEXT column_name
        TEXT old_type
        TEXT new_type
        TEXT change_type
        TIMESTAMP detected_at
        TEXT schema_name
        UUID tracking_run_id
        TEXT tenant_id
    }

    table_registry {
        SERIAL id PK
        TEXT source_engine
        TEXT source_host
        TEXT source_database
        TEXT source_schema
        TEXT source_table
        TEXT target_table
        TEXT tenant_id
        TEXT status
        BIGINT row_count
        TIMESTAMP imported_at
        TIMESTAMP last_viewed_at
        TEXT notes
    }

    import_jobs {
        UUID job_id PK
        UUID connection_id FK
        TEXT schema_name
        TEXT source_table
        TEXT target_table
        TEXT if_exists
        TEXT status
        TEXT tenant_id
        BIGINT row_count
        TEXT error_msg
        TIMESTAMP created_at
        TIMESTAMP started_at
        TIMESTAMP finished_at
    }

    import_jobs }o--|| connections : "references"
    field_snapshots }o--o{ catalog_changes : "version tracked by"
```

---

## Infrastructure & Deployment

```mermaid
graph TB
    subgraph github["GitHub Repository"]
        DEV["develop branch"]
        MAIN_BR["main branch"]
    end

    subgraph gha["GitHub Actions CI/CD"]
        TEST["job: test\npostgres:17 service\npytest unit + e2e"]
        CI_JOB["job: ci\nbuild Docker image\npush to Artifact Registry"]
        CD_JOB["job: cd\ngcloud run deploy"]
    end

    subgraph staging["GCP Project: bloodev-proci"]
        AR_DEV["Artifact Registry\nus-east1-docker.pkg.dev/bloodev-proci/blooquality"]
        RUN_DEV["Cloud Run\nblooquality-catalog\nport 8080"]
        SQL_DEV["Cloud SQL\nbloo-dev (PostgreSQL)\ndb: blooquality-dev4"]
        SM_DEV["Secret Manager\nCATALOG-API-KEY"]
    end

    subgraph prod["GCP Project: blooprod"]
        AR_PROD["Artifact Registry\nus-east1-docker.pkg.dev/blooprod/blooquality"]
        RUN_PROD["Cloud Run\nblooquality-catalog\nport 8080"]
        SQL_PROD["Cloud SQL\nblooprod (PostgreSQL)\ndb: demo_bq"]
        SM_PROD["Secret Manager\nCATALOG-API-KEY"]
    end

    DEV --> TEST
    MAIN_BR --> TEST
    TEST --> CI_JOB
    CI_JOB -- "develop → push" --> AR_DEV
    CI_JOB -- "main → push" --> AR_PROD
    AR_DEV --> CD_JOB
    AR_PROD --> CD_JOB
    CD_JOB -- "develop" --> RUN_DEV
    CD_JOB -- "main" --> RUN_PROD
    RUN_DEV -- "Cloud SQL Connector\nIAM auth" --> SQL_DEV
    RUN_PROD -- "Cloud SQL Connector\nIAM auth" --> SQL_PROD
    RUN_DEV -- "Secret Manager API" --> SM_DEV
    RUN_PROD -- "Secret Manager API" --> SM_PROD
```

---

## Environment Variables Reference

| Variable | Component | Default | Description |
|---|---|---|---|
| `ENVIRONMENT` | settings.py | `production` | Runtime environment: `production`, `staging`, or `test` |
| `DEBUG` | settings.py | `false` | Enable debug mode (development only) |
| `API_KEY` | main.py / settings.py | `""` | Secret value for `X-API-Key` header auth. Empty = auth disabled (dev mode) |
| `INSTANCE_CONNECTION_NAME` | settings.py | `blooprod:us-east1:blooprod` | Cloud SQL connection name (`project:region:instance`) |
| `DB_NAME` | settings.py | `demo_bq` | PostgreSQL database name |
| `DB_USER` | settings.py | `catalog` | IAM service account email for DB auth (`user@project.iam`) |
| `DB_PASSWORD` | settings.py | `""` | DB password (local dev only; production uses IAM auth) |
| `DB_HOST` | settings.py | `""` | DB host for direct TCP connections (local dev only) |
| `DB_PORT` | settings.py | `5432` | DB port for direct TCP connections (local dev only) |
| `CATALOG_SCHEMA` | settings.py | `bq_catalog` | PostgreSQL schema for catalog tables |
| `DATA_SCHEMA` | settings.py | `tenant_data` | PostgreSQL schema for imported external tables |
| `GCP_PROJECT_ID` | settings.py | `""` | GCP project ID for Secret Manager. Derived from `INSTANCE_CONNECTION_NAME` if empty |
| `GCS_BUCKET_NAME` | settings.py | `""` | GCS bucket for optional data versioning |
| `GCS_PATH_NEW` | settings.py | `versionamiento/nuevos` | GCS path prefix for new-version files |
| `GCS_PATH_OLD` | settings.py | `versionamiento/antiguos` | GCS path prefix for old-version files |
| `PORT` | Dockerfile | `8080` | Port exposed by the container |

---

## Component Descriptions

### main.py — HTTP Entry Point

The single Cloud Function entry point decorated with `@functions_framework.http`. Handles CORS preflight (`OPTIONS`), validates the `X-API-Key` header against `settings.api_key`, and builds a SQLAlchemy engine using `settings.get_db_creator()` (Cloud SQL IAM auth in production, direct TCP in local dev). All business logic is delegated to `Dispatcher`. Engine construction uses a pool of 5 connections with 30-second timeout and 30-minute recycle.

### app/api/dispatcher.py — Central Router

Instantiated once per request. Constructs all four service objects and routes to the correct handler based on `operation_type`. Validates each incoming payload with the matching Pydantic model before calling the service. Returns `(dict, int)` tuples that `main.py` wraps with CORS headers. The `tenant_id` field (default `"default"`) scopes every operation.

### app/services/connection_service.py — Connection Lifecycle

Manages the full lifecycle of external source connections. On `connect`: pings the source (SQLAlchemy `SELECT 1` or MongoDB `ping`), inserts metadata into `bq_catalog.connections`, stores credentials as JSON in Secret Manager under `catalog-conn-{uuid}`. On `resolve`: checks TTL validity in the DB then retrieves credentials from Secret Manager to reconstruct a `ConnectionConfig`. On `disconnect`: deletes the secret and the DB row. Expired connections (TTL 4h) are purged on each `connect` call.

### app/services/connector.py — External Engine Factory

Stateless factory. Builds SQLAlchemy engines for SQL sources (PostgreSQL, MySQL, MariaDB, MSSQL, Oracle, SQLite) or a pymongo `MongoClient` for MongoDB. Each engine uses a small pool (size 2, no overflow) with `pool_pre_ping=True`. Oracle supports both SID and service_name modes. MSSQL requires ODBC Driver 17 to be installed on the container host.

### app/services/exploration_service.py — Source Exploration

Read-only queries against external sources. `list_schemas` and `list_tables` use engine-specific introspection queries (INFORMATION_SCHEMA, `sys.databases`, `all_users`, etc.). `preview` executes a `SELECT * LIMIT N` (1–10,000 rows). `full_scan` reads the full table in 500-row chunks via `pd.read_sql` and returns all rows as a list of dicts — intended for complete data transfer, not sampling.

### app/services/metadata_service.py — Schema Governance

`snapshot`: scans all tables of an external schema via `information_schema.columns` and persists a versioned snapshot in `bq_catalog.field_snapshots`. Version numbers are incremental per schema/tenant. `field_tracking`: compares current external columns against the latest snapshot to detect ADDED, REMOVED, and TYPE_CHANGED events, persists changes in `bq_catalog.catalog_changes` with a `tracking_run_id` UUID, and auto-saves a new snapshot. `bloo_audit`: read-only count of tables/fields, no writes.

### app/services/ingestion_service.py — Async Import

`create_import_job` creates a job record (status `pending`) and launches a daemon thread immediately, returning `202` to the client. The thread transitions: `pending → running → done | failed`. SQL imports use batched `SELECT LIMIT/OFFSET` + raw `INSERT` (pandas 2.x is incompatible with SA 2.x `.to_sql` for parameterized writes). MongoDB imports use `pymongo.find().skip().limit()` with pandas `.to_sql`. All rows are normalized (bytes→hex, dicts/lists→JSON string). On completion, `table_registry` is upserted with source provenance and row count. The `if_exists: "skip"` policy short-circuits before creating a job if the source table is already registered.

### app/repositories/jobs_repo.py — Job CRUD

Thin repository over `bq_catalog.import_jobs`. Handles DDL idempotency (`CREATE TABLE IF NOT EXISTS`), job creation (returns UUID), and state transitions (`set_running`, `set_done`, `set_failed`). All operations are tenant-scoped.

### app/field_tracking.py — Field Diff Engine

`FieldTracker.get_current_fields` reads `information_schema.columns` ordered by `ordinal_position`. `detect_changes` computes a symmetric diff between current and previous field sets, producing typed `FieldChange` dataclass instances. Not MongoDB-compatible (uses SQL `information_schema`).

### app/utils/secret_manager.py — GCP Secret Manager Client

Lazy-initializes the Google Cloud `SecretManagerServiceClient` (avoids import cost when mocked in tests). Secrets are named `catalog-conn-{connection_id}` and contain the full `ConnectionConfig` as JSON. The client is used only for connection credentials; the `API_KEY` secret is injected via Cloud Run env vars at deploy time.

### settings.py — Centralized Configuration

Pydantic `BaseSettings` with `.env` file support. `get_db_creator()` returns a SQLAlchemy `creator` function: if `DB_HOST` and `DB_PASSWORD` are set (local dev), uses direct TCP via `pg8000`; otherwise uses `cloud-sql-python-connector` with `enable_iam_auth=True` (production). Singleton via `@lru_cache(maxsize=1)`.

---

## Optional / Conditional Features

| Feature | Condition | Notes |
|---|---|---|
| API Key authentication | `API_KEY` env var non-empty | If empty, auth is disabled — intended for local development only |
| Cloud SQL IAM auth | `DB_HOST` / `DB_PASSWORD` not set | Default production path. Requires `cloud-sql-python-connector` |
| Direct TCP DB connection | `DB_HOST` and `DB_PASSWORD` both set | Local development path using `pg8000` directly |
| GCP Secret Manager | `SecretManagerClient` initialized | Skipped in tests via mock; required in all real deployments |
| GCS versioning | `GCS_BUCKET_NAME` non-empty | Not implemented in current service code; env vars are declared but unused |
| MongoDB support | `engine_type: "mongodb"` | Requires `pymongo`; `snapshot` and `field_tracking` are not supported for MongoDB |
| MSSQL support | `engine_type: "mssql"` | Requires ODBC Driver 17 installed on the container OS (`msodbcsql17`) |
| Oracle support | `engine_type: "oracle"` | Uses `python-oracledb` (successor to `cx_Oracle`); supports SID and service_name |

---

## Build & Runtime Notes

- **Base image**: `python:3.11-slim` — minimal Debian image, no ODBC drivers pre-installed (MSSQL requires additional layer)
- **Package manager**: `pip` installing from `requirements.txt` in the Docker build; `uv` + `pyproject.toml` for local development
- **Runtime framework**: `functions-framework` wraps the function in a Flask dev server for local invocation and a Gunicorn-based server for production
- **Async import**: daemon threads (not async/await). Cloud Run instances must stay alive long enough for threads to complete; set a generous request timeout (>60s) for large imports
- **SQLAlchemy pool**: internal DB uses `pool_size=5, max_overflow=2`; external source connections use `pool_size=2, max_overflow=0` to avoid connection exhaustion on ephemeral sources
- **Batch size**: `BATCH_SIZE = 500` rows per chunk for SQL imports; MongoDB imports also use 500-document batches
- **Deployment authentication**: uses GitHub OIDC Workload Identity Federation (`projects/491988234394/locations/global/workloadIdentityPools/github/providers/pcb-code`) — no long-lived service account keys in CI
- **Multi-tenancy migration**: `schema.sql` includes idempotent `ALTER TABLE … ADD COLUMN IF NOT EXISTS tenant_id` statements for upgrading existing deployments

---

## Scan Metadata

```
Files scanned : main.py · settings.py · pyproject.toml · Dockerfile
                .env.example · schema.sql · README.md
                .github/workflows/ci.yaml
                app/__init__.py · app/field_tracking.py
                app/api/__init__.py · app/api/dispatcher.py
                app/dto/__init__.py · app/dto/connection_models.py
                app/dto/request_models.py · app/dto/validators.py
                app/repositories/__init__.py · app/repositories/jobs_repo.py
                app/services/__init__.py · app/services/connection_service.py
                app/services/connector.py · app/services/exploration_service.py
                app/services/ingestion_service.py · app/services/metadata_service.py
                app/utils/__init__.py · app/utils/logger.py
                app/utils/secret_manager.py
                tests/conftest.py · tests/__init__.py
                tests/test_auth_connection_before_import.py
                tests/test_catalog_service.py · tests/test_connection_service.py
                tests/test_e2e_catalog.py · tests/test_field_tracker.py
                tests/test_handlers.py · tests/test_ingestion_service.py
                tests/test_jobs_repo.py · tests/test_request_models.py
Scan timestamp: 2026-05-22T00:00:00
Project type  : Python HTTP Cloud Function / Cloud Run
Primary lang  : Python 3.11
```
