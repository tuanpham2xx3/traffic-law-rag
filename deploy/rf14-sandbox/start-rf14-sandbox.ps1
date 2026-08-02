param([string]$Root="/home/tuan/traffic-rag-rf14-sandbox",[int]$ApiPort=8014,[int]$HttpsPort=8444)
$ErrorActionPreference="Stop";$repo=(Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path;$repoWsl="/mnt/"+$repo.Substring(0,1).ToLowerInvariant()+"/"+$repo.Substring(3).Replace("\","/")
$script=@"
set -euo pipefail
ROOT='$Root'
'$Root/venv/bin/supervisorctl' -c '$Root/supervisor/supervisord.conf' restart traffic-rag-api || true
if ! pgrep -f "rf14_sandbox_https_proxy.py.*$HttpsPort" >/dev/null; then
 nohup '$Root/venv/bin/python' '$Root/app/current/tools/rf14_sandbox_https_proxy.py' --port '$HttpsPort' --upstream '127.0.0.1:$ApiPort' --public-host 'rf14-sandbox-public.example.test' --api-host 'rf14-sandbox-api.example.test' --cert '$Root/secrets/tls/cert.pem' --key '$Root/secrets/tls/key.pem' >'$Root/logs/ui-proxy.log' 2>&1 &
fi
if ! pgrep -f "rf14_sandbox_key_setup.py.*8445" >/dev/null; then
 nohup '$Root/venv/bin/python' '$Root/app/current/tools/rf14_sandbox_key_setup.py' --sandbox-root '$Root' --cert '$Root/secrets/tls/cert.pem' --key '$Root/secrets/tls/key.pem' --allow-restart >'$Root/logs/key-setup.log' 2>&1 &
fi
echo "UI: https://127.0.0.1:$HttpsPort/"
echo "Sandbox key setup: https://127.0.0.1:8445/"
"@;$tmp=[IO.Path]::GetTempFileName();[IO.File]::WriteAllText($tmp,$script,[Text.UTF8Encoding]::new($false));$tmpWsl=(wsl wslpath -a $tmp.Replace("\","/")).Trim();wsl bash $tmpWsl;Remove-Item $tmp -Force
