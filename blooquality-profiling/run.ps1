<#
.SYNOPSIS
    Ejecuta el perfilado DAMA de una tabla PostgreSQL de forma interactiva.

.DESCRIPTION
    Flujo:
      1. Mata procesos Java/Spark colgados de ejecuciones anteriores
      2. Pre-chequea la conexion a la BD via pg8000 (sin Spark, < 5 s)
      3. Lanza main.py y muestra logs en tiempo real
      4. Resalta errores de conexion con mensajes accionables

.EXAMPLE
    .\run.ps1 -SourceTable tenant_data.clientes_cuentas -Tenant bloodev-proci
    .\run.ps1 -SourceTable tenant_data.clientes_cuentas -Tenant bloodev-proci -SampleFraction 0.1
    .\run.ps1 -SourceTable tenant_data.clientes_cuentas -Tenant bloodev-proci -SkipDbCheck
    .\run.ps1 -SourceTable tenant_data.clientes_cuentas -Tenant bloodev-proci -SourceId 42
    .\run.ps1 -SourceTable tenant_data.clientes_cuentas -Tenant bloodev-proci -SourceId 42 -SkipDbCheck
#>

param(
    [Parameter(Mandatory = $true)]
    [string] $SourceTable,

    [Parameter(Mandatory = $true)]
    [string] $Tenant,

    [float]  $SampleFraction = 1.0,
    [int]    $SourceId       = 0,      # ID bq_internal.source — activa autodiagnosis LLM si > 0
    [switch] $SkipDbCheck
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Python  = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$MainPy  = Join-Path $PSScriptRoot "main.py"
$CheckPy = Join-Path $PSScriptRoot "scripts\check_db.py"


# ─── helpers de color ────────────────────────────────────────────────────────

function Write-Ok    { param([string]$msg) Write-Host "  $msg" -ForegroundColor Green  }
function Write-Warn  { param([string]$msg) Write-Host "  $msg" -ForegroundColor Yellow }
function Write-Fail  { param([string]$msg) Write-Host "  $msg" -ForegroundColor Red    }
function Write-Step  { param([string]$msg) Write-Host "`n$msg" -ForegroundColor Cyan   }

# ─── mapeo de errores conocidos ──────────────────────────────────────────────

function Resolve-DbError {
    param([string]$line)
    if ($line -match "pg_hba.conf rejects|no encryption") {
        Write-Fail "BD rechaza conexion sin SSL."
        Write-Fail "  -> sslmode=require ya esta aplicado en profiling.py."
        Write-Fail "  -> Verifica que el servidor PostgreSQL permite SSL en puerto 5432."
    } elseif ($line -match "password authentication failed") {
        Write-Fail "Credenciales incorrectas."
        Write-Fail "  -> Actualiza user/pass en etcd con etcd_put.py."
    } elseif ($line -match "Connection refused|could not connect") {
        Write-Fail "No se puede alcanzar el servidor."
        Write-Fail "  -> Revisa host/puerto en etcd y allowlist de IP en el firewall."
    } elseif ($line -match "SSL|certificate") {
        Write-Fail "Error SSL/TLS."
        Write-Fail "  -> Verifica que el servidor tiene certificado valido."
    } elseif ($line -match "etcd|ConnectionFailed") {
        Write-Fail "No se pudo leer config desde etcd."
        Write-Fail "  -> Verifica ETCD_HOST y ETCD_PORT en .env y que etcd este corriendo."
    }
}

# ─── 1. Matar Java colgado ────────────────────────────────────────────────────

Write-Step "[1/3] Limpiando procesos Java previos..."
$javaProcs = Get-Process -Name java -ErrorAction SilentlyContinue
if ($javaProcs) {
    $javaProcs | Stop-Process -Force
    Write-Warn "$($javaProcs.Count) proceso(s) java.exe terminado(s)."
} else {
    Write-Ok "Sin procesos Java previos."
}

# ─── 2. Pre-chequeo BD ────────────────────────────────────────────────────────

if (-not $SkipDbCheck) {
    Write-Step "[2/3] Pre-chequeando conexion a BD (sin Spark)..."
    Write-Host "  Tenant : $Tenant"

    $checkOutput = & $Python $CheckPy --tenant $Tenant 2>&1
    $checkExit   = $LASTEXITCODE

    foreach ($line in $checkOutput) {
        if ($line -match "OK ") {
            Write-Ok $line
        } else {
            Write-Fail $line
            Resolve-DbError $line
        }
    }

    if ($checkExit -ne 0) {
        Write-Host ""
        Write-Fail "Pre-chequeo fallido. Spark no se iniciara."
        Write-Warn "Tip: usa -SkipDbCheck si quieres saltar este paso."
        exit 1
    }
} else {
    Write-Step "[2/3] Pre-chequeo omitido (-SkipDbCheck)."
}

# ─── 3. Ejecutar perfilado ────────────────────────────────────────────────────

Write-Step "[3/3] Iniciando perfilado..."
Write-Host "  Tabla          : $SourceTable"
Write-Host "  Tenant         : $Tenant"
Write-Host "  Muestra        : $($SampleFraction * 100)%"
if ($SourceId -gt 0) {
    Write-Host "  Source ID      : $SourceId  (autodiagnosis LLM activado)"
} else {
    Write-Warn "  Source ID      : no especificado -- autodiagnosis LLM omitido (usa -SourceId (id))"
}
Write-Host ""

# Patrones que activan resaltado rojo en la salida de main.py
$errorPatterns = @(
    "ERROR", "Exception", "CRITICAL", "PSQLException",
    "pg_hba", "authentication failed", "Connection refused",
    "Traceback", "raise ", "FAIL"
)

# Lanzar main.py y procesar cada linea al vuelo
# loguru escribe a stderr — bajar a Continue para que 2>&1 no dispare NativeCommandError
$ErrorActionPreference = "Continue"

$mainArgs = @(
    "--source_table",    $SourceTable,
    "--tenant",          $Tenant,
    "--sample_fraction", $SampleFraction
)
if ($SourceId -gt 0) { $mainArgs += @("--source_id", $SourceId) }

& $Python $MainPy @mainArgs 2>&1 | ForEach-Object {
        $line = $_
        $isError = $errorPatterns | Where-Object { $line -match $_ }
        if ($isError) {
            Write-Host $line -ForegroundColor Red
            Resolve-DbError $line
        } else {
            Write-Host $line
        }
    }

$profilingExit = $LASTEXITCODE
$ErrorActionPreference = "Stop"

Write-Host ""
if ($profilingExit -eq 0) {
    Write-Ok "Perfilado completado exitosamente."
} else {
    Write-Fail "Perfilado termino con errores (exit $profilingExit)."
}

exit $profilingExit
