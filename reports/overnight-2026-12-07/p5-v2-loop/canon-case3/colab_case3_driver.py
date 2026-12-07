"""Colab VM driver for p5-canon-case3 (Multi-Teacher Canonical + BGE-M3 + Jina-v2):
Step 0: Download Canonical FP32 via gdown; score S431 + 920 Replay with Canonical FP32, BGE-M3, and Jina-v2.
Step 1: Train Case 3A (MultiTeacher-Canon65, lr=8e-6, 2ep) and Case 3B (MultiTeacher-LowLR-3ep, lr=5e-6, 3ep).
Step 2: WiSE-FT Soup Sweep on GPU across lam in {0.40, 0.55, 0.70, 0.85, 1.00}; pick top-3 Gate-1 winners.
Step 3: Export top-3 to MatMul-only INT8 & MatMul+Gather INT8, run Gate 1 + Gate 2 with ORT_NUM_THREADS=6.
Step 4: Pack lightweight JSON/MD reports + winning model-int8.onnx ONLY if it clears BOTH Gate 1 and Gate 2.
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

WORK = Path("/content/canon3")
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
        ("einops", "einops"),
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

        # Patch Colab VM copy ONLY so ORT_NUM_THREADS / TRAFFIC_RAG_RERANKER_THREADS and dynamo=False work cleanly
        q_script = REPO / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts" / "quantize_onnx.py"
        if q_script.is_file():
            q_txt = q_script.read_text(encoding="utf-8")
            changed = False
            if "import os\n" not in q_txt:
                q_txt = q_txt.replace("import json\n", "import json\nimport os\n", 1)
                changed = True
            if "dynamo=" not in q_txt and "do_constant_folding=True," in q_txt:
                import inspect
                import torch as _torch

                if "dynamo" in inspect.signature(_torch.onnx.export).parameters:
                    q_txt = q_txt.replace("do_constant_folding=True,", "do_constant_folding=True,\n        dynamo=False,")
                    changed = True
            if "threads=2)" in q_txt:
                q_txt = q_txt.replace("threads=2)", 'threads=int(os.environ.get("ORT_NUM_THREADS", "2")))')
                changed = True
            if changed:
                q_script.write_text(q_txt, encoding="utf-8")
                print("Patched Colab copy of quantize_onnx.py (dynamo=False, ORT_NUM_THREADS)", flush=True)

        p4_script = REPO / "tools" / "eval" / "run_phase4_final_benchmark.py"
        if p4_script.is_file():
            p4_txt = p4_script.read_text(encoding="utf-8")
            if "reranker_threads=2," in p4_txt:
                p4_txt = p4_txt.replace(
                    "reranker_threads=2,",
                    'reranker_threads=int(os.environ.get("TRAFFIC_RAG_RERANKER_THREADS", os.environ.get("ORT_NUM_THREADS", "2"))),',
                )
                p4_script.write_text(p4_txt, encoding="utf-8")
                print("Patched Colab copy of run_phase4_final_benchmark.py to honor TRAFFIC_RAG_RERANKER_THREADS", flush=True)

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
            raise RuntimeError("Failed to download Canonical config.json cleanly")

    tok_src = BUNDLE / "tokenizer"
    for fname in ("sentencepiece.bpe.model", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"):
        shutil.copy2(tok_src / fname, CANON_DIR / fname)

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
    cpus = os.cpu_count() or 2
    n_threads = "6" if cpus >= 10 else str(max(2, cpus // 2))
    env["ORT_NUM_THREADS"] = n_threads
    env["TRAFFIC_RAG_RERANKER_THREADS"] = n_threads
    return env


def run_case3_training() -> list[tuple[str, str, Path]]:
    runs_dir = WORK / "runs"
    configs = [
        {
            "run_name": "Case3A_MultiTeacher_Canon65",
            "epochs": "2",
            "lr": "8e-6",
            "s431_anch": "0.05",
            "replay_anch": "0.45",
            "rep_canon": "0.65",
            "rep_bge": "0.20",
            "rep_jina": "0.15",
            "s431_bge": "0.65",
            "s431_jina": "0.35",
            "replay_weight": "1.0",
            "runtime_s431_weight": "1.2",
            "seed": "202612077",
        },
        {
            "run_name": "Case3B_MultiTeacher_LowLR_3ep",
            "epochs": "3",
            "lr": "5e-6",
            "s431_anch": "0.05",
            "replay_anch": "0.50",
            "rep_canon": "0.70",
            "rep_bge": "0.15",
            "rep_jina": "0.15",
            "s431_bge": "0.60",
            "s431_jina": "0.40",
            "replay_weight": "1.0",
            "runtime_s431_weight": "1.2",
            "seed": "202612078",
        },
    ]

    for cfg in configs:
        out_run = runs_dir / cfg["run_name"]
        if (out_run / f"{cfg['run_name']}_summary.json").is_file():
            print("Skipping completed Case 3 run:", cfg["run_name"], flush=True)
            continue
        run_streamed(
            [
                sys.executable,
                "-B",
                "/content/colab_case3_train.py",
                "--run-name",
                cfg["run_name"],
                "--repo",
                str(REPO),
                "--bundle",
                str(BUNDLE),
                "--init-model",
                str(CANON_DIR),
                "--s431-cache",
                str(WORK / "step0" / "s431_multiteacher_scored.jsonl"),
                "--s431-summary",
                str(WORK / "step0" / "s431_step0_summary.json"),
                "--replay-cache",
                str(WORK / "step0" / "runtime_replay_920_multiteacher.jsonl"),
                "--replay-summary",
                str(WORK / "step0" / "replay_step0_summary.json"),
                "--output",
                str(out_run),
                "--epochs",
                cfg["epochs"],
                "--lr",
                cfg["lr"],
                "--s431-anch",
                cfg["s431_anch"],
                "--replay-anch",
                cfg["replay_anch"],
                "--rep-canon-weight",
                cfg["rep_canon"],
                "--rep-bge-weight",
                cfg["rep_bge"],
                "--rep-jina-weight",
                cfg["rep_jina"],
                "--s431-bge-weight",
                cfg["s431_bge"],
                "--s431-jina-weight",
                cfg["s431_jina"],
                "--replay-weight",
                cfg["replay_weight"],
                "--runtime-s431-weight",
                cfg["runtime_s431_weight"],
                "--seed",
                cfg["seed"],
            ]
        )

    targets: list[tuple[str, str, Path]] = []
    for cfg in configs:
        rname = cfg["run_name"]
        n_ep = int(cfg["epochs"])
        for ep in range(1, n_ep + 1):
            ckpt = runs_dir / rname / f"{rname}-epoch{ep}" / "checkpoint"
            assert (ckpt / "model.safetensors").is_file(), f"Missing {ckpt}"
            short = "Case3A" if rname.startswith("Case3A") else "Case3B"
            targets.append((f"{short}-ep{ep}", f"{rname}-epoch{ep}", ckpt))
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


def run_soup_and_select(targets: list[tuple[str, str, Path]]) -> list[dict[str, Any]]:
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

    soup_dir = WORK / "soup"
    soup_dir.mkdir(parents=True, exist_ok=True)
    res_path = soup_dir / "soup_val70_results.json"
    ckpt_store = soup_dir / "checkpoints"
    ckpt_store.mkdir(parents=True, exist_ok=True)

    tok = AutoTokenizer.from_pretrained(CANON_DIR, local_files_only=True)
    eval_model = AutoModelForSequenceClassification.from_pretrained(CANON_DIR, local_files_only=True)
    canon_sd = {k: v.cpu().clone() for k, v in eval_model.state_dict().items()}
    eval_model = eval_model.to("cuda").eval()

    lambdas = [0.40, 0.55, 0.70, 0.85, 1.00]
    all_results: list[dict[str, Any]] = []

    def eval_point(family: str, target_label: str, ckpt_path: Path, target_sd: dict[str, Any], lam: float) -> dict[str, Any]:
        lam_r = round(lam, 4)
        run_id = f"{family}-lam{int(round(lam_r * 100)):03d}"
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
            f"[Soup {run_id}] gate1={rep['gate1_pass']} MRR={m['mrr10']:.4f} nDCG={m['ndcg10']:.4f} "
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

        for lam in lambdas:
            rep = eval_point(family, target_label, ckpt_path, ft_sd, lam)
            all_results.append(rep)

    # Safety fallback if fewer than 3 Gate-1 winners across {0.40..1.00}: test lower lambdas {0.25, 0.32}
    if sum(1 for r in all_results if r["gate1_pass"]) < 3:
        for family, (target_label, ckpt_path, ft_sd) in target_sds.items():
            for lam in (0.25, 0.32):
                rep = eval_point(family, target_label, ckpt_path, ft_sd, lam)
                all_results.append(rep)

    # Pick top-3 Gate-1 winners: prefer top winner from Case3A, top from Case3B, then highest overall remaining
    passing = [r for r in all_results if r["gate1_pass"]]
    passing_sorted = sorted(
        passing,
        key=lambda r: (r["macro"]["mrr10"] + r["macro"]["ndcg10"], r["macro"]["mrr10"], r["macro"]["ndcg10"], r["lambda"]),
        reverse=True,
    )
    selected_ids: list[str] = []

    def add_pick(r: dict[str, Any] | None) -> None:
        if r is not None and r["run_id"] not in selected_ids:
            selected_ids.append(r["run_id"])

    for prefix in ("Case3A", "Case3B"):
        grp_pass = [r for r in passing_sorted if r["family"].startswith(prefix)]
        if grp_pass:
            add_pick(grp_pass[0])

    for r in passing_sorted:
        if len(selected_ids) >= 3:
            break
        add_pick(r)

    if len(selected_ids) < 3:
        near_sorted = sorted(
            all_results,
            key=lambda r: (
                int(r["gate1_pass"]),
                r["macro"]["all_fact_coverage10"],
                -len(r["role_group_drops"]),
                r["macro"]["mrr10"] + r["macro"]["ndcg10"],
            ),
            reverse=True,
        )
        for r in near_sorted:
            if len(selected_ids) >= 3:
                break
            add_pick(r)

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
                "selected_top3": [r["run_id"] for r in selected_records],
                "passing_count": len(passing_sorted),
                "results": all_results,
                "locked_test_read": False,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print("Soup top-3 selected for ONNX + Dual-Gate Eval:", [r["run_id"] for r in selected_records], flush=True)
    return selected_records


def run_onnx_and_gates(selected: list[dict[str, Any]]) -> list[dict[str, Any]]:
    eval_root = WORK / "eval_onnx"
    eval_root.mkdir(parents=True, exist_ok=True)
    scripts_dir = REPO / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts"
    env = eval_env()
    print(f"ONNX eval thread config: cpus={os.cpu_count()} ORT_NUM_THREADS={env['ORT_NUM_THREADS']} TRAFFIC_RAG_RERANKER_THREADS={env['TRAFFIC_RAG_RERANKER_THREADS']}", flush=True)

    eval_results: list[dict[str, Any]] = []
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

            should_run_g2 = g1_pass or (mode == "matmul" and len(eval_results) < 2)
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
            eval_results.append(rec)
            g2_str = (
                f"G2_PASS={g2_pass} Rec={g2_obs['unit_recall_at_10']:.6f} Hit={g2_obs['unit_all_hit_at_10']:.6f} "
                f"MRR={g2_obs['unit_mrr_at_10']:.6f} nDCG={g2_obs['unit_ndcg_at_10']:.6f} "
                f"Ans={g2_obs['answerable_completed']}/87 Unseen={g2_obs['unseen_passed']}/16 P95={g2_obs['latency_ms_p95']:.1f}ms"
                if g2_obs
                else "G2_SKIPPED(failed_gate1)"
            )
            print(
                f"[ONNX {rid} {mode}] G1_PASS={g1_pass} MRR={g1_rep['macro']['mrr10']:.4f} nDCG={g1_rep['macro']['ndcg10']:.4f} "
                f"Drops={len(g1_rep['role_group_drops'])} | {g2_str}",
                flush=True,
            )

    (eval_root / "case3_eval_summary.json").write_text(json.dumps(eval_results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return eval_results


def pack_results(eval_results: list[dict[str, Any]]) -> None:
    out_dir = WORK / "export_parts"
    out_dir.mkdir(parents=True, exist_ok=True)
    eval_root = WORK / "eval_onnx"

    # Build lightweight Markdown summary
    lines = ["# Case 3 Multi-Teacher (Canonical + BGE-M3 + Jina-v2) Results", ""]
    lines.append("| Variant | Mode | G1 | Val MRR | Val nDCG | Drops | G2 | Unit Rec@10 | Hit@10 | Unit MRR@10 | Unit nDCG@10 | Ans | Unseen | P95ms |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in eval_results:
        o = r.get("gate2_observed") or {}
        lines.append(
            f"| {r['run_id']} | {r['mode']} | {r['gate1_pass']} | {r['gate1_mrr10']:.4f} | {r['gate1_ndcg10']:.4f} | "
            f"{r['gate1_drops']} | {r['gate2_pass']} | "
            f"{o.get('unit_recall_at_10', 0):.6f} | {o.get('unit_all_hit_at_10', 0):.6f} | "
            f"{o.get('unit_mrr_at_10', 0):.6f} | {o.get('unit_ndcg_at_10', 0):.6f} | "
            f"{o.get('answerable_completed', '-')}/87 | {o.get('unseen_passed', '-')}/16 | {o.get('latency_ms_p95', 0):.1f} |"
        )
    (out_dir / "CASE3_SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 1. Pack lightweight reports ONLY (JSON/JSONL/MD)
    rep_zip = out_dir / "case3_reports.zip"
    with zipfile.ZipFile(rep_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in (
            WORK / "gpu-preflight.json",
            CANON_DIR / "canonical_fp32_meta.json",
            WORK / "step0" / "s431_step0_summary.json",
            WORK / "step0" / "replay_step0_summary.json",
            WORK / "soup" / "soup_val70_results.json",
            eval_root / "case3_eval_summary.json",
            out_dir / "CASE3_SUMMARY.md",
        ):
            if f.is_file():
                zf.write(f, f.relative_to(WORK).as_posix())
        for sub in (WORK / "runs", eval_root):
            if sub.exists():
                for p in sorted(sub.rglob("*")):
                    if p.is_file() and p.suffix in {".json", ".jsonl", ".md"}:
                        zf.write(p, p.relative_to(WORK).as_posix())
    print("Packed lightweight reports:", rep_zip, "MB=", round(rep_zip.stat().st_size / (1024 * 1024), 2), flush=True)

    # 2. Pack winning ONNX INT8 ONLY if it passes BOTH Gate 1 AND Gate 2!
    both_pass = [r for r in eval_results if r["gate1_pass"] and r["gate2_pass"]]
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

        from datetime import datetime, timezone

        tracked = ["config.json", "model-int8.onnx", "sentencepiece.bpe.model", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"]
        m_obj = {
            "schema_version": "model-manifest-v1",
            "model_id": f"legal-reranker-{vid}-int8",
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "model_file": "model-int8.onnx",
            "quantization": f"dynamic_qint8_per_channel_{winner['mode']}_pre_processed",
            "source_checkpoint": winner["run_id"],
            "teacher_model": "Canonical-FP32 + BAAI/bge-reranker-v2-m3 + jinaai/jina-reranker-v2-base-multilingual",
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
        print("No Case 3 variant cleared BOTH Gate 1 and Gate 2; skipping ONNX binary export.", flush=True)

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

    # Step 0: Score S431 + 920 Replay with Canonical FP32, BGE-M3, and Jina-v2
    if not (WORK / "step0" / "replay_step0_summary.json").is_file() or not (WORK / "step0" / "s431_step0_summary.json").is_file():
        run_streamed(
            [
                sys.executable,
                "-B",
                "/content/colab_case3_score.py",
                "--canon-dir",
                str(CANON_DIR),
                "--s431-cache",
                str(WORK / "data" / "train431_teacher_cache.jsonl"),
                "--replay",
                str(WORK / "data" / "runtime_replay_920_canon.jsonl"),
                "--out-s431",
                str(WORK / "step0" / "s431_multiteacher_scored.jsonl"),
                "--out-s431-summary",
                str(WORK / "step0" / "s431_step0_summary.json"),
                "--out-replay",
                str(WORK / "step0" / "runtime_replay_920_multiteacher.jsonl"),
                "--out-replay-summary",
                str(WORK / "step0" / "replay_step0_summary.json"),
            ]
        )

    # Step 1: Train Case 3A & Case 3B from Canonical FP32
    targets = run_case3_training()

    # Step 2: WiSE-FT Soup Sweep on GPU + Top-3 Gate-1 selection
    selected = run_soup_and_select(targets)

    # Step 3: ONNX Export (MatMul & MatMul+Gather) + Gate 1 & Gate 2 eval
    eval_results = run_onnx_and_gates(selected)

    # Step 4: Pack lightweight reports + winning ONNX INT8 ONLY if dual-gate passes
    pack_results(eval_results)


if __name__ == "__main__":
    main()
