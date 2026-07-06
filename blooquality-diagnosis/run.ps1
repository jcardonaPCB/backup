$ScriptDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPython  = "$ScriptDir\.venv\Scripts\python.exe"
$SparkSubmit = "$ScriptDir\.venv\Scripts\spark-submit.cmd"
$Tenant      = "sandford"
$Packages    = "com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4"

# ── Validate environment ────────────────────────────────────────────────────
if (-not (Test-Path $VenvPython)) {
    Write-Host "ERROR: venv python not found at $VenvPython" -ForegroundColor Red
    Write-Host "Run: uv sync" -ForegroundColor Yellow
    exit 1
}
if (-not (Test-Path $SparkSubmit)) {
    Write-Host "ERROR: spark-submit not found at $SparkSubmit" -ForegroundColor Red
    Write-Host "Run: uv sync" -ForegroundColor Yellow
    exit 1
}

# ── Pick params file ────────────────────────────────────────────────────────
$ParamsFiles = Get-ChildItem -Path "$ScriptDir\params" -Filter "params_test_*.json" -ErrorAction SilentlyContinue | Sort-Object Name
if ($ParamsFiles.Count -eq 0) {
    $ParamsFiles = Get-ChildItem -Path $ScriptDir -Filter "params_test_*.json" | Sort-Object Name
}

if ($ParamsFiles.Count -eq 0) {
    Write-Host "ERROR: No params_test_*.json files found in $ScriptDir" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "  BlooQuality Diagnosis Runner" -ForegroundColor Cyan
Write-Host "  ============================`n"
Write-Host "  Select params file:`n"
for ($i = 0; $i -lt $ParamsFiles.Count; $i++) {
    Write-Host "    [$($i + 1)] $($ParamsFiles[$i].Name)"
}
Write-Host ""

$Raw = Read-Host "  Enter number (1-$($ParamsFiles.Count))"
if ($Raw -notmatch '^\d+$' -or [int]$Raw -lt 1 -or [int]$Raw -gt $ParamsFiles.Count) {
    Write-Host "ERROR: Invalid selection." -ForegroundColor Red
    exit 1
}

$ParamsPath = $ParamsFiles[[int]$Raw - 1].FullName
Write-Host "`n  -> $($ParamsFiles[[int]$Raw - 1].Name)" -ForegroundColor Green
Write-Host ""

# ── Resolve SPARK_HOME directly (bypasses find-spark-home.cmd which breaks on
#    paths with spaces like "Juan Esteban") ────────────────────────────────────
$SparkHome = & $VenvPython -c "import pyspark, os; print(os.path.dirname(pyspark.__file__))"
if (-not $SparkHome) {
    Write-Host "ERROR: Could not resolve SPARK_HOME from pyspark package." -ForegroundColor Red
    exit 1
}

$env:SPARK_HOME             = $SparkHome
$env:PYSPARK_PYTHON         = $VenvPython
$env:PYSPARK_DRIVER_PYTHON  = $VenvPython

# ── Run ─────────────────────────────────────────────────────────────────────
& $SparkSubmit `
    --packages $Packages `
"$ScriptDir\main.py" `
    --path $ParamsPath `
    --tenant $Tenant
