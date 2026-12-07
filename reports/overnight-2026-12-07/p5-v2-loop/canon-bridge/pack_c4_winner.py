import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

WORK = Path("/content/canon")
REPO = WORK / "repo"
BUNDLE = WORK / "bundle-v5"
SCRIPTS = REPO / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts"
C4_ROOT = WORK / "eval_c4"
WIN_DIR = C4_ROOT / "c4-R1-lam035"
ONNX_DIR = WIN_DIR / "onnx"
G2_JSON = WIN_DIR / "gate2_fast_matmul" / "summary.json"
G1_JSON = WIN_DIR / "gate1_matmul.json"
PACK_DIR = WIN_DIR / "winner_pack"
EXPORT_DIR = WORK / "export_parts"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    t0 = time.time()
    assert (ONNX_DIR / "model-int8-matmul.onnx").is_file(), "Missing model-int8-matmul.onnx"
    assert G2_JSON.is_file(), "Missing gate2 summary.json"

    env = os.environ.copy()
    env["PYTHONPATH"] = f"{REPO}:{SCRIPTS}"
    env["ORT_NUM_THREADS"] = "6"
    env["TRAFFIC_RAG_RERANKER_THREADS"] = "6"

    if not G1_JSON.is_file():
        print("Running eval_gate1.py on c4-R1-lam035/onnx/model-int8-matmul.onnx (threads=6)...", flush=True)
        subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPTS / "eval_gate1.py"),
                "--run-id",
                "c4-R1-lam035-matmul",
                "--onnx",
                str(ONNX_DIR / "model-int8-matmul.onnx"),
                "--tokenizer-dir",
                str(ONNX_DIR),
                "--bundle",
                str(BUNDLE),
                "--threads",
                "6",
                "--output",
                str(G1_JSON),
            ],
            cwd=str(REPO),
            env=env,
            check=True,
        )
    print(f"Gate 1 ready in {time.time() - t0:.1f}s", flush=True)

    g1 = json.loads(G1_JSON.read_text(encoding="utf-8"))
    g2 = json.loads(G2_JSON.read_text(encoding="utf-8"))

    if PACK_DIR.exists():
        shutil.rmtree(PACK_DIR)
    PACK_DIR.mkdir(parents=True, exist_ok=True)

    shutil.copy2(ONNX_DIR / "model-int8-matmul.onnx", PACK_DIR / "model-int8.onnx")
    tok_files = [
        "config.json",
        "sentencepiece.bpe.model",
        "special_tokens_map.json",
        "tokenizer.json",
        "tokenizer_config.json",
    ]
    for fn in tok_files:
        src = ONNX_DIR / fn
        if src.is_file():
            shutil.copy2(src, PACK_DIR / fn)

    shutil.copy2(G1_JSON, PACK_DIR / "gate1_report.json")
    shutil.copy2(G2_JSON, PACK_DIR / "gate2_report.json")

    tracked = [
        "config.json",
        "model-int8.onnx",
        "sentencepiece.bpe.model",
        "special_tokens_map.json",
        "tokenizer.json",
        "tokenizer_config.json",
        "gate1_report.json",
        "gate2_report.json",
    ]
    manifest = {
        "schema_version": "model-manifest-v1",
        "model_id": "legal-reranker-c4-R1-lam035-matmul-int8",
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model_file": "model-int8.onnx",
        "source_onnx_file": "model-int8-matmul.onnx",
        "quantization": "dynamic_qint8_per_channel_matmul_pre_processed",
        "source_checkpoint": "c4-R1-lam035 (0.65 * Canonical_FP32 + 0.35 * R1_warmstart)",
        "teacher_model": "Canonical-FP32 + BAAI/bge-reranker-v2-m3",
        "gate1_pass": g1.get("gate1_pass"),
        "gate1_macro": g1.get("macro"),
        "gate2_observed": g2.get("gate2", {}).get("observed"),
        "gate2_checks": g2.get("gate2", {}).get("checks"),
        "locked_test_read": False,
        "model_promoted": False,
        "test_open_authorized": False,
        "tokenizer_files": [f for f in tok_files if (PACK_DIR / f).is_file()],
        "files": [
            {
                "path": fname,
                "sha256": sha256_file(PACK_DIR / fname),
                "size_bytes": (PACK_DIR / fname).stat().st_size,
            }
            for fname in tracked
            if (PACK_DIR / fname).is_file()
        ],
    }
    (PACK_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    vid = "c4-R1-lam035-matmul"
    zpath = EXPORT_DIR / f"{vid}_winner.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fn in tracked + ["MANIFEST.json"]:
            fp = PACK_DIR / fn
            if fp.is_file():
                zf.write(fp, fn)

    data = zpath.read_bytes()
    chunk = 25 * 1024 * 1024
    parts = []
    for i in range(0, len(data), chunk):
        pname = f"{vid}_winner.part{len(parts):03d}"
        (EXPORT_DIR / pname).write_bytes(data[i : i + chunk])
        parts.append(pname)
    zpath.unlink()

    parts_meta = {
        "variant_id": vid,
        "zip_sha256": hashlib.sha256(data).hexdigest(),
        "zip_size": len(data),
        "parts": parts,
    }
    (EXPORT_DIR / f"{vid}_winner.parts.json").write_text(json.dumps(parts_meta, indent=2) + "\n", encoding="utf-8")

    # Also build a compact c4_reports.zip with all gate2 summaries + log
    rep_zip = EXPORT_DIR / "c4_reports.zip"
    with zipfile.ZipFile(rep_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if Path("/content/c4_driver.log").is_file():
            zf.write("/content/c4_driver.log", "c4_driver.log")
        for p in sorted(C4_ROOT.rglob("*.json")):
            zf.write(p, p.relative_to(WORK).as_posix())

    print("PACK_COMPLETE", json.dumps(parts_meta), flush=True)


if __name__ == "__main__":
    main()
