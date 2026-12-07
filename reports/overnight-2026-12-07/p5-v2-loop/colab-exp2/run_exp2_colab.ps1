$ErrorActionPreference = "Continue"
$cfg = "/root/.config/colab-cli/exp2-sessions.json"
$sess = "p5-exp2"
$wslBase = "/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/colab-exp2"
$localExp = "C:\PROJECT\GP\reports\overnight-2026-12-07\p5-v2-loop\colab-exp2"

$provisioned = $false
try {
    foreach ($gpu in @("A100", "L4", "H100", "G4", "T4")) {
        Write-Output "[colab-exp2] Trying GPU=$gpu ..."
        wsl env COLAB_CLI_ASSIGN_RETRIES=1 COLAB_CLI_RETRY_BACKOFF=2 colab --config $cfg new -s $sess --gpu $gpu
        if ($LASTEXITCODE -eq 0) {
            $provisioned = $true
            Write-Output "[colab-exp2] Provisioned $sess on GPU=$gpu"
            break
        }
        Write-Output "[colab-exp2] GPU=$gpu unavailable (rc=$LASTEXITCODE), trying next..."
        wsl colab --config $cfg stop -s $sess
    }
    if (-not $provisioned) {
        throw "Failed to provision any GPU (A100/L4/H100/T4)"
    }

    wsl colab --config $cfg status -s $sess

    Write-Output "[colab-exp2] Uploading parts.json and chunks..."
    function Invoke-ColabTransferWithRetry {
        param([string]$Op, [string]$Src, [string]$Dst)
        for ($attempt = 1; $attempt -le 5; $attempt++) {
            wsl colab --config $cfg $Op -s $sess "$Src" "$Dst"
            if ($LASTEXITCODE -eq 0) { return }
            Write-Output "[colab-exp2] $Op attempt $attempt failed (rc=$LASTEXITCODE) for $Src -> $Dst, retrying..."
            Start-Sleep -Seconds 5
        }
        throw "$Op failed after 5 attempts: $Src -> $Dst"
    }

    Invoke-ColabTransferWithRetry -Op "upload" -Src "$wslBase/upload_parts/p5_exp2_payload.parts.json" -Dst "/content/p5_exp2_payload.parts.json"

    $meta = Get-Content "$localExp\upload_parts\p5_exp2_payload.parts.json" -Raw | ConvertFrom-Json
    $idx = 0
    foreach ($part in $meta.parts) {
        $idx++
        Write-Output "[colab-exp2] Uploading $idx/$($meta.parts.Count): $part"
        Invoke-ColabTransferWithRetry -Op "upload" -Src "$wslBase/upload_parts/$part" -Dst "/content/$part"
    }

    Write-Output "[colab-exp2] Executing colab_exp2_driver.py stages on Colab VM..."
    foreach ($stage in @("setup", "train_e1", "train_e2", "eval_and_e3")) {
        Write-Output "[colab-exp2] Running stage=$stage ..."
        wsl colab --config $cfg exec -s $sess --timeout 0 --env "EXP2_STAGE=$stage" -f "$wslBase/colab_exp2_driver.py"
        if ($LASTEXITCODE -ne 0) { throw "colab_exp2_driver.py stage=$stage failed with rc=$LASTEXITCODE" }
    }

    $dlDir = "$localExp\extracted"
    New-Item -ItemType Directory -Force -Path $dlDir | Out-Null
    $wslDl = "$wslBase/extracted"

    Write-Output "[colab-exp2] Downloading export_manifest.json and exp2_reports.zip..."
    Invoke-ColabTransferWithRetry -Op "download" -Src "/content/exp2/export_parts/export_manifest.json" -Dst "$wslDl/export_manifest.json"
    Invoke-ColabTransferWithRetry -Op "download" -Src "/content/exp2/export_parts/exp2_reports.zip" -Dst "$wslDl/exp2_reports.zip"

    $expManifest = Get-Content "$dlDir\export_manifest.json" -Raw | ConvertFrom-Json
    foreach ($win in $expManifest.winners) {
        Write-Output "[colab-exp2] Downloading winning ONNX INT8 package: $($win.id) ($($win.parts.Count) parts)..."
        foreach ($wp in $win.parts) {
            Invoke-ColabTransferWithRetry -Op "download" -Src "/content/exp2/export_parts/$wp" -Dst "$wslDl/$wp"
        }
    }
    Write-Output "[colab-exp2] All remote work and downloads completed cleanly."
}
finally {
    Write-Output "[colab-exp2] Stopping Colab VM $sess..."
    wsl colab --config $cfg stop -s $sess
    wsl colab --config $cfg sessions
}
