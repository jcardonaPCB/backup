# BlooQuality Remediation

Data quality remediation platform using Apache Spark. Diagnoses and fixes data quality issues in PostgreSQL databases using configurable rules.

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Quick Start (Windows)](#quick-start-windows)
3. [Quick Start (Linux/macOS)](#quick-start-linuxmacos)
4. [Detailed Setup](#detailed-setup)
5. [Running the Application](#running-the-application)
6. [Configuration Files](#configuration-files)
7. [CLI Arguments](#cli-arguments)
8. [Common Errors](#common-errors)
9. [Docker Deployment](#docker-deployment)

---

## Prerequisites

| Tool | Required Version | Notes |
|------|------------------|-------|
| **Python** | 3.9 - 3.11 | Python 3.12+ breaks `soda-core` (distutils dependency) |
| **Java** | 17 | PySpark 4.x requires Java 17. Java 8/21 will fail |
| **uv** | latest | Package manager for Python dependencies |
| **PostgreSQL** | 12+ | Target database for remediation |

### Verify Prerequisites

```powershell
# Check Python version (must be 3.9-3.11)
python --version

# Check Java version (must be 17)
java -version

# Check uv is installed
uv --version
```

---

## Quick Start (Windows)

### Step 1: Clone and Install Dependencies

```powershell
git clone <repository-url>
cd blooquality-remediation
uv sync
```

### Step 2: Download Hadoop Binaries (Windows Only)

```powershell
# Create hadoop bin folder
$hadoopBin = "$env:USERPROFILE\hadoop\bin"
New-Item -ItemType Directory -Force -Path $hadoopBin

# Download required binaries
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/kontext-tech/winutils/master/hadoop-3.4.0-win10-x64/bin/winutils.exe" -OutFile "$hadoopBin\winutils.exe"
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/kontext-tech/winutils/master/hadoop-3.4.0-win10-x64/bin/hadoop.dll" -OutFile "$hadoopBin\hadoop.dll"
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/kontext-tech/winutils/master/hadoop-3.4.0-win10-x64/bin/hdfs.dll" -OutFile "$hadoopBin\hdfs.dll"
```

### Step 3: Create Environment File

Create a `.env` file in the project root:

```env
# Required - ETCD configuration
ETCD_HOST=127.0.0.1
ETCD_PORT=2379

# Optional - ETCD authentication
# ETCD_USER=your_user
# ETCD_PASS=your_password

# Optional - GCP Cloud SQL IAM authentication
# DB_IAM_USER=your-service-account@project.iam.gserviceaccount.com
```

> **Important:** ETCD must be running and accessible at the configured host:port before starting the application.

### Step 4: Set Environment Variables and Run

```powershell
# Activate virtual environment
.venv\Scripts\activate

# Set required environment variables
# IMPORTANT: Adjust JAVA_HOME to your actual Java 17 installation path
# Example paths:
#   - Eclipse Temurin: C:\Java\jdk-17.0.17+10
#   - Oracle JDK: C:\Program Files\Java\jdk-17
#   - OpenJDK: C:\Program Files\Eclipse Adoptium\jdk-17.0.x.x-hotspot

$env:JAVA_HOME = "C:\Java\jdk-17.0.17+10"
$env:PATH = "$env:JAVA_HOME\bin;" + $env:PATH
$env:HADOOP_HOME = "$env:USERPROFILE\hadoop"
$env:SPARK_HOME = ".\.venv\Lib\site-packages\pyspark"

# Run the application
spark-submit `
  --conf "spark.pyspark.python=$PWD\.venv\Scripts\python.exe" `
  --packages "com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4" `
  main.py `
  --path "rules.json" `
  --tenant "demo"
```

> **Tip:** To find your Java installation path, run: `where java` in PowerShell

---

## Quick Start (Linux/macOS)

### Step 1: Clone and Install Dependencies

```bash
git clone <repository-url>
cd blooquality-remediation
uv sync
```

### Step 2: Create Environment File

```bash
cat > .env << 'EOF'
ETCD_HOST=127.0.0.1
ETCD_PORT=2379
EOF
```

### Step 3: Set Environment Variables and Run

```bash
# Activate virtual environment
source .venv/bin/activate

# Set Java (adjust path to your installation)
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk
export PATH=$JAVA_HOME/bin:$PATH

# Run the application
spark-submit \
  --conf "spark.pyspark.python=$(pwd)/.venv/bin/python" \
  --packages "com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4" \
  main.py \
  --path "rules.json" \
  --tenant "demo"
```

---

## Detailed Setup

### 1. Install Python Dependencies

The project uses `uv` for dependency management:

```powershell
uv sync
```

This creates `.venv` and installs all packages from `pyproject.toml`:

| Package | Purpose |
|---------|---------|
| `pyspark>=4.0.0` | Distributed data processing |
| `etcd3` | Service configuration management |
| `injector` | Dependency injection |
| `loguru` | Structured logging |
| `pydantic-settings` | Configuration validation |
| `google-cloud-storage` | GCS access for cloud deployments |
| `soda-core-spark-df` | Data quality validation |
| `protobuf>=3.19.0,<3.21.0` | Protocol Buffers (pinned for etcd3 compatibility) |

> **Note:** The `protobuf` version is pinned to `<3.21.0` due to compatibility issues with `etcd3`. Using protobuf 4.x will cause a `TypeError: Descriptors cannot be created directly` error.

### 2. Configure Java 17

PySpark 4.x requires Java 17. Download from:
- [Eclipse Temurin](https://adoptium.net/) (Recommended)
- [Oracle JDK 17](https://www.oracle.com/java/technologies/downloads/#java17)

**Windows - Persistent Environment Variables:**

1. Open **System Properties** → **Environment Variables**
2. Add/Edit these variables:

| Variable | Value (example) |
|----------|-----------------|
| `JAVA_HOME` | `C:\Program Files\Java\jdk-17` |
| `HADOOP_HOME` | `C:\Users\YourName\hadoop` |

3. Add `%JAVA_HOME%\bin` to your `PATH`

**Windows - Per-Session (PowerShell):**

```powershell
$env:JAVA_HOME = "C:\Program Files\Java\jdk-17"
$env:PATH = "$env:JAVA_HOME\bin;" + $env:PATH
$env:HADOOP_HOME = "$env:USERPROFILE\hadoop"
```

### 3. Download Hadoop Binaries (Windows Only)

Spark on Windows requires `winutils.exe` for file system operations:

```powershell
$hadoopBin = "$env:USERPROFILE\hadoop\bin"
New-Item -ItemType Directory -Force -Path $hadoopBin

# Download all required files
@("winutils.exe", "hadoop.dll", "hdfs.dll") | ForEach-Object {
    Invoke-WebRequest -Uri "https://raw.githubusercontent.com/kontext-tech/winutils/master/hadoop-3.4.0-win10-x64/bin/$_" -OutFile "$hadoopBin\$_"
}

Write-Host "Hadoop binaries installed to: $hadoopBin"
```

### 4. Configure ETCD Connection

The application uses ETCD to fetch database configuration. Create a `.env` file:

```env
# Required
ETCD_HOST=127.0.0.1
ETCD_PORT=2379

# Optional - Authentication
ETCD_USER=your_username
ETCD_PASS=your_password

# Optional - GCP Cloud SQL IAM
DB_IAM_USER=service-account@project.iam.gserviceaccount.com
```

### 5. Create Rules Configuration

Create a `rules.json` file with your remediation rules. See [Configuration Files](#configuration-files) for the full schema.

---

## Running the Application

### Basic Execution

**Windows (PowerShell):**

```powershell
# Activate environment
.venv\Scripts\activate

# Run with local config
spark-submit `
  --conf "spark.pyspark.python=$PWD\.venv\Scripts\python.exe" `
  --packages "com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4" `
  main.py `
  --path "rules.json" `
  --tenant "demo"
```

**Linux/macOS:**

```bash
source .venv/bin/activate

spark-submit \
  --conf "spark.pyspark.python=$(pwd)/.venv/bin/python" \
  --packages "com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4" \
  main.py \
  --path "rules.json" \
  --tenant "demo"
```

### With All Options

```powershell
spark-submit `
  --conf "spark.pyspark.python=$PWD\.venv\Scripts\python.exe" `
  --packages "com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4" `
  main.py `
  --path "rules.json" `
  --tenant "demo" `
  --source-schema "tenant_data" `
  --target-schema "bq_results" `
  --sample-fraction 0.1
```

### Using GCS Configuration

```powershell
spark-submit `
  --conf "spark.pyspark.python=$PWD\.venv\Scripts\python.exe" `
  --packages "com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4" `
  main.py `
  --path "gs://your-bucket/configs/rules.json" `
  --tenant "production"
```

---

## CLI Arguments

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `--path` | Yes | - | Path to JSON config file (local path or `gs://` URL) |
| `--tenant` | Yes | - | Tenant identifier for the remediation run |
| `--source-schema` | No | `tenant_data` | Source database schema |
| `--target-schema` | No | `bq_results` | Target schema for remediation results |
| `--sample-fraction` | No | `1.0` | Data sampling fraction (0.0-1.0) for testing |

---

## Configuration Files

### rules.json Structure

```json
{
  "rules": [
    {
      "id": 1,
      "expression": "_FIELD_ IS NULL OR TRIM(_FIELD_) = ''",
      "type": "DIAGNOSTIC",
      "applicationType": "FIELD"
    },
    {
      "id": 4,
      "expression": "COALESCE(_FIELD_, 'N/A')",
      "type": "REMEDIATION",
      "applicationType": "FIELD"
    }
  ],
  "imported": [],
  "sources": [
    {
      "id": 1,
      "sourceTable": "your_table_name",
      "fields": [
        {
          "name": "column_name",
          "internalType": "string",
          "rules": [1, 4],
          "importedRules": []
        }
      ],
      "rules": []
    }
  ]
}
```

### Rule Types

| Type | `type` | Purpose |
|------|--------|---------|
| Diagnostic | `DIAGNOSTIC` | Identifies records with quality issues |
| Remediation | `REMEDIATION` | Transforms/fixes identified issues |

### Application Types

| Type | `applicationType` | Description |
|------|-------------------|-------------|
| Field | `FIELD` | SQL expression applied to a field |
| Row | `ROW` | SQL expression applied to entire row |
| Python | `PYTHON_FUN` | Custom Python function |

### Expression Placeholders

| Placeholder | Replaced With |
|-------------|---------------|
| `_FIELD_` | The actual column name at runtime |

### Example Rules

```json
{
  "rules": [
    {
      "id": 200,
      "expression": "_FIELD_ IS NULL OR TRIM(CAST(_FIELD_ AS STRING)) = ''",
      "type": "DIAGNOSTIC",
      "applicationType": "FIELD",
      "description": "Detect NULL or empty values"
    },
    {
      "id": 201,
      "expression": "COUNT(*) OVER (PARTITION BY _FIELD_) > 1",
      "type": "DIAGNOSTIC",
      "applicationType": "FIELD",
      "description": "Detect duplicate values"
    },
    {
      "id": 4,
      "expression": "COALESCE(_FIELD_, 'SIN DATO')",
      "type": "REMEDIATION",
      "applicationType": "FIELD",
      "description": "Replace NULL with default value"
    },
    {
      "id": 12,
      "expression": "UPPER(REGEXP_REPLACE(_FIELD_, '[^A-Za-z0-9 ]', ''))",
      "type": "REMEDIATION",
      "applicationType": "FIELD",
      "description": "Normalize to uppercase alphanumeric"
    }
  ]
}
```

---

## Environment Variables

All variables below are fields on `AppSettings` (`app/config/settings.py`, pydantic-settings)
— nothing in this codebase reads `os.getenv()` directly anymore. Resolution order:
real process environment variable → `.env` file in the project root → the default shown
in the table. Matching is case-insensitive, so `CHECKPOINT_PATH` (env var / `.env`) maps
to the `checkpoint_path` field either way; use whichever casing you prefer.

The GCS path variables also accept a `JOBS_`-prefixed name (e.g. `JOBS_OUTPUT_BUCKET`)
— that's what the deployed k8s Job manifest actually sets. Either form works; the
`JOBS_`-prefixed one wins if both happen to be set. `ENABLE_VERSIONED_FIXED_TABLES` and
the numeric tuning knobs below do **not** have a `JOBS_`-prefixed alias.

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `JAVA_HOME` | Yes | - | Path to JDK 17 installation. Not an `AppSettings` field — used by the JVM launcher before Python even starts, must be a real shell export. |
| `HADOOP_HOME` | Windows | - | Path to hadoop folder with winutils.exe |
| `SPARK_HOME` | Optional | Auto-detected | Path to PySpark installation |
| `ETCD_HOST` | Yes | - | ETCD server hostname |
| `ETCD_PORT` | No | `2379` | ETCD server port |
| `ETCD_USER` | No | - | ETCD username |
| `ETCD_PASS` | No | - | ETCD password |
| `DB_IAM_USER` | No | - | GCP IAM user for Cloud SQL |
| `DIAGNOSIS_FAILED_RECORDS_BUCKET` / `JOBS_DIAGNOSIS_FAILED_RECORDS_BUCKET` | No | `gs://blooprod-infra/quality/diagnosis-failed-records` | Diagnosis findings registry: parquet `{table}/data` + `{table}/_manifest.json` per table. Read to resume/reuse a previous diagnosis (this job's own interrupted run, or an external diagnosis-only pipeline writing to the same bucket) instead of re-scanning the source. Also written by this job: registers a `pending` manifest after a fresh diagnosis, flips it to `remediated` once the run succeeds. |
| `MAX_READ_PARTITIONS` | No | `16` | Cap on JDBC read partitions for `read_table_partitioned`. Each partition is a separate hash-predicate full table scan on the Postgres side, so effective parallelism is bounded by the database, not Spark. |
| `READ_PARTITION_SIZE` | No | `10000` | Target rows per JDBC read partition before hitting the `MAX_READ_PARTITIONS` cap. |
| `WRITE_PARTITIONS` | No | `16` | Default JDBC write parallelism (concurrent connections). Individual call sites (e.g. wide/large writes) can override this with an explicit `num_partitions`. |
| `SHUFFLE_PARTITIONS` | No | `64` | `spark.sql.shuffle.partitions` for the session. |
| `CHECKPOINT_PATH` / `JOBS_CHECKPOINT_PATH` | No | `gs://internal-infrab/quality/checkpoints` | Base GCS path for the per-run Spark checkpoint (namespaced `{tenant}/{run_id}`), used to truncate lineage before releasing the cached diagnosis DataFrame early. Cleaned up automatically at the end of each run. |
| `OUTPUT_BUCKET` / `JOBS_OUTPUT_BUCKET` | No | - (unset = skip) | GCS path to upload `output.json` (the execution summary) after each run. Unset skips the upload — the local file is still written. |
| `ENABLE_VERSIONED_FIXED_TABLES` | No | `false` | When `true`, also creates an incremental snapshot (`{table}_fixed_v1`, `_v2`, ...) of the *entire* corrected source table on every run, in addition to the canonical `{table}_fixed` upsert. This is an O(N) full-table copy (re-reads the whole source), not O(f) — expensive, off by default. |
| `CONFIG_SOURCE` | No | Auto-detected from `--path` | Force `gcs` or `local` config loading instead of inferring it from whether `--path` starts with `gs://`. |

---

## Common Errors

| Error | Cause | Solution |
|-------|-------|----------|
| `spark-submit: command not found` | Virtual environment not activated | Run `.venv\Scripts\activate` |
| `UnsupportedClassVersionError: class file version 61.0` | Wrong Java version (need Java 17) | Set `JAVA_HOME` to JDK 17 |
| `Failed to find Spark jars directory` | `SPARK_HOME` not set | Set `SPARK_HOME=.\.venv\Lib\site-packages\pyspark` |
| `The system cannot find the path specified` | `JAVA_HOME` points to non-existent path | Verify Java path with `where java` and update `JAVA_HOME` |
| `HADOOP_HOME and hadoop.home.dir are unset` | Missing winutils.exe | Download hadoop binaries (see Setup) |
| `Python was not found` | Windows Python alias or wrong path | Use absolute path to `.venv\Scripts\python.exe` and set `SPARK_HOME` |
| `ValidationError: etcd_host Field required` | `.env` file empty or missing | Create `.env` with `ETCD_HOST=127.0.0.1` |
| `TypeError: Descriptors cannot be created directly` | protobuf version too new for etcd3 | Pin `protobuf>=3.19.0,<3.21.0` in pyproject.toml and run `uv sync` |
| `--path` file not found | JSON file doesn't exist | Create `rules.json` or provide valid path |
| `JDBC connection failed` | ETCD not configured or database unreachable | Check ETCD is running and database connectivity |
| `ModuleNotFoundError: distutils` | Python 3.12+ incompatibility | Use Python 3.9-3.11 |

---

## Docker Deployment

### Build Image

```bash
docker build -t blooquality-remediation:latest .
```

### Run Container

```bash
docker run --rm \
  -e ETCD_HOST=your-etcd-host \
  -e ETCD_PORT=2379 \
  -v /path/to/rules.json:/app/rules.json \
  blooquality-remediation:latest \
  --path /app/rules.json \
  --tenant production
```

---

## Output

After execution, the application generates:

| Output | Location | Description |
|--------|----------|-------------|
| `output.json` | Project root | Execution summary with metrics |
| `r_control` table | Target schema | Remediation run control records |
| `r_metrics_detail` table | Target schema | Detailed quality metrics |
| Versioned tables | Target schema | Remediated data (e.g., `table_fixed_v1`) |

### Example output.json

```json
{
  "run_id": "abc123-uuid",
  "tenant": "demo",
  "start_time": "2024-01-15T10:30:00",
  "end_time": "2024-01-15T10:35:00",
  "sources_processed": 1,
  "sources_succeeded": 1,
  "sources_failed": 0,
  "total_records_processed": 10000,
  "total_records_remediated": 150
}
```

---

## Files Not in Repository

These files are gitignored and must be created locally:

| File | Purpose | Action Required |
|------|---------|-----------------|
| `.env` | Environment configuration | Create with ETCD settings |
| `*.json` | Rules configuration | Create rules.json |
| `.venv/` | Virtual environment | Run `uv sync` |
| `output.json` | Execution output | Generated at runtime |

---

## Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   rules.json    │────▶│    main.py       │────▶│  PostgreSQL     │
│   (Config)      │     │  (Orchestrator)  │     │  (Source DB)    │
└─────────────────┘     └────────┬─────────┘     └─────────────────┘
                                 │
                    ┌────────────┼────────────┐
                    ▼            ▼            ▼
            ┌───────────┐ ┌───────────┐ ┌───────────┐
            │ Diagnostic│ │Remediation│ │  Metrics  │
            │   Rules   │ │   Rules   │ │ Calculator│
            └───────────┘ └───────────┘ └───────────┘
                    │            │            │
                    └────────────┼────────────┘
                                 ▼
                    ┌─────────────────────────┐
                    │   PostgreSQL (Target)   │
                    │  - r_control            │
                    │  - r_metrics_detail     │
                    │  - table_fixed_v1       │
                    └─────────────────────────┘
```

---

## Tested Configuration

This application has been tested with the following configuration:

| Component | Version | Notes |
|-----------|---------|-------|
| **OS** | Windows 10/11 | Also works on Linux/macOS |
| **Python** | 3.11.x | Python 3.12+ not supported |
| **Java** | Eclipse Temurin 17.0.17+10 | OpenJDK 17 also works |
| **PySpark** | 4.0.0+ | Requires Java 17 |
| **protobuf** | 3.20.3 | Must be <3.21.0 for etcd3 compatibility |
| **ETCD** | 3.x | Required for database configuration |

### Working Environment Variables (Windows)

```powershell
$env:JAVA_HOME = "C:\Java\jdk-17.0.17+10"
$env:PATH = "$env:JAVA_HOME\bin;" + $env:PATH
$env:HADOOP_HOME = "$env:USERPROFILE\hadoop"
$env:SPARK_HOME = ".\.venv\Lib\site-packages\pyspark"
```

### Working spark-submit Command

```powershell
spark-submit `
  --conf "spark.pyspark.python=C:\Users\YourName\path\to\project\.venv\Scripts\python.exe" `
  --packages "com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4" `
  main.py `
  --path "rules.json" `
  --tenant "demo"
```

---

## License

Proprietary - Procibernetica
