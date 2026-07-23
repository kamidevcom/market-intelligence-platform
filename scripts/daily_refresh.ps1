# Daily MIP refresh: ingest -> narrative snapshot -> dashboard (no browser).
# Designed for Windows Task Scheduler. Idempotent; safe to re-run.

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$LogDir = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$Stamp = Get-Date -Format "yyyy-MM-dd_HHmmss"
$LogFile = Join-Path $LogDir "refresh-$Stamp.log"

function Write-Log([string]$Message) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
    Write-Host $line
}

$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    Write-Log "ERROR: venv python not found at $Python"
    exit 1
}

Write-Log "Starting daily refresh in $Root"
$exit = 0

Write-Log ">>> mip ingest"
& $Python -m mip.cli ingest 2>&1 | ForEach-Object { Write-Log "$_" }
if ($LASTEXITCODE -ne 0) {
    Write-Log "WARN: ingest exited with code $LASTEXITCODE"
    $exit = $LASTEXITCODE
}

Write-Log ">>> mip narrative (persists snapshot + assessment)"
$env:PYTHONIOENCODING = "utf-8"
& $Python -m mip.cli narrative 2>&1 | ForEach-Object { Write-Log "$_" }
if ($LASTEXITCODE -ne 0) {
    Write-Log "ERROR: narrative exited with code $LASTEXITCODE"
    exit $LASTEXITCODE
}

Write-Log ">>> mip dashboard --no-open --lang both"
& $Python -m mip.cli dashboard --no-open --lang both 2>&1 | ForEach-Object { Write-Log "$_" }
if ($LASTEXITCODE -ne 0) {
    Write-Log "ERROR: dashboard exited with code $LASTEXITCODE"
    exit $LASTEXITCODE
}

Write-Log "Daily refresh finished (ingest_exit=$exit)"
exit $exit
