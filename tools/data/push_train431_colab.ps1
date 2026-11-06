param([string]$Remote = 'getlink:TRAIN_COLAB/train431-learning-curve-v2')
$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$bundle = Join-Path $repo 'reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5'
$launcher = Join-Path $repo 'reports/train431-learning-curve-v1/colab-launcher-v1/TRAIN431_Direct.ipynb'
$archive = Join-Path $env:TEMP ("train431-bundle-v5-{0}.zip" -f $PID)
Get-Command rclone -ErrorAction Stop | Out-Null
Push-Location $repo
try {
    py -3.12 -m tools.eval.verify_train431_learning_curve --bundle $bundle --cpu-fixture 'reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v5.json'
    if ($LASTEXITCODE -ne 0) { throw 'Bundle verifier failed' }
    tar.exe -a -cf $archive -C $bundle .
    if ($LASTEXITCODE -ne 0) { throw 'Bundle archive failed' }
    $archiveHash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
    rclone copyto $archive "$Remote/train431-bundle-v5.zip" --stats 10s --stats-one-line
    if ($LASTEXITCODE -ne 0) { throw 'Bundle archive upload failed' }
    $archiveUrl = rclone link "$Remote/train431-bundle-v5.zip"
    if ($LASTEXITCODE -ne 0 -or $archiveUrl -notmatch '[?&]id=([^&]+)') { throw 'Cannot obtain archive file ID' }
    $fileId = $Matches[1]
    py -3.12 tools/data/build_train431_download_notebook.py --file-id $fileId --sha256 $archiveHash --output $launcher
    if ($LASTEXITCODE -ne 0) { throw 'Notebook build failed' }
    rclone copyto $launcher "$Remote/TRAIN431_Colab.ipynb"
    if ($LASTEXITCODE -ne 0) { throw 'Notebook upload failed' }
    rclone link "$Remote/TRAIN431_Colab.ipynb"
    if ($LASTEXITCODE -ne 0) { throw 'Cannot obtain notebook link' }
} finally {
    if (Test-Path -LiteralPath $archive) { Remove-Item -LiteralPath $archive -Force }
    Pop-Location
}
