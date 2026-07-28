param(
  [string]$Distro = "Ubuntu",
  [string]$TaskName = "Traffic RAG Public Demo"
)

$ErrorActionPreference = "Stop"
if ($Distro -notmatch '^[A-Za-z0-9._-]+$') {
  throw "Invalid WSL distro name."
}

$arguments = "-d $Distro -- bash -lc '/home/tuan/traffic-rag-demo/app/current/deploy/demo-local/start.sh'"
$action = New-ScheduledTaskAction -Execute "wsl.exe" -Argument $arguments
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet `
  -ExecutionTimeLimit ([TimeSpan]::Zero) `
  -RestartCount 3 `
  -RestartInterval (New-TimeSpan -Minutes 1) `
  -StartWhenAvailable

Register-ScheduledTask `
  -TaskName $TaskName `
  -Action $action `
  -Trigger $trigger `
  -Settings $settings `
  -Description "Starts the isolated Traffic RAG demo API and Cloudflare Tunnel in WSL." `
  -Force

Write-Host "Registered startup task: $TaskName"
