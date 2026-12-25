# Production runner for the FastAPI backend behind IIS Reverse Proxy
param(
    [int]$Port = 8000,
    [string]$BindHost = "127.0.0.1"
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment not found at $PythonExe. Run .\setup.ps1 first."
    exit 1
}

$LogsDir = Join-Path $RepoRoot "logs"
if (-not (Test-Path $LogsDir)) {
    New-Item -ItemType Directory -Path $LogsDir -Force | Out-Null
}

$LogFile = Join-Path $LogsDir "iis_backend.log"
$ErrLogFile = Join-Path $LogsDir "iis_backend_err.log"

$env:PYTHONUNBUFFERED = "1"
$env:PYTHONIOENCODING = "utf-8"

Write-Output "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] Starting AI Video Creator backend on http://${BindHost}:${Port}"

& $PythonExe -m uvicorn api_server:app `
    --host $BindHost `
    --port $Port `
    --proxy-headers `
    --forwarded-allow-ips "127.0.0.1" `
    --log-level info 1>> $LogFile 2>> $ErrLogFile
