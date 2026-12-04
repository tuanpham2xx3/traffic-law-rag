$ErrorActionPreference = "Stop"

$daytonaKey = (Get-Clipboard -Raw).Trim()
if (-not $daytonaKey.StartsWith("dtn") -or $daytonaKey.Length -lt 32) {
    throw "Clipboard does not contain a valid Daytona API key"
}

$configPath = Join-Path $env:APPDATA "daytona/config.json"
$config = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
$profile = $config.profiles |
    Where-Object id -eq $config.activeProfile |
    Select-Object -First 1
if (-not $profile) {
    throw "Active Daytona profile not found"
}

$profile.api.key = $daytonaKey
$json = $config | ConvertTo-Json -Depth 20
$utf8WithoutBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($configPath, $json, $utf8WithoutBom)

Set-Clipboard -Value " "
$daytonaKey = $null
Write-Output "daytona_key_saved=true; clipboard_cleared=true"
