from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import subprocess
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

WORK = Path("/content/canon2")
WIN_ID = "case2-Case2A_HighAnchor_2xS431-ep2-lam100"
ONNX_DIR = WORK / "eval_onnx" / WIN_ID / "onnx"
GATE2_DIR = WORK / "eval_onnx" / WIN_ID / "gate2_matmul"
OUT_DIR = WORK / "export_parts"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def kill_running_driver() -> None:
    for pat in ("quantize_onnx.py", "eval_gate2.py", "colab_case2_driver.py"):
        subprocess.run(["pkill", "-TERM", "-f", pat], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    for pat in ("quantize_onnx.py", "eval_gate2.py", "colab_case2_driver.py"):
        subprocess.run(["pkill", "-KILL", "-f", pat], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("TERMINATED_BACKGROUND_DRIVER", flush=True)


def main() -> None:
    kill_running_driver()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    src_onnx = ONNX_DIR / "model-int8-matmul.onnx"
    assert src_onnx.is_file(), f"Missing {src_onnx}"
    assert (ONNX_DIR / "onnx_export_report.json").is_file(), "Missing onnx_export_report.json"
    assert (GATE2_DIR / "summary.json").is_file(), "Missing gate2 summary.json"

    final_int8 = ONNX_DIR / "model-int8.onnx"
    shutil.copy2(src_onnx, final_int8)

    tracked = [
        "config.json",
        "model-int8.onnx",
        "sentencepiece.bpe.model",
        "special_tokens_map.json",
        "tokenizer.json",
        "tokenizer_config.json",
    ]
    for fname in tracked:
        assert (ONNX_DIR / fname).is_file(), f"Missing {ONNX_DIR / fname}"

    manifest = {
        "schema_version": "model-manifest-v1",
        "model_id": f"legal-reranker-{WIN_ID}-matmul-int8",
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model_file": "model-int8.onnx",
        "quantization": "dynamic_qint8_per_channel_matmul_pre_processed",
        "source_checkpoint": WIN_ID,
        "teacher_model": "Canonical-FP32 + BAAI/bge-reranker-v2-m3",
        "locked_test_read": False,
        "model_promoted": False,
        "test_open_authorized": False,
        "tokenizer_files": [f for f in tracked if f != "model-int8.onnx"],
        "files": [
            {
                "path": fname,
                "sha256": sha256_file(ONNX_DIR / fname),
                "size_bytes": (ONNX_DIR / fname).stat().st_size,
            }
            for fname in tracked
        ],
    }
    (ONNX_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # Pack winner ONNX bundle (including Gate 1 & Gate 2 JSON reports)
    win_zip = OUT_DIR / "winner_onnx.zip"
    if win_zip.exists():
        win_zip.unlink()
    print("PACKING_WINNER_ZIP...", flush=True)
    with zipfile.ZipFile(win_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname in tracked + ["MANIFEST.json", "onnx_export_report.json"]:
            print(f"  adding {fname}", flush=True)
            zf.write(ONNX_DIR / fname, fname)
        zf.write(GATE2_DIR / "summary.json", "gate2_summary.json")
    print("SPLITTING_WINNER_ZIP...", flush=True)

    data = win_zip.read_bytes()
    chunk = 25 * 1024 * 1024
    parts = []
    for i in range(0, len(data), chunk):
        pname = f"winner_onnx.part{len(parts):03d}"
        (OUT_DIR / pname).write_bytes(data[i : i + chunk])
        parts.append(pname)
    parts_meta = {
        "variant_id": f"{WIN_ID}-matmul",
        "sha256": hashlib.sha256(data).hexdigest(),
        "size": len(data),
        "parts": parts,
        "model_int8_sha256": sha256_file(final_int8),
    }
    (OUT_DIR / "winner_onnx.parts.json").write_text(json.dumps(parts_meta, indent=2) + "\n", encoding="utf-8")
    win_zip.unlink()

    # Pack lightweight reports
    rep_zip = OUT_DIR / "case2_reports.zip"
    with zipfile.ZipFile(rep_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in (
            WORK / "gpu-preflight.json",
            WORK / "canonical_fp32" / "canonical_fp32_meta.json",
            WORK / "step0" / "s431_step0_summary.json",
            WORK / "step0" / "replay_step0_summary.json",
            WORK / "wiseft_soup" / "wiseft_val70_results.json",
            Path("/content/case2_driver.log"),
        ):
            if f.is_file():
                arc = f.name if f.parent == Path("/content") else f.relative_to(WORK).as_posix()
                zf.write(f, arc)
        for sub in (WORK / "runs", WORK / "eval_onnx"):
            if sub.exists():
                for p in sorted(sub.rglob("*")):
                    if p.is_file() and p.suffix in {".json", ".jsonl", ".md"}:
                        zf.write(p, p.relative_to(WORK).as_posix())

    print("PACK_COMPLETE", json.dumps({"parts_meta": parts_meta, "rep_zip_bytes": rep_zip.stat().st_size}), flush=True)


if __name__ == "__main__":
    main()
