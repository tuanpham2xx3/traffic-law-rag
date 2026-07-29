param(
  [string]$Distro = "Ubuntu",
  [string]$DemoRoot = "/home/tuan/traffic-rag-demo",
  [string]$ReleaseId = "",
  [switch]$SkipPublicSmoke
)

$ErrorActionPreference = "Stop"
if ($Distro -notmatch '^[A-Za-z0-9._-]+$') {
  throw "Invalid WSL distro name."
}
if ($DemoRoot -notmatch '^/home/[A-Za-z0-9._-]+/traffic-rag-demo$') {
  throw "DemoRoot must be an isolated /home/<user>/traffic-rag-demo path."
}

$repoRoot = (git rev-parse --show-toplevel).Trim()
if (-not $ReleaseId) {
  $ReleaseId = "$(Get-Date -Format 'yyyyMMdd-HHmmss')-$(git rev-parse --short=12 HEAD)"
}
if ($ReleaseId -notmatch '^[A-Za-z0-9._-]+$') {
  throw "Invalid release ID."
}
$skipPublicSmokeValue = if ($SkipPublicSmoke) { "1" } else { "0" }

$archive = Join-Path ([System.IO.Path]::GetTempPath()) "traffic-rag-demo-$ReleaseId.tar"
try {
  git -C $repoRoot archive --format=tar --output=$archive HEAD
  $archiveFullPath = [System.IO.Path]::GetFullPath($archive)
  if ($archiveFullPath -notmatch '^([A-Za-z]):\\(.+)$') {
    throw "Archive must be on a Windows drive mounted by WSL."
  }
  $drive = $matches[1].ToLowerInvariant()
  $relativeArchive = $matches[2].Replace('\', '/')
  $wslArchive = "/mnt/$drive/$relativeArchive"

  $script = @"
set -euo pipefail
ROOT='$DemoRoot'
RELEASE_ID='$ReleaseId'
RELEASE="`$ROOT/app/releases/`$RELEASE_ID"
ARCHIVE='$wslArchive'
test ! -e "`$RELEASE"
install -d -m 0750 "`$RELEASE"
tar -xf "`$ARCHIVE" -C "`$RELEASE"
TRAFFIC_RAG_ROOT="`$ROOT" "`$RELEASE/deploy/demo-local/bootstrap-runtime.sh" "`$RELEASE"
CURRENT=""
if [ -L "`$ROOT/app/current" ]; then
  RESOLVED_CURRENT="`$(readlink -f "`$ROOT/app/current" 2>/dev/null || true)"
  case "`$RESOLVED_CURRENT" in
    "`$ROOT/app/releases/"*) CURRENT="`$RESOLVED_CURRENT" ;;
  esac
fi
ln -sfn "`$RELEASE" "`$ROOT/app/candidate"
TRAFFIC_RAG_ROOT="`$ROOT" "`$RELEASE/deploy/demo-local/preflight.sh" "`$RELEASE"
if [ -n "`$CURRENT" ] && [ -d "`$CURRENT" ]; then
  ln -sfn "`$CURRENT" "`$ROOT/app/previous"
fi
mv -Tf "`$ROOT/app/candidate" "`$ROOT/app/current"
if ! TRAFFIC_RAG_ROOT="`$ROOT" "`$ROOT/app/current/deploy/demo-local/start.sh" ||
   ! "`$ROOT/venv/bin/supervisorctl" -c "`$ROOT/supervisor/supervisord.conf" restart traffic-rag-demo-api ||
   ! TRAFFIC_RAG_SKIP_PUBLIC_SMOKE='$skipPublicSmokeValue' TRAFFIC_RAG_ROOT="`$ROOT" "`$ROOT/app/current/deploy/demo-local/smoke.sh"; then
  if [ -n "`$CURRENT" ] && [ -d "`$CURRENT" ]; then
    ln -sfn "`$CURRENT" "`$ROOT/app/rollback"
    mv -Tf "`$ROOT/app/rollback" "`$ROOT/app/current"
    "`$ROOT/venv/bin/supervisorctl" -c "`$ROOT/supervisor/supervisord.conf" restart traffic-rag-demo-api
    TRAFFIC_RAG_SKIP_PUBLIC_SMOKE='$skipPublicSmokeValue' TRAFFIC_RAG_ROOT="`$ROOT" "`$ROOT/app/current/deploy/demo-local/smoke.sh"
  fi
  exit 1
fi
echo "promoted demo release: `$RELEASE"
"@
  $script | & wsl.exe -d $Distro -- bash -s --
  if ($LASTEXITCODE -ne 0) {
    throw "WSL promotion failed with exit code $LASTEXITCODE."
  }
} finally {
  if (Test-Path -LiteralPath $archive) {
    Remove-Item -LiteralPath $archive -Force
  }
}
