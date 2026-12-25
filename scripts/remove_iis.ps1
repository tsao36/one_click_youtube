<#
.SYNOPSIS
    Removes the AI Video Creator IIS website, AppPool, and backend Scheduled Task.
#>
param(
    [string]$SiteName = "AIVideoCreator",
    [string]$TaskName = "AIVideoCreator-Backend"
)

$ErrorActionPreference = "Stop"

$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
if (-not $isAdmin) {
    Write-Host "[ERROR] This script must be run as Administrator." -ForegroundColor Red
    exit 1
}

if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "[OK] Removed Scheduled Task '$TaskName'." -ForegroundColor Green
}

if (Get-Module -ListAvailable -Name WebAdministration) {
    Import-Module WebAdministration
    if (Test-Path "IIS:\Sites\$SiteName") {
        Remove-Website -Name $SiteName
        Write-Host "[OK] Removed IIS Website '$SiteName'." -ForegroundColor Green
    }
    if (Test-Path "IIS:\AppPools\$SiteName") {
        Remove-WebAppPool -Name $SiteName
        Write-Host "[OK] Removed IIS AppPool '$SiteName'." -ForegroundColor Green
    }
}
