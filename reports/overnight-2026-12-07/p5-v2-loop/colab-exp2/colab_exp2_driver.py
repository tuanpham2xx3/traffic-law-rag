"""Master Colab VM driver for p5-colab-exp2: unpack, score replay, train E1/E2 (+ conditional E3), soup, ONNX INT8, Gate 1 & Gate 2."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["PYTHONUNBUFFERED"] = "1"
sys.dont_write_bytecode = True


WORK = Path("/content/exp2")
REPO = WORK / "repo"
BUNDLE = REPO / "reports" / "train431-learning-curve-v1" / "01-harness-preflight" / "bundle-v5"
SCRIPTS = REPO / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts"


def run_streamed(cmd: list[str], cwd: Path | None = None) -> None:
    print("RUN:", " ".join(cmd), flush=True)
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{REPO}:{SCRIPTS}"
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd or WORK),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="", flush=True)
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"Command exited {rc}: {' '.join(cmd)}")


def ensure_deps() -> None:
    needed = []
    for mod, pkg in (
        ("onnx", "onnx"),
        ("onnxruntime", "onnxruntime"),
        ("onnxscript", "onnxscript"),
        ("yaml", "pyyaml"),
        ("psutil", "psutil"),
        ("rank_bm25", "rank-bm25"),
        ("tokenizers", "tokenizers"),
    ):
        try:
            __import__(mod)
        except ImportError:
            needed.append(pkg)
    if needed:
        run_streamed([sys.executable, "-m", "pip", "install", "-q", *needed])


def ensure_base_model() -> None:
    base_st = BUNDLE / "base-model" / "model.safetensors"
    expected = "5daeca2481a76b5976a2bdc32f0a78532b6716da4f8cd3ff59460ef8d2f359b4"
    if base_st.is_file() and hashlib.sha256(base_st.read_bytes()).hexdigest() == expected:
        return
    import urllib.request
    base_st.parent.mkdir(parents=True, exist_ok=True)
    url = "https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1/resolve/1427fd652930e4ba29e8149678df786c240d8825/model.safetensors"
    print("Downloading pinned base-model/model.safetensors on Colab VM...", flush=True)
    urllib.request.urlretrieve(url, base_st)
    actual = hashlib.sha256(base_st.read_bytes()).hexdigest()
    assert actual == expected, f"base-model sha mismatch: {actual} != {expected}"
    print("Verified base-model/model.safetensors sha256:", actual, flush=True)


def unpack_payload() -> None:
    if (BUNDLE / "manifest.json").is_file() and (WORK / "scripts" / "colab_exp2_train.py").is_file():
        ensure_base_model()
        print("Payload already unpacked.", flush=True)
        return
    WORK.mkdir(parents=True, exist_ok=True)
    meta = json.loads(Path("/content/p5_exp2_payload.parts.json").read_text(encoding="utf-8"))
    zip_path = WORK / "p5_exp2_payload.zip"
    with zip_path.open("wb") as out:
        for p in meta["parts"]:
            out.write(Path("/content", p).read_bytes())
    actual_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    assert actual_sha == meta["sha256"], f"zip sha mismatch: {actual_sha} != {meta['sha256']}"
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(WORK)
    zip_path.unlink()
    ensure_base_model()
    print("Unpacked exp2 payload to", WORK, flush=True)


def ensure_r1_warmstart() -> None:
    r1_dir = WORK / "r1_warmstart"
    if (r1_dir / "model.safetensors").is_file():
        print("r1_warmstart already present.", flush=True)
        return
    r1_out = WORK / "r1_warmstart_run"
    r1_ckpt = r1_out / "R1_teacher_replay-epoch2" / "checkpoint"
    if not (r1_ckpt / "model.safetensors").is_file():
        print("Rebuilding R1_teacher_replay-epoch2 warmstart on Colab GPU...", flush=True)
        run_streamed(
            [
                sys.executable,
                "-B",
                str(SCRIPTS / "colab_iter2_train.py"),
                "--run-name", "R1_teacher_replay",
                "--bundle", str(BUNDLE),
                "--s431-cache", str(WORK / "data" / "train431_teacher_cache.jsonl"),
                "--s431-summary", str(WORK / "data" / "step0_summary.json"),
                "--replay-cache", str(WORK / "data" / "iter2_runtime_replay_scored.jsonl"),
                "--replay-summary", str(WORK / "data" / "iter2_replay_step0_summary.json"),
                "--output", str(r1_out),
                "--epochs", "2",
                "--lr", "2e-5",
                "--freeze-layers", "0",
                "--s431-anch", "0.05",
                "--replay-anch", "0.05",
                "--replay-teacher-mix", "0.95",
                "--runtime-s431-weight", "1.2",
            ]
        )
    if r1_dir.exists() or r1_dir.is_symlink():
        if r1_dir.is_symlink():
            r1_dir.unlink()
        else:
            shutil.rmtree(r1_dir)
    os.symlink(str(r1_ckpt), str(r1_dir))
    print("Verified r1_warmstart ready at", r1_dir, flush=True)


def run_train(cfg: dict[str, str]) -> None:
    out_run = WORK / "runs" / cfg["run_name"]
    if (out_run / f"{cfg['run_name']}_summary.json").is_file():
        print("Skipping completed", cfg["run_name"], flush=True)
        return
    cmd = [
        sys.executable,
        "-B",
        str(WORK / "scripts" / "colab_exp2_train.py"),
        "--run-name", cfg["run_name"],
        "--bundle", str(BUNDLE),
        "--init-model", cfg["init_model"],
        "--s431-cache", str(WORK / "data" / "train431_teacher_cache.jsonl"),
        "--s431-summary", str(WORK / "data" / "step0_summary.json"),
        "--replay-cache", str(WORK / "step0_replay" / "runtime_replay_920_scored.jsonl"),
        "--replay-summary", str(WORK / "step0_replay" / "replay_step0_summary.json"),
        "--output", str(out_run),
        "--epochs", cfg["epochs"],
        "--lr", cfg["lr"],
        "--freeze-layers", cfg.get("freeze_layers", "0"),
        "--s431-anch", cfg["s431_anch"],
        "--replay-anch", cfg["replay_anch"],
        "--canon-weight", cfg["canon_weight"],
        "--replay-weight", cfg["replay_weight"],
        "--runtime-s431-weight", cfg.get("runtime_s431_weight", "1.3"),
        "--target-std-mode", cfg.get("target_std_mode", "canon"),
        "--kl-temp", cfg.get("kl_temp", "1.5"),
        "--canon-pair-weight", cfg.get("canon_pair_weight", "0.0"),
        "--replay-repeat", cfg.get("replay_repeat", "1"),
    ]
    if cfg.get("no_base_anchor") == "1":
        cmd.append("--no-base-anchor")
    run_streamed(cmd)


def pack_outputs() -> None:
    export_dir = WORK / "export_parts"
    if export_dir.exists():
        shutil.rmtree(export_dir)
    export_dir.mkdir(parents=True, exist_ok=True)

    rep_zip = export_dir / "exp2_reports.zip"
    with zipfile.ZipFile(rep_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in (
            WORK / "gpu-preflight.json",
            WORK / "step0_replay" / "replay_step0_summary.json",
        ):
            if f.is_file():
                zf.write(f, f.relative_to(WORK).as_posix())
        for root_dir in (WORK / "runs", WORK / "reports", WORK / "gate2"):
            if not root_dir.is_dir():
                continue
            for p in sorted(root_dir.rglob("*")):
                if p.is_file() and p.suffix in {".json", ".jsonl", ".md"}:
                    zf.write(p, p.relative_to(WORK).as_posix())
        # Include Gate 1 ONNX reports (not raw .onnx binaries)
        for p in sorted((WORK / "onnx").rglob("*.json")):
            zf.write(p, p.relative_to(WORK).as_posix())

    print("Packed exp2_reports.zip MB=", round(rep_zip.stat().st_size / (1024 * 1024), 2), flush=True)

    eval_sum_path = WORK / "reports" / "exp2_eval_summary.json"
    winner_manifest: dict = {"winners": []}
    if eval_sum_path.is_file():
        eval_sum = json.loads(eval_sum_path.read_text(encoding="utf-8"))
        winners = [r for r in eval_sum.get("evaluated", []) if r.get("gate1_int8_pass") and r.get("gate2_pass")]
        if winners:
            best = max(
                winners,
                key=lambda r: (
                    r["gate2"]["observed"]["unit_mrr_at_10"] + r["gate2"]["observed"]["unit_recall_at_10"],
                    r["gate1_mrr10"] + r["gate1_ndcg10"],
                ),
            )
            wid = best["id"]
            onnx_dir = WORK / "onnx" / wid
            zpath = export_dir / f"winner_{wid}.zip"
            with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for p in sorted(onnx_dir.iterdir()):
                    if p.is_file() and p.name != "model-fp32.onnx":
                        zf.write(p, p.name)
            data = zpath.read_bytes()
            parts = []
            chunk = 5 * 1024 * 1024
            for i in range(0, len(data), chunk):
                pname = f"winner_{wid}.part{len(parts):03d}"
                (export_dir / pname).write_bytes(data[i : i + chunk])
                parts.append(pname)
            zpath.unlink()
            winner_manifest["winners"].append(
                {
                    "id": wid,
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "size": len(data),
                    "parts": parts,
                    "onnx_sha256": best["onnx_sha256"],
                }
            )
            print(f"Packed WINNING ONNX INT8 {wid}: {len(parts)} parts", flush=True)

    (export_dir / "export_manifest.json").write_text(json.dumps(winner_manifest, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    stage = os.environ.get("EXP2_STAGE", "all")

    if stage in ("all", "setup"):
        unpack_payload()
        ensure_deps()
        ensure_r1_warmstart()
        run_streamed(
            [
                sys.executable,
                "-B",
                "-c",
                "from tools.eval import run_phase4_final_benchmark as p4; from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker; cases = p4.load_expanded90_cases(); suite = p4.build_unseen_slang_suite(expanded90_cases=cases); print('GATE2_PREFLIGHT_OK', len(cases), len(suite))",
            ],
            cwd=REPO,
        )

        if not (WORK / "gpu-preflight.json").is_file():
            run_streamed(
                [
                    sys.executable,
                    "-B",
                    str(BUNDLE / "train431_learning_curve.py"),
                    "--bundle", str(BUNDLE),
                    "--output", str(WORK / "gpu-preflight.json"),
                    "--action", "gpu-preflight",
                ]
            )

        if not (WORK / "step0_replay" / "replay_step0_summary.json").is_file():
            run_streamed(
                [
                    sys.executable,
                    "-B",
                    str(WORK / "scripts" / "colab_iter3_score_replay.py"),
                    "--bundle", str(BUNDLE),
                    "--replay", str(WORK / "data" / "runtime_replay_920_canon.jsonl"),
                    "--out-cache", str(WORK / "step0_replay" / "runtime_replay_920_scored.jsonl"),
                    "--out-summary", str(WORK / "step0_replay" / "replay_step0_summary.json"),
                ]
            )

    e1_cfg = {
        "run_name": "E1_base_canon70",
        "init_model": str(BUNDLE / "base-model"),
        "epochs": "2",
        "lr": "2.5e-5",
        "s431_anch": "0.04",
        "replay_anch": "0.01",
        "canon_weight": "0.70",
        "replay_weight": "1.35",
        "runtime_s431_weight": "1.3",
        "target_std_mode": "canon",
        "kl_temp": "1.4",
    }
    e2_configs = [
        {
            "run_name": "E2a_r1warm_canon75",
            "init_model": str(WORK / "r1_warmstart"),
            "epochs": "2",
            "lr": "7e-6",
            "s431_anch": "0.04",
            "replay_anch": "0.01",
            "canon_weight": "0.75",
            "replay_weight": "1.4",
            "runtime_s431_weight": "1.3",
            "target_std_mode": "canon",
            "kl_temp": "1.4",
        },
        {
            "run_name": "E2b_r1warm_canon85_margin",
            "init_model": str(WORK / "r1_warmstart"),
            "epochs": "2",
            "lr": "1e-5",
            "s431_anch": "0.04",
            "replay_anch": "0.005",
            "canon_weight": "0.85",
            "replay_weight": "1.6",
            "runtime_s431_weight": "1.3",
            "target_std_mode": "canon",
            "kl_temp": "1.2",
            "canon_pair_weight": "0.15",
        },
    ]

    if stage in ("all", "train_e1"):
        run_train(e1_cfg)

    if stage in ("all", "train_e2"):
        for cfg in e2_configs:
            run_train(cfg)

    if stage in ("all", "eval_and_e3"):
        run_streamed(
            [
                sys.executable,
                "-B",
                str(WORK / "scripts" / "colab_exp2_soup_and_eval.py"),
                "--work-dir", str(WORK),
                "--run-names",
                "E1_base_canon70",
                "E2a_r1warm_canon75",
                "E2b_r1warm_canon85_margin",
                "--max-gate2", "6",
            ],
            cwd=REPO,
        )

        eval_sum = json.loads((WORK / "reports" / "exp2_eval_summary.json").read_text(encoding="utf-8"))
        if not eval_sum.get("any_both_gates_pass"):
            print("Phase 1 did not clear BOTH Gate 1 + Gate 2 -> launching E3a (mMiniLMv2 canon90 + margin + 2x replay)...", flush=True)
            e3a_cfg = {
                "run_name": "E3a_r1warm_canon90_2x",
                "init_model": str(WORK / "r1_warmstart"),
                "epochs": "2",
                "lr": "1.2e-5",
                "s431_anch": "0.03",
                "replay_anch": "0.0",
                "canon_weight": "0.90",
                "replay_weight": "1.8",
                "runtime_s431_weight": "1.4",
                "target_std_mode": "canon",
                "kl_temp": "1.0",
                "canon_pair_weight": "0.25",
                "replay_repeat": "2",
            }
            run_train(e3a_cfg)
            run_streamed(
                [
                    sys.executable,
                    "-B",
                    str(WORK / "scripts" / "colab_exp2_soup_and_eval.py"),
                    "--work-dir", str(WORK),
                    "--run-names",
                    "E1_base_canon70",
                    "E2a_r1warm_canon75",
                    "E2b_r1warm_canon85_margin",
                    "E3a_r1warm_canon90_2x",
                    "--max-gate2", "12",
                ],
                cwd=REPO,
            )
            eval_sum = json.loads((WORK / "reports" / "exp2_eval_summary.json").read_text(encoding="utf-8"))

        if not eval_sum.get("any_both_gates_pass"):
            print("E3a did not clear BOTH gates -> launching E3b (BAAI/bge-reranker-base)...", flush=True)
            e3b_cfg = {
                "run_name": "E3b_bge_base_dual",
                "init_model": "BAAI/bge-reranker-base",
                "epochs": "2",
                "lr": "1.5e-5",
                "s431_anch": "0.0",
                "replay_anch": "0.0",
                "canon_weight": "0.80",
                "replay_weight": "1.5",
                "runtime_s431_weight": "1.3",
                "target_std_mode": "canon",
                "kl_temp": "1.2",
                "canon_pair_weight": "0.15",
                "no_base_anchor": "1",
            }
            run_train(e3b_cfg)
            run_streamed(
                [
                    sys.executable,
                    "-B",
                    str(WORK / "scripts" / "colab_exp2_soup_and_eval.py"),
                    "--work-dir", str(WORK),
                    "--run-names",
                    "E1_base_canon70",
                    "E2a_r1warm_canon75",
                    "E2b_r1warm_canon85_margin",
                    "E3a_r1warm_canon90_2x",
                    "E3b_bge_base_dual",
                    "--max-gate2", "16",
                ],
                cwd=REPO,
            )

        pack_outputs()


if __name__ == "__main__":
    main()
