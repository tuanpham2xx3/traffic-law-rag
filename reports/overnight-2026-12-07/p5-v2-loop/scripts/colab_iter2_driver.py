"""Colab VM driver for Iter 2: unpack, preflight, score replay, train R1-R3, and pack results."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["PYTHONUNBUFFERED"] = "1"
sys.dont_write_bytecode = True


def run_streamed(cmd: list[str]) -> None:
    print("RUN:", " ".join(cmd), flush=True)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="", flush=True)
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"Command exited {rc}: {' '.join(cmd)}")


def unpack_payload() -> None:
    work = Path("/content/iter2")
    if (work / "bundle-v5" / "manifest.json").is_file():
        print("Payload already unpacked.", flush=True)
        return
    work.mkdir(parents=True, exist_ok=True)
    meta = json.loads(Path("/content/p5_v2_payload.parts.json").read_text(encoding="utf-8"))
    zip_path = work / "p5_v2_payload.zip"
    with zip_path.open("wb") as out:
        for p in meta["parts"]:
            out.write(Path("/content", p).read_bytes())
    actual_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    assert actual_sha == meta["sha256"], f"zip sha mismatch: {actual_sha} != {meta['sha256']}"
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(work)
    zip_path.unlink()
    print("Unpacked payload to", work, flush=True)


def pack_results() -> None:
    runs_dir = Path("/content/iter2/runs")
    out_dir = Path("/content/iter2/export_parts")
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Pack all JSON/JSONL summaries + replay cache
    rep_zip = out_dir / "iter2_reports.zip"
    with zipfile.ZipFile(rep_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in (
            Path("/content/iter2/gpu-preflight.json"),
            Path("/content/iter2/step0_replay/replay_step0_summary.json"),
            Path("/content/iter2/step0_replay/runtime_replay_scored.jsonl"),
        ):
            if f.is_file():
                zf.write(f, f.relative_to("/content/iter2").as_posix())
        for p in sorted(runs_dir.rglob("*")):
            if p.is_file() and p.suffix in {".json", ".jsonl"}:
                zf.write(p, p.relative_to("/content/iter2").as_posix())
    print("Packed reports:", rep_zip, "MB=", round(rep_zip.stat().st_size / (1024 * 1024), 2), flush=True)

    # 2. Pack checkpoints that pass strict Gate 1 (or top 3 by nDCG@10 if <=3 pass)
    summaries = []
    for sp in sorted(runs_dir.glob("*/*/summary.json")):
        s = json.loads(sp.read_text(encoding="utf-8"))
        s["_run_dir"] = sp.parent
        summaries.append(s)
    passing = [s for s in summaries if s.get("strict_promotion_gate_pass")]
    if not passing:
        passing = sorted(summaries, key=lambda s: -float(s["macro"]["ndcg10"]))[:2]
    else:
        passing = sorted(passing, key=lambda s: (-float(s["macro"]["mrr10"]), -float(s["macro"]["ndcg10"])))[:4]

    manifest = []
    for s in passing:
        rid = s["run_id"]
        ckpt_dir = s["_run_dir"] / "checkpoint"
        zpath = out_dir / f"{rid}.zip"
        with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for p in sorted(ckpt_dir.rglob("*")):
                if p.is_file():
                    zf.write(p, p.relative_to(ckpt_dir).as_posix())
        data = zpath.read_bytes()
        parts = []
        chunk = 25 * 1024 * 1024
        for i in range(0, len(data), chunk):
            pname = f"{rid}.part{len(parts):03d}"
            (out_dir / pname).write_bytes(data[i : i + chunk])
            parts.append(pname)
        meta = {"run_id": rid, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "parts": parts}
        (out_dir / f"{rid}.parts.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        zpath.unlink()
        manifest.append(meta)
        print(f"Packed checkpoint {rid}: {len(parts)} parts, sha256={meta['sha256']}", flush=True)

    (out_dir / "export_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    unpack_payload()
    work = Path("/content/iter2")
    bundle = work / "bundle-v5"

    if not (work / "gpu-preflight.json").is_file():
        run_streamed(
            [
                sys.executable,
                "-B",
                str(bundle / "train431_learning_curve.py"),
                "--bundle",
                str(bundle),
                "--output",
                str(work / "gpu-preflight.json"),
                "--action",
                "gpu-preflight",
            ]
        )

    if not (work / "step0_replay" / "replay_step0_summary.json").is_file():
        run_streamed(
            [
                sys.executable,
                "-B",
                "/content/colab_iter2_score_replay.py",
                "--bundle",
                str(bundle),
                "--replay",
                str(work / "data" / "runtime_replay_420.jsonl"),
                "--out-cache",
                str(work / "step0_replay" / "runtime_replay_scored.jsonl"),
                "--out-summary",
                str(work / "step0_replay" / "replay_step0_summary.json"),
            ]
        )

    configs = [
        {
            "run_name": "R1_teacher_replay",
            "epochs": "2",
            "lr": "2e-5",
            "freeze_layers": "0",
            "s431_anch": "0.05",
            "replay_anch": "0.05",
            "replay_teacher_mix": "0.95",
            "runtime_s431_weight": "1.2",
        },
        {
            "run_name": "R2_balanced_freeze2",
            "epochs": "2",
            "lr": "1.5e-5",
            "freeze_layers": "2",
            "s431_anch": "0.12",
            "replay_anch": "0.12",
            "replay_teacher_mix": "0.85",
            "runtime_s431_weight": "1.5",
        },
        {
            "run_name": "R3_pure_distill_3ep",
            "epochs": "3",
            "lr": "2.5e-5",
            "freeze_layers": "0",
            "s431_anch": "0.03",
            "replay_anch": "0.02",
            "replay_teacher_mix": "1.00",
            "runtime_s431_weight": "1.5",
        },
    ]

    for cfg in configs:
        out_run = work / "runs" / cfg["run_name"]
        if (out_run / f"{cfg['run_name']}_summary.json").is_file():
            print("Skipping completed", cfg["run_name"], flush=True)
            continue
        run_streamed(
            [
                sys.executable,
                "-B",
                "/content/colab_iter2_train.py",
                "--run-name",
                cfg["run_name"],
                "--bundle",
                str(bundle),
                "--s431-cache",
                str(work / "data" / "train431_teacher_cache.jsonl"),
                "--s431-summary",
                str(work / "data" / "step0_summary.json"),
                "--replay-cache",
                str(work / "step0_replay" / "runtime_replay_scored.jsonl"),
                "--replay-summary",
                str(work / "step0_replay" / "replay_step0_summary.json"),
                "--output",
                str(out_run),
                "--epochs",
                cfg["epochs"],
                "--lr",
                cfg["lr"],
                "--freeze-layers",
                cfg["freeze_layers"],
                "--s431-anch",
                cfg["s431_anch"],
                "--replay-anch",
                cfg["replay_anch"],
                "--replay-teacher-mix",
                cfg["replay_teacher_mix"],
                "--runtime-s431-weight",
                cfg["runtime_s431_weight"],
            ]
        )

    pack_results()


if __name__ == "__main__":
    main()
