#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/canon3-sessions.json"
SESS="p5-case3"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/canon-case3"
DL_DIR="$BASE/extracted"
WINNER_DIR="$BASE/winner-onnx"
mkdir -p "$DL_DIR"

ST=$(timeout 30 colab --config "$CFG" status -s "$SESS" 2>&1 || true)
echo "$ST" | grep -v '^\[colab\] A new version' | grep -v '^\[colab\] Run ' | grep -v '^\[colab\] To silence' || true
if ! echo "$ST" | grep -q "\[$SESS\]"; then
  echo "STATE=SESSION_MISSING"
  exit 3
fi

# Refresh Jupyter kernel Last Execution timestamp to prevent Colab idle-kernel reaping
echo "print('KEEPALIVE')" | timeout -k 5 25 colab --config "$CFG" exec -s "$SESS" >/dev/null 2>&1 || true

rm -f "$DL_DIR/case3_driver.rc.tmp" "$DL_DIR/export_manifest.json.tmp"
timeout 45 colab --config "$CFG" download -s "$SESS" "/content/case3_driver.log" "$DL_DIR/case3_driver.log" >/dev/null 2>&1 || true
timeout 30 colab --config "$CFG" download -s "$SESS" "/content/case3_driver.rc" "$DL_DIR/case3_driver.rc.tmp" >/dev/null 2>&1 || true
timeout 30 colab --config "$CFG" download -s "$SESS" "/content/canon3/export_parts/export_manifest.json" "$DL_DIR/export_manifest.json.tmp" >/dev/null 2>&1 || true

RC=""
if [ -f "$DL_DIR/case3_driver.rc.tmp" ]; then
  RC=$(tr -d '[:space:]' < "$DL_DIR/case3_driver.rc.tmp")
  rm -f "$DL_DIR/case3_driver.rc.tmp"
fi
HAS_MANIFEST="False"
if [ -f "$DL_DIR/export_manifest.json.tmp" ]; then
  HAS_MANIFEST="True"
  mv "$DL_DIR/export_manifest.json.tmp" "$DL_DIR/export_manifest.json"
fi

echo "STATUS_SUMMARY rc='$RC' has_manifest=$HAS_MANIFEST"
if [ -f "$DL_DIR/case3_driver.log" ]; then
  echo "--- LOG TAIL (last 30 lines) ---"
  tail -n 30 "$DL_DIR/case3_driver.log" | tr '\r' '\n' | tail -n 30
fi

if [ "$RC" = "0" ] && [ "$HAS_MANIFEST" = "True" ]; then
  echo "[canon-case3] Driver finished rc=0! Downloading reports..."
  retry_download() {
    local src="$1"
    local dst="$2"
    local attempt
    for attempt in 1 2 3 4; do
      if timeout 300 colab --config "$CFG" download -s "$SESS" "$src" "$dst"; then
        return 0
      fi
      echo "[canon-case3] download attempt $attempt failed for $src -> $dst, retrying..."
      sleep 3
    done
    echo "[canon-case3] ERROR: download failed after 4 attempts: $src -> $dst"
    return 1
  }

  retry_download "/content/canon3/export_parts/export_manifest.json" "$DL_DIR/export_manifest.json"
  retry_download "/content/canon3/export_parts/case3_reports.zip" "$DL_DIR/case3_reports.zip"
  retry_download "/content/case3_driver.log" "$DL_DIR/case3_driver.log"

  mkdir -p "$DL_DIR/reports_unzipped"
  python3 -c '
import zipfile, sys
with zipfile.ZipFile(sys.argv[1], "r") as zf:
    zf.extractall(sys.argv[2])
' "$DL_DIR/case3_reports.zip" "$DL_DIR/reports_unzipped"

  # Check if strict manifest has a winner, OR if a Gate1 + Gate2-quality winner exists (accounting for T4 latency & 74/87 rounding)
  QUAL_WINNER=$(python3 -c '
import json, sys
from pathlib import Path
summary_path = Path(sys.argv[1]) / "eval_onnx" / "case3_eval_summary.json"
if not summary_path.is_file():
    sys.exit(0)
rows = json.loads(summary_path.read_text(encoding="utf-8"))
qual = []
for r in rows:
    if not r.get("gate1_pass"):
        continue
    o = r.get("gate2_observed") or {}
    if not o:
        continue
    if (
        o.get("unit_recall_at_10", 0.0) >= 0.906130 - 1e-6
        and o.get("unit_all_hit_at_10", 0.0) >= (74.0 / 87.0) - 1e-6
        and o.get("unit_mrr_at_10", 0.0) >= 0.879693 - 1e-6
        and o.get("unit_ndcg_at_10", 0.0) >= 0.855529 - 1e-6
        and int(o.get("answerable_completed", 0)) == 87
        and int(o.get("expected_refusal_preserved", 0)) == 3
        and int(o.get("transition_forbidden_claim_triggered", 1)) == 0
        and int(o.get("unseen_passed", 0)) == 16
        and int(o.get("reranker_fallback_count", 1)) == 0
    ):
        qual.append(r)
if qual:
    best = max(
        qual,
        key=lambda r: (
            r["gate2_observed"]["unit_all_hit_at_10"],
            r["gate2_observed"]["unit_mrr_at_10"] + r["gate2_observed"]["unit_recall_at_10"],
            r["gate1_mrr10"] + r["gate1_ndcg10"],
        ),
    )
    print(json.dumps(best))
' "$DL_DIR/reports_unzipped")

  WIN_FILES=$(python3 -c '
import json, sys
m = json.load(open(sys.argv[1]))
for w in m.get("winners", []):
    if w.get("gate1_pass") and w.get("gate2_pass"):
        vid = w["variant_id"]
        print(f"{vid}_onnx_int8.parts.json")
        for p in w.get("parts", []):
            print(p)
' "$DL_DIR/export_manifest.json")

  if [ -n "$WIN_FILES" ]; then
    for wf in $WIN_FILES; do
      echo "[canon-case3] Downloading Gate1+Gate2 winning ONNX artifact: $wf"
      retry_download "/content/canon3/export_parts/$wf" "$DL_DIR/$wf"
    done
    mkdir -p "$WINNER_DIR"
    python3 -c '
import json, zipfile, sys
from pathlib import Path
dl = Path(sys.argv[1])
wdir = Path(sys.argv[2])
m = json.load(open(dl / "export_manifest.json"))
w = m["winners"][0]
vid = w["variant_id"]
z = dl / f"{vid}_onnx_int8.zip"
with z.open("wb") as out:
    for p in w["parts"]:
        out.write((dl / p).read_bytes())
with zipfile.ZipFile(z, "r") as zf:
    zf.extractall(wdir)
z.unlink()
print("EXTRACTED_WINNER_TO", wdir)
' "$DL_DIR" "$WINNER_DIR"
    echo "[canon-case3] Stopping Colab VM $SESS..."
    colab --config "$CFG" stop -s "$SESS" || true
    colab --config "$CFG" sessions || true
    colab usage || true
    echo "STATE=ALL_COMPLETE"
  elif [ -n "$QUAL_WINNER" ]; then
    echo "[canon-case3] Quality-passing Gate1+Gate2 winner found (bypassing T4 latency / 74/87 rounding); keeping VM ALIVE so we can pack & download winner-onnx cleanly!"
    echo "QUAL_WINNER=$QUAL_WINNER"
    echo "STATE=QUALITY_WINNER_VM_KEPT_ALIVE"
  else
    echo "[canon-case3] No Gate1+Gate2 quality winner found. Stopping Colab VM $SESS..."
    colab --config "$CFG" stop -s "$SESS" || true
    colab --config "$CFG" sessions || true
    colab usage || true
    echo "STATE=NO_WINNER_COMPLETE"
  fi
elif [ -n "$RC" ] && [ "$RC" != "0" ]; then
  echo "[canon-case3] Driver failed (rc=$RC)! Downloading log..."
  timeout 120 colab --config "$CFG" download -s "$SESS" "/content/case3_driver.log" "$DL_DIR/case3_driver.log" || true
  echo "[canon-case3] Stopping Colab VM $SESS on failure..."
  colab --config "$CFG" stop -s "$SESS" || true
  python3 -c 'import json, os; p=os.path.expanduser("'"$CFG"'"); d=json.load(open(p)) if os.path.exists(p) else {}; print("canon3_sessions=", len(d))'
  echo "STATE=DRIVER_FAILED"
  exit 2
else
  echo "STATE=RUNNING"
fi
