# Install a Windows Task Scheduler job for the MIP daily refresh.
# Run from an elevated PowerShell if your policy requires it:
#   powershell -ExecutionPolicy Bypass -File scripts\install_scheduled_task.ps1
#
# Default: every day at 22:30 local time (approx. after US energy settlement for Iran/UTC+3:30).

param(
    [string]$TaskName = "MIP-DailyRefresh",
    [string]$Time = "22:30"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Script = Join-Path $Root "scripts\daily_refresh.ps1"

if (-not (Test-Path $Script)) {
    throw "daily_refresh.ps1 not found at $Script"
}

# Prefer Register-ScheduledTask so paths with spaces (e.g. "Market Intelligence") work.
$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$Script`""
$trigger = New-ScheduledTaskTrigger -Daily -At $Time
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "Market Intelligence Platform: daily ingest, narrative snapshot, dashboard" `
    -Force | Out-Null

Write-Host "Installed scheduled task '$TaskName' daily at $Time"
Write-Host "  Script: $Script"
Write-Host "  Logs:   $(Join-Path $Root 'logs')"
Write-Host "Run once now:  schtasks /Run /TN $TaskName"
Write-Host "Uninstall:     powershell -File scripts\uninstall_scheduled_task.ps1"
