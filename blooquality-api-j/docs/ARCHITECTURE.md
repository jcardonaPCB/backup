# Blooquality API — Architecture Reference

> **Generated:** 2026-05-22T00:00:00Z
> **Scanned files:** 27 key files · 165+ Java source files
> **Generator:** /drawthis — Claude Code

---

## Project Overview

Blooquality API is a multi-tenant data quality orchestration backend built on **Quarkus 3.x** (Java 21). It exposes REST endpoints for configuring data quality rules, parameterizing data sources, triggering Spark-based analysis jobs (diagnosis, remediation, profiling), and managing findings and fix plans. Each tenant (Keycloak organisation) gets its own isolated PostgreSQL database resolved dynamically via **etcd**, while the application itself is deployed as a single container on **Kubernetes** (GKE). A separate public **Sandbox** mode lets unauthenticated users trial the platform using a lightweight custom-JWT flow backed by a shared sandbox database.

The system integrates with an external **Catalog API** (two-layer auth: GCP IAM Bearer token + `X-API-Key`) for data source exploration and ingestion, and with a **RuleMaker API** for external rule resolution. Spark jobs are submitted as `SparkApplication` CRDs to a dedicated `bloo-spark` Kubernetes namespace and scheduled through **Yunikorn**. Artifacts (Spark config blobs) are staged in **Google Cloud Storage** before job submission. The application is deployed via a Helm chart with Istio service-mesh integration.

---

## High-Level System Architecture

```mermaid
graph TB
    subgraph Clients
        FE["Frontend SPA"]
        SandboxUser["Sandbox User\n(unauthenticated)"]
    end

    subgraph GKE["Google Kubernetes Engine"]
        subgraph AppNS["Namespace: blooquality"]
            API["Blooquality API\nQuarkus / Java 21\nport: 8080 | metrics: 9000"]
        end
        subgraph SparkNS["Namespace: bloo-spark"]
            SparkDiag["SparkApplication\nDiagnosis Job"]
            SparkRem["SparkApplication\nRemediation Job"]
            SparkProf["SparkApplication\nProfiling Job"]
        end
        SparkOp["Spark Operator\n(CRD controller)"]
        Yunikorn["Yunikorn\n(batch scheduler)"]
    end

    subgraph GCP["Google Cloud Platform"]
        GCS["Cloud Storage\nbucket: spark configs JSON"]
        CloudSQL_T["Cloud SQL (PostgreSQL)\nper-tenant DBs\nbq_internal schema"]
        CloudSQL_SB["Cloud SQL (PostgreSQL)\nSandbox DB\ntenant_data schema"]
        ArtReg["Artifact Registry\nus-east1-docker.pkg.dev"]
    end

    subgraph External["External Services"]
        Keycloak["Keycloak (OIDC)\nIssues org-claim JWTs\nrole: user + admin"]
        Etcd["etcd cluster\n/blooquality/config_db/{tenant}"]
        CatalogAPI["Catalog API\nHTTP POST /\ndata source explorer"]
        RuleMakerAPI["RuleMaker API\nexternal rule resolver"]
    end

    subgraph Istio["Istio Service Mesh"]
        VS["VirtualService"]
        DR["DestinationRule"]
        AP["AuthorizationPolicy"]
    end

    FE -- "HTTPS REST + OIDC JWT" --> VS
    SandboxUser -- "HTTPS REST + X-Sandbox-Token" --> VS
    VS --> API
    API -- "JDBC / Cloud SQL Connector (IAM)" --> CloudSQL_T
    API -- "JDBC (sandbox)" --> CloudSQL_SB
    API -- "gRPC / TCP" --> Etcd
    API -- "HTTP POST Bearer+X-API-Key" --> CatalogAPI
    API -- "HTTP REST" --> RuleMakerAPI
    API -- "GCS SDK (ADC)" --> GCS
    API -- "Fabric8 k8s client" --> SparkOp
    SparkOp -- "creates pods" --> SparkDiag & SparkRem & SparkProf
    Yunikorn -- "schedules" --> SparkDiag & SparkRem & SparkProf
    SparkDiag & SparkRem & SparkProf -- "reads config from" --> GCS
    SparkDiag & SparkRem & SparkProf -- "reads/writes" --> CloudSQL_T
    API -- "Keycloak OIDC" --> Keycloak
    GithubCI["GitHub Actions CI"] -- "docker push" --> ArtReg
    ArtReg -- "image pull" --> API
```

---

## Data Flow Diagram

```mermaid
sequenceDiagram
    participant C as Client / Frontend
    participant API as Blooquality API
    participant KC as Keycloak (OIDC)
    participant ETCD as etcd
    participant DB as Tenant PostgreSQL
    participant GCS as Google Cloud Storage
    participant K8S as Kubernetes (SparkOperator)
    participant SP as Spark Job Pod
    participant CAT as Catalog API

    Note over C,KC: Main API flow — authenticated tenant user

    C->>KC: OIDC login → JWT with org claim
    KC-->>C: access_token (org=<tenant_id>)
    C->>API: POST /jobs/run-diag {sourceId} + Bearer JWT

    API->>KC: validate token (OIDC introspection)
    KC-->>API: identity + roles

    API->>ETCD: GET /blooquality/config_db/<tenant_id>
    ETCD-->>API: {host, name, user?, pass?}

    API->>DB: SELECT rules, sources, fields (JPA/Hibernate multi-tenant)
    DB-->>API: rule configs + source fields

    API->>GCS: upload NotebookConfig JSON → gs://bucket/prefix/<uuid>_<tenant>.json
    GCS-->>API: GCS path

    API->>K8S: CREATE SparkApplication CRD (namespace: bloo-spark)
    K8S-->>API: 202 Accepted

    K8S->>SP: schedule via Yunikorn, start driver+executor pods
    SP->>GCS: read job config JSON
    SP->>DB: read/write diagnosis results

    C->>API: GET /jobs?jobType=DIAGNOSIS
    API->>K8S: list SparkApplications (by tenant label)
    K8S-->>API: SparkApplication list + status
    API-->>C: [{sparkApplicationId, state, creationTimestamp}]

    Note over C,CAT: Catalog flow — data source exploration

    C->>API: POST /catalog/connect {engineType, host, ...}
    API->>CAT: POST / {operation_type:connect, source:{...}, tenant_id, ...} + Bearer+X-API-Key
    CAT-->>API: {connection_id, ...}
    API-->>C: connection result
```

---

## Module / Package Dependency Graph

```mermaid
graph LR
    subgraph Controllers
        CJ[CronJobController]
        JC[JobController]
        CAT_C[CatalogController]
        SC[SandboxController]
        PC[ParameterizationControllers]
        DC[DiagnosisController]
        RC[RemediationController]
        RLC[RuleControllers]
        TC[TableController]
        GC[GlossaryController]
    end

    subgraph Services
        JS[JobService]
        DRS[DiagRemService]
        PROFS[ProfilingService]
        CATS[CatalogService]
        SS[SourceService]
        SubS[SubsidiaryService]
        FS[FindingService]
        FPS[FixPlanService]
        RS[RuleService]
        CJS[CronJobService]
        ETCD[EtcdService]
        GCP_ST[StorageService]
        GCP_IT[GcpIdentityTokenService]
        SandboxSvcs[SandboxServices]
    end

    subgraph Repositories
        RuleRepo[RuleRepository]
        SourceRepo[SourceRepository]
        FindRepo[FindingRepository]
        CronRepo[CronJobRepository]
        ExtRuleRepo[ExternalRuleRepository]
        SandboxRepos[SandboxRepositories]
    end

    subgraph Security
        BIA[BlooIdentityAugmentor]
        TCR[InternalTenantConnectionResolver]
        SRF[SandboxRequestFilter]
        SJWT[SandboxJwtService]
    end

    subgraph RestClients
        CatRC[CatalogResource]
        RMR[RuleMakerResource]
        CCF[CatalogClientFilter]
    end

    subgraph ExternalLibs
        Fabric8[Fabric8 K8s Client]
        JetCD[jetcd-core]
        QuarkusOIDC[quarkus-oidc]
        HibernateORM[quarkus-hibernate-orm]
        GCSLib[quarkus-google-cloud-storage]
        JJWT[jjwt-api]
        MapStruct[mapstruct]
        ApachePOI[apache-poi]
        Micrometer[micrometer-prometheus]
    end

    JC --> JS & DRS & PROFS
    DRS --> JS & RuleRepo & ExtRuleRepo & SS & GCP_ST & RMR
    CATS --> CatRC
    CatRC --> CCF
    CCF --> GCP_IT
    TCR --> ETCD
    BIA --> QuarkusOIDC
    SRF --> SJWT

    JS --> Fabric8
    ETCD --> JetCD
    TCR --> HibernateORM
    GCP_ST --> GCSLib
    SandboxSvcs --> SandboxRepos
    SandboxSvcs --> GCP_ST & Fabric8
```

---

## Database / Data Model

```mermaid
erDiagram
    subsidiary {
        bigint id PK
        text name
        text nit
        text contact
        timestamp created_at
        timestamp updated_at
    }
    subsidiary_users {
        uuid user_id PK
        text username
        bigint subsidiary_id FK
    }
    source {
        bigint id PK
        text name
        text source_table
        bigint subsidiary_id FK
    }
    information_asset {
        bigint id PK
        text name
        text classification_type
        text confidentiality
        text integrity
        text format
        text language
        text update_frequency
        bigint subsidiary_id FK
        bigint information_asset_id FK
    }
    information_asset_source {
        bigint information_assets_id FK
        bigint sources_id FK
    }
    source_field {
        bigint id PK
        text name
        text internal_type
        text friendly_name
        bigint source_id FK
        bigint type_id FK
    }
    field_type {
        bigint id PK
        text name
        bigint subsidiary_id FK
    }
    rule_type {
        bigint id PK
        text name
        bigint subsidiary_id FK
    }
    rule {
        bigint id PK
        text name
        text expression
        text dimension
        text type
        text status
        text application_type
        bigint subsidiary_id FK
        bigint rule_type_id FK
    }
    field_rule {
        bigint id FK
    }
    source_rule {
        bigint id FK
        bigint source_id FK
    }
    python_fun_rule {
        bigint id FK
    }
    ai_fun_rule {
        bigint id FK
    }
    external_rule {
        uuid external_rule PK
        bigint sf_id FK
    }
    field_rule_source_field {
        bigint rules_id FK
        bigint source_fields_id FK
    }
    python_fun_rule_source_field {
        bigint python_fun_rule_id FK
        bigint source_fields_id FK
    }
    finding {
        bigint id PK
        text name
        text analysis
        date date
        text status
        bigint subsidiary_id FK
        bigint information_asset_id FK
        bigint rule_id FK
        bigint source_field_id FK
        bigint fix_plan_id FK
    }
    fix_plan {
        bigint id PK
        text action_type
        text priority
        text status
        text quality_manager
        bigint subsidiary_id FK
        bigint finding_id FK
        bigint fix_rule_id FK
    }
    cron_job {
        bigint id PK
        text type
        text frequency
        text status
        bigint subsidiary_id FK
        bigint information_asset_id FK
    }
    glossary {
        bigint id PK
        text name
        text description
        bigint subsidiary_id FK
    }
    glossary_source_field {
        bigint source_fields_id FK
        bigint glossary_id FK
    }
    sandbox_users {
        uuid user_id PK
        text email
        timestamp created_at
    }

    subsidiary ||--o{ subsidiary_users : "has"
    subsidiary ||--o{ source : "owns"
    subsidiary ||--o{ information_asset : "owns"
    subsidiary ||--o{ finding : "scopes"
    subsidiary ||--o{ fix_plan : "scopes"
    subsidiary ||--o{ cron_job : "schedules"
    subsidiary ||--o{ glossary : "maintains"
    information_asset ||--o{ information_asset_source : "linked via"
    source ||--o{ information_asset_source : "linked via"
    source ||--o{ source_field : "contains"
    source_field ||--o{ field_rule_source_field : "used in"
    source_field ||--o{ python_fun_rule_source_field : "used in"
    source_field ||--o{ external_rule : "has"
    field_type ||--o{ source_field : "types"
    rule_type ||--o{ rule : "classifies"
    rule ||--|| field_rule : "specialised as"
    rule ||--|| source_rule : "specialised as"
    rule ||--|| python_fun_rule : "specialised as"
    rule ||--|| ai_fun_rule : "specialised as"
    field_rule ||--o{ field_rule_source_field : "applies to"
    python_fun_rule ||--o{ python_fun_rule_source_field : "applies to"
    source ||--|| source_rule : "bound by"
    rule ||--o{ finding : "triggers"
    finding ||--o{ fix_plan : "resolved by"
    information_asset ||--o{ finding : "in scope of"
    information_asset ||--o{ cron_job : "scheduled on"
    source_field ||--o{ finding : "affected field"
    glossary ||--o{ glossary_source_field : "terms"
    source_field ||--o{ glossary_source_field : "annotated by"
```

---

## Infrastructure & Deployment

```mermaid
graph TB
    subgraph GHCI["GitHub Actions CI"]
        Push["git push\n(master/develop)"]
        Build["docker build\n(eclipse-temurin:21-jdk)"]
        Push2["docker push"]
    end

    subgraph ArtReg["GCP Artifact Registry"]
        DevImage["us-east1-docker.pkg.dev/bloodev-proci/blooquality/blooquality-api:tag"]
        ProdImage["us-east1-docker.pkg.dev/blooprod/blooquality/blooquality-api:tag"]
    end

    subgraph GKE["Google Kubernetes Engine"]
        subgraph NS_BQ["Namespace: blooquality (Helm release)"]
            Deploy["Deployment\nblooquality-api\nreplicas: N"]
            Svc["Service (LoadBalancer)\nport: 8080 | metrics: 9000"]
            SA["ServiceAccount\nblooquality-sa"]
            Role["Role (RBAC)\nSparkApplication CRD r/w"]
            CM["ConfigMap\nenv vars"]
            HPA["HorizontalPodAutoscaler"]
        end
        subgraph NS_BQ_ISTIO["Istio for blooquality NS"]
            VirtSvc["VirtualService"]
            DestRule["DestinationRule"]
            AuthzPol["AuthorizationPolicy"]
        end
        subgraph NS_SPARK["Namespace: bloo-spark"]
            SparkApps["SparkApplication CRDs"]
            Yunikorn["Yunikorn Scheduler\nqueue: root.blooquality"]
        end
        subgraph NS_INFRA["Namespace: blooinfra"]
            EtcdSvc["etcd.blooinfra.svc"]
        end
    end

    Push --> Build --> Push2
    Push2 -- develop --> DevImage
    Push2 -- master --> ProdImage
    DevImage --> Deploy
    ProdImage --> Deploy
    Deploy --> Svc
    Deploy --> SA --> Role
    CM --> Deploy
    HPA --> Deploy
    VirtSvc --> Svc
    AuthzPol --> Svc
    Deploy -- "creates SparkApplication" --> SparkApps
    SparkApps --> Yunikorn
    Deploy -- "DNS" --> EtcdSvc
```

---

## Environment Variables Reference

| Variable | Component | Default | Description |
|---|---|---|---|
| `QUARKUS_OIDC_AUTH_SERVER_URL` | API | — | Keycloak realm URL for OIDC token validation |
| `ETCD_HOST` | API / Spark | — | etcd endpoint(s), e.g. `http://etcd.blooinfra.svc:2379` |
| `ETCD_USER` | API | — | etcd username (optional, anonymous allowed) |
| `ETCD_PASS` | API | — | etcd password (optional) |
| `GCP_PROJECT` | API | `dev-project` | GCP project ID for Cloud Storage |
| `GCP_REGION` | CI / infra | — | GCP region used by CI pipeline |
| `GCP_CLUSTER_NAME` | CI / infra | — | GKE cluster name |
| `GCP_BUCKET_NAME` | API | `dev-bucket` | GCS bucket for Spark job config JSON blobs |
| `BLOOQUALITY_CATALOG_API_URL` | API | `http://localhost:8081` (dev) | Base URL of the external Catalog API |
| `BLOOQUALITY_CATALOG_API_KEY` | API | `dev-key` (dev) | `X-API-Key` header value for the Catalog API |
| `SANDBOX_JWT_SECRET` | API | random fallback | HMAC secret for signing/verifying sandbox JWTs |
| `SANDBOX_JWT_EXPIRATION_HOURS` | API | `3` | Lifetime (hours) of issued sandbox tokens |
| `jobs.namespace` | API | `bloo-spark` | Kubernetes namespace for SparkApplication CRDs |
| `jobs.memory` / `jobs.memoryLimit` | API | `2g` / `3g` | Spark driver/executor memory requests/limits |
| `jobs.memoryOverhead` | API | `512m` | Spark memory overhead |
| `jobs.dbIamUser` | API / Spark | `bloospark@blooprod.iam` | GCP IAM user used by Spark pods for DB auth |
| `jobs.diagnosis.image` / `jobs.profiling.image` / `jobs.remediation.image` | API | — | Container image for each Spark job type |
| `gcp.iamuser` | API | `blooquality-api@blooprod.iam` | GCP IAM user for the API's Cloud SQL connection |

---

## Component Descriptions

### REST API (Quarkus Application)

The single deployable unit. Exposes HTTP on port `8080` and metrics on port `9000` (Prometheus/Micrometer). Built with Quarkus REST (RESTEasy Reactive) and uses virtual threads (`@RunOnVirtualThread`) for blocking I/O calls (Kubernetes client, etcd, JDBC).

**Route groups:**

| Path prefix | Auth | Purpose |
|---|---|---|
| `/jobs/*` | OIDC `admin` role | Submit and monitor Spark jobs |
| `/catalog/*` | OIDC | Proxy operations to Catalog API |
| `/parameterization/*` | OIDC | Manage subsidiaries, sources, fields |
| `/rules/*` | OIDC | CRUD for rules and rule types |
| `/diagnosis/*` | OIDC | Manage findings |
| `/remediation/*` | OIDC | Manage fix plans |
| `/cron-jobs/*` | OIDC | Scheduled job configuration |
| `/data/*` | OIDC | Glossary management |
| `/sandbox/*` | Custom JWT (`X-Sandbox-Token`) | Free-tier sandbox mode |
| `/debug/*` | Permit (no auth) | GCP token debug utilities |
| `/metrics` | Management port 9000 | Prometheus scrape endpoint |

### Multi-Tenant Database Resolution

Each Keycloak organisation becomes a tenant. On the first request from a tenant, `InternalTenantConnectionResolver` looks up `/blooquality/config_db/<tenant_id>` in etcd and builds a dedicated Agroal connection pool (max size 2). Two connection modes are supported:

- **Standard PostgreSQL** (`user`+`pass` present in etcd): `jdbc:postgresql://<host>:5432/<db>?ssl=require`
- **GCP Cloud SQL IAM** (no credentials in etcd): uses `com.google.cloud.sql.postgres.SocketFactory` with IAM auth, the host field is the Cloud SQL instance name.

Connection pools are cached in a `ConcurrentHashMap` for the process lifetime.

### EtcdService

Wraps the `jetcd-core` client. Reads keys from `/blooquality/config_db/` prefix with a 4-second timeout. Deserializes the JSON value into `{host, name, user?, pass?}`. Used exclusively by `InternalTenantConnectionResolver`.

### JobService / DiagRemService / ProfilingService

`DiagRemService.runJob()` orchestrates diagnosis/remediation:
1. Loads rules and source fields from the tenant DB (one transaction).
2. Optionally calls `RuleMakerAPI` to resolve external rule expressions.
3. Serializes a `NotebookConfig` JSON to GCS via `StorageService`.
4. Submits a `SparkApplication` CRD (Fabric8 Kubernetes client) to `bloo-spark` namespace.

`JobService` checks for already-running jobs (by tenant+type labels, max 50) before submitting a new one to prevent duplicates. Jobs are optionally routed through the Yunikorn batch scheduler (`queue: root.blooquality`).

### CatalogService / CatalogResource

Single-endpoint REST client (`POST /`) that dispatches named operations (`connect`, `disconnect`, `list_schemas`, `list_tables`, `preview`, `import`, `snapshot`, `field_tracking`, `bloo_audit`, `job_status`, `get_registry`, `update_status`) to the Catalog API. Every outbound request is enriched with:

- `tenant_id` from the Keycloak `org` claim
- `Authorization: Bearer <GCP Identity Token>` (fetched from GCE metadata server, cached, refreshed 5 min before expiry; falls back to `gcloud auth print-identity-token` in dev)
- `X-API-Key` header when `catalog.api-key` is configured

### Sandbox Module

Provides a trial/free-tier environment under `/sandbox/*`. Uses its own JWT-based auth (`X-Sandbox-Token`) handled by `SandboxRequestFilter`. Users register with their email at `POST /sandbox/register` (no token required) and receive a token valid for 3 hours. Sandbox jobs run against a dedicated sandbox PostgreSQL schema (`tenant_data`), whose connection details also come from etcd under key `/blooquality/config_db/sandbox`. Supports CSV/Excel file upload (Apache POI + Commons CSV), column profiling, diagnosis, and auto-diagnosis via dedicated Spark jobs.

### Security

**Main API**: Quarkus OIDC validates JWTs against Keycloak. `BlooIdentityAugmentor` extracts the `org` claim from the `resource_access/blooquality/roles` path and attaches it as a `SecurityIdentity` attribute, also enforcing the `user` role. Admin-only endpoints additionally require the `admin` role.

**Sandbox**: `SandboxRequestFilter` (JAX-RS `@Provider`) intercepts all `/sandbox/*` paths, parses the `X-Sandbox-Token` header via `SandboxJwtService` (JJWT), and populates a request-scoped `SandboxContext` (UUID + email).

### GcpIdentityTokenService

Fetches a GCP identity token from the GCE metadata server (`http://metadata.google.internal/…`) using the catalog URL as the audience. Caches the token and proactively refreshes 5 minutes before expiry. Falls back to `gcloud auth print-identity-token` for local development.

### StorageService

Uploads job configuration JSON blobs to GCS using `StorageOptions.newBuilder().setProjectId(…).build()` (Application Default Credentials). Returns a `gs://bucket/path` URI passed as `--path` to the Spark job.

### Metrics

Uses Quarkus Micrometer + Prometheus registry. A custom `@BlooCount` annotation (interceptor) increments per-job-type counters (`bloo_blooquality_process_started{jobType=...}`). Metrics are served on a dedicated management port to keep them separated from traffic-bearing endpoints.

---

## Optional / Conditional Features

| Feature | Condition | Notes |
|---|---|---|
| Yunikorn batch scheduling | `jobs.useYunikorn=true` (default) | Disabling falls back to default Kubernetes scheduler |
| GCP Cloud SQL IAM auth | No `user`/`pass` in etcd key | Requires `com.google.cloud.sql` socket factory and `enableIamAuth=true` |
| Standard PostgreSQL auth | `user`+`pass` present in etcd | TLS required (`ssl=require`) |
| GCP Bearer token for Catalog | `catalog.url` is non-blank | In dev without metadata server, falls back to `gcloud` CLI |
| Catalog `X-API-Key` | `catalog.api-key` is non-blank | Skipped silently when blank |
| Sandbox mode | Always enabled | Routes `/sandbox/*` bypass OIDC; guarded by custom JWT only |
| Quarkus dev mode SQL logging | `%dev` profile | `hibernate-orm.log.sql=true`, live-reload instrumentation |
| Native image build | `Dockerfile.native` | Separate Dockerfile using GraalVM native compile (not used in CI) |
| SonarQube analysis | `sonarqube` Gradle plugin | Configured but not wired to CI pipeline yet |

---

## Build & Runtime Notes

**Build** (`Dockerfile`):
1. Stage 1 — `eclipse-temurin:21-jdk`: runs `./gradlew build -x test`, produces a Quarkus fast-jar under `build/quarkus-app/`.
2. Stage 2 — `registry.access.redhat.com/ubi9/openjdk-21:1.21`: copies the fast-jar layout (`lib/`, `app/`, `quarkus/`, `quarkus-run.jar`) and runs via `/opt/jboss/container/java/run/run-java.sh`.

The native Dockerfile (`Dockerfile.native`) follows the same pattern but is not part of the CI pipeline.

**Runtime requirements:**
- Java 21 (virtual threads used extensively via `@RunOnVirtualThread`)
- `JAVA_OPTS_APPEND=-Dquarkus.http.host=0.0.0.0 -Djava.util.logging.manager=org.jboss.logmanager.LogManager`
- Kubernetes `ServiceAccount` with RBAC `Role` granting `get`, `list`, `create`, `update`, `delete` on `sparkapplications` CRD in the `bloo-spark` namespace
- Application Default Credentials on the pod for GCS access (Workload Identity recommended)
- Access to etcd service at `etcd.blooinfra.svc`
- Liquibase/Liquibase YAML changelogs run at startup (`master.yaml` → V1–V4)

**Database migrations** (Liquibase, `src/main/resources/db/changelog/`):
| Migration | Content |
|---|---|
| V1 | Initial schema: all core tables + FK constraints in `bq_internal` schema |
| V2 | Adds `python_fun_rule` + `python_fun_rule_source_field` tables |
| V3 | Adds `ai_fun_rule` table |
| V4 | Adds `sandbox_users` table + email index |

---

## Scan Metadata

```
Files scanned : build.gradle.kts, Dockerfile, Dockerfile.native, .env.example,
                src/main/resources/application.yaml,
                src/main/resources/db/changelog/V1__initial_schema.yaml,
                src/main/resources/db/changelog/V2__add_python_fun_rule.yaml,
                src/main/resources/db/changelog/V4__sandbox_users_table.yaml,
                chart/Chart.yaml, chart/values.yaml,
                chart/templates/deployment.yaml, chart/templates/configmap.yaml,
                chart/templates/istio/virtual-service.yaml,
                .github/workflows/ci.yaml,
                JobService.java, DiagRemService.java, ProfilingService.java,
                JobController.java, CatalogService.java, CatalogResource.java,
                CatalogClientFilter.java, EtcdService.java, JobsConfig.java,
                BlooIdentityAugmentor.java, InternalTenantConnectionResolver.java,
                SandboxRequestFilter.java, GcpIdentityTokenService.java,
                StorageService.java  (+ 165 additional Java source files enumerated)
Scan timestamp: 2026-05-22T00:00:00Z
Project type  : Java / Quarkus REST microservice (single deployable unit)
Primary lang  : Java 21
```
