<#
.SYNOPSIS
    Verify local runtime prerequisites (Python 3.12, Node/npm, legal corpus,
    canonical ONNX reranker manifest) and optionally launch local BE + FE.
#>
param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173,
    [switch]$VerifyOnly,
    [switch]$SkipFrontend,
    [switch]$EnableReranker
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot

function Assert-LastExit {
    param([Parameter(Mandatory = $true)][string]$StepName)
    if ($LASTEXITCODE -ne 0) {
        throw "$StepName failed with exit code $LASTEXITCODE"
    }
}

function Resolve-NodeBinDir {
    $nodeCmd = Get-Command node -ErrorAction SilentlyContinue
    if ($nodeCmd) {
        return Split-Path -Parent $nodeCmd.Source
    }

    $candidates = @()
    if ($env:NVM_SYMLINK) {
        $candidates += $env:NVM_SYMLINK
    }
    if ($env:NVM_HOME -and (Test-Path -LiteralPath $env:NVM_HOME)) {
        $nvmDirs = Get-ChildItem -LiteralPath $env:NVM_HOME -Directory -Filter "v*" -ErrorAction SilentlyContinue |
            Sort-Object {
                $verText = $_.Name.TrimStart("v")
                $parsed = $null
                if ([version]::TryParse($verText, [ref]$parsed)) { $parsed } else { [version]"0.0.0" }
            } -Descending
        foreach ($dir in $nvmDirs) {
            $candidates += $dir.FullName
        }
    }
    $candidates += "C:\Program Files\nodejs"

    foreach ($dir in $candidates) {
        if ($dir -and (Test-Path -LiteralPath (Join-Path $dir "node.exe"))) {
            return $dir
        }
    }
    return $null
}

function New-EphemeralSessionSecret {
    $secretBytes = New-Object byte[] 48
    $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $random.GetBytes($secretBytes)
    }
    finally {
        $random.Dispose()
    }
    return [Convert]::ToBase64String($secretBytes)
}

Write-Host "[1/4] Verifying Python 3.12 tooling..."
$pyVersion = & py -3.12 --version 2>&1
Assert-LastExit "Python 3.12 version check"
if ($pyVersion -notmatch "Python 3\.12\.") {
    throw "Expected Python 3.12.x, got: $pyVersion"
}
& py -3.12 -c "import fastapi, onnxruntime, pytest, tokenizers, uvicorn; print('python-deps-ok')"
Assert-LastExit "Python 3.12 dependency check"
Write-Host "  OK: $pyVersion"

Write-Host "[2/4] Verifying Node & npm tooling..."
$nodeDir = Resolve-NodeBinDir
if (-not $nodeDir) {
    throw "node.exe was not found on PATH, NVM_SYMLINK, NVM_HOME, or Program Files."
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    $env:PATH = "$nodeDir;$env:PATH"
}
$nodeVersion = & node --version
Assert-LastExit "node --version"
$npmCmd = Join-Path $nodeDir "npm.cmd"
if (-not (Test-Path -LiteralPath $npmCmd)) {
    $npmResolved = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $npmResolved) {
        $npmResolved = Get-Command npm -ErrorAction SilentlyContinue
    }
    if (-not $npmResolved) {
        throw "npm was not found alongside node at $nodeDir"
    }
    $npmCmd = $npmResolved.Source
}
$npmVersion = & $npmCmd --version
Assert-LastExit "npm --version"
$frontendDir = Join-Path $repoRoot "frontend"
if (-not (Test-Path -LiteralPath (Join-Path $frontendDir "package.json"))) {
    throw "Missing frontend/package.json at $frontendDir"
}
if (-not (Test-Path -LiteralPath (Join-Path $frontendDir "node_modules"))) {
    throw "Missing frontend/node_modules. Run 'npm ci' inside $frontendDir."
}
Write-Host "  OK: node $nodeVersion, npm $npmVersion ($nodeDir)"

Write-Host "[3/4] Verifying legal corpus..."
$corpusDir = Join-Path $repoRoot "data\laws\runtime\corpus\current"
if (-not (Test-Path -LiteralPath $corpusDir)) {
    throw "Missing corpus directory: $corpusDir"
}
Push-Location $repoRoot
try {
    & py -3.12 -m traffic_rag.corpus_release validate $corpusDir | Out-Null
    Assert-LastExit "Corpus validation"
}
finally {
    Pop-Location
}
Write-Host "  OK: corpus validated at $corpusDir"

Write-Host "[4/4] Verifying canonical ONNX reranker manifest (SHA-256)..."
$modelDir = Join-Path $repoRoot "models\legal-reranker-int8"
$manifestPath = Join-Path $modelDir "MANIFEST.json"
if (-not (Test-Path -LiteralPath $manifestPath)) {
    throw "Missing ONNX manifest: $manifestPath"
}

$verifyOnnxScript = @'
import hashlib
import json
import sys
from pathlib import Path

model_dir = Path(sys.argv[1])
manifest = json.loads((model_dir / "MANIFEST.json").read_text(encoding="utf-8"))
files = manifest.get("files") or []
if not files:
    raise SystemExit("MANIFEST.json contains no files")

for entry in files:
    rel = entry["path"]
    target = model_dir / rel
    if not target.is_file():
        raise SystemExit(f"Missing model package file: {target}")
    actual_size = target.stat().st_size
    if actual_size != int(entry["size_bytes"]):
        raise SystemExit(f"Size mismatch for {rel}: {actual_size} != {entry['size_bytes']}")
    digest = hashlib.sha256()
    with target.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    actual_sha = digest.hexdigest()
    if actual_sha != str(entry["sha256"]).lower():
        raise SystemExit(f"SHA-256 mismatch for {rel}: {actual_sha} != {entry['sha256']}")

model_file = model_dir / str(manifest.get("model_file") or "model-int8.onnx")
if not model_file.is_file():
    raise SystemExit(f"Missing model file: {model_file}")

print(f"verified {len(files)} files in {model_dir} (model={model_file.name})")
'@
$verifyOnnxScript | & py -3.12 - $modelDir
Assert-LastExit "ONNX manifest SHA-256 verification"

if ($VerifyOnly) {
    Write-Host "All local verification checks passed (-VerifyOnly)."
    exit 0
}

Write-Host "Starting local backend and frontend..."
$env:TRAFFIC_RAG_ROOT = $repoRoot
$env:TRAFFIC_RAG_CORPUS_DIR = $corpusDir
$env:TRAFFIC_RAG_STATE_DB_PATH = Join-Path $repoRoot "state\runtime.sqlite3"
$env:TRAFFIC_RAG_FRONTEND_DIST = Join-Path $repoRoot "frontend\dist"
$env:TRAFFIC_RAG_RF15_ENABLED = "true"
$env:TRAFFIC_RAG_PARSER_V2_MODE = "serve"
$env:TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT = "100"
$env:TRAFFIC_RAG_PARSER_V2_KILL_SWITCH = "false"
$env:TRAFFIC_RAG_RERANKER_MODEL_PATH = Join-Path $modelDir "model-int8.onnx"
if ($EnableReranker) {
    $env:TRAFFIC_RAG_RERANKER_ENABLED = "true"
}
if (-not $env:TRAFFIC_RAG_ALLOWED_ORIGIN) {
    $env:TRAFFIC_RAG_ALLOWED_ORIGIN = "http://127.0.0.1:$FrontendPort"
}
if (-not $env:TRAFFIC_RAG_SESSION_SECRET -or $env:TRAFFIC_RAG_SESSION_SECRET.Length -lt 32) {
    $env:TRAFFIC_RAG_SESSION_SECRET = New-EphemeralSessionSecret
}

$beArgs = @(
    "-3.12", "-m", "uvicorn", "traffic_rag.api.local_main:app",
    "--host", "127.0.0.1",
    "--port", "$BackendPort",
    "--workers", "1"
)
$dotEnvPath = Join-Path $repoRoot ".env"
if (Test-Path -LiteralPath $dotEnvPath) {
    $beArgs += @("--env-file", $dotEnvPath)
}

$beProc = $null
$feProc = $null
try {
    $beProc = Start-Process -FilePath "py" -ArgumentList $beArgs -WorkingDirectory $repoRoot -NoNewWindow -PassThru
    Write-Host "Backend started (PID $($beProc.Id)) at http://127.0.0.1:$BackendPort"

    if (-not $SkipFrontend) {
        $env:VITE_TRAFFIC_RAG_API_BASE = "http://127.0.0.1:$BackendPort"
        $feArgs = @("run", "dev", "--", "--host", "127.0.0.1", "--port", "$FrontendPort")
        $feProc = Start-Process -FilePath $npmCmd -ArgumentList $feArgs -WorkingDirectory $frontendDir -NoNewWindow -PassThru
        Write-Host "Frontend started (PID $($feProc.Id)) at http://127.0.0.1:$FrontendPort"
    }

    while (-not $beProc.HasExited) {
        if ($feProc -and $feProc.HasExited) {
            throw "Frontend process exited unexpectedly with code $($feProc.ExitCode)"
        }
        Start-Sleep -Milliseconds 500
    }
    if ($beProc.ExitCode -ne 0) {
        throw "Backend process exited with code $($beProc.ExitCode)"
    }
}
finally {
    if ($feProc -and -not $feProc.HasExited) {
        Stop-Process -Id $feProc.Id -Force -ErrorAction SilentlyContinue
    }
    if ($beProc -and -not $beProc.HasExited) {
        Stop-Process -Id $beProc.Id -Force -ErrorAction SilentlyContinue
    }
}
