"""Colab VM driver for p5-canon-bridge:
C0: Download Canonical FP32 from Drive + verify on Gate 1 (val70) & Gate 2 (Expanded90).
Step0 + R1: Score S431 + 920 Replay with Canonical FP32 & BGE-M3; build R1 checkpoint.
C1: Fine-tune C1a & C1b directly from Canonical FP32 weights.
C2: Weight-space Bridge Soup (Canonical + C1a/C1b/R1) across lambdas + boundary refinement on GPU.
C3: Export best dual-gate candidate(s) to ONNX + test BOTH MatMul-only and MatMul+Gather INT8 on Gate 1 & Gate 2.
Pack lightweight reports + winning ONNX INT8 (ONLY if dual-gate passes).
"""
from __future__ import annotations

import gc
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["PYTHONUNBUFFERED"] = "1"
sys.dont_write_bytecode = True

CANON_MODEL_FILE_ID = "1IluRdiDNGvJK5V0kVxM-ynR5aUiDwdVg"
CANON_MODEL_EXPECTED_BYTES = 470588492
CANON_CONFIG_FILE_ID = "1tG5LY4B_VaEFeqEwkeFglMv-0X4stGlU"
CANON_CONFIG_EXPECTED_BYTES = 731

WORK = Path("/content/canon")
BUNDLE = WORK / "bundle-v5"
REPO = WORK / "repo"
CANON_DIR = WORK / "canonical_fp32"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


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
        ("gdown", "gdown"),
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
    if not (BUNDLE / "manifest.json").is_file():
        WORK.mkdir(parents=True, exist_ok=True)
        meta = json.loads(Path("/content/p5_iter3_lite.parts.json").read_text(encoding="utf-8"))
        zip_path = WORK / "p5_iter3_lite.zip"
        with zip_path.open("wb") as out:
            for p in meta["parts"]:
                out.write(Path("/content", p).read_bytes())
        actual_sha = sha256_file(zip_path)
        assert actual_sha == meta["sha256"], f"lite zip sha mismatch: {actual_sha} != {meta['sha256']}"
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(WORK)
        zip_path.unlink()
        print("Unpacked lite payload to", WORK, flush=True)

    base_weights = BUNDLE / "base-model" / "model.safetensors"
    expected_base_sha = "5daeca2481a76b5976a2bdc32f0a78532b6716da4f8cd3ff59460ef8d2f359b4"
    if not base_weights.is_file() or sha256_file(base_weights) != expected_base_sha:
        from huggingface_hub import hf_hub_download

        cfg = json.loads((BUNDLE / "config.json").read_text(encoding="utf-8"))
        dl = hf_hub_download(
            repo_id=cfg["base_model"],
            filename="model.safetensors",
            revision=cfg["base_model_revision"],
        )
        base_weights.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dl, base_weights)
        actual_base_sha = sha256_file(base_weights)
        assert actual_base_sha == expected_base_sha, f"base-model sha mismatch: {actual_base_sha}"
        print("Fetched & SHA-verified base-model/model.safetensors on Colab", flush=True)

    if not (REPO / "traffic_rag" / "__init__.py").is_file():
        REPO.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile("/content/p5_iter3_eval.zip", "r") as zf:
            zf.extractall(REPO)
        bundle_link = REPO / "reports" / "train431-learning-curve-v1" / "01-harness-preflight" / "bundle-v5"
        bundle_link.parent.mkdir(parents=True, exist_ok=True)
        if not bundle_link.exists():
            os.symlink(str(BUNDLE), str(bundle_link))
        q_script = REPO / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts" / "quantize_onnx.py"
        if q_script.is_file():
            q_txt = q_script.read_text(encoding="utf-8")
            if "dynamo=" not in q_txt and "do_constant_folding=True," in q_txt:
                import inspect
                import torch as _torch

                if "dynamo" in inspect.signature(_torch.onnx.export).parameters:
                    q_txt = q_txt.replace("do_constant_folding=True,", "do_constant_folding=True,\n        dynamo=False,")
                    q_script.write_text(q_txt, encoding="utf-8")
                    print("Patched Colab copy of quantize_onnx.py with dynamo=False", flush=True)
        print("Unpacked lightweight eval repo to", REPO, flush=True)


def download_canonical_fp32() -> dict[str, Any]:
    import gdown
    from transformers import AutoModelForSequenceClassification

    CANON_DIR.mkdir(parents=True, exist_ok=True)
    weights_path = CANON_DIR / "model.safetensors"
    config_path = CANON_DIR / "config.json"

    if not weights_path.is_file() or weights_path.stat().st_size != CANON_MODEL_EXPECTED_BYTES:
        t0 = time.perf_counter()
        gdown.download(id=CANON_MODEL_FILE_ID, output=str(weights_path), quiet=False)
        assert weights_path.is_file(), "gdown failed to download model.safetensors"
        sz = weights_path.stat().st_size
        assert sz == CANON_MODEL_EXPECTED_BYTES, f"Canonical FP32 size mismatch: {sz} != {CANON_MODEL_EXPECTED_BYTES}"
        print(f"Downloaded Canonical FP32 model.safetensors ({sz} bytes) in {time.perf_counter()-t0:.1f}s", flush=True)

    if not config_path.is_file() or config_path.stat().st_size != CANON_CONFIG_EXPECTED_BYTES:
        gdown.download(id=CANON_CONFIG_FILE_ID, output=str(config_path), quiet=False)
        if not config_path.is_file() or config_path.stat().st_size != CANON_CONFIG_EXPECTED_BYTES:
            raise RuntimeError(f"Failed to download Canonical config.json cleanly")

    tok_src = BUNDLE / "tokenizer"
    for fname in ("sentencepiece.bpe.model", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"):
        shutil.copy2(tok_src / fname, CANON_DIR / fname)

    # Sanity-check loading
    m = AutoModelForSequenceClassification.from_pretrained(CANON_DIR, local_files_only=True)
    del m
    meta = {
        "model_safetensors_bytes": weights_path.stat().st_size,
        "model_safetensors_sha256": sha256_file(weights_path),
        "config_sha256": sha256_file(config_path),
        "locked_test_read": False,
    }
    (CANON_DIR / "canonical_fp32_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print("Canonical FP32 ready:", json.dumps(meta), flush=True)
    return meta


def eval_env() -> dict[str, str]:
    scripts_dir = REPO / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts"
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{REPO}:{scripts_dir}"
    env["ORT_NUM_THREADS"] = "2"
    return env


def run_c0_verify() -> dict[str, Any]:
    c0_dir = WORK / "c0"
    c0_dir.mkdir(parents=True, exist_ok=True)
    scripts_dir = REPO / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts"
    env = eval_env()

    val_rep_path = c0_dir / "canonical_fp32_val70.json"
    if not val_rep_path.is_file():
        run_streamed(
            [
                sys.executable,
                "-B",
                str(scripts_dir / "eval_gate1.py"),
                "--run-id",
                "C0-canonical-fp32",
                "--checkpoint",
                str(CANON_DIR),
                "--tokenizer-dir",
                str(CANON_DIR),
                "--bundle",
                str(BUNDLE),
                "--output",
                str(val_rep_path),
            ],
            cwd=REPO,
            env=env,
        )

    onnx_dir = c0_dir / "onnx"
    if not (onnx_dir / "onnx_export_report.json").is_file():
        run_streamed(
            [
                sys.executable,
                "-B",
                str(scripts_dir / "quantize_onnx.py"),
                "--checkpoint",
                str(CANON_DIR),
                "--out-dir",
                str(onnx_dir),
                "--run-id",
                "C0-canonical",
                "--modes",
                "matmul",
                "matmul_gather",
                "--skip-pt-eval",
            ],
            cwd=REPO,
            env=env,
        )

    gate2_fp32_dir = c0_dir / "gate2_fp32"
    if not (gate2_fp32_dir / "summary.json").is_file():
        run_streamed(
            [
                sys.executable,
                "-B",
                str(scripts_dir / "eval_gate2.py"),
                "--model-path",
                str(onnx_dir / "model-fp32.onnx"),
                "--output",
                str(gate2_fp32_dir),
                "--skip-v83",
                "--skip-load-test",
            ],
            cwd=REPO,
            env=env,
        )

    c0_val = json.loads(val_rep_path.read_text(encoding="utf-8"))
    c0_g2 = json.loads((gate2_fp32_dir / "summary.json").read_text(encoding="utf-8"))
    c0_sum = {
        "val70_pt": c0_val,
        "onnx_export": json.loads((onnx_dir / "onnx_export_report.json").read_text(encoding="utf-8")),
        "gate2_fp32": c0_g2["gate2"],
    }
    (c0_dir / "c0_summary.json").write_text(json.dumps(c0_sum, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    g2o = c0_g2["gate2"]["observed"]
    print(
        f"[C0] Val70 MRR={c0_val['macro']['mrr10']:.4f} nDCG={c0_val['macro']['ndcg10']:.4f} "
        f"| Gate2(FP32) Recall@10={g2o['unit_recall_at_10']:.6f} Hit@10={g2o['unit_all_hit_at_10']:.6f} "
        f"MRR@10={g2o['unit_mrr_at_10']:.6f} nDCG@10={g2o['unit_ndcg_at_10']:.6f} P95={g2o['latency_ms_p95']:.1f}ms",
        flush=True,
    )
    return c0_sum


def ensure_r1_model() -> Path:
    r1_dir = WORK / "r1_warmstart"
    if (r1_dir / "model.safetensors").is_file():
        return r1_dir
    r1_out = WORK / "r1_warmstart_run"
    r1_ckpt = r1_out / "R1_teacher_replay-epoch2" / "checkpoint"
    if not (r1_ckpt / "model.safetensors").is_file():
        run_streamed(
            [
                sys.executable,
                "-B",
                str(WORK / "scripts" / "colab_iter2_train.py"),
                "--run-name",
                "R1_teacher_replay",
                "--bundle",
                str(BUNDLE),
                "--s431-cache",
                str(WORK / "data" / "train431_teacher_cache.jsonl"),
                "--s431-summary",
                str(WORK / "data" / "step0_summary.json"),
                "--replay-cache",
                str(WORK / "data" / "iter2_runtime_replay_scored.jsonl"),
                "--replay-summary",
                str(WORK / "data" / "iter2_replay_step0_summary.json"),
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
    print("Prepared R1 checkpoint on Colab:", r1_dir, flush=True)
    return r1_dir


def run_c1_training() -> list[tuple[str, str, Path]]:
    runs_dir = WORK / "runs"
    configs = [
        {
            "run_name": "C1a_canon_lr1e5_anch35",
            "epochs": "2",
            "lr": "1e-5",
            "freeze_layers": "0",
            "s431_anch": "0.05",
            "replay_anch": "0.35",
            "canon_weight": "0.60",
            "replay_weight": "1.0",
            "runtime_s431_weight": "1.2",
        },
        {
            "run_name": "C1b_canon_lr15e5_anch20_f4",
            "epochs": "2",
            "lr": "1.5e-5",
            "freeze_layers": "4",
            "s431_anch": "0.05",
            "replay_anch": "0.20",
            "canon_weight": "0.60",
            "replay_weight": "1.0",
            "runtime_s431_weight": "1.2",
        },
    ]
    for cfg in configs:
        out_run = runs_dir / cfg["run_name"]
        if (out_run / f"{cfg['run_name']}_summary.json").is_file():
            print("Skipping completed C1 run:", cfg["run_name"], flush=True)
            continue
        run_streamed(
            [
                sys.executable,
                "-B",
                "/content/colab_canon_train.py",
                "--run-name",
                cfg["run_name"],
                "--repo",
                str(REPO),
                "--bundle",
                str(BUNDLE),
                "--init-model",
                str(CANON_DIR),
                "--s431-cache",
                str(WORK / "step0" / "s431_canon_scored.jsonl"),
                "--s431-summary",
                str(WORK / "step0" / "s431_step0_summary.json"),
                "--replay-cache",
                str(WORK / "step0" / "runtime_replay_920_scored.jsonl"),
                "--replay-summary",
                str(WORK / "step0" / "replay_step0_summary.json"),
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
            ]
        )

    targets: list[tuple[str, str, Path]] = []
    for cfg in configs:
        rname = cfg["run_name"]
        for ep in (1, 2):
            ckpt = runs_dir / rname / f"{rname}-epoch{ep}" / "checkpoint"
            assert (ckpt / "model.safetensors").is_file(), f"Missing {ckpt}"
            targets.append((f"{rname}-ep{ep}", f"{rname}-epoch{ep}", ckpt))
    r1_dir = ensure_r1_model()
    targets.append(("R1-ep2", "R1_teacher_replay-epoch2", r1_dir))
    return targets


def _predict_val_gpu(model: Any, tokenizer: Any, validation: list[dict[str, Any]], batch_size: int = 32) -> dict[tuple[str, str], float]:
    import torch

    model.eval()
    score_map: dict[tuple[str, str], float] = {}
    with torch.inference_mode():
        for row in validation:
            cands = row["candidates"]
            qid = str(row["query_id"])
            for start in range(0, len(cands), batch_size):
                batch = cands[start : start + batch_size]
                enc = tokenizer(
                    [row["query"]] * len(batch),
                    [x["passage"] for x in batch],
                    padding=True,
                    truncation=True,
                    max_length=384,
                    return_tensors="pt",
                ).to("cuda")
                logits = model(**enc).logits.reshape(-1).float().cpu().tolist()
                for item, sc in zip(batch, logits):
                    score_map[(qid, str(item["chunk_id"]))] = float(sc)
    return score_map


def _interpolate_sd(sd_a: dict[str, Any], sd_b: dict[str, Any], lam: float) -> dict[str, Any]:
    import torch

    out: dict[str, Any] = {}
    for k, ta in sd_a.items():
        if k not in sd_b:
            out[k] = ta.clone()
            continue
        tb = sd_b[k]
        if torch.is_floating_point(ta):
            out[k] = ((1.0 - lam) * ta.float() + lam * tb.float()).to(ta.dtype)
        else:
            out[k] = ta.clone()
    return out


def run_c2_soup_and_select(targets: list[tuple[str, str, Path]]) -> list[dict[str, Any]]:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    scripts_dir = REPO / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts"
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from eval_gate1 import DEFAULT_BASE_METRICS, evaluate_gate1, load_core

    core = load_core(BUNDLE)
    validation = core.read_jsonl(BUNDLE / "validation.jsonl")
    roles = core.read_jsonl(BUNDLE / "validation-roles.jsonl")
    baseline_metrics = json.loads(DEFAULT_BASE_METRICS.read_text(encoding="utf-8"))["baseline"]

    c2_dir = WORK / "c2_soup"
    c2_dir.mkdir(parents=True, exist_ok=True)
    res_path = c2_dir / "c2_soup_val70_results.json"

    tok = AutoTokenizer.from_pretrained(CANON_DIR, local_files_only=True)
    eval_model = AutoModelForSequenceClassification.from_pretrained(CANON_DIR, local_files_only=True)
    canon_sd = {k: v.cpu().clone() for k, v in eval_model.state_dict().items()}
    eval_model = eval_model.to("cuda").eval()

    base_lambdas = [0.20, 0.35, 0.50, 0.65, 0.80, 1.00]
    all_results: list[dict[str, Any]] = []
    ckpt_store = c2_dir / "checkpoints"
    ckpt_store.mkdir(parents=True, exist_ok=True)

    def eval_point(family: str, target_label: str, ckpt_path: Path, target_sd: dict[str, Any], lam: float) -> dict[str, Any]:
        lam_r = round(lam, 4)
        run_id = f"bridge-{family}-lam{int(round(lam_r * 100)):03d}"
        soup_sd = target_sd if abs(lam_r - 1.0) < 1e-6 else _interpolate_sd(canon_sd, target_sd, lam_r)
        eval_model.load_state_dict(soup_sd, strict=False)
        scores = _predict_val_gpu(eval_model, tok, validation, batch_size=32)
        rep = evaluate_gate1(
            run_id=run_id,
            scores=scores,
            validation=validation,
            roles=roles,
            core=core,
            baseline_metrics=baseline_metrics,
        )
        rep["family"] = family
        rep["target_label"] = target_label
        rep["target_checkpoint"] = str(ckpt_path)
        rep["lambda"] = lam_r
        m = rep["macro"]
        print(
            f"[C2 {run_id}] gate1={rep['gate1_pass']} MRR={m['mrr10']:.4f} nDCG={m['ndcg10']:.4f} "
            f"AllFact={m['all_fact_coverage10']:.4f} Drops={len(rep['role_group_drops'])} "
            f"007={rep['diag_ranks']['v3-val-007']} 026={rep['diag_ranks']['v3-val-026']}",
            flush=True,
        )
        del soup_sd
        return rep

    target_sds: dict[str, tuple[str, Path, dict[str, Any]]] = {}
    for family, target_label, ckpt_path in targets:
        ft_m = AutoModelForSequenceClassification.from_pretrained(ckpt_path, local_files_only=True)
        ft_sd = {k: v.cpu().clone() for k, v in ft_m.state_dict().items()}
        del ft_m
        gc.collect()
        target_sds[family] = (target_label, ckpt_path, ft_sd)

        fam_rows = []
        for lam in base_lambdas:
            rep = eval_point(family, target_label, ckpt_path, ft_sd, lam)
            fam_rows.append(rep)
            all_results.append(rep)

        # Pass 2: Adaptive boundary refinement around the Gate-1 transition (~10s extra)
        passing_lams = sorted(r["lambda"] for r in fam_rows if r["gate1_pass"])
        failing_lams = sorted(r["lambda"] for r in fam_rows if not r["gate1_pass"])
        extra_lams: list[float] = []
        if passing_lams:
            low_pass = passing_lams[0]
            below_fails = [x for x in failing_lams if x < low_pass]
            lo = below_fails[-1] if below_fails else max(0.05, low_pass - 0.15)
            # Sample 3 intermediate points at ~0.04-0.05 step
            for frac in (0.25, 0.50, 0.75):
                cand_l = round(lo + frac * (low_pass - lo), 2)
                if 0.05 <= cand_l <= 0.98 and all(abs(cand_l - x) > 0.015 for x in base_lambdas + extra_lams):
                    extra_lams.append(cand_l)
        for lam in extra_lams:
            rep = eval_point(family, target_label, ckpt_path, ft_sd, lam)
            all_results.append(rep)

    # Select top candidates to materialize & test in C3 (ONNX INT8 + Gate 1 + Gate 2)
    # Strategy:
    # 1. For each macro group (C1a, C1b, R1), take:
    #    - lowest-lambda Gate-1 winner with safe margin (mrr10 >= 0.8680 and ndcg10 >= 0.8940, fallback any Gate-1 winner)
    #    - lowest-lambda Gate-1 winner overall (closest to Canonical FP32!)
    #    - highest (mrr10 + ndcg10) Gate-1 winner in that group
    # 2. Cap total C3 candidates at 8 to keep runtime crisp (~25-35 min total).
    selected_ids: list[str] = []

    def add_pick(r: dict[str, Any] | None) -> None:
        if r is not None and r["run_id"] not in selected_ids:
            selected_ids.append(r["run_id"])

    groups = {
        "C1a": [r for r in all_results if r["family"].startswith("C1a_")],
        "C1b": [r for r in all_results if r["family"].startswith("C1b_")],
        "R1": [r for r in all_results if r["family"].startswith("R1-")],
    }
    for gname, rows in groups.items():
        g_pass = [r for r in rows if r["gate1_pass"]]
        if g_pass:
            closest = min(g_pass, key=lambda r: (r["lambda"], -(r["macro"]["mrr10"] + r["macro"]["ndcg10"])))
            add_pick(closest)
            safe_margin = [r for r in g_pass if r["macro"]["mrr10"] >= 0.8690 and r["macro"]["ndcg10"] >= 0.8950]
            if safe_margin:
                closest_safe = min(safe_margin, key=lambda r: (r["lambda"], -(r["macro"]["mrr10"] + r["macro"]["ndcg10"])))
                add_pick(closest_safe)
            best_g1 = max(g_pass, key=lambda r: (r["macro"]["mrr10"] + r["macro"]["ndcg10"], -r["lambda"]))
            add_pick(best_g1)
        else:
            best_near = max(rows, key=lambda r: (r["macro"]["all_fact_coverage10"], r["macro"]["mrr10"] + r["macro"]["ndcg10"]))
            add_pick(best_near)

    selected_ids = selected_ids[:8]
    by_id = {r["run_id"]: r for r in all_results}
    selected_records: list[dict[str, Any]] = []

    for rid in selected_ids:
        r = by_id[rid]
        fam = r["family"]
        _, ckpt_path, target_sd = target_sds[fam]
        lam = r["lambda"]
        out_ckpt = ckpt_store / rid
        if abs(lam - 1.0) < 1e-6:
            r["materialized_checkpoint"] = str(ckpt_path)
        else:
            if not (out_ckpt / "model.safetensors").is_file():
                out_ckpt.mkdir(parents=True, exist_ok=True)
                soup_sd = _interpolate_sd(canon_sd, target_sd, lam)
                save_m = AutoModelForSequenceClassification.from_pretrained(CANON_DIR, local_files_only=True)
                save_m.load_state_dict(soup_sd, strict=False)
                save_m.save_pretrained(out_ckpt, safe_serialization=True)
                tok.save_pretrained(out_ckpt)
                del save_m, soup_sd
                gc.collect()
            r["materialized_checkpoint"] = str(out_ckpt)
        selected_records.append(r)

    del eval_model, canon_sd, target_sds
    gc.collect()
    torch.cuda.empty_cache()

    res_path.write_text(
        json.dumps(
            {
                "selected_for_c3": [r["run_id"] for r in selected_records],
                "results": all_results,
                "locked_test_read": False,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print("C2 selected for C3:", [r["run_id"] for r in selected_records], flush=True)
    return selected_records


def run_c3_onnx_and_gates(selected: list[dict[str, Any]]) -> list[dict[str, Any]]:
    eval_root = WORK / "eval_c3"
    eval_root.mkdir(parents=True, exist_ok=True)
    scripts_dir = REPO / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts"
    env = eval_env()

    c3_results: list[dict[str, Any]] = []
    for cand in selected:
        rid = cand["run_id"]
        ckpt_dir = Path(cand["materialized_checkpoint"])
        out_onnx = eval_root / rid / "onnx"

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
                    "matmul_gather",
                    "--skip-pt-eval",
                    "--skip-fp32-eval",
                ],
                cwd=REPO,
                env=env,
            )

        export_rep = json.loads((out_onnx / "onnx_export_report.json").read_text(encoding="utf-8"))
        for mode, fname in (("matmul", "model-int8-matmul.onnx"), ("matmul_gather", "model-int8-mg.onnx")):
            g1_rep = export_rep["int8_variants"][mode]
            onnx_path = out_onnx / fname
            g1_pass = bool(g1_rep["gate1_pass"])
            out_gate2 = eval_root / rid / f"gate2_{mode}"

            # Run Gate 2 for all Gate-1 passing INT8 variants (and also top matmul if none pass Gate 1)
            should_run_g2 = g1_pass or (mode == "matmul" and len(c3_results) < 2)
            g2_pass = False
            g2_checks = None
            g2_obs = None
            if should_run_g2:
                if not (out_gate2 / "summary.json").is_file():
                    run_streamed(
                        [
                            sys.executable,
                            "-B",
                            str(scripts_dir / "eval_gate2.py"),
                            "--model-path",
                            str(onnx_path),
                            "--output",
                            str(out_gate2),
                            "--skip-v83",
                            "--skip-load-test",
                        ],
                        cwd=REPO,
                        env=env,
                    )
                g2_sum = json.loads((out_gate2 / "summary.json").read_text(encoding="utf-8"))
                g2 = g2_sum["gate2"]
                g2_pass = bool(g2["gate2_pass"])
                g2_checks = g2["checks"]
                g2_obs = g2["observed"]

            rec = {
                "run_id": rid,
                "mode": mode,
                "variant_id": f"{rid}-{mode}",
                "family": cand["family"],
                "lambda": cand["lambda"],
                "pt_gate1_pass": bool(cand["gate1_pass"]),
                "gate1_pass": g1_pass,
                "gate1_mrr10": g1_rep["macro"]["mrr10"],
                "gate1_ndcg10": g1_rep["macro"]["ndcg10"],
                "gate1_all_fact10": g1_rep["macro"]["all_fact_coverage10"],
                "gate1_doc_mismatch10": g1_rep["macro"]["document_mismatch10"],
                "gate1_drops": len(g1_rep["role_group_drops"]),
                "gate2_evaluated": should_run_g2,
                "gate2_pass": g2_pass,
                "gate2_checks": g2_checks,
                "gate2_observed": g2_obs,
                "onnx_dir": str(out_onnx),
                "onnx_file": fname,
                "onnx_sha256": g1_rep["sha256"],
                "size_mb": g1_rep["size_mb"],
            }
            c3_results.append(rec)
            g2_str = (
                f"G2_PASS={g2_pass} Rec={g2_obs['unit_recall_at_10']:.6f} Hit={g2_obs['unit_all_hit_at_10']:.6f} "
                f"MRR={g2_obs['unit_mrr_at_10']:.6f} nDCG={g2_obs['unit_ndcg_at_10']:.6f} P95={g2_obs['latency_ms_p95']:.1f}ms"
                if g2_obs
                else "G2_SKIPPED(failed_gate1)"
            )
            print(
                f"[C3 {rid} {mode}] G1_PASS={g1_pass} MRR={g1_rep['macro']['mrr10']:.4f} nDCG={g1_rep['macro']['ndcg10']:.4f} "
                f"Drops={len(g1_rep['role_group_drops'])} | {g2_str}",
                flush=True,
            )

    (eval_root / "c3_eval_summary.json").write_text(json.dumps(c3_results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return c3_results


def pack_results(c3_results: list[dict[str, Any]]) -> None:
    out_dir = WORK / "export_parts"
    out_dir.mkdir(parents=True, exist_ok=True)
    eval_root = WORK / "eval_c3"

    # 1. Pack lightweight reports ONLY (JSON/JSONL/MD)
    rep_zip = out_dir / "canon_reports.zip"
    with zipfile.ZipFile(rep_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in (
            WORK / "gpu-preflight.json",
            CANON_DIR / "canonical_fp32_meta.json",
            WORK / "step0" / "s431_step0_summary.json",
            WORK / "step0" / "replay_step0_summary.json",
            WORK / "c2_soup" / "c2_soup_val70_results.json",
            eval_root / "c3_eval_summary.json",
        ):
            if f.is_file():
                zf.write(f, f.relative_to(WORK).as_posix())
        for sub in (WORK / "c0", WORK / "runs", eval_root):
            if sub.exists():
                for p in sorted(sub.rglob("*")):
                    if p.is_file() and p.suffix in {".json", ".jsonl", ".md"}:
                        zf.write(p, p.relative_to(WORK).as_posix())
    print("Packed lightweight reports:", rep_zip, "MB=", round(rep_zip.stat().st_size / (1024 * 1024), 2), flush=True)

    # 2. Pack winning ONNX INT8 ONLY if it passes BOTH Gate 1 AND Gate 2!
    both_pass = [r for r in c3_results if r["gate1_pass"] and r["gate2_pass"]]
    manifest: list[dict[str, Any]] = []
    if both_pass:
        winner = max(
            both_pass,
            key=lambda r: (
                r["gate2_observed"]["unit_mrr_at_10"] + r["gate2_observed"]["unit_recall_at_10"],
                r["gate1_mrr10"] + r["gate1_ndcg10"],
            ),
        )
        vid = winner["variant_id"]
        onnx_dir = Path(winner["onnx_dir"])
        chosen_onnx = onnx_dir / winner["onnx_file"]
        final_int8 = onnx_dir / "model-int8.onnx"
        shutil.copy2(chosen_onnx, final_int8)

        # Write canonical MANIFEST.json matching the winning quantization mode
        from datetime import datetime, timezone

        tracked = ["config.json", "model-int8.onnx", "sentencepiece.bpe.model", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"]
        m_obj = {
            "schema_version": "model-manifest-v1",
            "model_id": f"legal-reranker-{vid}-int8",
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "model_file": "model-int8.onnx",
            "quantization": f"dynamic_qint8_per_channel_{winner['mode']}_pre_processed",
            "source_checkpoint": winner["run_id"],
            "teacher_model": "Canonical-FP32 + BAAI/bge-reranker-v2-m3",
            "locked_test_read": False,
            "model_promoted": False,
            "test_open_authorized": False,
            "tokenizer_files": [f for f in tracked if f != "model-int8.onnx"],
            "files": [
                {"path": fname, "sha256": sha256_file(onnx_dir / fname), "size_bytes": (onnx_dir / fname).stat().st_size}
                for fname in tracked
                if (onnx_dir / fname).is_file()
            ],
        }
        (onnx_dir / "MANIFEST.json").write_text(json.dumps(m_obj, indent=2) + "\n", encoding="utf-8")

        zpath = out_dir / f"{vid}_onnx_int8.zip"
        with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fname in tracked + ["MANIFEST.json", "onnx_export_report.json", winner["onnx_file"]]:
                fp = onnx_dir / fname
                if fp.is_file():
                    zf.write(fp, fname)
        data = zpath.read_bytes()
        parts = []
        chunk = 25 * 1024 * 1024
        for i in range(0, len(data), chunk):
            pname = f"{vid}_onnx_int8.part{len(parts):03d}"
            (out_dir / pname).write_bytes(data[i : i + chunk])
            parts.append(pname)
        meta = {
            "variant_id": vid,
            "run_id": winner["run_id"],
            "mode": winner["mode"],
            "gate1_pass": True,
            "gate2_pass": True,
            "both_pass": True,
            "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data),
            "parts": parts,
        }
        (out_dir / f"{vid}_onnx_int8.parts.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        zpath.unlink()
        manifest.append(meta)
        print(f"Packed DUAL-GATE WINNING ONNX INT8 {vid}: {len(parts)} parts, {round(len(data)/(1024*1024),2)} MB", flush=True)
    else:
        print("No variant cleared BOTH Gate 1 and Gate 2; skipping ONNX binary export.", flush=True)

    (out_dir / "export_manifest.json").write_text(
        json.dumps({"both_pass_count": len(both_pass), "winners": manifest, "locked_test_read": False}, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    ensure_packages()
    unpack_payload()
    download_canonical_fp32()

    if not (WORK / "gpu-preflight.json").is_file():
        run_streamed(
            [
                sys.executable,
                "-B",
                str(BUNDLE / "train431_learning_curve.py"),
                "--bundle",
                str(BUNDLE),
                "--output",
                str(WORK / "gpu-preflight.json"),
                "--action",
                "gpu-preflight",
            ]
        )

    # C0: Verify Canonical FP32 on Gate 1 and Gate 2
    run_c0_verify()

    # Step 0: Score S431 + 920 Replay with Canonical FP32 and BAAI/bge-reranker-v2-m3
    if not (WORK / "step0" / "replay_step0_summary.json").is_file() or not (WORK / "step0" / "s431_step0_summary.json").is_file():
        run_streamed(
            [
                sys.executable,
                "-B",
                "/content/colab_canon_score_replay.py",
                "--canon-dir",
                str(CANON_DIR),
                "--s431-cache",
                str(WORK / "data" / "train431_teacher_cache.jsonl"),
                "--replay",
                str(WORK / "data" / "runtime_replay_920_canon.jsonl"),
                "--out-s431",
                str(WORK / "step0" / "s431_canon_scored.jsonl"),
                "--out-s431-summary",
                str(WORK / "step0" / "s431_step0_summary.json"),
                "--out-replay",
                str(WORK / "step0" / "runtime_replay_920_scored.jsonl"),
                "--out-replay-summary",
                str(WORK / "step0" / "replay_step0_summary.json"),
            ]
        )

    # C1: Train C1a & C1b directly from Canonical FP32 (+ prepare R1)
    targets = run_c1_training()

    # C2: Weight-Space Bridge Soup (Canonical + C1a/C1b/R1) on GPU
    selected = run_c2_soup_and_select(targets)

    # C3: Export selected candidates to ONNX + test MatMul & MatMul+Gather INT8 on Gate 1 & Gate 2
    c3_results = run_c3_onnx_and_gates(selected)

    # Pack lightweight reports + winning ONNX INT8 ONLY if dual-gate passes
    pack_results(c3_results)


if __name__ == "__main__":
    main()
