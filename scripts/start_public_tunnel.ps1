<#
.SYNOPSIS
    Exposes the local IIS website (http://localhost:80) over a public HTTPS URL
    using Cloudflare Quick Tunnel (cloudflared) — works through CGNAT and Double NAT.
#>
param(
    [string]$LocalUrl = "http://localhost:80"
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$CfExe = Join-Path $RepoRoot "tools\cloudflared.exe"
$LogsDir = Join-Path $RepoRoot "logs"

if (-not (Test-Path $LogsDir)) {
    New-Item -ItemType Directory -Path $LogsDir -Force | Out-Null
}

if (-not (Test-Path $CfExe)) {
    Write-Host "Downloading official cloudflared binary..." -ForegroundColor Cyan
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest `
        -Uri "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" `
        -OutFile $CfExe `
        -UseBasicParsing
}

Write-Host "Starting Cloudflare Tunnel -> $LocalUrl" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop the public tunnel." -ForegroundColor Yellow
& $CfExe tunnel --url $LocalUrl --no-autoupdate
