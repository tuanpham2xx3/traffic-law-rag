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
if ($LASTEXITCODE -ne 0 -or -not $repoRoot) {
  throw "Run this command from a Git worktree."
}
$dirtyState = @(git -C $repoRoot status --porcelain=v1 --untracked-files=all)
if ($LASTEXITCODE -ne 0) {
  throw "Unable to inspect Git worktree state."
}
if ($dirtyState.Count -gt 0) {
  throw "Refusing deployment from a dirty worktree. Commit reviewed changes first."
}
$headCommit = (git -C $repoRoot rev-parse --verify HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $headCommit -notmatch '^[0-9a-f]{40}$') {
  throw "Unable to resolve an exact Git HEAD commit."
}
if (-not $ReleaseId) {
  $ReleaseId = "$(Get-Date -Format 'yyyyMMdd-HHmmss')-$($headCommit.Substring(0, 12))"
}
if ($ReleaseId -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{7,127}$') {
  throw "Invalid release ID."
}
$skipPublicSmokeValue = if ($SkipPublicSmoke) { "1" } else { "0" }

$archive = Join-Path ([System.IO.Path]::GetTempPath()) "traffic-rag-demo-$ReleaseId-$PID.tar"
$verificationArchive = Join-Path ([System.IO.Path]::GetTempPath()) "traffic-rag-demo-$ReleaseId-$PID.verify.tar"
try {
  Push-Location $repoRoot
  try {
    # This command validates the checked-in RF15 semantic tuple. Missing
    # external canary approval is intentionally reported but is not a semantic
    # preflight failure.
    & py -3 -m traffic_eval.gates.rf15_release_preflight
    if ($LASTEXITCODE -ne 0) {
      throw "RF15 semantic release preflight failed in the source checkout."
    }
  } finally {
    Pop-Location
  }

  git -C $repoRoot archive --format=tar --output=$archive $headCommit
  if ($LASTEXITCODE -ne 0) {
    throw "Unable to build release archive from exact HEAD."
  }
  git -C $repoRoot archive --format=tar --output=$verificationArchive $headCommit
  if ($LASTEXITCODE -ne 0) {
    throw "Unable to build verification archive from exact HEAD."
  }
  $archiveHash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash
  $verificationHash = (Get-FileHash -LiteralPath $verificationArchive -Algorithm SHA256).Hash
  if ($archiveHash -ne $verificationHash) {
    throw "Release archive does not exactly reproduce the captured Git HEAD."
  }
  $postArchiveHead = (git -C $repoRoot rev-parse --verify HEAD).Trim()
  $postArchiveDirtyState = @(git -C $repoRoot status --porcelain=v1 --untracked-files=all)
  if (
    $LASTEXITCODE -ne 0 -or
    $postArchiveHead -ne $headCommit -or
    $postArchiveDirtyState.Count -gt 0
  ) {
    throw "Worktree changed while the release archive was being built."
  }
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
printf '%s\n' '$headCommit' > "`$RELEASE/.release-git-commit"
printf '%s\n' "`$RELEASE_ID" > "`$RELEASE/.release-id"
chmod 0440 "`$RELEASE/.release-git-commit" "`$RELEASE/.release-id"
TRAFFIC_RAG_ROOT="`$ROOT" "`$RELEASE/deploy/demo-local/bootstrap-runtime.sh" "`$RELEASE"
CURRENT=""
if [ -L "`$ROOT/app/current" ]; then
  RESOLVED_CURRENT="`$(readlink -f "`$ROOT/app/current" 2>/dev/null || true)"
  case "`$RESOLVED_CURRENT" in
    "`$ROOT/app/releases/"*) CURRENT="`$RESOLVED_CURRENT" ;;
  esac
fi
ln -sfn "`$RELEASE" "`$ROOT/app/candidate"
(
  cd "`$RELEASE"
  TRAFFIC_RAG_ROOT="`$ROOT" \
  TRAFFIC_RAG_RELEASE_GIT_COMMIT='$headCommit' \
    "`$RELEASE/deploy/demo-local/preflight.sh" "`$RELEASE"
)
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
  if (Test-Path -LiteralPath $verificationArchive) {
    Remove-Item -LiteralPath $verificationArchive -Force
  }
}
