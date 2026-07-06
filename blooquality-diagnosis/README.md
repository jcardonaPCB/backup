# blooquality-diagnosis

Data quality diagnosis tool using PySpark and Soda.

---

## Prerequisites

| Tool | Required Version | Notes |
|---|---|---|
| Python | 3.11 (< 3.12) | 3.12+ breaks `soda-core` (distutils dependency) |
| Java | 17 | PySpark 4.x requires Java 17. Java 8 will fail with `UnsupportedClassVersionError` |
| uv | latest | Used to manage the virtual environment and dependencies |

---

## Setup

### 1. Install dependencies

```powershell
uv sync
```

This creates `.venv` and installs all packages defined in `pyproject.toml`.

### 2. Create the `.env` file

The `.env` file is gitignored and will not exist after cloning. The app reads it on startup via `pydantic-settings` ([app/config/settings.py](app/config/settings.py)). Create `.env` in the project root with at least the required variable:

```env
# Required
ETCD_HOST=127.0.0.1

# Optional — override defaults only if needed
# ETCD_PORT=2379
# ETCD_USER=
# ETCD_PASS=
# SERVICE_ACCOUNT=bloospark@blooprod.iam
```

### 3. Create a params JSON file

All `*.json` files are gitignored. The `--path` argument passed to `spark-submit` must point to a params file that you create locally (or store in GCS). The file defines the diagnosis rules and the source tables to check. Minimal structure:

```json
{
  "rules": [
    {
      "id": 1,
      "expression": "<SQL expression using _FIELD_ as placeholder>",
      "type": "DIAGNOSIS",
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
          "rules": [1],
          "importedRules": []
        }
      ],
      "rules": []
    }
  ]
}
```

| Key | Description |
|---|---|
| `rules` | List of reusable diagnosis rules. `_FIELD_` is replaced at runtime with the actual column name |
| `rules[].applicationType` | `FIELD` for SQL expressions, `PYTHON_FUN` for Python functions |
| `imported` | Rules imported from an external source (can be empty) |
| `sources` | Tables to diagnose. Each source lists which fields to check and which rule IDs apply |
| `sources[].fields[].rules` | Array of rule IDs (from the top-level `rules` list) to run against that field |

### 4. Set Java 17

Spark requires Java 17. If you have multiple Java versions installed, point `JAVA_HOME` to the JDK 17 path before running anything:

```powershell
$env:JAVA_HOME = "C:\Java\jdk-17.0.17+10"       # adjust path to your JDK 17 install
$env:PATH = "$env:JAVA_HOME\bin;" + $env:PATH
```

### 5. Download Hadoop winutils (Windows only)

Spark on Windows requires `winutils.exe`, `hadoop.dll`, and `hdfs.dll` to handle file permissions. These are **not** included with PySpark when installed via pip.

Create a folder (e.g. `C:\Users\<you>\hadoop\bin`) and download the three binaries from the [kontext-tech/winutils](https://github.com/kontext-tech/winutils) GitHub repo, under `hadoop-3.4.0-win10-x64/bin/`:

- `winutils.exe`
- `hadoop.dll`
- `hdfs.dll`

Or download them in one shot from PowerShell (adjust the target path as needed):

```powershell
$hadoopBin = "C:\Users\<you>\hadoop\bin"
mkdir -p $hadoopBin
curl -sL -o "$hadoopBin\winutils.exe" "https://raw.githubusercontent.com/kontext-tech/winutils/master/hadoop-3.4.0-win10-x64/bin/winutils.exe"
curl -sL -o "$hadoopBin\hadoop.dll"   "https://raw.githubusercontent.com/kontext-tech/winutils/master/hadoop-3.4.0-win10-x64/bin/hadoop.dll"
curl -sL -o "$hadoopBin\hdfs.dll"     "https://raw.githubusercontent.com/kontext-tech/winutils/master/hadoop-3.4.0-win10-x64/bin/hdfs.dll"
```

> These binaries are for development and testing only. Do not use in production.

---

## Running the app

### Activate the virtual environment

```powershell
.venv\Scripts\activate
```

`spark-submit` lives inside `.venv\Scripts`. The venv must be active (or you must call `.venv\Scripts\spark-submit` directly).

### Set environment variables

All four of these must be set in the same PowerShell session before `spark-submit`:

```powershell
$env:JAVA_HOME   = "C:\Java\jdk-17.0.17+10"                  # path to JDK 17
$env:PATH        = "$env:JAVA_HOME\bin;" + $env:PATH
$env:SPARK_HOME  = ".\.venv\Lib\site-packages\pyspark"        # set automatically if venv is activated, but set explicitly if unsure
$env:HADOOP_HOME = "C:\Users\<you>\hadoop"                    # parent of the bin\ folder containing winutils.exe
```

> These are **session-scoped**. They reset when the PowerShell window closes. To persist them across sessions, set them via `System Properties > Environment Variables` in Windows Settings, or add them to your PowerShell profile (`$PROFILE`).

### Run spark-submit

```powershell
spark-submit `
  --conf "spark.pyspark.python=<absolute-path-to-project>\.venv\Scripts\python.exe" `
  --packages "com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4" `
  .\main.py `
  --path "params_test_sanford_clientes.json" `
  --tenant "demo"
```

Replace `<absolute-path-to-project>` with the full path to this repo. The `--conf spark.pyspark.python` value **must** be an absolute path — relative paths are not resolved correctly by Spark on Windows.

#### Arguments

| Argument | Description |
|---|---|
| `--path` | Path to the JSON params file (local path or a `gs://` GCS path) |
| `--tenant` | Tenant identifier for the diagnosis run |

---

## Common errors on Windows

| Error | Cause | Fix |
|---|---|---|
| `spark-submit: command not found` | Virtual environment not activated | Run `.venv\Scripts\activate` first |
| `UnsupportedClassVersionError: class file version 61.0 ... only recognizes up to 52.0` | Running on Java 8 instead of Java 17 | Set `JAVA_HOME` to JDK 17 and prepend its `bin` to `PATH` |
| `Failed to find Spark jars directory` | `SPARK_HOME` not set | Set `SPARK_HOME` to `.venv\Lib\site-packages\pyspark` |
| `HADOOP_HOME and hadoop.home.dir are unset` | `winutils.exe` not downloaded or `HADOOP_HOME` not set | Download winutils (see Setup step 5) and set `HADOOP_HOME` |
| `Python was not found` | `spark.pyspark.python` points to a wrong path | Use the absolute path to `python.exe` inside your `.venv\Scripts` |
| App starts but `.env` variables are missing | `.env` file does not exist | Create `.env` in the project root (see Setup step 2) |
| `--path` file not found | Params JSON files are gitignored | Create your params JSON locally (see Setup step 3) |

---

## Files not in the repository

These files are listed in `.gitignore` and will **not** be present after cloning. They must be created or obtained manually before the app can run:

| File / Pattern | Why it's ignored | What to do |
|---|---|---|
| `.env` | Contains credentials and host config | Create it — see Setup step 2 |
| `*.json` | Params files are environment-specific | Create at least one — see Setup step 3 |
| `.venv` / `venv/` | Virtual environment | Recreated automatically by `uv sync` |
| `*.jar` | Java dependencies | Downloaded automatically by Spark at runtime |
| `artifacts/` | Generated output | Created at runtime |
| `etcd/` | etcd data directory | Created at runtime if etcd runs locally |
