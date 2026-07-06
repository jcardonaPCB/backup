# Blooquality API – Complete Project Documentation

> **Audience**: New developer coming from a TypeScript background with basic Java knowledge.
> **Purpose**: Give you a thorough understanding of the codebase so you can maintain and extend it confidently.

---

## Table of Contents

1. [What Is This Project?](#1-what-is-this-project)
2. [Tech Stack at a Glance](#2-tech-stack-at-a-glance)
3. [Key Concepts You Need to Know](#3-key-concepts-you-need-to-know)
4. [Project Structure Overview](#4-project-structure-overview)
5. [Build System (Gradle)](#5-build-system-gradle)
6. [Application Configuration](#6-application-configuration)
7. [Domain Model – Entities & Database](#7-domain-model--entities--database)
8. [Architecture & Request Lifecycle](#8-architecture--request-lifecycle)
9. [Multi-Tenancy System](#9-multi-tenancy-system)
10. [Security & Authentication](#10-security--authentication)
11. [REST API Endpoints](#11-rest-api-endpoints)
12. [Service Layer](#12-service-layer)
13. [Repository Layer & QueryMaker](#13-repository-layer--querymaker)
14. [Mappers (MapStruct)](#14-mappers-mapstruct)
15. [Spark Job Orchestration](#15-spark-job-orchestration)
16. [External Integrations](#16-external-integrations)
17. [Custom Annotations & Interceptors](#17-custom-annotations--interceptors)
18. [Metrics & Observability](#18-metrics--observability)
19. [Database Migrations (Liquibase)](#19-database-migrations-liquibase)
20. [Testing](#20-testing)
21. [Docker & Deployment](#21-docker--deployment)
22. [CI/CD Pipeline](#22-cicd-pipeline)
23. [Environment Variables Reference](#23-environment-variables-reference)
24. [Common Patterns & Conventions](#24-common-patterns--conventions)
25. [TypeScript ↔ Java Cheat Sheet](#25-typescript--java-cheat-sheet)
26. [Quick Reference: Where to Find Things](#26-quick-reference-where-to-find-things)

---

## 1. What Is This Project?

**Blooquality API** is a **data quality management platform** built by Procibernética / Blootech. It allows organizations (tenants) to:

- **Define data sources** (PostgreSQL tables) and their fields.
- **Create quality rules** (SQL-like expressions) to diagnose data issues.
- **Run Spark jobs** (diagnosis, remediation, profiling) on those data sources via Kubernetes.
- **Track findings** (quality issues found) and **create fix plans** (remediation workflows).
- **Manage organizational structure** via subsidiaries (business units) with user assignments.

Think of it as a backend API that powers a data-quality dashboard. The frontend talks to this API to manage everything related to data governance.

---

## 2. Tech Stack at a Glance

| Technology | Purpose | TypeScript Equivalent |
|---|---|---|
| **Java 21** | Programming language | TypeScript |
| **Quarkus 3.30** | Web framework (fast startup, cloud-native) | NestJS or Express |
| **Hibernate ORM / Panache** | Database ORM | TypeORM / Prisma / Drizzle |
| **RESTEasy Reactive** | REST framework (JAX-RS) | Express routes / NestJS controllers |
| **PostgreSQL** | Database | Same |
| **Lombok** | Auto-generates boilerplate (getters, builders) | N/A (TS doesn't need it) |
| **MapStruct** | Object-to-object mapping (DTO ↔ Entity) | Class-transformer / manual mapping |
| **Gradle (Kotlin DSL)** | Build tool | npm / yarn |
| **Liquibase** | Database migrations | Prisma migrate / Knex migrations |
| **Fabric8 K8s Client** | Kubernetes API interaction | @kubernetes/client-node |
| **GCP Storage SDK** | Google Cloud Storage | @google-cloud/storage |
| **etcd (jetcd)** | Distributed KV store for tenant DB config | N/A (like Redis for config) |
| **Keycloak (OIDC)** | Authentication & Authorization | Auth0 / Keycloak |
| **Micrometer + Prometheus** | Metrics | prom-client |
| **Testcontainers** | Spin up Postgres in tests | testcontainers-node |
| **Docker** | Containerization | Same |
| **Helm Chart** | Kubernetes deployment | Same |

---

## 3. Key Concepts You Need to Know

### 3.1 Quarkus Framework
Quarkus is like NestJS for Java. It is a modern, cloud-native Java framework. Key things:
- **CDI (Contexts and Dependency Injection)**: Quarkus uses `@Inject` for dependency injection, similar to NestJS `@Injectable()`.
- **JAX-RS**: REST endpoints are defined with annotations like `@GET`, `@POST`, `@Path("/something")` — similar to NestJS `@Get()`, `@Post()`.
- **`@ApplicationScoped`**: Singleton service (one instance for the whole app). Like a NestJS `@Injectable()` with default scope.
- **`@RequestScoped`**: One instance per HTTP request.
- **Dev Mode**: Run `./gradlew quarkusDev` for hot-reload (like `npm run dev`).

### 3.2 Lombok
Lombok generates boilerplate code at compile time via annotations:
- `@Builder` → generates a builder pattern (like `new Thing.builder().name("x").build()`)
- `@NoArgsConstructor`, `@AllArgsConstructor` → generate constructors
- `@Getter`, `@Setter` → generate getters/setters
- `@SuperBuilder` → builder that works with inheritance
- `@Data` → generates getters, setters, equals, hashCode, toString

> **Important**: Fields in this project are mostly `public` (Quarkus/Panache style), so Lombok getters/setters are mainly used for specific cases.

### 3.3 Panache
Panache is Quarkus's simplified layer on top of Hibernate. Instead of writing boilerplate repository code, you extend `PanacheRepository<Entity>` and get methods like `findById()`, `persist()`, `delete()`, `find("query", params)` for free. Think of it as Prisma's auto-generated methods.

### 3.4 Virtual Threads
The `@RunOnVirtualThread` annotation means the endpoint runs on Java 21 virtual threads (Project Loom). This allows blocking I/O (like DB calls) without consuming OS threads. You don't need to worry about this — just know it's there for performance.

---

## 4. Project Structure Overview

```
blooquality-api-j/
├── build.gradle.kts          # Build configuration (like package.json)
├── settings.gradle.kts       # Project settings
├── gradle.properties         # Quarkus version & platform config
├── .env / .env.example       # Environment variables
├── Dockerfile                # JVM-based Docker build
├── Dockerfile.native         # GraalVM native image build
├── chart/                    # Helm chart for Kubernetes deployment
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/            # K8s manifests (deployment, service, istio, etc.)
├── .github/workflows/ci.yaml # CI pipeline
└── src/
    ├── main/
    │   ├── java/com/procibernetica/blooquality/
    │   │   ├── annotations/      # Custom Java annotations
    │   │   ├── config/           # Configuration classes
    │   │   ├── constants/        # Static constants
    │   │   ├── controller/       # REST API endpoints (like NestJS controllers)
    │   │   │   ├── config/       #   CronJob endpoints
    │   │   │   ├── data/         #   Glossary endpoints
    │   │   │   ├── internal/     #   Core business endpoints
    │   │   │   │   ├── diagnosis/       # Finding endpoints
    │   │   │   │   ├── extra/           # Table discovery endpoints
    │   │   │   │   ├── parameterization/# Source, SourceField, Subsidiary, IA, FieldType
    │   │   │   │   ├── remediation/     # FixPlan endpoints
    │   │   │   │   └── rules/           # Rule and RuleType endpoints
    │   │   │   └── jobs/         #   Spark job execution endpoints
    │   │   ├── dto/              # Data Transfer Objects (request/response)
    │   │   │   ├── notebooks/    #   Spark notebook config DTOs
    │   │   │   ├── request/      #   Incoming request DTOs
    │   │   │   ├── response/     #   Outgoing response DTOs
    │   │   │   └── views/        #   View DTOs for external rule config
    │   │   ├── entity/           # JPA Entities (database models)
    │   │   │   ├── config/       #   CronJob entity
    │   │   │   ├── data/         #   Glossary entity
    │   │   │   ├── internal/     #   Core entities
    │   │   │   │   ├── diagnosis/       # Finding
    │   │   │   │   ├── parameterization/# Source, SourceField, Subsidiary, IA, FieldType
    │   │   │   │   ├── remediation/     # FixPlan
    │   │   │   │   └── rule/            # Rule hierarchy (FieldRule, SourceRule, etc.)
    │   │   │   └── listener/     #   JPA entity lifecycle listeners
    │   │   ├── exception/        # Custom exception handling
    │   │   ├── interceptor/      # CDI interceptors (middleware)
    │   │   ├── k8s/              # Kubernetes CRD models (SparkApplication)
    │   │   ├── mapper/           # MapStruct mappers (Entity ↔ DTO)
    │   │   ├── metrics/          # Custom Prometheus metrics
    │   │   ├── repository/       # Data access layer (Panache repositories)
    │   │   ├── resolver/         # Multi-tenant resolvers
    │   │   ├── restclient/       # REST client interfaces (external APIs)
    │   │   ├── security/         # Auth identity augmentors
    │   │   └── service/          # Business logic
    │   │       ├── config/       #   CronJob service
    │   │       ├── data/         #   Glossary service
    │   │       ├── gcp/          #   Google Cloud Storage service
    │   │       ├── interfaces/   #   DatabaseConfigProvider interface
    │   │       ├── internal/     #   Core business services
    │   │       │   ├── diagnosis/       # FindingService
    │   │       │   ├── parameterization/# Source, SourceField, Subsidiary, IA, FieldType services
    │   │       │   ├── remediation/     # FixPlanService
    │   │       │   └── rules/           # RuleService, RuleTypeService
    │   │       └── process/      #   Spark job orchestration
    │   └── resources/
    │       ├── application.yaml  # App configuration
    │       └── db/changelog/     # Liquibase database migrations
    └── test/
        ├── java/.../             # Test classes
        └── resources/
            └── application.yaml  # Test configuration overrides
```

---

## 5. Build System (Gradle)

The project uses **Gradle** with Kotlin DSL (`build.gradle.kts`). This is analogous to `package.json` in Node.js.

### Key Commands
```bash
# Run in dev mode (hot-reload, like `npm run dev`)
./gradlew quarkusDev

# Build the project (like `npm run build`)
./gradlew build

# Build skipping tests
./gradlew build -x test

# Run tests only
./gradlew test
```

### Key Dependencies (from `build.gradle.kts`)
| Dependency | What It Does |
|---|---|
| `quarkus-rest` | RESTEasy Reactive (REST endpoints) |
| `quarkus-rest-jackson` | JSON serialization/deserialization |
| `quarkus-hibernate-orm` | ORM for database access |
| `quarkus-hibernate-orm-panache` | Simplified ORM (Active Record + Repository pattern) |
| `quarkus-hibernate-validator` | Bean validation (`@NotNull`, `@NotEmpty`, etc.) |
| `quarkus-jdbc-postgresql` | PostgreSQL JDBC driver |
| `quarkus-oidc` | OpenID Connect authentication (Keycloak) |
| `quarkus-config-yaml` | YAML configuration support |
| `quarkus-kubernetes-client` | Fabric8 Kubernetes client |
| `quarkus-google-cloud-storage` | GCP Storage SDK |
| `quarkus-micrometer-registry-prometheus` | Prometheus metrics |
| `quarkus-rest-client-jackson` | Type-safe REST client for calling other APIs |
| `mapstruct` | Compile-time object mapping |
| `jetcd-core` | etcd client for tenant config |
| `postgres-socket-factory` | CloudSQL connector for GCP |
| `lombok` | Boilerplate code generation |

### Version Management
- Quarkus version: **3.30.1** (defined in `gradle.properties`)
- Java version: **21** (defined in `build.gradle.kts`)

---

## 6. Application Configuration

Configuration lives in `src/main/resources/application.yaml` and environment variables.

```yaml
quarkus:
  devservices:
    enabled: false                    # Don't auto-start dev services (DB, etc.)
  management:
    enabled: true                      # Separate management port for metrics
    port: 9091                         # Metrics on port 9091

  oidc:
    roles:
      role-claim-path: resource_access/blooquality/roles  # Where to find roles in JWT

  hibernate-orm:
    physical-naming-strategy: CamelCaseToUnderscoresNamingStrategy  # Java camelCase → SQL snake_case
    multitenant: DATABASE              # Each tenant has their own database
    jdbc:
      statement-batch-size: 32         # Batch DB inserts
    fetch:
      batch-size: 32                   # Batch lazy-load fetches

  http:
    port: 8081                         # App listens on port 8081
```

### Dev Profile (`%dev`)
- Enables SQL logging
- Enables live-reload instrumentation

### Test Profile (in `src/test/resources/application.yaml`)
- Disables multi-tenancy (`multitenant: none`)
- Enables Liquibase migrations at startup
- Uses mock job images

---

## 7. Domain Model – Entities & Database

All entities live in `src/main/java/.../entity/`. All tables reside in the `bq_internal` PostgreSQL schema.

### 7.1 Entity Hierarchy (Base Classes)

```
BaseEntity (abstract)
├── id: Long (auto-increment)
├── createdAt: Instant
├── updatedAt: Instant
├── deletedAt: Instant
└── @SoftDelete (Hibernate soft-delete: records are marked deleted, not removed)

BaseChildEntity extends BaseEntity
├── subsidiary: Subsidiary (required, @ManyToOne)
├── @Filter("subsidiary") – Row-level security filter
└── @EntityListeners(SubsidiaryAdder) – Auto-assigns subsidiary on create

BaseChildEntityOptional extends BaseEntity
├── subsidiary: Subsidiary (optional, @ManyToOne)
├── @Filter("subsidiary") – allows NULL subsidiary (shared entities)
└── Used for: Rules, RuleTypes, FieldTypes
```

> **In TypeScript terms**: `BaseEntity` is like a base class with `id`, `createdAt`, `updatedAt`. `BaseChildEntity` adds a mandatory `subsidiaryId` foreign key. `BaseChildEntityOptional` makes it optional.

### 7.2 Core Entities

#### Parameterization Domain
| Entity | Description | Key Fields |
|---|---|---|
| **Subsidiary** | Business unit / organization branch | `name`, `nit`, `contact`, `users[]`, `sources[]` |
| **SubsidiaryUsers** | Join table: Users ↔ Subsidiaries | `userId` (UUID from Keycloak), `username`, `subsidiary` |
| **Source** | A data source (a PostgreSQL table) | `name`, `sourceTable`, `sourceFields[]`, `rules[]` |
| **SourceField** | A column in a Source | `name`, `internalType`, `friendlyName`, `type`, `rules[]` |
| **FieldType** | Categorization label for SourceFields | `name` |
| **InformationAsset** | A logical data asset grouping Sources | `name`, `classificationType`, `confidentiality`, `custodian`, `integrity`, `dependency`, `format`, `language`, `updateFrequency`, `sources[]`, `cronJobs[]`, `findings[]` |

#### Rules Domain
The Rule entity uses **JPA inheritance** (`@Inheritance(strategy = InheritanceType.JOINED)`). This means the base `rule` table holds common fields, and each subclass has its own table with additional fields joined by ID.

```
Rule (abstract) extends BaseChildEntityOptional
├── name: String (unique)
├── description: String
├── expression: String (unique) – The SQL-like quality expression
├── dimension: RuleDimension (enum)
├── type: RuleTypeEnum (DIAGNOSIS | REMEDIATION)
├── status: RuleStatus (ACTIVE | INACTIVE)
├── ruleType: RuleType (optional categorization)
├── model: String (AI model name, only for AIFunRule)
│
├── FieldRule extends Rule
│   └── sourceFields: Set<SourceField> (ManyToMany)
│   └── Application: evaluates a single column (expression uses _FIELD_ placeholder)
│
├── SourceRule extends Rule
│   └── source: Source (OneToOne)
│   └── Application: evaluates the whole source table
│
├── PythonFunRule extends Rule
│   └── sourceFields: Set<SourceField> (ManyToMany)
│   └── Application: calls a predefined Python function
│
├── AIFunRule extends Rule
│   └── sourceFields: Set<SourceField> (ManyToMany)
│   └── Application: uses an AI model for evaluation
│
└── ExternalRule (separate entity, not in hierarchy)
    └── Composite key: (sf: SourceField, externalRule: UUID)
    └── Links external rules (from another service) to source fields
```

**Rule enums:**
- `RuleApplicationType`: `FIELD`, `SOURCE`, `PYTHON_FUN`, `AI_FUN` — _what_ the rule targets
- `RuleTypeEnum`: `DIAGNOSIS`, `REMEDIATION` — _when_ the rule runs
- `RuleDimension`: `COMPLETENESS`, `VALIDITY`, `CONSISTENCY`, `ACCURACY`, `UNIQUENESS`, `INTEGRITY` — the DAMA data quality dimension
- `RuleStatus`: `ACTIVE`, `INACTIVE`

#### Diagnosis Domain
| Entity | Description |
|---|---|
| **Finding** | A data quality issue found by a diagnosis job. Links to InformationAsset, Rule, SourceField |
| `FindingStatus`: `ACTIVE`, `INACTIVE` |

#### Remediation Domain
| Entity | Description |
|---|---|
| **FixPlan** | A plan to fix a Finding. Links to Finding and a fix Rule |
| `FixPlanStatus`: `ANALYSIS` → `DEVELOPMENT` → `TESTING` → `DEPLOYMENT` → `CLOSING` (workflow) |
| `FixPlanPriority`: `LOW`, `MEDIUM`, `HIGH` |
| `FixPlanActionType`: `FIX`, `CLEANING`, `ENRICHMENT`, `AREA_PERSON` |

#### Config Domain
| Entity | Description |
|---|---|
| **CronJob** | Scheduled job configuration tied to an InformationAsset |
| `CronJobType`: `DIAGNOSIS`, `REMEDIATION`, `PROFILING` |
| `CronJobFrequency`: `DAILY`, `WEEKLY`, `MONTHLY`, `YEARLY` |
| `CronJobStatus`: `ACTIVE`, `INACTIVE` |

#### Data Domain
| Entity | Description |
|---|---|
| **Glossary** | Business term definitions linked to SourceFields |

### 7.3 Entity Relationship Diagram (Simplified)

```
Subsidiary ──1:N──> Source ──1:N──> SourceField
     │                │                  │
     │                │                  ├──M:N──> FieldRule
     │                │                  ├──M:N──> PythonFunRule
     │                │                  ├──M:N──> AIFunRule
     │                │                  └──1:N──> ExternalRule
     │                │
     │                └──1:1──> SourceRule
     │
     ├──1:N──> InformationAsset ──M:N──> Source
     │              │
     │              ├──1:N──> CronJob
     │              └──1:N──> Finding ──1:1──> FixPlan
     │
     └──1:N──> SubsidiaryUsers

Glossary ──M:N──> SourceField
```

---

## 8. Architecture & Request Lifecycle

The application follows a classic **layered architecture**:

```
HTTP Request
    │
    ▼
[Controller]  ← REST endpoints, validation, auth check
    │
    ▼
[Service]     ← Business logic, transactions
    │
    ▼
[Repository]  ← Data access (Panache)
    │
    ▼
[Entity]      ← JPA Entity mapped to DB table
    │
    ▼
PostgreSQL
```

### Request Flow Example: `GET /sources?page=0&size=10`

1. **Controller** (`SourceController.java`): Receives the request. `@RolesAllowed({"admin"})` checks authorization. `@BeanParam` maps query params to `SourceParams` object.
2. **Interceptor** (`SessionFilterInterceptor`): If the user is not an admin, enables Hibernate filter to restrict data to user's subsidiaries.
3. **Service** (`SourceService.java`): Calls `QueryMaker` to build a dynamic query from params, then queries via `SourceRepository`.
4. **Repository** (`SourceRepository.java`): Extends `PanacheRepository<Source>`, provides CRUD operations.
5. **Mapper** (`ParameterizationMapper`): Converts `Source` entity → `SourceResponse` DTO.
6. **Response**: Returns `PagedResponse<SourceResponse>` as JSON.

---

## 9. Multi-Tenancy System

This is one of the most important concepts. Each **tenant** (organization) has their own **separate PostgreSQL database**. The same API serves all tenants.

### How It Works

```
                       ┌─────────────┐
HTTP Request ──────────▶  API Server  │
(JWT with "org" claim) │             │
                       └──────┬──────┘
                              │
                 ┌────────────┴────────────┐
                 │  TenantResolver          │
                 │  Extracts "org" from JWT │
                 └────────────┬────────────┘
                              │
                 ┌────────────┴────────────┐
                 │  TenantConnectionResolver│
                 │  Looks up DB config      │
                 │  from etcd               │
                 └────────────┬────────────┘
                              │
                    ┌─────────┴─────────┐
                    │  etcd KV Store     │
                    │  /blooquality/     │
                    │  config_db/{org}   │
                    │  → {host, name,    │
                    │     user, pass}    │
                    └─────────┬─────────┘
                              │
                    ┌─────────┴─────────┐
                    │  PostgreSQL DB     │
                    │  (per-tenant)      │
                    └───────────────────┘
```

### Key Classes

| Class | Role |
|---|---|
| `InternalTenantResolver` | Extracts the tenant ID from the JWT `org` claim. Active only in `prod` profile. |
| `InternalTenantConnectionResolver` | Creates a JDBC connection for the given tenant. Supports two modes: regular PostgreSQL user/pass or GCP CloudSQL IAM authentication. Active only in `prod` profile. |
| `EtcdService` | Implements `DatabaseConfigProvider`. Reads tenant DB config from etcd at key `/blooquality/config_db/{tenantId}`. Returns host, database name, and optional user/pass. |
| `DatabaseConfigProvider` | Interface defining the `getDatabaseConfig(tenant)` method. |

### etcd Config Format
Each tenant has a JSON value stored at `/blooquality/config_db/{org_name}`:
```json
{
  "host": "10.0.0.1",        // or CloudSQL instance connection name
  "name": "blooquality_db",
  "user": "postgres_user",   // null for IAM auth
  "pass": "postgres_pass"    // null for IAM auth
}
```

> **For local development**: Multi-tenancy resolvers are only active in `prod` build profile (`@IfBuildProfile(anyOf = {"prod"})`). In dev/test mode, a single database is used.

---

## 10. Security & Authentication

### Authentication Flow

1. The API is protected by **OpenID Connect (OIDC)** via **Keycloak**.
2. Every request must include a valid JWT Bearer token.
3. The JWT contains:
   - **Roles** at `resource_access/blooquality/roles` (e.g., `admin`, `subsidiary_user`, `user`)
   - **Org claim** at `org` — a map where the key is the organization name (tenant ID)
   - **User ID** as the JWT subject (`sub`)

### Identity Augmentors (like middleware)

Two `SecurityIdentityAugmentor` beans enrich the security context:

| Augmentor | Priority | What It Does |
|---|---|---|
| `BlooIdentityAugmentor` | 100 (runs first) | Extracts `org` from JWT claims and adds it as an attribute. Rejects users without the `user` role or without an `org` claim. |
| `UserEntityAugmentor` | 50 (runs second) | For non-admin users: looks up which subsidiaries the user belongs to (from the DB) and adds them as a `subsidiaries` attribute. |

### Role-Based Access

| Role | Access Level |
|---|---|
| `admin` | Full access to all endpoints, all data across all subsidiaries |
| `subsidiary_user` | Access limited to their assigned subsidiaries' data |
| `user` | Base role required for any API access |

### Row-Level Security (Hibernate Filters)

For `subsidiary_user` role, data is automatically filtered:
- The `SessionFilterInterceptor` enables a Hibernate `@Filter` on queries.
- The filter restricts results to only show data belonging to the user's subsidiaries.
- **Admin users bypass all filters** (see interceptor logic).

---

## 11. REST API Endpoints

All endpoints require authentication. The base URL format depends on deployment.

### Parameterization

| Method | Path | Roles | Description |
|---|---|---|---|
| `GET` | `/subsidiary` | admin, subsidiary_user, user | List subsidiaries (paginated) |
| `POST` | `/subsidiary` | admin | Create subsidiary |
| `PUT` | `/subsidiary/{id}` | admin | Update subsidiary |
| `DELETE` | `/subsidiary/{id}` | admin | Delete subsidiary |
| `GET` | `/source` | admin, subsidiary_user | List sources (paginated) |
| `POST` | `/source` | admin | Create source (auto-discovers columns) |
| `PUT` | `/source/{id}` | admin | Update source (cannot change table) |
| `DELETE` | `/source/{id}` | admin | Delete source |
| `GET` | `/source-fields` | admin, subsidiary_user | List source fields (paginated) |
| `PUT` | `/source-fields/{id}` | admin, subsidiary_user | Update source field metadata |
| `GET` | `/field-type` | admin, subsidiary_user | List field types |
| `POST` | `/field-type` | admin, subsidiary_user | Create field type |
| `PUT` | `/field-type/{id}` | admin, subsidiary_user | Update field type |
| `DELETE` | `/field-type/{id}` | admin, subsidiary_user | Delete field type |
| `GET` | `/information-assets` | admin, subsidiary_user | List information assets |
| `POST` | `/information-assets` | admin, subsidiary_user | Create information asset |
| `PUT` | `/information-assets/{id}` | admin, subsidiary_user | Update information asset |
| `DELETE` | `/information-assets/{id}` | admin, subsidiary_user | Delete information asset |

### Rules

| Method | Path | Roles | Description |
|---|---|---|---|
| `GET` | `/rules` | admin, subsidiary_user | List rules (paginated, filterable) |
| `POST` | `/rules` | admin, subsidiary_user | Create rule (polymorphic: FIELD/SOURCE/PYTHON_FUN/AI_FUN) |
| `PUT` | `/rules/{id}` | admin, subsidiary_user | Update rule |
| `PATCH` | `/rules` | admin, subsidiary_user | Batch update rule status |
| `DELETE` | `/rules/{id}` | admin, subsidiary_user | Delete rule |
| `GET` | `/rules/external/{uuid}` | admin, subsidiary_user | Get external rule source-field assignments |
| `POST` | `/rules/external/{uuid}` | admin, subsidiary_user | Set external rule source-field assignments |
| `GET` | `/rule-type` | admin, subsidiary_user | List rule types |
| `POST` | `/rule-type` | admin, subsidiary_user | Create rule type |
| `PUT` | `/rule-type/{id}` | admin, subsidiary_user | Update rule type |
| `DELETE` | `/rule-type/{id}` | admin, subsidiary_user | Delete rule type |

### Diagnosis & Remediation

| Method | Path | Roles | Description |
|---|---|---|---|
| `GET` | `/findings` | admin, subsidiary_user | List findings (paginated) |
| `POST` | `/findings` | admin, subsidiary_user | Create finding |
| `PUT` | `/findings/{id}` | admin, subsidiary_user | Update finding |
| `DELETE` | `/findings/{id}` | admin, subsidiary_user | Delete finding |
| `GET` | `/plan` | admin, subsidiary_user | List fix plans (paginated) |
| `POST` | `/plan` | admin, subsidiary_user | Create fix plan |
| `PUT` | `/plan/{id}` | admin, subsidiary_user | Update fix plan |
| `PATCH` | `/plan/{id}` | admin, subsidiary_user | Advance fix plan to next status |
| `DELETE` | `/plan/{id}` | admin, subsidiary_user | Delete fix plan |

### Jobs (Spark)

| Method | Path | Roles | Description |
|---|---|---|---|
| `GET` | `/jobs?jobType=X` | admin | List running/completed Spark jobs |
| `GET` | `/jobs/preconfig?jobType=X&sourceId=Y` | admin | Preview the Spark job config |
| `POST` | `/jobs/profiling` | admin | Run profiling job |
| `POST` | `/jobs/run-diag` | admin | Run diagnosis job |
| `POST` | `/jobs/run-rem` | admin | Run remediation job |

### Config

| Method | Path | Roles | Description |
|---|---|---|---|
| `GET` | `/cron-jobs` | admin | List cron jobs |
| `POST` | `/cron-jobs` | admin | Create cron job |
| `PUT` | `/cron-jobs/{id}` | admin | Update cron job |
| `DELETE` | `/cron-jobs/{id}` | admin | Delete cron job |
| `PATCH` | `/cron-jobs/{id}` | admin | Execute cron job (currently mocked) |

### Data

| Method | Path | Roles | Description |
|---|---|---|---|
| `GET` | `/glossary` | admin, subsidiary_user | List glossary terms |
| `POST` | `/glossary` | admin, subsidiary_user | Create glossary term |
| `PUT` | `/glossary/{id}` | admin, subsidiary_user | Update glossary term |
| `DELETE` | `/glossary/{id}` | admin, subsidiary_user | Delete glossary term |

### Extra

| Method | Path | Roles | Description |
|---|---|---|---|
| `GET` | `/tables` | admin | List available tenant tables (not yet added as sources) |

### Pagination

All list endpoints support pagination via query params:
- `page` (default: 0, min: 0)
- `size` (default: 10, min: 10, max: 200)

Response format:
```json
{
  "data": [...],
  "total": 42
}
```

---

## 12. Service Layer

Services contain the business logic. They are `@ApplicationScoped` (singletons).

### Common Patterns

1. **`@Transactional`**: Marks methods that write to the DB. Opens a database transaction.
2. **`@ApplySessionFilter(name = "subsidiary")`**: Intercepted by `SessionFilterInterceptor` to apply row-level filtering for non-admin users.
3. **Error handling**: Services throw `ApiException` (custom) or JAX-RS exceptions (`NotFoundException`, `BadRequestException`). The `ApiExceptionMapper` converts `ApiException` to proper HTTP responses.
4. **ConstraintViolationException handling**: Database unique constraint violations are caught and mapped to friendly `ApiException` messages.

### Key Services

| Service | Responsibility |
|---|---|
| `SourceService` | CRUD for sources. On create, auto-discovers table columns via `TableService`. |
| `RuleService` | CRUD for rules. Handles polymorphic creation/update based on `RuleApplicationType`. |
| `SubsidiaryService` | CRUD for subsidiaries and user assignments. Auto-adds the creator user. `getUserSubsidiaries()` is called by `UserEntityAugmentor`. |
| `FindingService` | CRUD for findings. |
| `FixPlanService` | CRUD for fix plans. `advancePlan()` moves status through the workflow. |
| `DiagRemService` | Generates Spark notebook configs and submits diagnosis/remediation jobs. |
| `ProfilingService` | Submits profiling Spark jobs. |
| `JobService` | Interacts with K8s API to submit and list SparkApplication CRDs. |
| `EtcdService` | Reads tenant database config from etcd. |
| `StorageService` | Uploads Spark job configs to GCP Storage. |
| `TableService` | Queries `pg_tables` and `information_schema.columns` to discover tenant tables. |

---

## 13. Repository Layer & QueryMaker

### Repositories
All repositories implement `PanacheRepository<Entity>` which gives you:
- `findById(id)` / `findByIdOptional(id)`
- `persist(entity)` / `persistAndFlush(entity)`
- `delete(entity)` / `deleteById(id)`
- `find("query", params)` — HQL/JPQL queries
- `findAll().page(Page.of(page, size))` — pagination
- `count()` — total count

### QueryMaker
`QueryMaker` is a **generic dynamic query builder** that works with request parameter objects (`@BeanParam`). It has two modes:

1. **Simple mode** (`generateQuery(Object params)`): Uses Panache's string-based queries. Iterates through fields of the params object and builds a HQL `WHERE` clause. Strings use `ilike` (case-insensitive), others use `=`.

2. **Criteria API mode** (`generateQuery(HibernateCriteriaBuilder, Object params, Class<T>)`): Uses JPA Criteria API for more complex queries involving relations. Supports the `@QueryMakerRelation` annotation on param fields for joining related entities.

> **In TypeScript terms**: QueryMaker is like a dynamic Prisma `where` clause builder that reads your filter DTO and builds the query automatically.

---

## 14. Mappers (MapStruct)

MapStruct generates mapping code at **compile time** (not runtime). It converts:
- **Request DTO → Entity** (for creates)
- **Entity → Response DTO** (for reads)
- **Request DTO → existing Entity** (for updates, using `@MappingTarget`)

### Key Mappers

| Mapper | Maps Between |
|---|---|
| `RuleMapper` | `RuleRequest` ↔ `Rule` (with subclass mappings for FIELD/SOURCE/PYTHON_FUN/AI_FUN) |
| `ParameterizationMapper` | `SourceRequest` ↔ `Source`, `SubsidiaryRequest` ↔ `Subsidiary`, etc. |
| `DiagnosisMapper` | `FindingRequest` ↔ `Finding` |
| `RemediationMapper` | `FixPlanRequest` ↔ `FixPlan` |
| `ConfigMapper` | `CronJobRequest` ↔ `CronJob` |
| `DataMapper` | `GlossaryRequest` ↔ `Glossary` |

### CommonMapperConfig
Defines common ignore rules for all mappers:
- On create: ignores `id`, `createdAt`, `updatedAt` (auto-generated)
- On update: ignores `id`, `createdAt`, `updatedAt` (should not change)

---

## 15. Spark Job Orchestration

This is how the API triggers data quality jobs:

### How Spark Jobs Work

1. **User calls** `POST /jobs/run-diag` with `{ "sourceId": 42 }`.
2. **`DiagRemService.runJob()`**:
   - Loads the source and its fields/rules from the DB.
   - Generates a `NotebookConfig` JSON (rules, source fields, expressions).
   - Uploads the JSON to **GCP Cloud Storage** bucket.
   - Creates a **SparkApplication** Kubernetes custom resource (CRD).
3. **`JobService.submitJob()`**:
   - Checks no job is already running for this source/type.
   - Submits the SparkApplication manifest to K8s via the Fabric8 client.
4. The **Kubeflow Spark Operator** (running in the cluster) picks up the CRD and runs the Spark job.
5. The Spark job reads the config from GCS, connects to the tenant's DB (via etcd config), and processes the data.

### SparkApplication CRD
The project models the Kubeflow Spark Operator CRD:
- `SparkApplication` — Custom Kubernetes resource (`sparkoperator.k8s.io/v1beta2`)
- `SparkApplicationSpec` — Spec with image, arguments, driver/executor config
- `SparkApplicationStatus` — Status with state (RUNNING, COMPLETED, FAILED, etc.)

### Job Types
| Type | Service | What It Does |
|---|---|---|
| `DIAGNOSIS` | `DiagRemService` | Evaluates rules to find data quality issues |
| `REMEDIATION` | `DiagRemService` | Applies fix rules to correct data |
| `PROFILING` | `ProfilingService` | Runs PyDeequ profiling on a table |

### Job Config (`NotebookConfig`)
```json
{
  "rules": [
    { "id": 1, "expression": "_FIELD_ > 5", "type": "DIAGNOSIS", "applicationType": "FIELD" }
  ],
  "imported": [],
  "sources": [
    {
      "id": 42,
      "sourceTable": "customer_data",
      "fields": [
        { "name": "age", "internalType": "integer", "rules": [1], "importedRules": [] }
      ],
      "rules": []
    }
  ]
}
```

---

## 16. External Integrations

### 16.1 etcd
- **Purpose**: Stores per-tenant database connection configs.
- **Client**: `jetcd-core` library
- **Key pattern**: `/blooquality/config_db/{tenant_name}`
- **Class**: `EtcdService`

### 16.2 Google Cloud Storage
- **Purpose**: Stores Spark job config JSON files.
- **Client**: `google-cloud-storage` SDK
- **Bucket**: Configured via `GCP_BUCKET` env var.
- **Class**: `StorageService`

### 16.3 RuleMaker Service
- **Purpose**: External microservice that manages imported/external rules.
- **Client**: `RuleMakerResource` (MicroProfile REST Client interface)
- **Endpoint**: `POST /api/v1/config` — receives rule UUIDs, returns rule expressions.
- **Config key**: `quarkus.rest-client.blooquality-rulemaker.url`

### 16.4 Keycloak (OIDC)
- **Purpose**: Authentication and authorization.
- **Config**: `QUARKUS_OIDC_AUTH_SERVER_URL` env var.

### 16.5 Kubernetes API
- **Purpose**: Submit and monitor SparkApplication CRDs.
- **Client**: Fabric8 `KubernetesClient` (auto-configured by Quarkus).
- **Namespace**: Configured via `jobs.namespace` (default: `bloo-spark`).

---

## 17. Custom Annotations & Interceptors

### `@ApplySessionFilter`
- **Location**: `annotations/ApplySessionFilter.java`
- **Purpose**: Marks service methods that need row-level tenant filtering.
- **How**: The `SessionFilterInterceptor` intercepts the call, checks if the user is an admin (skip), otherwise enables the Hibernate `@Filter` named in the annotation with the user's subsidiary IDs.
- **Usage**: `@ApplySessionFilter(name = "subsidiary")`

### `@QueryMakerRelation`
- **Location**: `annotations/QueryMakerRelation.java`
- **Purpose**: Marks DTO fields that correspond to JPA relationships, so `QueryMaker` can properly build JOINs.
- **Fields**: `baseEntity` (entity name), `fieldName` (field in related entity), `needsJoin` (boolean).

### `@BlooCount`
- **Location**: `metrics/BlooCount.java`
- **Purpose**: Marks methods that should increment a Prometheus counter.
- **How**: The `TenantMetrics` interceptor reads the annotation, creates/increments a counter with the tenant tag.
- **Usage**: `@BlooCount(name = "bloo_blooquality_process_started", tags = {"jobType","diagnosis"})`

### `SubsidiaryAdder` (Entity Listener)
- **Location**: `entity/listener/SubsidiaryAdder.java`
- **Purpose**: Automatically assigns a subsidiary to new entities for non-admin users.
- **How**: `@PrePersist` JPA callback. If the user is not admin and has exactly one subsidiary, it auto-assigns.

---

## 18. Metrics & Observability

- **Prometheus metrics** exposed on port **9091** (management port, separate from app port for security).
- **Custom counter**: `@BlooCount` annotation creates tenant-tagged counters via Micrometer.
- **Example metric**: `bloo_blooquality_process_started{tenant="org_name", jobType="diagnosis"}` counts diagnosis job starts per tenant.

---

## 19. Database Migrations (Liquibase)

Migrations live in `src/main/resources/db/changelog/`.

| File | Content |
|---|---|
| `master.yaml` | Includes all migration files in order |
| `V1__initial_schema.yaml` | Creates `bq_internal` schema, all PostgreSQL enum types, and all tables |
| `V2__add_python_fun_rule.yaml` | Adds PythonFunRule table and application_type enum |
| `V3__add_new_dama_dimentions.yaml` | Adds ACCURACY, UNIQUENESS, INTEGRITY to rule_dimension enum |
| `V4__add_ai_fun_rule.yaml` | Adds AIFunRule table |

> **Important**: Liquibase only runs in **test** mode (configured in test's `application.yaml`). In production, Hibernate `create-schemas: true` handles schema creation, but migrations should be managed separately. This is a common pattern where the initial schema is managed via Liquibase and Hibernate validates/auto-adjusts.

---

## 20. Testing

### Test Stack
- **JUnit 5** via `quarkus-junit5`
- **Testcontainers** for PostgreSQL (spins up a real Postgres Docker container)
- **`@QuarkusTest`** for integration tests
- **`@TestSecurity`** for mocking authentication
- **`@TestTransaction`** for auto-rollback after each test

### Test Resources
- `PostgresResource.java`: Starts a PostgreSQL 17 Testcontainers container and configures the datasource.
- Test application.yaml: Disables multi-tenancy, enables Liquibase migrations.

### Running Tests
```bash
./gradlew test
```

> **Note**: Tests require Docker running locally (for Testcontainers).

### Current Test Coverage
- `DiagRemServiceTest`: Tests the diagnosis/remediation config generation logic with various rule/source/field combinations.
- The CI pipeline currently has a **mock test step** (`echo "Running tests... TODO"`).

---

## 21. Docker & Deployment

### Dockerfile (JVM mode)
```
Stage 1: Build with eclipse-temurin:21-jdk
  → Runs `./gradlew build -x test`
Stage 2: Runtime with ubi9/openjdk-21
  → Copies Quarkus fast-jar artifacts
  → Exposes port 8080
  → Runs via JBoss run-java.sh
```

### Dockerfile.native (GraalVM native mode)
```
Stage 1: Build with Mandrel builder
  → Compiles to native binary (no JVM needed)
Stage 2: Runtime with ubi9-quarkus-micro-image
  → Copies native binary
  → Much faster startup, lower memory
```

### Helm Chart
Located in `chart/`. Deploys to Kubernetes with:
- `Deployment` (pod spec with configmap env vars)
- `Service` (ClusterIP, ports 8080 + 9000 for metrics)
- `ServiceAccount` + `Role` (RBAC for K8s API access)
- `HPA` (Horizontal Pod Autoscaler)
- `ConfigMap` (environment variables)
- **Istio** resources: `AuthorizationPolicy`, `DestinationRule`, `VirtualService`

---

## 22. CI/CD Pipeline

Located at `.github/workflows/ci.yaml`. Triggers on push to `master` or `develop` (excluding `chart/` changes).

### Steps
1. Checkout code
2. Authenticate to GCP via Workload Identity Federation
3. Configure Docker for Google Artifact Registry
4. Generate image tag from timestamp
5. Run tests (currently mocked)
6. Build Docker image and push to:
   - `develop` → `bloodev-proci` project
   - `master` → `blooprod` project
   - Registry: `us-east1-docker.pkg.dev/{project}/blooquality/blooquality-api:{tag}`

---

## 23. Environment Variables Reference

| Variable | Description | Example |
|---|---|---|
| `QUARKUS_OIDC_AUTH_SERVER_URL` | Keycloak realm URL | `https://accounts.blootech.co/realms/BlooDev` |
| `QUARKUS_REST_CLIENT__BLOOQUALITY_RULEMAKER__URL` | RuleMaker service URL | `http://localhost:8080` |
| `ETCD_HOST` | etcd endpoint | `http://localhost:2379` |
| `ETCD_USER` | etcd username (optional) | |
| `ETCD_PASS` | etcd password (optional) | |
| `GCP_BUCKET` | GCS bucket for Spark configs | `internal-infrab` |
| `GCP_IAMUSER` | GCP IAM service account | `blooquality-api@project.iam` |
| `GCP_PROJECT` | GCP project ID | `bloodev-proci` |
| `GCP_REGION` | GCP region | `us-east1` |
| `JOBS_DB_IAM_USER` | IAM user for Spark→DB connection | `bloospark@project.iam` |
| `JOBS_DIAGNOSIS_IMAGE` | Docker image for diagnosis Spark job | `us-east1-docker.pkg.dev/.../diagnosis` |
| `JOBS_PROFILING_IMAGE` | Docker image for profiling Spark job | `us-east1-docker.pkg.dev/.../profiling` |
| `JOBS_REMEDIATION_IMAGE` | Docker image for remediation Spark job | `us-east1-docker.pkg.dev/.../remediation` |
| `JOBS_PROFILING_TAG` | Profiling image tag | `a13edc4` |
| `JOBS_REMEDIATION_TAG` | Remediation image tag | `348e358` |
| `JOBS_USE_YUNIKORN` | Use Yunikorn batch scheduler | `false` |

---

## 24. Common Patterns & Conventions

### Code Conventions
1. **Public fields**: Entities and DTOs use `public` fields (Quarkus/Panache convention — no getters/setters needed).
2. **Immutable DTOs**: Request/response DTOs are simple POJOs. Responses use `@Builder`.
3. **Service methods**: Always `@Transactional` for writes. Use `@ApplySessionFilter` for tenant-filtered reads.
4. **Error handling**: Throw `ApiException(code, message, status)` for business errors. JAX-RS exceptions (`NotFoundException`, `BadRequestException`) for standard HTTP errors.

### Adding a New Entity (step-by-step)
1. Create the entity in `entity/internal/` extending `BaseChildEntity` (or `BaseChildEntityOptional`).
2. Create request/response DTOs in `dto/request/` and `dto/response/`.
3. Create a mapper interface in `mapper/`.
4. Create a repository in `repository/` implementing `PanacheRepository<YourEntity>`.
5. Create a service in `service/` with `@ApplicationScoped`.
6. Create a controller in `controller/` with JAX-RS annotations.
7. Add a Liquibase migration in `db/changelog/` and include it in `master.yaml`.

### Adding a New Endpoint
1. Add the method to the appropriate controller.
2. Annotate with `@GET`/`@POST`/`@PUT`/`@DELETE` and `@Path`.
3. Add `@RolesAllowed` for authorization.
4. Add `@RunOnVirtualThread` for blocking operations.
5. Call the service method.

---

## 25. TypeScript ↔ Java Cheat Sheet

| TypeScript | Java (Quarkus) |
|---|---|
| `interface/type` | `class` or `record` |
| `@Injectable()` | `@ApplicationScoped` |
| `@Controller()` | `@Path("/resource")` on a class |
| `@Get()` | `@GET` |
| `@Post()` | `@POST` |
| `@Body()` | Method parameter (auto-deserialized) |
| `@Param('id')` | `@PathParam("id")` |
| `@Query('page')` | `@QueryParam("page")` |
| `@UseGuards(AuthGuard)` | `@RolesAllowed({"admin"})` |
| `@Module({ providers: [...] })` | CDI auto-discovery (no module files!) |
| `constructor(private svc: MyService)` | `@Inject MyService svc;` |
| `Promise<T>` / `async/await` | Direct return (blocking on virtual threads) |
| `Prisma.find({where: ...})` | `repository.find("query", params)` |
| `class-transformer` | MapStruct |
| `class-validator` | Hibernate Validator (`@NotNull`, `@NotEmpty`) |
| `npm run dev` | `./gradlew quarkusDev` |
| `npm run build` | `./gradlew build` |
| `npm test` | `./gradlew test` |
| `package.json` | `build.gradle.kts` |
| `tsconfig.json` | `gradle.properties` + `build.gradle.kts` |
| `null` / `undefined` | `null` (no undefined in Java) |
| `Optional chaining ?.` | `Optional<T>` or null checks |
| `const x = {...obj, newField}` | `.toBuilder().newField(val).build()` (with Lombok) |
| `export default` | `public class` (one class per file) |
| `enum Direction { UP = "UP" }` | `public enum Direction { UP }` |
| `string[]` | `List<String>` |
| `Record<string, T>` | `Map<String, T>` |
| `Set<T>` | `Set<T>` |

---

## 26. Quick Reference: Where to Find Things

| I Want To... | Look In... |
|---|---|
| Add a new REST endpoint | `controller/` package |
| Change business logic | `service/` package |
| Modify a database query | `repository/` package |
| Change a database table | `entity/` package + add a Liquibase migration |
| Change request/response shape | `dto/request/` or `dto/response/` |
| Change entity↔DTO mapping | `mapper/` package |
| Change auth behavior | `security/` package |
| Change tenant resolution | `resolver/` package |
| Change Spark job configuration | `service/process/` + `config/JobsConfig.java` |
| Add an environment variable | `.env` + `application.yaml` or `@ConfigProperty` |
| Change K8s deployment | `chart/` folder |
| Change CI pipeline | `.github/workflows/ci.yaml` |
| Change database schema | `src/main/resources/db/changelog/` |
| Add a dependency | `build.gradle.kts` |
| Understand error responses | `exception/` package |
| Add custom metrics | `metrics/` package, use `@BlooCount` |

---

## Appendix: Important Files Quick-Link

| File | Purpose |
|---|---|
| `build.gradle.kts` | Dependencies & build config |
| `gradle.properties` | Quarkus version |
| `src/main/resources/application.yaml` | Application configuration |
| `.env` / `.env.example` | Environment variables |
| `entity/internal/BaseEntity.java` | Base entity with ID, timestamps, soft-delete |
| `entity/internal/BaseChildEntity.java` | Base entity with mandatory subsidiary |
| `entity/internal/rule/Rule.java` | Abstract rule base class |
| `resolver/InternalTenantResolver.java` | Extracts tenant from JWT |
| `resolver/InternalTenantConnectionResolver.java` | Creates per-tenant DB connections |
| `service/EtcdService.java` | Reads tenant config from etcd |
| `security/BlooIdentityAugmentor.java` | Extracts org from JWT claims |
| `security/UserEntityAugmentor.java` | Adds subsidiary IDs to security context |
| `interceptor/SessionFilterInterceptor.java` | Applies row-level security filters |
| `repository/util/QueryMaker.java` | Dynamic query builder |
| `service/process/DiagRemService.java` | Spark job config generation & submission |
| `service/process/JobService.java` | K8s SparkApplication CRD management |
| `exception/ApiException.java` | Custom API error class |
| `mapper/CommonMapperConfig.java` | Shared mapping ignore rules |

