# Sandbox Feature – Technical Documentation

> **Audience**: Developer maintaining or extending the Blooquality API.  
> **Purpose**: Understand the full sandbox implementation — architecture, data flow, user isolation, and how it coexists with the production multi-tenant system.

---

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture: Production vs. Sandbox](#2-architecture-production-vs-sandbox)
3. [File Inventory](#3-file-inventory)
4. [Request Lifecycle — How a Sandbox Request Works](#4-request-lifecycle--how-a-sandbox-request-works)
5. [Flow 0: Registration](#5-flow-0-registration)
6. [Flow 1: File Upload (CSV or Excel)](#6-flow-1-file-upload-csv-or-excel)
7. [Flow 2: Run Profiling](#7-flow-2-run-profiling)
8. [Flow 3: Run Diagnosis](#8-flow-3-run-diagnosis)
9. [Flow 4: Delete Data](#9-flow-4-delete-data)
10. [User Isolation & Security Model](#10-user-isolation--security-model)
11. [Database Architecture](#11-database-architecture)
12. [Tenant Resolution for Sandbox](#12-tenant-resolution-for-sandbox)
13. [Scheduled Cleanup](#13-scheduled-cleanup)
14. [REST API Reference](#14-rest-api-reference)
15. [Configuration Reference](#15-configuration-reference)
16. [Production Safeguards — What Was Modified](#16-production-safeguards--what-was-modified)
17. [Infrastructure Setup Checklist](#17-infrastructure-setup-checklist)
18. [Frontend Integration Guide](#18-frontend-integration-guide)

---

## 1. Overview

The sandbox is a **public** mode of the Blooquality API that allows users to trial data quality features without a full enterprise account. A sandbox user can:

1. **Register** with an email to receive a JWT token (valid for 3 hours)
2. **Upload 1 CSV file** (max 3 MB) → the API creates a PostgreSQL table from it
3. **Run profiling** on their uploaded data
4. **Run diagnosis** — all predefined rules are applied automatically
5. **Delete their data** when done (legal requirement — data cannot be retained)

Sandbox users are identified by a **JWT token** issued at registration. The token contains a UUID (generated server-side) and the user's email. The frontend stores this token (e.g., in `localStorage`) and sends it as an `X-Sandbox-Token` header on every request. The UUID inside the token is the sole identity of the user and scopes everything they do.

> **Why JWT instead of a raw UUID?** Previously, the sandbox used a frontend-generated UUID sent as `X-Sandbox-UUID`. This was vulnerable to manipulation — a developer could change the UUID in localStorage/sessionStorage and access another user's data. The JWT is signed server-side, so any tampering invalidates it.

The **same deployed API binary** serves both production (authenticated, multi-tenant) and sandbox (JWT-scoped, single shared database) traffic. There is no separate deployment.

```
┌──────────────────────────────────────────────────────────────────┐
│                     Same Quarkus API Server                      │
│                                                                  │
│  ┌─────────────────────┐       ┌──────────────────────────────┐  │
│  │  PRODUCTION PATH    │       │  SANDBOX PATH                │  │
│  │                     │       │                              │  │
│  │  /jobs, /sources,   │       │  /sandbox/*                  │  │
│  │  /rules, /findings  │       │                              │  │
│  │                     │       │  Keycloak JWT NOT required   │  │
│  │  JWT + @RolesAllowed│       │  @PermitAll                  │  │
│  │  SecurityIdentity   │       │  X-Sandbox-Token header      │  │
│  │  Per-tenant DB      │       │  Shared "sandbox" DB         │  │
│  │  Full features      │       │  Register + Upload + Profile │  │
│  │                     │       │  + Diagnose (1 file limit)   │  │
│  └─────────────────────┘       └──────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

---

## 2. Architecture: Production vs. Sandbox

### Production (existing — unchanged)

```
Frontend ──JWT──▶ API ──SecurityIdentity──▶ InternalTenantResolver
                                                    │
                                              org = "acme"
                                                    │
                                              etcd lookup
                                                    │
                                                    ▼
                                           ┌─────────────────┐
                                           │  PostgreSQL DB   │
                                           │  "acme_db"       │
                                           │  schema:          │
                                           │   tenant_data    │
                                           │   bq_internal    │
                                           └─────────────────┘
```

### Sandbox

```
Frontend ──X-Sandbox-Token──▶ API ──SandboxRequestFilter──▶ SandboxContext
                                                                │
                                                          userUuid = "abc-123"
                                                          email = "user@test.com"
                                                          tenantId = "sandbox"
                                                                │
                                                     InternalTenantResolver
                                                     (sees SandboxContext has UUID)
                                                                │
                                                          resolves to "sandbox"
                                                                │
                                                          etcd lookup
                                                                │
                                                                ▼
                                                       ┌─────────────────┐
                                                       │  PostgreSQL DB   │
                                                       │  "sandbox"       │
                                                       │  schemas:        │
                                                       │   tenant_data   │
                                                       │   bq_internal    │
                                                       │   bq_results     │
                                                       └─────────────────┘
```

- Identity comes from a **signed JWT** in the `X-Sandbox-Token` header
- `SandboxRequestFilter` validates the JWT → populates `SandboxContext` with UUID + email
- `InternalTenantResolver` checks `SandboxContext` first → if UUID present, returns `"sandbox"`
- `@PermitAll` on the controller — no Keycloak role check
- CSV data lives in the `tenant_data` schema; metadata (Source, SourceField, SandboxUser) in `bq_internal`
- Raw JDBC via `SandboxDataSourceProvider` for DDL (CREATE/DROP TABLE)
- Hibernate (via tenant resolver) for JPA entities (Source, SourceField, Rule, SandboxUser)

---

## 3. File Inventory

All sandbox-specific files live under `com.procibernetica.blooquality.sandbox`:

```
src/main/java/com/procibernetica/blooquality/sandbox/
│
├── config/
│   └── SandboxConfig.java                  ← ConfigMapping: DB, limits, JWT secret, schema
│
├── security/
│   ├── SandboxContext.java                 ← @RequestScoped bean holding user UUID + email
│   ├── SandboxRequestFilter.java           ← JAX-RS filter: validates JWT from X-Sandbox-Token
│   └── SandboxJwtService.java              ← JWT generation and validation (jjwt library)
│
├── controller/
│   └── SandboxController.java              ← REST controller: all /sandbox/* endpoints
│
├── entity/
│   ├── SandboxUser.java                    ← JPA entity: bq_internal.sandbox_users
│   ├── ProfilingControl.java               ← JPA entity (read-only): bq_results.p_control
│   ├── ProfilingResult.java                ← JPA entity (read-only): bq_results.profiling_results
│   ├── ProfilingResultId.java              ← Composite PK for ProfilingResult (runId + columnName)
│   ├── DiagnosisControl.java               ← JPA entity (read-only): bq_results.d_control
│   ├── DiagnosisResult.java                ← JPA entity (read-only): bq_results.diagnosis
│   ├── AutodiagnosisDetail.java            ← JPA entity (read-only): bq_results.autodiagnosis_details
│   └── AutodiagnosisResult.java            ← JPA entity (read-only): bq_results.autodiagnosis_results
│
├── repository/
│   ├── SandboxUserRepository.java          ← Panache repository for SandboxUser
│   ├── ProfilingControlRepository.java     ← Panache repository for ProfilingControl
│   ├── ProfilingResultRepository.java      ← Panache repository for ProfilingResult
│   ├── DiagnosisControlRepository.java     ← Panache repository for DiagnosisControl
│   ├── DiagnosisResultRepository.java      ← Panache repository for DiagnosisResult
│   ├── AutodiagnosisDetailRepository.java  ← Panache repository for AutodiagnosisDetail
│   └── AutodiagnosisResultRepository.java  ← Panache repository for AutodiagnosisResult
│
├── dto/
│   ├── request/
│   │   ├── SandboxRegisterRequest.java     ← { email }
│   │   └── SandboxJobRequest.java          ← { sourceId }
│   └── response/
│       ├── SandboxRegisterResponse.java    ← { token }
│       ├── SandboxUploadResponse.java      ← { tableName, columns, rowCount, sourceId }
│       ├── SandboxTableResponse.java       ← { tableName, columns }
│       ├── SandboxRuleResponse.java        ← { id, name, expression, dimension, ... }
│       ├── ProfilingChartResponse.java     ← { chartName, chartType, data }
│       └── ChartType.java                  ← Enum: GAUGE, NUMERIC, BAR, PIE, SPIDER, TABLE, LINEAR
│
├── service/
│   ├── SandboxDataSourceProvider.java      ← Raw JDBC connections to sandbox DB
│   ├── SandboxCsvService.java              ← File upload orchestration: validate, parse, CREATE TABLE, INSERT, DROP
│   │                                         Delegates to SandboxExcelParser for .xlsx/.xls;
│   │                                         auto-detects CSV delimiter (comma/tab/semicolon/pipe)
│   ├── SandboxExcelParser.java             ← Excel parser (Apache POI): first sheet only, formula evaluation,
│   │                                         charts ignored, dates → ISO-8601, integers drop decimal point
│   ├── ParsedFileData.java                 ← Shared record: List<String> headers + List<String[]> rows
│   ├── ColumnProfiler.java                 ← Infers PostgreSQL column types from row samples
│   ├── SandboxSourceService.java           ← Source + SourceField JPA entity management
│   └── SandboxCleanupService.java          ← @Scheduled: auto-drop tables older than 24h
│
└── service/process/
    ├── SandboxProfilingService.java        ← Spark profiling job + profiling results charts
    ├── SandboxDiagnosisService.java        ← Spark diagnosis job + diagnosis results charts (13 charts)
    └── SandboxJobStatusService.java        ← K8S job status filtered by user UUID
```

### Database Migration

```
src/main/resources/db/changelog/
└── V4__sandbox_users_table.yaml            ← Creates bq_internal.sandbox_users table
```

### Modified Non-Sandbox Files

| File | What Changed |
|---|---|
| `InternalTenantResolver.java` | Import updated to `sandbox.security.SandboxContext` |
| `TenantMetrics.java` | Import updated to `sandbox.security.SandboxContext`; null-safe tenant resolution |
| `application.yaml` | Added `sandbox.jwt` config block; set `max-tables-per-user: 1` |
| `db/changelog/master.yaml` | Added V4 migration include |

---

## 4. Request Lifecycle — How a Sandbox Request Works

```
 Frontend                          API Server
    │                                  │
    │  POST /sandbox/upload            │
    │  Header: X-Sandbox-Token: eyJ... │
    │  Body: multipart (CSV file)      │
    │─────────────────────────────────▶│
    │                                  │
    │                    ┌─────────────┴──────────────┐
    │                    │  1. Quarkus HTTP Auth       │
    │                    │     /sandbox/* → policy:    │
    │                    │     permit (no Keycloak JWT)│
    │                    └─────────────┬──────────────┘
    │                                  │
    │                    ┌─────────────┴──────────────┐
    │                    │  2. SandboxRequestFilter    │
    │                    │     - Checks path starts   │
    │                    │       with "sandbox"        │
    │                    │     - Skips /sandbox/register│
    │                    │     - Reads X-Sandbox-Token │
    │                    │     - Validates JWT (jjwt)  │
    │                    │     - Extracts UUID + email │
    │                    │     - Sets SandboxContext   │
    │                    └─────────────┬──────────────┘
    │                                  │
    │                    ┌─────────────┴──────────────┐
    │                    │  3. InternalTenantResolver  │
    │                    │     - Sees SandboxContext   │
    │                    │       has UUID              │
    │                    │     - Returns "sandbox"     │
    │                    └─────────────┬──────────────┘
    │                                  │
    │                    ┌─────────────┴──────────────┐
    │                    │  4. TenantConnectionResolver│
    │                    │     - Looks up "sandbox" in │
    │                    │       etcd → gets DB config │
    │                    │     - Opens connection to   │
    │                    │       sandbox database      │
    │                    └─────────────┬──────────────┘
    │                                  │
    │                    ┌─────────────┴──────────────┐
    │                    │  5. SandboxController       │
    │                    │     - @PermitAll (no roles) │
    │                    │     - Delegates to sandbox  │
    │                    │       services              │
    │                    └─────────────┬──────────────┘
    │                                  │
    │◀─────────────────────────────────│
    │  Response JSON                   │
```

> **Key difference from production**: Steps 1–3 bypass Keycloak JWT entirely. The `SandboxContext` (not `SecurityIdentity`) carries the user identity throughout the request.
> 
> **Exception**: `POST /sandbox/register` is the only endpoint that does NOT require a token — the filter skips it.

---

## 5. Flow 0: Registration

**Endpoint**: `POST /sandbox/register`

This is the entry point — the user provides their email and receives a signed JWT token.

```
 Frontend                     SandboxController              SandboxUserRepository    SandboxJwtService
    │                              │                              │                        │
    │  POST /sandbox/register      │                              │                        │
    │  { "email": "user@test.com"} │                              │                        │
    │─────────────────────────────▶│                              │                        │
    │                              │                              │                        │
    │                              │  1. Create SandboxUser       │                        │
    │                              │     (UUID auto-generated)    │                        │
    │                              │─────────────────────────────▶│                        │
    │                              │     persisted to             │                        │
    │                              │     bq_internal.sandbox_users│                        │
    │                              │                              │                        │
    │                              │  2. generateToken(uuid,email)│                        │
    │                              │──────────────────────────────────────────────────────▶│
    │                              │     JWT claims:              │                        │
    │                              │       sub = uuid             │                        │
    │                              │       email = user@test.com  │                        │
    │                              │       exp = now + 3 hours    │                        │
    │                              │     signed with HMAC-SHA256  │                        │
    │                              │                              │                        │
    │  { "token": "eyJhbGc..." }   │                              │                        │
    │◀─────────────────────────────│                              │                        │
    │                              │                              │                        │
    │  (store token in localStorage)│                             │                        │
```

### JWT Structure

```
Header:  { "alg": "HS256" }
Payload: {
  "sub": "f737a74d-3a5e-4013-abec-d9e5ee19b273",    // user UUID
  "email": "user@test.com",
  "iat": 1743530400,                                   // issued at
  "exp": 1743541200                                    // expires (3h later)
}
Signature: HMAC-SHA256(secret, header + "." + payload)
```

### sandbox_users Table

```sql
CREATE TABLE bq_internal.sandbox_users (
    user_id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email     VARCHAR(255) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL
);
```

> **email is NOT unique** — the same person can register multiple times, each time getting a new UUID and a fresh sandbox environment.

---

## 6. Flow 1: File Upload (CSV or Excel)

**Endpoint**: `POST /sandbox/upload` (multipart form data)

After registering, the user uploads a **CSV** (`.csv`) or **Excel** (`.xlsx`, `.xls`) file and gets back a `sourceId` used for profiling/diagnosis. **Limit: 1 file per user.**

```
 Frontend                     SandboxController              SandboxCsvService                       SandboxSourceService
    │                              │                              │                                        │
    │  POST /sandbox/upload        │                              │                                        │
    │  file: data.csv / data.xlsx  │                              │                                        │
    │  X-Sandbox-Token: eyJ...     │                              │                                        │
    │─────────────────────────────▶│                              │                                        │
    │                              │                              │                                        │
    │                              │  uploadCsv(stream,           │                                        │
    │                              │    "data.csv", "abc-123",    │                                        │
    │                              │    fileSize)                 │                                        │
    │                              │─────────────────────────────▶│                                        │
    │                              │                              │                                        │
    │                              │                              │  1. Validate file ≤ 3 MB               │
    │                              │                              │  2. Validate extension (csv/xlsx/xls)   │
    │                              │                              │  3. Build table name                    │
    │                              │                              │  4. Get JDBC connection                 │
    │                              │                              │  5. Check max tables = 1                │
    │                              │                              │     (rejects if already has 1)          │
    │                              │                              │  6. Parse file:                         │
    │                              │                              │     ├─ CSV → read first line,           │
    │                              │                              │     │        detect delimiter,           │
    │                              │                              │     │        parse with Apache Commons   │
    │                              │                              │     └─ XLSX/XLS → SandboxExcelParser    │
    │                              │                              │          (first sheet only, formulas    │
    │                              │                              │           evaluated, charts ignored)    │
    │                              │                              │  7. Sanitize column names               │
    │                              │                              │  8. Infer PostgreSQL column types        │
    │                              │                              │  9. CREATE TABLE                        │
    │                              │                              │  10. Batch INSERT rows                  │
    │                              │                              │                                        │
    │                              │  CsvUploadResult             │                                        │
    │                              │◀─────────────────────────────│                                        │
    │                              │                              │                                        │
    │                              │  createSandboxSource(        │                                        │
    │                              │    tableName, uuid)          │                                        │
    │                              │────────────────────────────────────────────────────────────────────────▶│
    │                              │                              │     Create Source entity                │
    │                              │                              │     (subsidiary = "sandbox")            │
    │                              │                              │     Create SourceField entities         │
    │                              │  Source (with .id)           │                                        │
    │                              │◀───────────────────────────────────────────────────────────────────────│
    │                              │                              │                                        │
    │  {                           │                              │                                        │
    │    tableName: "sales_...",   │                              │                                        │
    │    columns: ["col1","col2"], │                              │                                        │
    │    rowCount: 1500,           │                              │                                        │
    │    sourceId: 42              │                              │                                        │
    │  }                           │                              │                                        │
    │◀─────────────────────────────│                              │                                        │
```

### Supported File Formats

| Extension | Parser | Notes |
|---|---|---|
| `.csv` | Apache Commons CSV | Delimiter auto-detected from first line (comma, tab, semicolon, pipe) |
| `.xlsx` | Apache POI (XSSF) | First sheet only; formulas evaluated; charts/images ignored; dates → ISO-8601 |
| `.xls` | Apache POI (HSSF) | Same rules as .xlsx |

### CSV Delimiter Auto-Detection

The parser reads the **first line only** of the CSV file, counts the occurrences of each candidate delimiter (`,`, `\t`, `;`, `|`), and selects the one that appears most often. The stream is then reset to the beginning so the header row is parsed normally.

**Why this matters**: Files exported from Windows tools (Bitwarden, Excel "Save As CSV", SAP, etc.) often use tab (`\t`) or semicolon (`;`) as the delimiter. If the parser were hardcoded to use comma, every row would be treated as a single column — resulting in 1 column parsed, 0 usable rows, and an empty table in the database.

> **Example bug**: `username-password-recovery-code.csv` from a Bitwarden export uses tabs. Without auto-detection, the parser would see the entire header line as one column named `"Username\tIdentifier\tOne-time password\t..."`, produce 5 "rows" with one value each, and then insert nothing because the column count mismatch caused every row to be silently dropped. Auto-detection fixes this.

### Excel Parsing Rules (`SandboxExcelParser`)

- **Sheet**: only `workbook.getSheetAt(0)` is read; all other sheets are ignored
- **Charts & drawings**: POI does not expose chart data as cells — they are automatically ignored
- **Formulas**: evaluated via `FormulaEvaluator`; if evaluation fails, the cached result value is used
- **Merged cells**: only the top-left cell holds the value; merged continuations are treated as blank
- **Dates**: date-formatted numeric cells are converted to `yyyy-MM-dd` strings
- **Integers**: whole-number floats (e.g. `42.0`) are output as `"42"` (no decimal point)
- **Empty rows**: completely blank rows are skipped
- **Trailing phantom columns**: blank cells at the end of the header row are not included in the column list

### Table Naming Convention

```
Original file:  "Sales Report Q4 (2024).csv"
                        │
                   sanitizeName()
                        │
                        ▼
Sanitized base:  "sales_report_q4_2024"
                        │
                   + "_" + UUID (no dashes)
                        │
                        ▼
Final table:     "sales_report_q4_2024_abc123def456789..."
                        │
                   Stored in schema "tenant_data"
                        │
                        ▼
Qualified:       tenant_data."sales_report_q4_2024_abc123def456789..."
```

---

## 7. Flow 2: Run Profiling

**Endpoint**: `POST /sandbox/profiling`

After uploading, the user triggers profiling. This submits a Spark job to Kubernetes.

```
 Frontend                     SandboxController         SandboxProfilingService          Kubernetes
    │                              │                              │                        │
    │  POST /sandbox/profiling     │                              │                        │
    │  { sourceId: 42 }            │                              │                        │
    │  X-Sandbox-Token: eyJ...     │                              │                        │
    │─────────────────────────────▶│                              │                        │
    │                              │  runProfiling(42)            │                        │
    │                              │─────────────────────────────▶│                        │
    │                              │                              │  1. Get UUID from       │
    │                              │                              │     SandboxContext      │
    │                              │                              │  2. Verify ownership    │
    │                              │                              │  3. Check no running job│
    │                              │                              │  4. Submit SparkApp ───▶│
    │  { status: "queued" }        │                              │                        │
    │◀─────────────────────────────│                              │                        │
    │                              │                              │                        │
    │  GET /sandbox/jobs?          │                              │                        │
    │    jobType=PROFILING         │                              │                        │
    │─────────────────────────────▶│  (poll for status)           │                        │
```

---

## 7b. Flow 2b: Get Profiling Results

**Endpoint**: `GET /sandbox/profiling/results`

Once the profiling job completes, the frontend fetches the results. The API returns an array of **10 chart objects**, each ready for the frontend to render as a dashboard widget.

```
 Frontend                     SandboxController        SandboxProfilingService     ProfilingControlRepo / ProfilingResultRepo
    │                              │                              │                        │
    │  GET /sandbox/profiling/     │                              │                        │
    │      results                 │                              │                        │
    │  X-Sandbox-Token: eyJ...     │                              │                        │
    │─────────────────────────────▶│                              │                        │
    │                              │  getProfilingResults()       │                        │
    │                              │─────────────────────────────▶│                        │
    │                              │                              │  1. Get UUID from       │
    │                              │                              │     SandboxContext      │
    │                              │                              │                        │
    │                              │                              │  2. Query p_control     │
    │                              │                              │     WHERE table_name    │
    │                              │                              │     LIKE '%_{uuid}' ───▶│
    │                              │                              │     → get run_id        │
    │                              │                              │                        │
    │                              │                              │  3. Query profiling_    │
    │                              │                              │     results WHERE       │
    │                              │                              │     run_id = ? ─────────▶│
    │                              │                              │     → all column rows   │
    │                              │                              │                        │
    │                              │                              │  4. buildCharts()       │
    │                              │                              │     Compute 10 charts   │
    │                              │                              │     from entity data    │
    │                              │                              │                        │
    │  [                           │                              │                        │
    │    { chartName, chartType,   │                              │                        │
    │      data },                 │                              │                        │
    │    ...10 charts              │                              │                        │
    │  ]                           │                              │                        │
    │◀─────────────────────────────│                              │                        │
```

### Charts Returned

The `ChartType` enum (`sandbox/dto/response/ChartType.java`) defines the supported types:

| # | chartName | chartType | data shape | Visual |
|---|---|---|---|---|
| 1 | Calidad general de datos | `gauge` | `{ "value": 17.1 }` | Semicircular gauge 0–100% |
| 2 | Total de registros | `numeric` | `{ "value": 780000 }` | Big number |
| 3 | Valores únicos | `numeric` | `{ "value": 244000 }` | Big number |
| 4 | Total columnas | `numeric` | `{ "value": 39 }` | Big number |
| 5 | Total filas | `numeric` | `{ "value": 20000 }` | Big number |
| 6 | Top 10 nulos por campo | `bar` | `[{ "column_name": "x", "null_count": 150 }, ...]` | Horizontal bars |
| 7 | Total Nulos | `numeric` | `{ "value": 127000 }` | Big number |
| 8 | Promedio de datos DAMA | `spider` | `{ "dama_uniqueness": 0.95, "dama_validity": 0.99, ... }` | Radar/spider chart |
| 9 | Tipo de datos | `pie` | `[{ "data_type": "string", "count": 15 }, ...]` | Pie chart |
| 10 | Tabla resumen | `table` | `[{ "column_name": "x", "data_type": "text", "null_count": 0, "distinct_count": 100, "column_score": 33.3 }, ...]` | Data table |

### Profiling Results Database Tables

The Spark profiling job writes results into two tables in the `bq_results` schema. These are mapped as **read-only JPA entities**:

#### `bq_results.p_control` → `ProfilingControl.java`

| Column | Type | Description |
|---|---|---|
| `run_id` | UUID (PK) | Unique profiling run identifier |
| `profiling_date` | timestamp with time zone | When the profiling ran |
| `table_name` | text | Full qualified table name (`tenant_data.{file}_{uuid}`) |
| `profiling_time` | double precision | Execution time in seconds |
| `spark_app_id` | text | Spark application identifier |
| `column_count` | integer | Number of columns profiled |
| `row_count` | bigint | Number of rows in the table |
| `data_count` | bigint | Total data points (rows × columns) |
| `soda_checks_passed` | integer | Soda quality checks passed |
| `soda_checks_total` | integer | Total soda quality checks |

#### `bq_results.profiling_results` → `ProfilingResult.java`

| Column | Type | Description |
|---|---|---|
| `run_id` | UUID (PK) | References p_control.run_id |
| `column_name` | text (PK) | Column that was profiled |
| `data_type` | text | Detected data type (string, bigint, etc.) |
| `null_count` | bigint | Number of null values |
| `distinct_count` | bigint | Number of distinct values |
| `min_value` | text | Minimum value (as text) |
| `max_value` | text | Maximum value (as text) |
| `mean` | double precision | Mean (numeric columns only) |
| `std_deviation` | double precision | Standard deviation |
| `sum` | double precision | Sum of values |
| `q1`, `median`, `q3`, `iqr` | double precision | Quartile statistics |
| `nan_count` | bigint | Number of NaN values |
| `min_length`, `max_length` | integer | String length bounds |
| `outlier_count` | bigint | Number of outliers |
| `dama_completeness` | double precision | DAMA completeness score (0–1) |
| `dama_uniqueness` | double precision | DAMA uniqueness score (0–1) |
| `dama_validity` | double precision | DAMA validity score (0–1) |
| `dama_timeliness` | double precision | DAMA timeliness score (0–1) |
| `dama_reasonability` | double precision | DAMA reasonability score (0–1) |
| `dama_consistency` | double precision | DAMA consistency score (0–1) |

The `column_score` is computed in Java (not stored):
```
column_score = (COALESCE(completeness,0) + COALESCE(uniqueness,0) + COALESCE(validity,0)
              + COALESCE(timeliness,0) + COALESCE(reasonability,0) + COALESCE(consistency,0)) / 6
```

---

## 8. Flow 3: Run Diagnosis

**Endpoint**: `POST /sandbox/diagnosis`

The user triggers diagnosis on their uploaded source. **All active predefined diagnosis rules in the sandbox database are applied automatically** — the user does not select rules. This simplifies the sandbox experience: the `bq_internal.rule` table should be pre-seeded with rules that make sense for all data types.

```
 Frontend                     SandboxController         SandboxDiagnosisService          GCS / K8S
    │                              │                              │                        │
    │  POST /sandbox/diagnosis     │                              │                        │
    │  { sourceId: 42 }            │                              │                        │
    │  X-Sandbox-Token: eyJ...     │                              │                        │
    │─────────────────────────────▶│                              │                        │
    │                              │  runDiagnosis(42)            │                        │
    │                              │─────────────────────────────▶│                        │
    │                              │                              │                        │
    │                              │                              │  1. Verify source       │
    │                              │                              │     ownership           │
    │                              │                              │  2. Check no running    │
    │                              │                              │     diagnosis job       │
    │                              │                              │  3. Fetch ALL active    │
    │                              │                              │     DIAGNOSIS rules     │
    │                              │                              │     from bq_internal    │
    │                              │                              │  4. genSandboxConfig()  │
    │                              │                              │     (all rules → all    │
    │                              │                              │      fields)            │
    │                              │                              │  5. Upload config ─────▶│ GCS
    │                              │                              │  6. Submit SparkApp ───▶│ K8S
    │                              │                              │                        │
    │  { status: "queued" }        │                              │                        │
    │◀─────────────────────────────│                              │                        │
```

---

## 8b. Flow 3b: Get Diagnosis Results

**Endpoint**: `GET /sandbox/diagnosis/results`

Once the diagnosis job completes, the frontend fetches the results. The API returns an array of **13 chart objects** built from two tables: `bq_results.d_control` (control row) and `bq_results.diagnosis` (per-column/rule detail rows). Rule names and dimensions are resolved via a JOIN to `bq_internal.rule`.

```
 Frontend                     SandboxController        SandboxDiagnosisService     DiagnosisControlRepo / DiagnosisResultRepo / RuleRepo
    │                              │                              │                        │
    │  GET /sandbox/diagnosis/     │                              │                        │
    │      results                 │                              │                        │
    │  X-Sandbox-Token: eyJ...     │                              │                        │
    │─────────────────────────────▶│                              │                        │
    │                              │  getDiagnosisResults()       │                        │
    │                              │─────────────────────────────▶│                        │
    │                              │                              │  1. Get UUID from       │
    │                              │                              │     SandboxContext      │
    │                              │                              │                        │
    │                              │                              │  2. Query d_control     │
    │                              │                              │     WHERE table_name    │
    │                              │                              │     LIKE '%_{uuid}'    │
    │                              │                              │     ORDER BY timestamp  │
    │                              │                              │     DESC ──────────────▶│
    │                              │                              │     → most recent run   │
    │                              │                              │                        │
    │                              │                              │  3. Query diagnosis     │
    │                              │                              │     WHERE run_id = ? ──▶│
    │                              │                              │     → all detail rows   │
    │                              │                              │                        │
    │                              │                              │  4. Query rule          │
    │                              │                              │     WHERE id IN (...)──▶│
    │                              │                              │     → name, dimension   │
    │                              │                              │                        │
    │                              │                              │  5. buildDiagnosisCharts│
    │                              │                              │     Compute 13 charts   │
    │                              │                              │                        │
    │  [ ...13 chart objects ]     │                              │                        │
    │◀─────────────────────────────│                              │                        │
```

### Charts Returned

The charts are organized into two dashboard tabs:

**Resumen ejecutivo:**

| # | chartName | chartType | data shape | Visual |
|---|---|---|---|---|
| 1 | Top 10 hallazgos por fuente | `pie` | `[{ "fuente": "table_name", "findings_count": 584066 }, ...]` | Donut chart |
| 2 | Reglas con hallazgos | `numeric` | `{ "value": 27 }` | Big number |
| 3 | Reglas ejecutadas | `numeric` | `{ "value": 27 }` | Big number |
| 4 | Conformidad | `numeric` | `{ "value": "81.8%" }` | Big number (percentage) |
| 5 | Cantidad de Hallazgos | `numeric` | `{ "value": 584066 }` | Big number |
| 6 | Registros evaluados | `numeric` | `{ "value": 3212000 }` | Big number |
| 7 | Resultados diagnóstico | `table` | `[{ "marcador_tiempo": "...", "fuente": "...", "nombre_columna": "...", "cantidad_hallazgos": 385, "cantidad_sin_hallazos": 9615, "cantidad_filas": 10000, "nivel_severidad": "Bajo", "porcentaje_error": "3.85%" }, ...]` | Data table |

**Análisis de campos:**

| # | chartName | chartType | data shape | Visual |
|---|---|---|---|---|
| 8 | Porcentaje de hallazgos por dimensión a lo largo del tiempo | `linear` | `[{ "timestamp": "...", "rule_dimension": "VALIDITY", "porcentaje_de_hallazgos": 5.16 }, ...]` | Line chart |
| 9 | Detalle de registros por fecha de análisis | `bar` | `[{ "marcador_tiempo": "...", "cantidad_hallazgos": 584066, "cantidad_sin_hallazgos": 2627965 }]` | Bar chart |
| 10 | Concentración de hallazgos por regla | `bar` | `[{ "rule_name": "Validación código único", "hallazgos_por_regla": 263000 }, ...]` | Bar chart |
| 11 | Cantidad de hallazgos por campo | `bar` | `[{ "field_name": "ingresos_declarados_mensuales", "findings_count": 210000 }, ...]` | Horizontal bar chart |
| 12 | Porcentaje de hallazgos por dimensión | `pie` | `[{ "rule_dimension": "CONSISTENCY", "porcentaje_de_hallazgos": 45.2 }, ...]` | Pie chart |
| 13 | Concentración de hallazgos por dimensión y campo | `bar` | `[{ "rule_dimension": "COMPLETENESS", "field_name": "codigo_swift", "findings_count": 15000 }, ...]` | Stacked bar chart |

### Diagnosis Results Database Tables

The Spark diagnosis job writes results into two tables in the `bq_results` schema:

#### `bq_results.d_control` → `DiagnosisControl.java`

| Column | Type | Description |
|---|---|---|
| `run_id` | UUID (PK) | Unique diagnosis run identifier |
| `timestamp` | timestamp with time zone | When the diagnosis ran |
| `table_name` | text | Full qualified table name (`tenant_data.{file}_{uuid}`) |
| `data_source_name` | text | Data source name |
| `scan_results` | text (JSON) | Soda scan log/results (not used for charts — detail comes from `diagnosis` table) |
| `has_errors` | text | "true"/"false" — scan had errors |
| `has_warnings` | text | "true"/"false" — scan had warnings |
| `has_failures` | text | "true"/"false" — scan had failures |
| `total_checks` | text | Total number of checks performed |
| `total_failed` | text | Number of checks that failed |

#### `bq_results.diagnosis` → `DiagnosisResult.java`

| Column | Type | Description |
|---|---|---|
| `id` | integer (PK, auto) | Auto-incremented row ID |
| `run_id` | UUID | References d_control.run_id |
| `rule_id` | bigint | References bq_internal.rule.id |
| `column_name` | text | Column that was diagnosed |
| `source` | text | Source table name (e.g. `tenant_data.{file}_{uuid}`) |
| `passed_count` | integer | Number of rows that passed the rule check |
| `failed_count` | integer | Number of rows that failed |
| `invalid_count` | integer | Number of invalid rows |
| `warning_count` | integer | Number of warning rows |
| `row_count` | bigint | Total rows evaluated |
| `failed_percent` | double precision | Failure rate (0.0 to 1.0) |
| `outcome` | text | Overall outcome ("pass", "fail", etc.) |

Key computed fields (Java, not stored):
- `findings_count = failed_count + invalid_count + warning_count`
- `findings_rate_percent = findings_count / row_count`
- `severity_level = Alto (≥50%), Medio (10-49.99%), Bajo (>0 & <10%), None (0%)`

The user is matched by UUID suffix in `d_control.table_name` (same pattern as profiling). The `run_id` links `d_control` to `diagnosis` rows.

---

## 9. Flow 4: Delete Data

**Endpoint**: `DELETE /sandbox/data`

Legal requirement — all sandbox data must be deletable.

```
 Frontend                     SandboxController         SandboxSourceService       SandboxCsvService
    │                              │                              │                      │
    │  DELETE /sandbox/data        │                              │                      │
    │  X-Sandbox-Token: eyJ...     │                              │                      │
    │─────────────────────────────▶│                              │                      │
    │                              │  deleteUserSources(uuid)     │                      │
    │                              │─────────────────────────────▶│                      │
    │                              │                              │  DELETE Source +      │
    │                              │                              │  SourceField entities │
    │                              │  deleteUserData(uuid)        │                      │
    │                              │──────────────────────────────────────────────────────▶│
    │                              │                              │  DROP TABLE IF EXISTS │
    │  { status: "deleted",        │                              │                      │
    │    tablesDeleted: 1 }        │                              │                      │
    │◀─────────────────────────────│                              │                      │
```

---

## 10. User Isolation & Security Model

### How Users Are Isolated

Sandbox users are isolated from each other via the UUID embedded in their JWT:

| Layer | Mechanism |
|---|---|
| **JWT Token** | Signed server-side — cannot be forged or tampered with |
| **Table names** | Contain UUID suffix → `tableName.endsWith("_" + uuid)` |
| **Source entities** | Ownership verified via table name UUID suffix |
| **K8S jobs** | Label `blooquality.com/sandbox-user={uuid}` → status queries filter by this |
| **Table listing** | SQL: `WHERE tablename LIKE '%{uuid}'` |
| **Table deletion** | Verifies UUID suffix before dropping |

### What Sandbox Users CANNOT Do

| Blocked Action | Why |
|---|---|
| Access production endpoints | `@RolesAllowed("admin")` — no Keycloak JWT = rejected |
| Run remediation | Controller only exposes profiling + diagnosis |
| See other users' tables | UUID-based filtering at every query |
| Upload more than 1 file | `sandboxConfig.maxTablesPerUser() = 1` enforced |
| Upload files > 3 MB | `sandboxConfig.maxFileSize()` enforced |
| Forge identity | JWT is signed; tampering → `SANDBOX_INVALID_TOKEN` |
| Use expired token | JWT expires after 3 hours → `SANDBOX_TOKEN_EXPIRED` |
| Keep data indefinitely | Scheduled cleanup drops tables after 24h |

---

## 11. Database Architecture

```
┌──────────────────────────┐     ┌──────────────────────────┐
│   Production DB (per     │     │   Sandbox DB (shared)    │
│   tenant, e.g. "acme")  │     │   name: "sandbox"        │
│                          │     │                          │
│  ┌────────────────────┐  │     │  ┌────────────────────┐  │
│  │ tenant_data        │  │     │  │ tenant_data        │  │
│  │  - customer_table  │  │     │  │  - file1_uuid1...  │  │
│  │  - orders_table    │  │     │  │  - file2_uuid2...  │  │
│  └────────────────────┘  │     │  └────────────────────┘  │
│                          │     │                          │
│  ┌────────────────────┐  │     │  ┌────────────────────┐  │
│  │ bq_internal        │  │     │  │ bq_internal        │  │
│  │  - source          │  │     │  │  - source          │  │
│  │  - source_field    │  │     │  │  - source_field    │  │
│  │  - rule            │  │     │  │  - rule (preseeded)│  │
│  │  - finding         │  │     │  │  - sandbox_users   │  │
│  │  - fix_plan        │  │     │  └────────────────────┘  │
│  └────────────────────┘  │     │                          │
│                          │     │  ┌────────────────────┐  │
│  ┌────────────────────┐  │     │  │ bq_results         │  │
│  │ bq_results         │  │     │  │  (Spark output)    │  │
│  │  (Spark output)    │  │     │  └────────────────────┘  │
│  └────────────────────┘  │     │                          │
│                          │     └──────────────────────────┘
└──────────────────────────┘
```

### Two Connection Strategies in Sandbox

| Connection Type | Used For | Managed By |
|---|---|---|
| **Raw JDBC** (`SandboxDataSourceProvider`) | DDL: `CREATE TABLE`, `DROP TABLE`, `INSERT` (CSV data), `pg_tables` queries | `SandboxCsvService` |
| **Hibernate** (via `InternalTenantResolver` → tenant `"sandbox"`) | JPA entities: `Source`, `SourceField`, `Rule`, `SandboxUser` in `bq_internal`; read-only `ProfilingControl`, `ProfilingResult`, `AutodiagnosisDetail`, `AutodiagnosisResult` in `bq_results` | `SandboxSourceService`, `SandboxController`, `SandboxProfilingService` |

---

## 12. Tenant Resolution for Sandbox

```java
// InternalTenantResolver.java

@Override
public String resolveTenantId() {
    // For sandbox requests, resolve to the sandbox tenant
    if (sandboxContext.getUserUuid() != null) {
        return sandboxContext.getTenantId(); // always returns "sandbox"
    }
    // For authenticated requests, use JWT org claim
    return this.identity.getAttribute("org");
}
```

---

## 13. Scheduled Cleanup

`SandboxCleanupService` runs a cron job every 6 hours to drop abandoned tables:

```
Every 6 hours (cron: 0 0 */6 * * ?)
        │
        ▼
  Query sandbox DB for tables in "tenant_data" schema
  older than 24 hours (via pg_stat_file)
        │
        ▼
  DROP TABLE IF EXISTS for each
        │
        ▼
  Log: "Cleanup: dropped N tables"
```

---

## 14. REST API Reference

All endpoints are under `/sandbox`. All except `/sandbox/register` require the `X-Sandbox-Token` header.

### Registration

| Method | Path | Content-Type | Body | Response | Token Required |
|---|---|---|---|---|---|
| `POST` | `/sandbox/register` | `application/json` | `{ "email": "user@test.com" }` | `SandboxRegisterResponse` | **No** |

**Response:**
```json
{
  "token": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJmNzM3YTc0..."
}
```

### Upload

| Method | Path | Content-Type | Body | Response |
|---|---|---|---|---|
| `POST` | `/sandbox/upload` | `multipart/form-data` | `file`: CSV file (≤ 3MB, limit 1) | `SandboxUploadResponse` |

**Response:**
```json
{
  "tableName": "sales_data_abc123def456...",
  "columns": ["name", "age", "email"],
  "rowCount": 1500,
  "sourceId": 42
}
```

### Tables

| Method | Path | Response |
|---|---|---|
| `GET` | `/sandbox/tables` | `List<SandboxTableResponse>` |

### Rules (informational)

| Method | Path | Response |
|---|---|---|
| `GET` | `/sandbox/rules` | `List<SandboxRuleResponse>` |

> This endpoint lists the predefined rules that will be **automatically applied** during diagnosis. It is informational — the user does not need to select rules.

### Jobs

| Method | Path | Query Params | Response |
|---|---|---|---|
| `GET` | `/sandbox/jobs` | `jobType=PROFILING` or `DIAGNOSIS` | `List<JobStatusResponse>` |
| `POST` | `/sandbox/profiling` | — | `{ "status": "queued" }` |
| `POST` | `/sandbox/diagnosis` | — | `{ "status": "queued" }` |

**Profiling body:** `{ "sourceId": 42 }`

**Diagnosis body:** `{ "sourceId": 42 }`

> Diagnosis no longer requires `ruleIds` — all active predefined rules are applied automatically.

### Profiling Results

| Method | Path | Response |
|---|---|---|
| `GET` | `/sandbox/profiling/results` | `List<ProfilingChartResponse>` |

Returns an array of up to 15 chart objects — 10 profiling charts (always present) + 5 autodiagnosis charts (present when AI autodiagnosis has run).

#### Profiling Charts (1–10)

| # | Chart Name | Chart Type | Data Shape |
|---|---|---|---|
| 1 | Calidad general de datos | `gauge` | `{ "value": 85.5 }` |
| 2 | Total de registros | `numeric` | `{ "value": 780000 }` |
| 3 | Valores únicos | `numeric` | `{ "value": 12345 }` |
| 4 | Total columnas | `numeric` | `{ "value": 20 }` |
| 5 | Total filas | `numeric` | `{ "value": 10000 }` |
| 6 | Top 10 nulos por campo | `bar` | `[{ "column_name": "...", "null_count": 42 }]` |
| 7 | Total Nulos | `numeric` | `{ "value": 150 }` |
| 8 | Promedio de datos DAMA | `spider` | `{ "dama_uniqueness": 0.95, ... }` |
| 9 | Tipo de formato por columna | `pie` | `[{ "data_type": "string", "count": 15 }]` |
| 10 | Tabla resumen | `table` | `[{ "column_name": "...", "data_type": "...", ... }]` |

#### Autodiagnosis Charts (11–15) — from `bq_results.autodiagnosis_details`

These charts are **only included** when the `autodiagnosis_details` table has data for the user's source (matched by `source_name LIKE '%_{uuid}'`). They are sourced from two new read-only entities: `AutodiagnosisDetail` and `AutodiagnosisResult`.

| # | Chart Name | Chart Type | SQL Equivalent | Data Shape |
|---|---|---|---|---|
| 11 | Fallas en las distribucion | `pie` | `SELECT column_name, SUM(failed_count) ... GROUP BY column_name` | `[{ "column_name": "...", "SUM(failed_count)": 42 }]` |
| 12 | Porcentaje promedio de fallas | `numeric` | `SELECT AVG(failed_percent)/100.0 ...` | `{ "value": 0.15 }` |
| 13 | Total de reglas aplicadas | `numeric` | `SELECT COUNT(DISTINCT check_expression) ...` | `{ "value": 8 }` |
| 14 | Porcentaje de fallos por columnas | `bar` | `SELECT column_name, severity, AVG(failed_percent) ... GROUP BY ... ORDER BY DESC` | `[{ "column_name": "...", "severity": "Alta", "AVG(failed_percent)": 12.5 }]` |
| 15 | Detalles autodiagnostico | `table` | `SELECT analysis_date, id, source_name, column_name, ... LIMIT 1000` | `[{ "analysis_date": "...", "id": 1, "source_name": "...", ... }]` |

### Diagnosis Results

| Method | Path | Response |
|---|---|---|
| `GET` | `/sandbox/diagnosis/results` | `List<ProfilingChartResponse>` |

Returns an array of 13 chart objects built from `bq_results.d_control` + `bq_results.diagnosis` tables for the most recent run of this user. Rule names and dimensions are resolved from `bq_internal.rule`.

**Example response (abbreviated — showing 4 of 13 charts):**
```json
[
  {
    "chartName": "Top 10 hallazgos por fuente",
    "chartType": "pie",
    "data": [
      { "fuente": "ventas_general_0a708a3ce0fa41719bafdf6b65657860", "findings_count": 584066 }
    ]
  },
  {
    "chartName": "Reglas con hallazgos",
    "chartType": "numeric",
    "data": { "value": 27 }
  },
  {
    "chartName": "Conformidad",
    "chartType": "numeric",
    "data": { "value": "81.8%" }
  },
  {
    "chartName": "Resultados diagnóstico",
    "chartType": "table",
    "data": [
      {
        "marcador_tiempo": "2026-04-13T13:53:39",
        "fuente": "ventas_general_0a708a3ce0fa41719bafdf6b65657860",
        "nombre_columna": "id_producto",
        "cantidad_hallazgos": 4,
        "cantidad_sin_hallazos": 9996,
        "cantidad_filas": 10000,
        "nivel_severidad": "Bajo",
        "porcentaje_error": "0.04%"
      }
    ]
  }
]
```

| Field | Type | Description |
|---|---|---|
| `chartName` | `String` | Display name in Spanish |
| `chartType` | `ChartType` enum | One of: `gauge`, `numeric`, `bar`, `pie`, `spider`, `table`, `linear` |
| `data` | `Object` | Chart-specific payload (shape varies by chartType) |

**Example response (abbreviated — showing profiling + autodiagnosis charts):**
```json
[
  {
    "chartName": "Calidad general de datos",
    "chartType": "gauge",
    "data": { "value": 17.1 }
  },
  {
    "chartName": "Total de registros",
    "chartType": "numeric",
    "data": { "value": 780000 }
  },
  {
    "chartName": "Promedio de datos DAMA",
    "chartType": "spider",
    "data": {
      "dama_uniqueness": 0.95,
      "dama_validity": 0.99,
      "dama_timeliness": 0.0,
      "dama_reasonability": 0.95,
      "dama_consistency": 0.0
    }
  },
  {
    "chartName": "Tabla resumen",
    "chartType": "table",
    "data": [
      { "column_name": "id_cliente", "data_type": "bigint", "null_count": 0, "distinct_count": 19796, "column_score": 33.33 }
    ]
  },
  {
    "chartName": "Fallas en las distribucion",
    "chartType": "pie",
    "data": [
      { "column_name": "numero_identificacion", "SUM(failed_count)": 120 },
      { "column_name": "email", "SUM(failed_count)": 45 }
    ]
  },
  {
    "chartName": "Porcentaje promedio de fallas",
    "chartType": "numeric",
    "data": { "value": 0.15 }
  },
  {
    "chartName": "Total de reglas aplicadas",
    "chartType": "numeric",
    "data": { "value": 8 }
  },
  {
    "chartName": "Porcentaje de fallos por columnas",
    "chartType": "bar",
    "data": [
      { "column_name": "email", "severity": "Alta", "AVG(failed_percent)": 12.5 },
      { "column_name": "telefono", "severity": "Media", "AVG(failed_percent)": 5.3 }
    ]
  },
  {
    "chartName": "Detalles autodiagnostico",
    "chartType": "table",
    "data": [
      {
        "analysis_date": "2026-04-15T10:30:00-05:00",
        "id": 1,
        "source_name": "clientes_abc123def456",
        "column_name": "email",
        "failed_count": 45,
        "invalid_count": 0,
        "warning_count": 2,
        "row_count": 10000,
        "failed_percent": 0.45,
        "outcome": "fail",
        "failure_type": "format",
        "dimension": "validity",
        "severity": "Alta",
        "check_expression": "valid_email(email)",
        "rationale": "Email format validation",
        "ai_summary": "45 emails have invalid format",
        "ai_confidence": "high"
      }
    ]
  }
]
```

### Deletion

| Method | Path | Response |
|---|---|---|
| `DELETE` | `/sandbox/data` | `{ "status": "deleted", "tablesDeleted": 1 }` |

---

## 15. Configuration Reference

In `application.yaml`:

```yaml
quarkus:
  http:
    auth:
      permission:
        sandbox:
          paths: /sandbox/*
          policy: permit

sandbox:
  tenant-id: sandbox
  schema: tenant_data
  max-file-size: 3145728        # 3 MB in bytes
  max-tables-per-user: 1        # 1 file per user
  jwt:
    secret: ${SANDBOX_JWT_SECRET:...}    # Min 32 chars for HMAC-SHA256
    expiration-hours: ${SANDBOX_JWT_EXPIRATION_HOURS:3}
  db:
    host: ${SANDBOX_DB_HOST:localhost}
    port: ${SANDBOX_DB_PORT:5432}
    name: ${SANDBOX_DB_NAME:sandbox}
    user: ${SANDBOX_DB_USER:postgres}
    pass: ${SANDBOX_DB_PASS:postgres}
```

`SandboxConfig.java` maps these via `@ConfigMapping(prefix = "sandbox")`.

---

## 16. Production Safeguards — What Was Modified

Every modification to existing production code was made defensively:

### `InternalTenantResolver.java`
- `resolveTenantId()` checks `sandboxContext.getUserUuid() != null` **first**
- **Impact**: Zero change to production requests (SandboxContext UUID is always null for JWT requests)

### `TenantMetrics.java`
- Uses `SandboxContext` to resolve tenant tag for metrics, falls back to `SecurityIdentity`
- **Impact**: Prevents NPE for sandbox requests; no change to production behavior

### `SubsidiaryAdder.java` (Entity Listener)
- Has `if (identity.isAnonymous()) return;` guard
- **Impact**: Production requests are never anonymous, so the guard never triggers

### `StorageService.java`
- Has `uploadSandboxConfig()` method — does not modify existing `uploadConfig()`
- **Impact**: Additive only

---

## 17. Infrastructure Setup Checklist

Before the sandbox works in a deployed environment:

- [ ] **Create the sandbox PostgreSQL database**: `CREATE DATABASE sandbox;`
- [ ] **Run Liquibase migrations** against the sandbox DB (creates `bq_internal` schema + tables + `sandbox_users`)
- [ ] **Create the `tenant_data` schema**: `CREATE SCHEMA IF NOT EXISTS tenant_data;` (also auto-created on first upload)
- [ ] **Create the `bq_results` schema**: `CREATE SCHEMA IF NOT EXISTS bq_results;`
- [ ] **Register sandbox in etcd**: Add key `/blooquality/config_db/sandbox`
- [ ] **Pre-seed diagnosis rules**: Insert ACTIVE DIAGNOSIS rules into `bq_internal.rule`
- [ ] **Set environment variables**:
  - `SANDBOX_DB_HOST`, `SANDBOX_DB_PORT`, `SANDBOX_DB_NAME`, `SANDBOX_DB_USER`, `SANDBOX_DB_PASS`
  - `SANDBOX_JWT_SECRET` — **must be at least 32 characters** for HMAC-SHA256
  - `SANDBOX_JWT_EXPIRATION_HOURS` — defaults to 3
- [ ] **Configure CORS** if sandbox frontend is on a different origin

---

## 18. Frontend Integration Guide

### Token Management

```javascript
// Register to get a token
async function registerSandbox(email) {
  const res = await fetch('/sandbox/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email })
  });
  const { token } = await res.json();
  localStorage.setItem('sandbox-token', token);
  return token;
}

// Include token in all subsequent calls
function sandboxHeaders() {
  return {
    'X-Sandbox-Token': localStorage.getItem('sandbox-token')
  };
}
```

### Typical User Flow

```
1. Land on sandbox page
   └── Show email form

2. Register
   └── POST /sandbox/register { email }
   └── Store token in localStorage

3. Upload CSV (1 file max)
   └── POST /sandbox/upload (multipart + X-Sandbox-Token)
   └── Save response.sourceId

4. Run Profiling
   └── POST /sandbox/profiling { sourceId }
   └── Poll: GET /sandbox/jobs?jobType=PROFILING

5. Get Profiling Results (once job completes)
   └── GET /sandbox/profiling/results
   └── Render up to 15 charts using chartType to pick the component:
       gauge → semicircular gauge, numeric → big number,
       bar → bar chart, spider → radar chart,
       pie → pie chart, table → data table
       Charts 1-10: profiling data (always present)
       Charts 11-15: autodiagnosis data (present when AI autodiagnosis has run)

6. Browse Rules (informational)
   └── GET /sandbox/rules

7. Run Diagnosis
   └── POST /sandbox/diagnosis { sourceId }
   └── Poll: GET /sandbox/jobs?jobType=DIAGNOSIS

8. Get Diagnosis Results (once job completes)
   └── GET /sandbox/diagnosis/results
   └── Render 5 charts: gauge (quality %), numeric (totals),
       pie (pass/fail distribution), table (per-check detail)

9. Delete Data (when done)
   └── DELETE /sandbox/data
   └── Optionally: localStorage.removeItem('sandbox-token')
```

### Error Codes

| Code | HTTP Status | Meaning |
|---|---|---|
| `SANDBOX_MISSING_TOKEN` | 401 | No `X-Sandbox-Token` header sent |
| `SANDBOX_INVALID_TOKEN` | 401 | Token is not a valid JWT or has been tampered with |
| `SANDBOX_TOKEN_EXPIRED` | 401 | Token has expired (register again) |
| `SANDBOX_FILE_TOO_LARGE` | 400 | File exceeds 3 MB limit |
| `SANDBOX_MAX_TABLES_REACHED` | 409 | User already has 1 file uploaded |
| `SANDBOX_EMPTY_CSV` | 400 | CSV has no headers |
| `SANDBOX_CSV_PROCESSING_ERROR` | 500 | Failed to parse/create table |
| `SANDBOX_TABLE_NO_COLUMNS` | 400 | Table created but has no columns |
| `SANDBOX_UNAUTHORIZED_SOURCE` | 403 | Source doesn't belong to this user |
| `SANDBOX_UNAUTHORIZED_TABLE` | 403 | Table doesn't belong to this user |
| `SANDBOX_NO_RULES_SELECTED` | 400 | Diagnosis called with no rule IDs |
| `SANDBOX_NO_VALID_RULES` | 400 | None of the selected rule IDs are valid/active |
| `SANDBOX_NO_PROFILING_RESULTS` | 404 | No profiling results found (run profiling first, or job still running) |
| `SANDBOX_NO_DIAGNOSIS_RESULTS` | 404 | No diagnosis results found (run diagnosis first, or job still running) |
| `SANDBOX_PROFILING_RESULTS_ERROR` | 500 | Failed to fetch profiling results from database |
| `JOB_ALREADY_RUNNING` | 409 | A job of that type is already running |

