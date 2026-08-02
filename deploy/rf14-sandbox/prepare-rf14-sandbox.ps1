param(
    [string]$Root = "/home/tuan/traffic-rag-rf14-sandbox",
    [int]$ApiPort = 8014,
    [int]$HttpsPort = 8444,
    [switch]$Start
)

$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$repoWsl = "/mnt/" + $repo.Substring(0,1).ToLowerInvariant() + "/" + $repo.Substring(3).Replace("\", "/")
$publicHost = "rf14-sandbox-public.example.test"
$apiHost = "rf14-sandbox-api.example.test"

Push-Location (Join-Path $repo "frontend")
try {
    $env:VITE_TRAFFIC_RAG_API_BASE = ""
    $env:VITE_TRAFFIC_RAG_MOCK = "false"
    $env:VITE_TRAFFIC_RAG_PUBLIC_HOST = "127.0.0.1:$HttpsPort"
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "frontend build failed" }
}
finally { Pop-Location }

$script = @"
set -euo pipefail
cd '$repoWsl'
export TRAFFIC_RAG_LOCAL_ROOT='$Root'
export TRAFFIC_RAG_REPO='$repoWsl'
export TRAFFIC_RAG_RELEASE_ID='rf14-sandbox-$(date -u +%Y%m%dT%H%M%SZ)'
export TRAFFIC_RAG_CORPUS_SOURCE='$repoWsl/data/laws/runtime/corpus/current'
bash deploy/local-production-like/prepare-layout.sh
export TRAFFIC_RAG_LOCAL_ENV='$Root/secrets/production.env'
python3 deploy/local-production-like/make-l1-env.py
python3 - <<'PY'
from pathlib import Path
import re
p=Path('$Root/secrets/production.env')
values={
 'TRAFFIC_RAG_PUBLIC_HOST':'$publicHost', 'TRAFFIC_RAG_API_HOST':'$apiHost', 'TRAFFIC_RAG_OPS_HOST':'rf14-sandbox-ops.example.test',
 'TRAFFIC_RAG_PUBLIC_HOSTS':'$publicHost', 'TRAFFIC_RAG_API_HOSTS':'$apiHost', 'TRAFFIC_RAG_OPS_HOSTS':'rf14-sandbox-ops.example.test',
 'TRAFFIC_RAG_ALLOWED_ORIGIN':'https://${publicHost}:$HttpsPort', 'GEMINI_PROVIDER':'mock', 'TRAFFIC_RAG_HISTORY_ENABLED':'false',
}
text=p.read_text()
for key,value in values.items():
    text=re.sub(rf'^{re.escape(key)}=.*$', f'{key}={value}', text, flags=re.M)
    if not re.search(rf'^{re.escape(key)}=',text,flags=re.M): text += f'\n{key}={value}\n'
p.write_text(text); p.chmod(0o600)
q=Path('$Root/supervisor/supervisord.conf')
q.write_text(q.read_text().replace('--port 8000', '--port $ApiPort'))
PY
if [ ! -x '$Root/venv/bin/python' ]; then
  TRAFFIC_RAG_LOCAL_ROOT='$Root' TRAFFIC_RAG_PYTHON="${TRAFFIC_RAG_SANDBOX_PYTHON:-$HOME/.local/bin/python3.12}" bash deploy/local-production-like/bootstrap-runtime.sh
fi
mkdir -p '$Root/secrets/tls'
if [ ! -f '$Root/secrets/tls/cert.pem' ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -keyout '$Root/secrets/tls/key.pem' -out '$Root/secrets/tls/cert.pem' -days 30 -subj '/CN=localhost' >/dev/null 2>&1
  chmod 600 '$Root/secrets/tls/key.pem'
fi
"@
$tmp = [IO.Path]::GetTempFileName(); [IO.File]::WriteAllText($tmp,$script,[Text.UTF8Encoding]::new($false)); $tmpWsl=(wsl wslpath -a $tmp.Replace("\","/")).Trim(); wsl bash $tmpWsl; Remove-Item $tmp -Force
if ($LASTEXITCODE -ne 0) { throw "sandbox preparation failed" }
if ($Start) { & "$PSScriptRoot\start-rf14-sandbox.ps1" -Root $Root -ApiPort $ApiPort -HttpsPort $HttpsPort }
Write-Host "Sandbox prepared. Start with: .\deploy\rf14-sandbox\start-rf14-sandbox.ps1"
