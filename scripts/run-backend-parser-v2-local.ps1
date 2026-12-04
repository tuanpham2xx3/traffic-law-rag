param(
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$env:TRAFFIC_RAG_ROOT = $repoRoot
$env:TRAFFIC_RAG_CORPUS_DIR = Join-Path $repoRoot "data\laws\runtime\corpus\current"
$env:TRAFFIC_RAG_STATE_DB_PATH = Join-Path $repoRoot "state\runtime.sqlite3"
$env:TRAFFIC_RAG_FRONTEND_DIST = Join-Path $repoRoot "frontend\dist"
$env:TRAFFIC_RAG_RF15_ENABLED = "true"
$env:TRAFFIC_RAG_PARSER_V2_MODE = "serve"
$env:TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT = "100"
$env:TRAFFIC_RAG_PARSER_V2_KILL_SWITCH = "false"

# Keep local startup self-contained without weakening production validation.
# The value lives only in this process and is never printed or written to disk.
if (-not $env:TRAFFIC_RAG_SESSION_SECRET -or $env:TRAFFIC_RAG_SESSION_SECRET.Length -lt 32) {
    $secretBytes = New-Object byte[] 48
    $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $random.GetBytes($secretBytes)
    }
    finally {
        $random.Dispose()
    }
    $env:TRAFFIC_RAG_SESSION_SECRET = [Convert]::ToBase64String($secretBytes)
}

python -m uvicorn traffic_rag.api.local_main:app `
    --host 127.0.0.1 `
    --port $Port `
    --workers 1 `
    --env-file .env
