"""Step 0 on Colab GPU: verify bundle-v5, benchmark baseline & HF teacher zero-shot on validation70,
and build TRAIN431-only teacher + base score cache (0 optimizer steps)."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import hashlib
import importlib.util
import json
import math
import time
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer


def load_core(bundle: Path):
    spec = importlib.util.spec_from_file_location("frozen_core", bundle / "train431_learning_curve.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.verify_bundle(bundle)
    return module


def diag_ranks(validation: list[dict[str, Any]], scores: dict[tuple[str, str], float]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for qid in ("v3-val-007", "v3-val-026"):
        row = next(r for r in validation if str(r["query_id"]) == qid)
        ranked = sorted(
            row["candidates"],
            key=lambda c: (-float(scores[(qid, c["chunk_id"])]), int(c.get("rank", 10**9)), c["chunk_id"]),
        )
        items = []
        for idx, c in enumerate(ranked[:20], 1):
            items.append(
                {
                    "rank": idx,
                    "chunk_id": c["chunk_id"],
                    "score": float(scores[(qid, c["chunk_id"])]),
                    "verdict": c["relevance_verdict"],
                    "full_facts": c.get("fully_supported_fact_indices", []),
                }
            )
        fact_ranks: dict[int, int] = {}
        for idx, c in enumerate(ranked, 1):
            for fi in c.get("fully_supported_fact_indices", []):
                fact_ranks.setdefault(int(fi), idx)
        out[qid] = {"fact_first_ranks": fact_ranks, "top15": items[:15]}
    return out


def score_pairs_batched(
    model: Any,
    tokenizer: Any,
    pairs: list[tuple[str, str]],
    *,
    max_length: int = 384,
    batch_size: int = 32,
    device: str = "cuda",
    use_amp: bool = True,
) -> list[float]:
    model.eval()
    out: list[float] = []
    with torch.inference_mode():
        for start in range(0, len(pairs), batch_size):
            batch = pairs[start : start + batch_size]
            enc = tokenizer(
                [q for q, _ in batch],
                [p for _, p in batch],
                padding=True,
                truncation=True,
                max_length=max_length,
                return_tensors="pt",
            ).to(device)
            if use_amp:
                with torch.amp.autocast("cuda", dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16):
                    logits = model(**enc).logits.reshape(-1)
            else:
                logits = model(**enc).logits.reshape(-1)
            out.extend(float(x) for x in logits.float().cpu().tolist())
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--grouped-train", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--teacher-model", type=str, default="BAAI/bge-reranker-v2-m3")
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA_REQUIRED")

    args.output.mkdir(parents=True, exist_ok=True)
    core = load_core(args.bundle)
    validation = core.read_jsonl(args.bundle / "validation.jsonl")
    roles = core.read_jsonl(args.bundle / "validation-roles.jsonl")
    val_qids = {str(r["query_id"]) for r in validation}

    train_groups = [
        json.loads(line)
        for line in args.grouped_train.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(train_groups) == 431
    assert not (val_qids & {str(g["query_id"]) for g in train_groups}), "validation_query_in_train!"

    # 1. Baseline evaluation on validation70
    t0 = time.perf_counter()
    base_tok = AutoTokenizer.from_pretrained(args.bundle / "tokenizer", local_files_only=True)
    base_model = AutoModelForSequenceClassification.from_pretrained(
        args.bundle / "base-model", local_files_only=True
    ).to("cuda")
    base_val_scores = core.predict_validation(base_model, base_tok, validation, {"max_length": 384}, "cuda")
    base_metrics = core.score_validation(validation, base_val_scores, roles)
    base_diag = diag_ranks(validation, base_val_scores)
    print("BASELINE macro:", json.dumps(base_metrics["macro"], sort_keys=True), flush=True)
    print("BASELINE diag v3-val-007:", base_diag["v3-val-007"]["fact_first_ranks"], "v3-val-026:", base_diag["v3-val-026"]["fact_first_ranks"], flush=True)

    # 2. Score TRAIN431 grouped candidates with frozen base student
    train_pairs = [(g["query"], c["passage"]) for g in train_groups for c in g["candidates"]]
    base_train_logits = score_pairs_batched(base_model, base_tok, train_pairs, batch_size=64, use_amp=False)
    del base_model
    torch.cuda.empty_cache()

    # 3. Load strong HF teacher
    t1 = time.perf_counter()
    print(f"Loading teacher: {args.teacher_model}", flush=True)
    teacher_tok = AutoTokenizer.from_pretrained(args.teacher_model)
    teacher_model = AutoModelForSequenceClassification.from_pretrained(
        args.teacher_model,
        torch_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
    ).to("cuda")
    teacher_model.eval()

    # Pure validation70 diagnostic (NO labels/targets saved for training)
    val_pairs = [(r["query"], c["passage"]) for r in validation for c in r["candidates"]]
    val_pair_keys = [(str(r["query_id"]), c["chunk_id"]) for r in validation for c in r["candidates"]]
    teacher_val_logits = score_pairs_batched(teacher_model, teacher_tok, val_pairs, batch_size=32, use_amp=True)
    teacher_val_scores = {k: v for k, v in zip(val_pair_keys, teacher_val_logits, strict=True)}
    teacher_val_metrics = core.score_validation(validation, teacher_val_scores, roles)
    teacher_diag = diag_ranks(validation, teacher_val_scores)
    print("TEACHER zero-shot val70 macro:", json.dumps(teacher_val_metrics["macro"], sort_keys=True), flush=True)
    print("TEACHER diag v3-val-007:", teacher_diag["v3-val-007"]["fact_first_ranks"], "v3-val-026:", teacher_diag["v3-val-026"]["fact_first_ranks"], flush=True)

    # Check teacher against frozen baseline gates
    selection_check = core.choose_validation_winner(
        base_metrics,
        [{"run_id": args.teacher_model, "train_query_count": 0, "epoch": 0, "metrics": teacher_val_metrics}],
    )
    print("TEACHER vs baseline role-group gate:", selection_check["decision"], flush=True)

    # 4. Score strictly TRAIN431 grouped candidates with teacher
    teacher_train_logits = score_pairs_batched(teacher_model, teacher_tok, train_pairs, batch_size=32, use_amp=True)
    assert len(teacher_train_logits) == len(train_pairs) == len(base_train_logits)
    assert all(math.isfinite(x) for x in teacher_train_logits)
    assert all(math.isfinite(x) for x in base_train_logits)

    del teacher_model
    torch.cuda.empty_cache()

    # Compute global std ratio for MarginMSE scale alignment (TRAIN431 only!)
    import statistics
    std_base = statistics.pstdev(base_train_logits)
    std_teacher = statistics.pstdev(teacher_train_logits)
    mean_base = statistics.mean(base_train_logits)
    mean_teacher = statistics.mean(teacher_train_logits)

    # Write TRAIN-only cache
    idx = 0
    cache_rows = []
    for g in train_groups:
        cands_out = []
        for c in g["candidates"]:
            cands_out.append(
                {
                    **c,
                    "base_logit": float(base_train_logits[idx]),
                    "teacher_logit": float(teacher_train_logits[idx]),
                }
            )
            idx += 1
        cache_rows.append(
            {
                "query_id": g["query_id"],
                "query": g["query"],
                "doc_id": g["doc_id"],
                "canonical_family": g["canonical_family"],
                "candidates": cands_out,
            }
        )
    cache_path = args.output / "train431_teacher_cache.jsonl"
    cache_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in cache_rows),
        encoding="utf-8",
    )

    summary = {
        "schema": "train431-p5-step0-v1",
        "device": torch.cuda.get_device_name(0),
        "teacher_model": args.teacher_model,
        "optimizer_steps": 0,
        "locked_test_read": False,
        "bundle_manifest_sha256": core.sha256_file(args.bundle / "manifest.json"),
        "train_cache_sha256": hashlib.sha256(cache_path.read_bytes()).hexdigest(),
        "train_queries": len(cache_rows),
        "train_pairs_scored": idx,
        "train_logit_stats": {
            "base_mean": mean_base,
            "base_std": std_base,
            "teacher_mean": mean_teacher,
            "teacher_std": std_teacher,
            "scale_ratio_base_over_teacher": std_base / max(1e-6, std_teacher),
        },
        "baseline_macro": base_metrics["macro"],
        "baseline_diag": base_diag,
        "teacher_val70_macro": teacher_val_metrics["macro"],
        "teacher_val70_selection_check": selection_check,
        "teacher_diag": teacher_diag,
        "elapsed_seconds": time.perf_counter() - t0,
    }
    (args.output / "step0_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print("Step 0 complete in", round(summary["elapsed_seconds"], 1), "s", flush=True)


if __name__ == "__main__":
    main()
