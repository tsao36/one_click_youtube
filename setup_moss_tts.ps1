# Sets up a local OpenMOSS MOSS-TTS server (https://github.com/OpenMOSS/MOSS-TTS)
# Isolated Python 3.12 venv (.venv_moss_tts) so Transformers 5.x does not conflict with other TTS engines.
# Supports AMD Radeon RX 9000 (gfx120X) via ROCm, NVIDIA CUDA, or CPU fallback.
param(
    [ValidateSet("rocm", "cuda", "cpu")]
    [string]$Backend = "rocm",
    [string]$VenvTarget = ""
)

$ErrorActionPreference = "Continue"
$root   = Split-Path -Parent $MyInvocation.MyCommand.Path
$envDir = Join-Path $root ".venv_moss_tts"
$repo   = Join-Path $root "tools\MOSS-TTS"

function Step($m) { Write-Host "`n[+] $m" -ForegroundColor Green }

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Setting up OpenMOSS MOSS-TTS Voice Cloning Environment" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# Check free space on C: — ROCm PyTorch + MOSS-TTS weights need >15 GB.
# If C: is low and D:\ has room, store the venv & caches on D:\AI and link .venv_moss_tts via a junction.
$cFreeGB = [math]::Round((Get-PSDrive C).Free / 1GB, 2)
if (-not $VenvTarget -and $cFreeGB -lt 15 -and (Test-Path "D:\")) {
    $dFreeGB = [math]::Round((Get-PSDrive D).Free / 1GB, 2)
    if ($dFreeGB -gt 20) {
        $VenvTarget = "D:\AI\moss_tts_venv"
        $cacheRoot  = "D:\AI\moss_tts_cache"
        New-Item -ItemType Directory -Force -Path $cacheRoot, "$cacheRoot\pip", "$cacheRoot\tmp", "$cacheRoot\huggingface" | Out-Null
        $env:PIP_CACHE_DIR = "$cacheRoot\pip"
        $env:TMP           = "$cacheRoot\tmp"
        $env:TEMP          = "$cacheRoot\tmp"
        $env:HF_HOME       = "$cacheRoot\huggingface"
        Write-Host "[!] C: has only ${cFreeGB} GB free. Storing venv at $VenvTarget and caches at $cacheRoot (D: has ${dFreeGB} GB free)." -ForegroundColor Yellow
    }
}

$actualVenv = if ($VenvTarget) { $VenvTarget } else { $envDir }
$py = Join-Path $actualVenv "Scripts\python.exe"

if (-not (Test-Path (Join-Path $repo "pyproject.toml"))) {
    Step "Cloning OpenMOSS/MOSS-TTS..."
    git clone --depth 1 https://github.com/OpenMOSS/MOSS-TTS.git $repo
}

if (-not (Test-Path $py)) {
    Step "Creating Python 3.12 venv at $actualVenv ..."
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $actualVenv) | Out-Null
    py -3.12 -m venv $actualVenv
    if ($LASTEXITCODE -ne 0) {
        Write-Host "`n[FAIL] Failed to create Python 3.12 venv." -ForegroundColor Red
        exit 1
    }
}

if ($VenvTarget) {
    if (Test-Path $envDir) {
        $item = Get-Item $envDir -Force
        if (-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            Step "Removing old local .venv_moss_tts directory on C: to replace with junction..."
            Remove-Item -Recurse -Force $envDir
        }
    }
    if (-not (Test-Path $envDir)) {
        Step "Linking $envDir -> $actualVenv (junction)..."
        New-Item -ItemType Junction -Path $envDir -Target $actualVenv | Out-Null
    }
}

& $py -m pip install --upgrade pip wheel setuptools

if ($Backend -eq "rocm") {
    Step "Installing AMD ROCm PyTorch (gfx120X / Radeon RX 9000 series)..."
    & $py -m pip install --index-url https://rocm.nightlies.amd.com/v2/gfx120X-all/ --pre torch torchaudio
} elseif ($Backend -eq "cuda") {
    Step "Installing NVIDIA CUDA PyTorch (cu128)..."
    & $py -m pip install --extra-index-url https://download.pytorch.org/whl/cu128 torch torchaudio
} else {
    Step "Installing CPU PyTorch..."
    & $py -m pip install torch torchaudio
}
if ($LASTEXITCODE -ne 0) {
    Write-Host "`n[FAIL] PyTorch installation failed." -ForegroundColor Red
    exit 1
}

# Pin torch/torchaudio so downstream packages cannot replace the ROCm/CUDA wheel with CPU torch.
$tv  = & $py -c "import torch; print(torch.__version__)"
$tav = & $py -c "import torchaudio; print(torchaudio.__version__)"
$constraints = Join-Path $actualVenv "constraints.txt"
"torch==$tv`ntorchaudio==$tav" | Set-Content -Encoding ascii $constraints
Write-Host "    pinned torch==$tv torchaudio==$tav"

Step "Installing MOSS-TTS dependencies (Transformers 5.x, FastAPI, SoundFile)..."
& $py -m pip install -c $constraints "transformers>=5.0.0" "accelerate" "safetensors" "huggingface_hub" "soundfile" "numpy" "einops" "fastapi" "uvicorn" "python-multipart"
if ($LASTEXITCODE -ne 0) {
    Write-Host "`n[FAIL] Dependency installation failed." -ForegroundColor Red
    exit 1
}

if (Test-Path (Join-Path $repo "pyproject.toml")) {
    Step "Installing MOSS-TTS package (no-deps to preserve selected PyTorch backend)..."
    & $py -m pip install --no-deps -e $repo
}

Step "Verifying MOSS-TTS environment..."
$check = @"
import torch, transformers, soundfile, fastapi, uvicorn
print('torch:', torch.__version__, '| transformers:', transformers.__version__)
print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU fallback')
"@
& $py -c $check
if ($LASTEXITCODE -ne 0) {
    Write-Host "`n[FAIL] MOSS-TTS setup incomplete - see messages above." -ForegroundColor Red
    exit 1
}

Write-Host "`n[OK] OpenMOSS MOSS-TTS setup finished!" -ForegroundColor Cyan
Write-Host "The app starts tools/moss_tts_server.py automatically on port 50050 when a MOSS-TTS voice profile is used." -ForegroundColor Cyan
Write-Host "First synthesis will download the selected checkpoint (e.g. OpenMOSS-Team/MOSS-TTS-Local-Transformer-v1.5) from Hugging Face." -ForegroundColor Yellow
