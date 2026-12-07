#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/canon2-sessions.json"
SESS="p5-case2"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/canon-case2"
DL_DIR="$BASE/extracted"
WIN_DIR="$BASE/winner-onnx"
REP_DIR="$DL_DIR/reports"

mkdir -p "$DL_DIR" "$WIN_DIR" "$REP_DIR"

retry_download() {
  local src="$1"
  local dst="$2"
  local attempt
  for attempt in 1 2 3 4; do
    if timeout 300 colab --config "$CFG" download -s "$SESS" "$src" "$dst"; then
      return 0
    fi
    echo "[collect] download attempt $attempt failed for $src -> $dst, retrying..."
    sleep 3
  done
  echo "[collect] ERROR: download failed after 4 attempts: $src -> $dst"
  return 1
}

retry_download "/content/canon2/export_parts/winner_onnx.parts.json" "$DL_DIR/winner_onnx.parts.json"
retry_download "/content/canon2/export_parts/case2_reports.zip" "$DL_DIR/case2_reports.zip"
retry_download "/content/case2_driver.log" "$DL_DIR/case2_driver.log"

PARTS=$(python3 -c 'import json, sys; print(" ".join(json.load(open(sys.argv[1]))["parts"]))' "$DL_DIR/winner_onnx.parts.json")
for p in $PARTS; do
  if [ ! -f "$DL_DIR/$p" ]; then
    retry_download "/content/canon2/export_parts/$p" "$DL_DIR/$p"
  fi
done

python3 - <<PYEOF
import hashlib, json, zipfile
from pathlib import Path

dl_dir = Path("$DL_DIR")
win_dir = Path("$WIN_DIR")
rep_dir = Path("$REP_DIR")
meta = json.loads((dl_dir / "winner_onnx.parts.json").read_text(encoding="utf-8"))

zip_path = dl_dir / "winner_onnx.zip"
with zip_path.open("wb") as out:
    for p in meta["parts"]:
        out.write((dl_dir / p).read_bytes())

actual_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
assert actual_sha == meta["sha256"], f"ZIP SHA mismatch: {actual_sha} != {meta['sha256']}"
assert zip_path.stat().st_size == meta["size"], f"ZIP size mismatch"

with zipfile.ZipFile(zip_path, "r") as zf:
    zf.extractall(win_dir)
zip_path.unlink()

manifest = json.loads((win_dir / "MANIFEST.json").read_text(encoding="utf-8"))
for item in manifest["files"]:
    fp = win_dir / item["path"]
    assert fp.is_file(), f"Missing {fp}"
    sha = hashlib.sha256(fp.read_bytes()).hexdigest()
    assert sha == item["sha256"], f"SHA mismatch for {item['path']}: {sha} != {item['sha256']}"
    assert fp.stat().st_size == item["size_bytes"], f"Size mismatch for {item['path']}"

with zipfile.ZipFile(dl_dir / "case2_reports.zip", "r") as zf:
    zf.extractall(rep_dir)

print("VERIFIED_WINNER_ONNX:", win_dir, "model_int8_sha256=", meta["model_int8_sha256"])
PYEOF

echo "[collect] Stopping Colab VM $SESS..."
colab --config "$CFG" stop -s "$SESS" || true
echo "[collect] Local canon2-sessions.json count:"
python3 -c 'import json, os; p=os.path.expanduser("'"$CFG"'"); d=json.load(open(p)) if os.path.exists(p) else {}; print("canon2_sessions=", len(d))'
echo "[collect] Server sessions (filtered to canon2):"
colab --config "$CFG" sessions || true
echo "[collect] CU AFTER:"
colab usage | tee "$DL_DIR/cu_after.txt" || true
echo "COLLECT_AND_STOP_DONE"
