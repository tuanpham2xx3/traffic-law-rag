#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/canon-sessions.json"
SESS="p5-canon"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/canon-bridge"
DL_DIR="$BASE/extracted_c4"
WIN_DIR="$BASE/winner-onnx"
mkdir -p "$DL_DIR" "$WIN_DIR"

retry_download() {
  local src="$1"
  local dst="$2"
  local attempt
  for attempt in 1 2 3 4; do
    if timeout 300 colab --config "$CFG" download -s "$SESS" "$src" "$dst"; then
      return 0
    fi
    echo "[canon-collect] retry $attempt failed for $src -> $dst"
    sleep 3
  done
  echo "[canon-collect] ERROR: failed to download $src"
  return 1
}

retry_download "/content/canon/export_parts/c4-R1-lam035-matmul_winner.parts.json" "$DL_DIR/c4-R1-lam035-matmul_winner.parts.json"
retry_download "/content/canon/export_parts/c4_reports.zip" "$DL_DIR/c4_reports.zip"

PARTS=$(python3 -c 'import json,sys; m=json.load(open(sys.argv[1])); print("\n".join(m["parts"]))' "$DL_DIR/c4-R1-lam035-matmul_winner.parts.json")
for p in $PARTS; do
  echo "[canon-collect] Downloading $p..."
  retry_download "/content/canon/export_parts/$p" "$DL_DIR/$p"
done

python3 - "$DL_DIR" "$WIN_DIR" <<'PYEOF'
import hashlib, json, sys, zipfile
from pathlib import Path

dl_dir = Path(sys.argv[1])
win_dir = Path(sys.argv[2])
meta = json.loads((dl_dir / "c4-R1-lam035-matmul_winner.parts.json").read_text(encoding="utf-8"))
zpath = dl_dir / "c4-R1-lam035-matmul_winner.zip"
with zpath.open("wb") as out:
    for part in meta["parts"]:
        out.write((dl_dir / part).read_bytes())

actual_sha = hashlib.sha256(zpath.read_bytes()).hexdigest()
assert actual_sha == meta["zip_sha256"], f"zip sha mismatch: {actual_sha} != {meta['zip_sha256']}"
assert zpath.stat().st_size == meta["zip_size"], f"zip size mismatch"

with zipfile.ZipFile(zpath, "r") as zf:
    zf.extractall(win_dir)

manifest = json.loads((win_dir / "MANIFEST.json").read_text(encoding="utf-8"))
for entry in manifest["files"]:
    fp = win_dir / entry["path"]
    assert fp.is_file(), f"Missing extracted file: {fp}"
    h = hashlib.sha256()
    with fp.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    assert h.hexdigest() == entry["sha256"], f"SHA mismatch for {entry['path']}"
    assert fp.stat().st_size == entry["size_bytes"], f"Size mismatch for {entry['path']}"

with zipfile.ZipFile(dl_dir / "c4_reports.zip", "r") as zf:
    zf.extractall(dl_dir / "c4_reports")

print("VERIFIED_WINNER_ONNX_FILES:", len(manifest["files"]))
PYEOF

echo "[canon-collect] Stopping p5-canon..."
colab --config "$CFG" stop -s "$SESS" || true
python3 -c 'import json, os; p=os.path.expanduser("'"$CFG"'"); d=json.load(open(p)) if os.path.exists(p) else {}; print("canon_sessions_count=", len(d))'
colab --config "$CFG" sessions || true
colab usage || true
echo "ALL_DONE"
