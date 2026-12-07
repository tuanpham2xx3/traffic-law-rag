"""Colab VM driver for Iter 3: unpack, GPU preflight, BGE-M3 replay scoring, train 3 dual-teacher configs, ONNX MatMul INT8 export, Gate 1 + Gate 2 eval, and pack lightweight reports."""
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


def run_streamed(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    print("RUN:", " ".join(cmd), flush=True)
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd) if cwd else None,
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


def ensure_packages() -> None:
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


def unpack_payload() -> None:
    work = Path("/content/iter3")
    if not (work / "bundle-v5" / "manifest.json").is_file():
        work.mkdir(parents=True, exist_ok=True)
        lite_meta_path = Path("/content/p5_iter3_lite.parts.json")
        if lite_meta_path.is_file():
            meta = json.loads(lite_meta_path.read_text(encoding="utf-8"))
            zip_path = work / "p5_iter3_lite.zip"
            with zip_path.open("wb") as out:
                for p in meta["parts"]:
                    out.write(Path("/content", p).read_bytes())
            actual_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
            assert actual_sha == meta["sha256"], f"lite zip sha mismatch: {actual_sha} != {meta['sha256']}"
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(work)
            zip_path.unlink()
            print("Unpacked lite payload to", work, flush=True)
        else:
            meta = json.loads(Path("/content/p5_iter3_payload.parts.json").read_text(encoding="utf-8"))
            zip_path = work / "p5_iter3_payload.zip"
            with zip_path.open("wb") as out:
                for p in meta["parts"]:
                    direct = Path("/content", p)
                    if direct.is_file():
                        out.write(direct.read_bytes())
                    else:
                        subs = sorted(Path("/content").glob(f"{p}.s*"))
                        assert subs, f"Missing payload part or subparts for {p}"
                        for sp in subs:
                            out.write(sp.read_bytes())
            actual_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
            assert actual_sha == meta["sha256"], f"zip sha mismatch: {actual_sha} != {meta['sha256']}"
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(work)
            zip_path.unlink()
            print("Unpacked payload to", work, flush=True)

    # Fetch pinned base-model/model.safetensors directly on Colab if omitted from lite payload
    base_weights = work / "bundle-v5" / "base-model" / "model.safetensors"
    expected_base_sha = "5daeca2481a76b5976a2bdc32f0a78532b6716da4f8cd3ff59460ef8d2f359b4"
    if not base_weights.is_file() or hashlib.sha256(base_weights.read_bytes()).hexdigest() != expected_base_sha:
        import shutil
        from huggingface_hub import hf_hub_download

        cfg = json.loads((work / "bundle-v5" / "config.json").read_text(encoding="utf-8"))
        dl = hf_hub_download(
            repo_id=cfg["base_model"],
            filename="model.safetensors",
            revision=cfg["base_model_revision"],
        )
        base_weights.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dl, base_weights)
        actual_base_sha = hashlib.sha256(base_weights.read_bytes()).hexdigest()
        assert actual_base_sha == expected_base_sha, f"base-model sha mismatch: {actual_base_sha}"
        print("Fetched & SHA-verified base-model/model.safetensors on Colab", flush=True)

    # Build r1_warmstart on Colab if omitted from lite payload (~60s on A100)
    r1_dir = work / "r1_warmstart"
    if not (r1_dir / "model.safetensors").is_file():
        r1_out = work / "r1_warmstart_run"
        r1_ckpt = r1_out / "R1_teacher_replay-epoch2" / "checkpoint"
        if not (r1_ckpt / "model.safetensors").is_file():
            run_streamed(
                [
                    sys.executable,
                    "-B",
                    str(work / "scripts" / "colab_iter2_train.py"),
                    "--run-name",
                    "R1_teacher_replay",
                    "--bundle",
                    str(work / "bundle-v5"),
                    "--s431-cache",
                    str(work / "data" / "train431_teacher_cache.jsonl"),
                    "--s431-summary",
                    str(work / "data" / "step0_summary.json"),
                    "--replay-cache",
                    str(work / "data" / "iter2_runtime_replay_scored.jsonl"),
                    "--replay-summary",
                    str(work / "data" / "iter2_replay_step0_summary.json"),
                    "--output",
                    str(r1_out),
                    "--epochs",
                    "2",
                    "--lr",
                    "2e-5",
                    "--freeze-layers",
                    "0",
                    "--s431-anch",
                    "0.05",
                    "--replay-anch",
                    "0.05",
                    "--replay-teacher-mix",
                    "0.95",
                    "--runtime-s431-weight",
                    "1.2",
                ]
            )
        if not r1_dir.exists():
            os.symlink(str(r1_ckpt), str(r1_dir))
        print("Prepared r1_warmstart on Colab:", r1_dir, flush=True)

    repo = work / "repo"
    if not (repo / "traffic_rag" / "__init__.py").is_file() and Path("/content/p5_iter3_eval.zip").is_file():
        repo.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile("/content/p5_iter3_eval.zip", "r") as zf:
            zf.extractall(repo)
        bundle_link = repo / "reports" / "train431-learning-curve-v1" / "01-harness-preflight" / "bundle-v5"
        bundle_link.parent.mkdir(parents=True, exist_ok=True)
        if not bundle_link.exists():
            os.symlink(str(work / "bundle-v5"), str(bundle_link))
        q_script = repo / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts" / "quantize_onnx.py"
        if q_script.is_file():
            q_txt = q_script.read_text(encoding="utf-8")
            if "dynamo=" not in q_txt and "do_constant_folding=True," in q_txt:
                import inspect
                import torch as _torch
                if "dynamo" in inspect.signature(_torch.onnx.export).parameters:
                    q_txt = q_txt.replace("do_constant_folding=True,", "do_constant_folding=True,\n        dynamo=False,")
                    q_script.write_text(q_txt, encoding="utf-8")
                    print("Patched Colab copy of quantize_onnx.py with dynamo=False", flush=True)
        print("Unpacked lightweight eval repo to", repo, flush=True)


def run_onnx_and_gates() -> list[dict]:
    work = Path("/content/iter3")
    repo = work / "repo"
    runs_dir = work / "runs"
    eval_root = work / "eval_onnx"
    eval_root.mkdir(parents=True, exist_ok=True)

    summaries = []
    for sp in sorted(runs_dir.glob("*/*/summary.json")):
        s = json.loads(sp.read_text(encoding="utf-8"))
        s["_run_dir"] = sp.parent
        summaries.append(s)

    # Select best Gate-1 passing epoch (plus latest epoch if different) per config
    by_cfg: dict[str, list[dict]] = {}
    for s in summaries:
        cfg_name = s["_run_dir"].parent.name
        by_cfg.setdefault(cfg_name, []).append(s)

    candidates: list[dict] = []
    for cfg_name, items in sorted(by_cfg.items()):
        passing = [x for x in items if x.get("strict_promotion_gate_pass")]
        if passing:
            best = max(passing, key=lambda x: (float(x["macro"]["mrr10"]) + float(x["macro"]["ndcg10"]), int(x["epoch"])))
            candidates.append(best)
            latest = max(items, key=lambda x: int(x["epoch"]))
            if latest["run_id"] != best["run_id"] and latest.get("strict_promotion_gate_pass"):
                candidates.append(latest)
        else:
            candidates.append(max(items, key=lambda x: (float(x["macro"]["all_fact_coverage10"]), float(x["macro"]["ndcg10"]))))

    scripts_dir = repo / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts"
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{repo}:{scripts_dir}"
    env["ORT_NUM_THREADS"] = "2"

    results = []
    for s in candidates:
        rid = s["run_id"]
        ckpt_dir = s["_run_dir"] / "checkpoint"
        out_onnx = eval_root / rid / "onnx"
        out_gate2 = eval_root / rid / "gate2"
        if not (out_onnx / "onnx_export_report.json").is_file():
            run_streamed(
                [
                    sys.executable,
                    "-B",
                    str(scripts_dir / "quantize_onnx.py"),
                    "--checkpoint",
                    str(ckpt_dir),
                    "--out-dir",
                    str(out_onnx),
                    "--run-id",
                    rid,
                    "--modes",
                    "matmul",
                    "--write-manifest-for",
                    "matmul",
                    "--skip-pt-eval",
                    "--skip-fp32-eval",
                ],
                cwd=repo,
                env=env,
            )

        export_rep = json.loads((out_onnx / "onnx_export_report.json").read_text(encoding="utf-8"))
        g1_int8 = export_rep["int8_variants"]["matmul"]
        if not (out_gate2 / "summary.json").is_file():
            run_streamed(
                [
                    sys.executable,
                    "-B",
                    str(scripts_dir / "eval_gate2.py"),
                    "--model-path",
                    str(out_onnx / "model-int8.onnx"),
                    "--output",
                    str(out_gate2),
                    "--skip-v83",
                    "--skip-load-test",
                ],
                cwd=repo,
                env=env,
            )

        g2_sum = json.loads((out_gate2 / "summary.json").read_text(encoding="utf-8"))
        g2 = g2_sum["gate2"]
        results.append(
            {
                "run_id": rid,
                "gate1_pass": bool(g1_int8["gate1_pass"]),
                "gate1_mrr10": g1_int8["macro"]["mrr10"],
                "gate1_ndcg10": g1_int8["macro"]["ndcg10"],
                "gate1_all_fact10": g1_int8["macro"]["all_fact_coverage10"],
                "gate1_drops": len(g1_int8["role_group_drops"]),
                "gate2_pass": bool(g2["gate2_pass"]),
                "gate2_checks": g2["checks"],
                "gate2_observed": g2["observed"],
                "onnx_dir": str(out_onnx),
                "onnx_sha256": g1_int8["sha256"],
            }
        )
        print(
            f"[EVAL {rid}] G1_PASS={g1_int8['gate1_pass']} MRR={g1_int8['macro']['mrr10']:.4f} nDCG={g1_int8['macro']['ndcg10']:.4f} "
            f"| G2_PASS={g2['gate2_pass']} Recall@10={g2['observed']['unit_recall_at_10']:.6f} "
            f"Hit@10={g2['observed']['unit_all_hit_at_10']:.6f} MRR@10={g2['observed']['unit_mrr_at_10']:.6f} "
            f"nDCG@10={g2['observed']['unit_ndcg_at_10']:.6f} P95={g2['observed']['latency_ms_p95']:.1f}ms",
            flush=True,
        )

    (eval_root / "iter3_eval_summary.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return results


def pack_results(eval_results: list[dict]) -> None:
    work = Path("/content/iter3")
    runs_dir = work / "runs"
    eval_root = work / "eval_onnx"
    out_dir = work / "export_parts"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Pack lightweight reports ONLY (JSON/JSONL/MD)
    rep_zip = out_dir / "iter3_reports.zip"
    with zipfile.ZipFile(rep_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in (
            work / "gpu-preflight.json",
            work / "step0_replay" / "replay_step0_summary.json",
            eval_root / "iter3_eval_summary.json",
        ):
            if f.is_file():
                zf.write(f, f.relative_to(work).as_posix())
        for p in sorted(runs_dir.rglob("*")):
            if p.is_file() and p.suffix in {".json", ".jsonl"}:
                zf.write(p, p.relative_to(work).as_posix())
        for p in sorted(eval_root.rglob("*")):
            if p.is_file() and p.suffix in {".json", ".jsonl", ".md"}:
                zf.write(p, p.relative_to(work).as_posix())
    print("Packed lightweight reports:", rep_zip, "MB=", round(rep_zip.stat().st_size / (1024 * 1024), 2), flush=True)

    # 2. Pack ONLY the best ONNX INT8 package if it passes Gate 1 + Gate 2 (or top Gate 2 candidate if none pass both)
    both_pass = [r for r in eval_results if r["gate1_pass"] and r["gate2_pass"]]
    if both_pass:
        winners = [max(both_pass, key=lambda r: (r["gate2_observed"]["unit_mrr_at_10"] + r["gate2_observed"]["unit_recall_at_10"], r["gate1_mrr10"]))]
    else:
        g1_pass = [r for r in eval_results if r["gate1_pass"]]
        pool = g1_pass if g1_pass else eval_results
        winners = [max(pool, key=lambda r: (r["gate2_observed"]["unit_mrr_at_10"] + r["gate2_observed"]["unit_recall_at_10"]))] if pool else []

    manifest = []
    for w in winners:
        rid = w["run_id"]
        onnx_dir = Path(w["onnx_dir"])
        zpath = out_dir / f"{rid}_onnx_int8.zip"
        with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fname in (
                "config.json",
                "model-int8-matmul.onnx",
                "model-int8.onnx",
                "MANIFEST.json",
                "onnx_export_report.json",
                "sentencepiece.bpe.model",
                "special_tokens_map.json",
                "tokenizer.json",
                "tokenizer_config.json",
            ):
                fp = onnx_dir / fname
                if fp.is_file():
                    zf.write(fp, fname)
        data = zpath.read_bytes()
        parts = []
        chunk = 25 * 1024 * 1024
        for i in range(0, len(data), chunk):
            pname = f"{rid}_onnx_int8.part{len(parts):03d}"
            (out_dir / pname).write_bytes(data[i : i + chunk])
            parts.append(pname)
        meta = {
            "run_id": rid,
            "gate1_pass": w["gate1_pass"],
            "gate2_pass": w["gate2_pass"],
            "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data),
            "parts": parts,
        }
        (out_dir / f"{rid}_onnx_int8.parts.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        zpath.unlink()
        manifest.append(meta)
        print(f"Packed winning ONNX INT8 {rid}: {len(parts)} parts, both_pass={w['gate1_pass'] and w['gate2_pass']}", flush=True)

    (out_dir / "export_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    ensure_packages()
    unpack_payload()
    work = Path("/content/iter3")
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
                "/content/colab_iter3_score_replay.py",
                "--bundle",
                str(bundle),
                "--replay",
                str(work / "data" / "runtime_replay_920_canon.jsonl"),
                "--out-cache",
                str(work / "step0_replay" / "runtime_replay_920_scored.jsonl"),
                "--out-summary",
                str(work / "step0_replay" / "replay_step0_summary.json"),
            ]
        )

    configs = [
        {
            "run_name": "I3A_base_dual50",
            "init_model": str(bundle / "base-model"),
            "epochs": "3",
            "lr": "2e-5",
            "freeze_layers": "0",
            "s431_anch": "0.05",
            "replay_anch": "0.02",
            "canon_weight": "0.50",
            "replay_weight": "1.0",
            "runtime_s431_weight": "1.3",
            "target_std_mode": "blend",
        },
        {
            "run_name": "I3B_r1warm_dual65",
            "init_model": str(work / "r1_warmstart"),
            "epochs": "2",
            "lr": "1.5e-5",
            "freeze_layers": "0",
            "s431_anch": "0.05",
            "replay_anch": "0.01",
            "canon_weight": "0.65",
            "replay_weight": "1.2",
            "runtime_s431_weight": "1.3",
            "target_std_mode": "canon",
        },
        {
            "run_name": "I3C_base_canon75",
            "init_model": str(bundle / "base-model"),
            "epochs": "3",
            "lr": "2.5e-5",
            "freeze_layers": "0",
            "s431_anch": "0.04",
            "replay_anch": "0.01",
            "canon_weight": "0.75",
            "replay_weight": "1.3",
            "runtime_s431_weight": "1.4",
            "target_std_mode": "canon",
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
                "/content/colab_iter3_train.py",
                "--run-name",
                cfg["run_name"],
                "--bundle",
                str(bundle),
                "--init-model",
                cfg["init_model"],
                "--s431-cache",
                str(work / "data" / "train431_teacher_cache.jsonl"),
                "--s431-summary",
                str(work / "data" / "step0_summary.json"),
                "--replay-cache",
                str(work / "step0_replay" / "runtime_replay_920_scored.jsonl"),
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
                "--canon-weight",
                cfg["canon_weight"],
                "--replay-weight",
                cfg["replay_weight"],
                "--runtime-s431-weight",
                cfg["runtime_s431_weight"],
                "--target-std-mode",
                cfg["target_std_mode"],
            ]
        )

    eval_results = run_onnx_and_gates()
    pack_results(eval_results)


if __name__ == "__main__":
    main()
