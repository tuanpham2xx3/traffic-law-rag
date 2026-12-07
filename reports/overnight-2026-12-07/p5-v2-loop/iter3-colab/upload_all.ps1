$ErrorActionPreference = 'Stop'
$cfg = '/root/.config/colab-cli/iter3-sessions.json'
$partsDir = '/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/upload_parts'
$scriptsDir = '/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab'

$meta = Get-Content 'reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/upload_parts/p5_iter3_payload.parts.json' -Raw | ConvertFrom-Json

$existingRaw = wsl colab --config $cfg ls /content
$existing = @{}
foreach ($line in $existingRaw) {
    $t = "$line".Trim().TrimEnd('/')
    if ($t) { $existing[$t] = $true }
}

function Upload-WithRetry([string]$localPath, [string]$remotePath) {
    for ($attempt = 1; $attempt -le 4; $attempt++) {
        wsl timeout 120 colab --config $cfg upload -s p5-iter3 $localPath $remotePath
        if ($LASTEXITCODE -eq 0) {
            return
        }
        Write-Warning "Upload failed (exit=$LASTEXITCODE, attempt $attempt) for $remotePath; retrying in 3s..."
        Start-Sleep -Seconds 3
    }
    throw "Failed to upload $remotePath after 4 attempts"
}

foreach ($item in @(
    @("$partsDir/p5_iter3_payload.parts.json", 'p5_iter3_payload.parts.json'),
    @("$partsDir/p5_iter3_eval.zip", 'p5_iter3_eval.zip'),
    @("$scriptsDir/colab_iter3_score_replay.py", 'colab_iter3_score_replay.py'),
    @("$scriptsDir/colab_iter3_train.py", 'colab_iter3_train.py')
)) {
    if (-not $existing.ContainsKey($item[1])) {
        Upload-WithRetry $item[0] "/content/$($item[1])"
    } else {
        Write-Host "Already on /content: $($item[1])"
    }
}

$total = $meta.parts.Count
$idx = 0
foreach ($part in $meta.parts) {
    $idx++
    if ($existing.ContainsKey($part)) {
        Write-Host "[$idx/$total] Skipping existing $part"
        continue
    }
    Write-Host "[$idx/$total] Uploading $part..."
    Upload-WithRetry "$partsDir/$part" "/content/$part"
}
Write-Host "ALL_UPLOADS_COMPLETE ($total parts + eval + scripts)"
