<#
.SYNOPSIS
    Enables Windows IIS, installs URL Rewrite 2.1 + ARR 3.0, configures the
    AI Video Creator website on IIS, and registers the FastAPI backend to start
    automatically at logon.

.DESCRIPTION
    Must be run from an elevated (Administrator) PowerShell prompt.
    Examples:
        .\scripts\setup_iis.ps1
        .\scripts\setup_iis.ps1 -Port 8080
        .\scripts\setup_iis.ps1 -HostName "aivideo.local" -Port 80
#>
param(
    [string]$SiteName = "AIVideoCreator",
    [string]$HostName = "",
    [int]$Port = 80,
    [int]$BackendPort = 8000,
    [string]$TaskName = "AIVideoCreator-Backend"
)

$ErrorActionPreference = "Stop"

# 1. Require Administrator privileges
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
if (-not $isAdmin) {
    Write-Host "[ERROR] This script must be run as Administrator." -ForegroundColor Red
    Write-Host "Right-click PowerShell -> 'Run as administrator', then run:" -ForegroundColor Yellow
    Write-Host "  Set-ExecutionPolicy -Scope Process Bypass -Force; & '$PSCommandPath'" -ForegroundColor Cyan
    exit 1
}

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$IisSitePath = Join-Path $RepoRoot "iis"
$WebConfigPath = Join-Path $IisSitePath "web.config"
$StartScriptPath = Join-Path $RepoRoot "scripts\start_backend_prod.ps1"
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment not found at $PythonExe. Run .\setup.ps1 first."
    exit 1
}
if (-not (Test-Path $WebConfigPath)) {
    Write-Error "Missing IIS web.config at $WebConfigPath."
    exit 1
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  AI Video Creator - Windows IIS Setup" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# 2. Enable IIS Windows Optional Features
Write-Host "`n[1/7] Enabling Windows IIS features..." -ForegroundColor Green
$iisFeatures = @(
    "IIS-WebServerRole",
    "IIS-WebServer",
    "IIS-CommonHttpFeatures",
    "IIS-HttpErrors",
    "IIS-HttpRedirect",
    "IIS-ApplicationDevelopment",
    "IIS-WebSockets",
    "IIS-HealthAndDiagnostics",
    "IIS-HttpLogging",
    "IIS-Security",
    "IIS-RequestFiltering",
    "IIS-Performance",
    "IIS-HttpCompressionStatic",
    "IIS-WebServerManagementTools",
    "IIS-ManagementConsole"
)

$restartNeeded = $false
foreach ($feature in $iisFeatures) {
    $state = (Get-WindowsOptionalFeature -Online -FeatureName $feature -ErrorAction SilentlyContinue).State
    if ($state -ne "Enabled") {
        Write-Host "  Enabling $feature..."
        $res = Enable-WindowsOptionalFeature -Online -FeatureName $feature -All -NoRestart
        if ($res.RestartNeeded) { $restartNeeded = $true }
    }
}

$AppCmd = "$env:SystemRoot\System32\inetsrv\appcmd.exe"
if (-not (Test-Path $AppCmd)) {
    Write-Host "`n============================================================" -ForegroundColor Yellow
    Write-Host "  IIS features have been staged and require a Windows reboot." -ForegroundColor Yellow
    Write-Host "  Please restart your computer, then re-run this script as" -ForegroundColor Yellow
    Write-Host "  Administrator to complete steps 2-7:" -ForegroundColor Yellow
    Write-Host "    .\scripts\setup_iis.ps1" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Yellow
    exit 0
}

# 3. Install URL Rewrite 2.1 and ARR 3.0 if not already installed
Write-Host "`n[2/7] Checking IIS URL Rewrite 2.1 and ARR 3.0..." -ForegroundColor Green
$TempMsiDir = Join-Path $env:TEMP "iis_modules_aivideo"
New-Item -ItemType Directory -Path $TempMsiDir -Force | Out-Null

function Install-MsiIfMissing {
    param(
        [string]$DisplayName,
        [string]$CheckPath,
        [string]$DownloadUrl,
        [string]$FileName
    )
    if (Test-Path $CheckPath) {
        Write-Host "  [OK] $DisplayName is already installed."
        return
    }
    $msiPath = Join-Path $TempMsiDir $FileName
    Write-Host "  Downloading $DisplayName..."
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $DownloadUrl -OutFile $msiPath -UseBasicParsing
    Write-Host "  Installing $DisplayName silently..."
    $proc = Start-Process -FilePath "msiexec.exe" -ArgumentList "/i `"$msiPath`" /qn /norestart" -Wait -PassThru
    if ($proc.ExitCode -ne 0 -and $proc.ExitCode -ne 3010) {
        throw "Failed to install $DisplayName (msiexec exit code: $($proc.ExitCode))."
    }
    Write-Host "  [OK] Installed $DisplayName."
}

Install-MsiIfMissing `
    -DisplayName "IIS URL Rewrite Module 2.1" `
    -CheckPath "$env:SystemRoot\System32\inetsrv\rewrite.dll" `
    -DownloadUrl "https://download.microsoft.com/download/1/2/8/128E2E22-C1B9-44A4-BE2A-5859ED1D4592/rewrite_amd64_en-US.msi" `
    -FileName "rewrite_amd64_en-US.msi"

Install-MsiIfMissing `
    -DisplayName "IIS Application Request Routing (ARR) 3.0" `
    -CheckPath "$env:ProgramFiles\IIS\Application Request Routing\requestRouter.dll" `
    -DownloadUrl "https://download.microsoft.com/download/E/9/8/E9849D6A-020E-47E4-9FD0-A023E99B54EB/requestRouter_amd64.msi" `
    -FileName "requestRouter_amd64.msi"

# 4. Enable ARR Reverse Proxy & allow forwarded server variables
Write-Host "`n[3/7] Configuring ARR reverse proxy settings..." -ForegroundColor Green
& $AppCmd set config -section:system.webServer/proxy /enabled:"True" /preserveHostHeader:"True" /timeout:"00:30:00" /commit:apphost | Out-Null

foreach ($varName in @("HTTP_X_FORWARDED_PROTO", "HTTP_X_ORIGINAL_HOST")) {
    $existingVars = & $AppCmd list config -section:system.webServer/rewrite/allowedServerVariables
    if ($existingVars -notmatch [regex]::Escape($varName)) {
        & $AppCmd set config -section:system.webServer/rewrite/allowedServerVariables /+"[name='$varName']" /commit:apphost | Out-Null
    }
}

# Update web.config backend port if custom BackendPort was passed
if ($BackendPort -ne 8000) {
    $cfg = Get-Content -Raw $WebConfigPath
    $cfg = $cfg -replace 'http://127\.0\.0\.1:\d+/\{R:1\}', "http://127.0.0.1:${BackendPort}/{R:1}"
    Set-Content -Path $WebConfigPath -Value $cfg -Encoding UTF8
}

# 5. Grant IIS_IUSRS read permission to the iis/ folder
Write-Host "`n[4/7] Setting folder permissions on $IisSitePath..." -ForegroundColor Green
& icacls.exe $IisSitePath /grant "IIS_IUSRS:(OI)(CI)RX" /T /Q | Out-Null

# 6. Create or update the IIS Application Pool & Website
Write-Host "`n[5/7] Configuring IIS Website '$SiteName'..." -ForegroundColor Green
Import-Module WebAdministration

if (-not (Test-Path "IIS:\AppPools\$SiteName")) {
    New-WebAppPool -Name $SiteName | Out-Null
}
# No managed .NET runtime needed for reverse proxy
Set-ItemProperty "IIS:\AppPools\$SiteName" -Name managedRuntimeVersion -Value ""

# If binding port 80 with no HostName, stop Default Web Site to avoid port conflict
if ($Port -eq 80 -and [string]::IsNullOrWhiteSpace($HostName)) {
    if (Test-Path "IIS:\Sites\Default Web Site") {
        $defState = (Get-Website -Name "Default Web Site").State
        if ($defState -eq "Started") {
            Write-Host "  Stopping 'Default Web Site' to free port 80..."
            Stop-Website -Name "Default Web Site"
        }
    }
}

if (Test-Path "IIS:\Sites\$SiteName") {
    Remove-Website -Name $SiteName
}

$siteParams = @{
    Name            = $SiteName
    PhysicalPath    = $IisSitePath
    ApplicationPool = $SiteName
    Port            = $Port
    IPAddress       = "*"
}
if (-not [string]::IsNullOrWhiteSpace($HostName)) {
    $siteParams["HostHeader"] = $HostName
}

New-Website @siteParams | Out-Null
Start-Website -Name $SiteName

# Optional: Add custom HostName to Windows hosts file
if (-not [string]::IsNullOrWhiteSpace($HostName)) {
    $hostsFile = "$env:SystemRoot\System32\drivers\etc\hosts"
    $hostsContent = Get-Content $hostsFile -Raw
    if ($hostsContent -notmatch "(?m)^\s*127\.0\.0\.1\s+$([regex]::Escape($HostName))\b") {
        Write-Host "  Adding '127.0.0.1 $HostName' to Windows hosts file..."
        Add-Content -Path $hostsFile -Value "`r`n127.0.0.1`t$HostName"
    }
}

# Restart W3SVC so newly installed modules and proxy settings are active
Restart-Service W3SVC -Force

# 7. Register and start the FastAPI backend as a Scheduled Task at logon
Write-Host "`n[6/7] Registering auto-start backend task '$TaskName'..." -ForegroundColor Green
$currentUser = [Security.Principal.WindowsIdentity]::GetCurrent().Name

$actionArgs = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$StartScriptPath`" -Port $BackendPort"
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $actionArgs -WorkingDirectory $RepoRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $currentUser
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Days 3650) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -User $currentUser `
    -RunLevel Limited `
    -Description "Runs AI Video Creator FastAPI backend on 127.0.0.1:$BackendPort for IIS reverse proxy." `
    -Force | Out-Null

# Start the backend task now if nothing is listening on BackendPort yet
$listening = Get-NetTCPConnection -LocalPort $BackendPort -State Listen -ErrorAction SilentlyContinue
if (-not $listening) {
    Write-Host "  Starting backend task '$TaskName'..."
    Start-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 3
} else {
    Write-Host "  [OK] Backend is already listening on port $BackendPort."
}

# 8. Verify the IIS site responds
Write-Host "`n[7/7] Verifying website..." -ForegroundColor Green
$displayHost = if ([string]::IsNullOrWhiteSpace($HostName)) { "localhost" } else { $HostName }
$displayUrl = if ($Port -eq 80) { "http://$displayHost" } else { "http://${displayHost}:${Port}" }

$ok = $false
for ($i = 0; $i -lt 10; $i++) {
    try {
        $resp = Invoke-WebRequest -Uri $displayUrl -UseBasicParsing -TimeoutSec 5
        if ($resp.StatusCode -eq 200) {
            $ok = $true
            break
        }
    } catch {
        Start-Sleep -Seconds 1
    }
}

Write-Host "`n============================================================" -ForegroundColor Cyan
if ($ok) {
    Write-Host "  SUCCESS! Your webapp is live on IIS at: $displayUrl" -ForegroundColor Green
} else {
    Write-Host "  IIS site created at $displayUrl, but backend is still starting." -ForegroundColor Yellow
    Write-Host "  Check logs\iis_backend.log and logs\iis_backend_err.log if it doesn't load." -ForegroundColor Yellow
}
if ($restartNeeded) {
    Write-Host "  [NOTE] Windows indicated a restart may be required to finalize IIS features." -ForegroundColor Yellow
}
Write-Host "============================================================" -ForegroundColor Cyan
