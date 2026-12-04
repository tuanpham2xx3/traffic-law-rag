param(
    [string]$Root = "/home/tuan/traffic-rag-local",
    [string]$ExpectedRuntimeVersion = "traffic-rag-production-runtime-v5",
    [string]$ExpectedRetrieverConfigVersion = "r2-runtime-adapter-v3-reference-anchors",
    [string]$ExpectedApiHost = "local-apihoidapgiaothong.example.test",
    [string]$ReleaseId = "",
    [switch]$VerifyOnly,
    [switch]$SkipHealthAssert
)

$ErrorActionPreference = "Stop"

function Invoke-Wsl {
    param([Parameter(Mandatory = $true)][string]$Script)
    $tmp = [System.IO.Path]::GetTempFileName()
    try {
        [System.IO.File]::WriteAllText($tmp, $Script, [System.Text.UTF8Encoding]::new($false))
        $tmpWsl = (wsl wslpath -a $tmp.Replace("\", "/")).Trim()
        wsl bash $tmpWsl
        if ($LASTEXITCODE -ne 0) {
            throw "WSL command failed with exit code $LASTEXITCODE"
        }
    }
    finally {
        Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
    }
}

$repoWindows = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if ($repoWindows -match "^([A-Za-z]):\\(.*)$") {
    $drive = $Matches[1].ToLowerInvariant()
    $rest = $Matches[2].Replace("\", "/")
    $repoWsl = "/mnt/$drive/$rest"
}
else {
    $repoForWslPath = $repoWindows.Replace("\", "/")
    $repoWsl = (wsl wslpath -a "$repoForWslPath").Trim()
}
if (-not $ReleaseId) {
    $stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
    $shortSha = (git -C $repoWindows rev-parse --short HEAD 2>$null)
    if (-not $shortSha) {
        $shortSha = "dirty"
    }
    $ReleaseId = "workspace-$shortSha-$stamp"
}

Write-Host "repo:    $repoWindows"
Write-Host "wsl:     $repoWsl"
Write-Host "root:    $Root"
if (-not $VerifyOnly) {
    Write-Host "Promoting workspace to WSL local production-like release..."
    Write-Host "release: $ReleaseId"

    $promote = @"
set -euo pipefail
cd '$repoWsl'
export TRAFFIC_RAG_LOCAL_ROOT='$Root'
export TRAFFIC_RAG_REPO='$repoWsl'
export TRAFFIC_RAG_RELEASE_ID='$ReleaseId'
export TRAFFIC_RAG_CORPUS_SOURCE='$repoWsl/data/laws/runtime/corpus/current'
bash deploy/local-production-like/prepare-layout.sh
'$Root/venv/bin/supervisorctl' -c '$Root/supervisor/supervisord.conf' restart traffic-rag-api
'$Root/venv/bin/supervisorctl' -c '$Root/supervisor/supervisord.conf' status traffic-rag-api
"@
    Invoke-Wsl $promote
}
else {
    Write-Host "Verify-only mode: not copying or restarting."
}

if (-not $SkipHealthAssert) {
    Write-Host "Waiting for /health/ready to expose the expected code version..."
    $assert = @"
set -euo pipefail
python3 - <<'PY'
import json
import time
import urllib.request

expected_runtime = "$ExpectedRuntimeVersion"
expected_retriever = "$ExpectedRetrieverConfigVersion"
url = "http://127.0.0.1:8000/health/ready"
headers = {"Host": "$ExpectedApiHost"}
last = None
for _ in range(60):
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=2) as response:
            last = json.loads(response.read().decode("utf-8"))
        runtime = ((last.get("runtime") or {}).get("runtime") or {})
        version = runtime.get("version")
        retriever_version = runtime.get("retriever_config_version") or runtime.get("config_version")
        if version == expected_runtime and (not expected_retriever or retriever_version == expected_retriever):
            print(json.dumps(last, ensure_ascii=False))
            raise SystemExit(0)
    except Exception as exc:
        last = {"error": type(exc).__name__, "message": str(exc)}
    time.sleep(1)
print(json.dumps(last, ensure_ascii=False))
raise SystemExit("health version assertion failed")
PY
"@
    Invoke-Wsl $assert
}

Write-Host "Promotion complete."
