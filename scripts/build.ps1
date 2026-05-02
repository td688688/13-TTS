param(
    [ValidateSet("auto", "cpu", "cu121", "cu124")]
    [string]$TorchVariant = "auto",
    [switch]$AutoInstallTorch = $false,
    [string]$TorchInfoOverrideJson = "",
    [switch]$SkipPyInstaller = $false
)

$ErrorActionPreference = "Stop"

Write-Host "--- Starting Build Process for 13-TTS ---" -ForegroundColor Cyan

function Get-TorchInfoJson {
    if ($TorchInfoOverrideJson) {
        return $TorchInfoOverrideJson
    }
    python -c "import json, torch; print(json.dumps({'torch': getattr(torch,'__version__','unknown'), 'cuda_build': getattr(getattr(torch,'version',None),'cuda', None), 'cuda_available': torch.cuda.is_available()}, ensure_ascii=False))"
}

Write-Host "Checking PyTorch build..." -ForegroundColor Green
$torchInfoRaw = Get-TorchInfoJson
$torchInfo = $torchInfoRaw | ConvertFrom-Json
$cudaBuildLabel = if ($null -eq $torchInfo.cuda_build) { "none" } else { $torchInfo.cuda_build }
Write-Host ("PyTorch: {0}; CUDA build: {1}; CUDA available: {2}" -f $torchInfo.torch, $cudaBuildLabel, $torchInfo.cuda_available)

if ($TorchVariant -like "cu*") {
    $indexUrl = ("https://download.pytorch.org/whl/{0}" -f $TorchVariant)
    if ($AutoInstallTorch) {
        Write-Host ("Ensuring CUDA torch via index-url: {0}" -f $indexUrl) -ForegroundColor Yellow
        python -m pip install --upgrade --index-url $indexUrl torch
        $torchInfoRaw = Get-TorchInfoJson
        $torchInfo = $torchInfoRaw | ConvertFrom-Json
        $cudaBuildLabel = if ($null -eq $torchInfo.cuda_build) { "none" } else { $torchInfo.cuda_build }
        Write-Host ("PyTorch: {0}; CUDA build: {1}; CUDA available: {2}" -f $torchInfo.torch, $cudaBuildLabel, $torchInfo.cuda_available)
    }

    if (-not $torchInfo.cuda_build) {
        throw ("TorchVariant={0} requested but current torch is CPU-only. Install CUDA torch using: python -m pip install --index-url {1} torch" -f $TorchVariant, $indexUrl)
    }
}

# 1. Clean previous builds
if (Test-Path "dist") {
    Write-Host "Cleaning dist folder..."
    Remove-Item -Path "dist" -Recurse -Force
}
if (Test-Path "build") {
    Write-Host "Cleaning build folder..."
    Remove-Item -Path "build" -Recurse -Force
}

# 2. Run PyInstaller
if (-not $SkipPyInstaller) {
    Write-Host "Running PyInstaller..." -ForegroundColor Green
    pyinstaller --clean --noconfirm tts-app.spec
} else {
    Write-Host "Skipping PyInstaller (SkipPyInstaller=true)..." -ForegroundColor Yellow
}

# 3. Create necessary directories in dist
$distPath = "dist/13-TTS"
Write-Host "Preparing distribution folders in $distPath..." -ForegroundColor Green

$dirs = @("voices", "cache", "runs")
foreach ($dir in $dirs) {
    $path = Join-Path $distPath $dir
    if (-not (Test-Path $path)) {
        New-Item -ItemType Directory -Path $path | Out-Null
        Write-Host "Created $dir folder."
    }
}

# 4. Copy models (Optional but recommended for offline completeness)
# We only copy the smaller model if it exists to save time/space in dev builds
$modelSource = "qwen3-tts"
$modelDest = Join-Path $distPath "qwen3-tts"

if (Test-Path $modelSource) {
    Write-Host "Copying models from $modelSource to $modelDest... (This may take a while)" -ForegroundColor Yellow
    Copy-Item -Path $modelSource -Destination $modelDest -Recurse -Force
} else {
    Write-Host "Warning: $modelSource not found. You will need to copy it manually to the dist folder." -ForegroundColor Red
}

Write-Host "--- Build Completed Successfully ---" -ForegroundColor Cyan
Write-Host "Output location: $distPath"
