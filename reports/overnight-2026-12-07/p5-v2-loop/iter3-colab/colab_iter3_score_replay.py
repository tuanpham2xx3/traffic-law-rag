"""Score Runtime-Corpus Replay dataset on Colab GPU with BOTH frozen base-model and BAAI/bge-reranker-v2-m3 teacher (preserving canon_logit)."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer


def score_groups(
    model: AutoModelForSequenceClassification,
    tokenizer: AutoTokenizer,
    groups: list[dict],
    *,
    max_length: int = 384,
    batch_size: int = 32,
    use_fp16: bool = True,
) -> list[list[float]]:
    model.eval()
    all_scores: list[list[float]] = []
    with torch.inference_mode():
        for idx, g in enumerate(groups, 1):
            q = g["query"]
            cands = g["candidates"]
            q_scores: list[float] = []
            for start in range(0, len(cands), batch_size):
                batch = cands[start : start + batch_size]
                enc = tokenizer(
                    [q] * len(batch),
                    [c["passage"] for c in batch],
                    padding=True,
                    truncation=True,
                    max_length=max_length,
                    return_tensors="pt",
                ).to("cuda")
                if use_fp16:
                    with torch.amp.autocast("cuda", dtype=torch.float16):
                        logits = model(**enc).logits.reshape(-1).float().cpu().tolist()
                else:
                    logits = model(**enc).logits.reshape(-1).float().cpu().tolist()
                q_scores.extend(float(x) for x in logits)
            all_scores.append(q_scores)
            if idx % 50 == 0 or idx == len(groups):
                print(f"  scored {idx}/{len(groups)} groups", flush=True)
    return all_scores


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--replay", type=Path, required=True)
    parser.add_argument("--out-cache", type=Path, required=True)
    parser.add_argument("--out-summary", type=Path, required=True)
    parser.add_argument("--teacher-model", default="BAAI/bge-reranker-v2-m3")
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA_REQUIRED")

    groups = [json.loads(line) for line in args.replay.read_text(encoding="utf-8").splitlines() if line.strip()]
    t0 = time.perf_counter()

    # 1. Score with frozen baseline (base-model) in FP32 for exact logit anchor
    base_tok = AutoTokenizer.from_pretrained(args.bundle / "tokenizer", local_files_only=True)
    base_model = AutoModelForSequenceClassification.from_pretrained(args.bundle / "base-model", local_files_only=True).to("cuda").eval()
    base_scores = score_groups(base_model, base_tok, groups, max_length=384, batch_size=32, use_fp16=False)
    del base_model
    torch.cuda.empty_cache()

    # 2. Score with BAAI/bge-reranker-v2-m3 teacher in FP16
    teacher_tok = AutoTokenizer.from_pretrained(args.teacher_model)
    teacher_model = AutoModelForSequenceClassification.from_pretrained(args.teacher_model, torch_dtype=torch.float16).to("cuda").eval()
    teacher_scores = score_groups(teacher_model, teacher_tok, groups, max_length=384, batch_size=32, use_fp16=True)
    del teacher_model
    torch.cuda.empty_cache()

    flat_base: list[float] = []
    flat_teacher: list[float] = []
    flat_canon: list[float] = []
    out_lines: list[str] = []
    for g, b_sc, t_sc in zip(groups, base_scores, teacher_scores, strict=True):
        new_cands = []
        for c, b_val, t_val in zip(g["candidates"], b_sc, t_sc, strict=True):
            c_copy = dict(c)
            assert "canon_logit" in c_copy and c_copy["canon_logit"] is not None, "Missing canon_logit"
            c_copy["base_logit"] = b_val
            c_copy["teacher_logit"] = t_val
            new_cands.append(c_copy)
            flat_base.append(b_val)
            flat_teacher.append(t_val)
            flat_canon.append(float(c_copy["canon_logit"]))
        g_copy = dict(g)
        g_copy["candidates"] = new_cands
        out_lines.append(json.dumps(g_copy, ensure_ascii=False))

    args.out_cache.parent.mkdir(parents=True, exist_ok=True)
    args.out_cache.write_text("\n".join(out_lines) + "\n", encoding="utf-8")

    b_std = statistics.pstdev(flat_base)
    t_std = statistics.pstdev(flat_teacher)
    c_std = statistics.pstdev(flat_canon)
    summary = {
        "schema": "runtime-replay-dual-teacher-step0-v1",
        "query_count": len(groups),
        "total_candidates": len(flat_base),
        "teacher_model": args.teacher_model,
        "canon_model": "models/legal-reranker-int8/model-int8.onnx",
        "gpu": torch.cuda.get_device_name(0),
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
        "base_mean": statistics.mean(flat_base),
        "base_std": b_std,
        "teacher_mean": statistics.mean(flat_teacher),
        "teacher_std": t_std,
        "canon_mean": statistics.mean(flat_canon),
        "canon_std": c_std,
        "scale_ratio_base_over_teacher": b_std / t_std if t_std > 0 else 1.0,
        "scale_ratio_base_over_canon": b_std / c_std if c_std > 0 else 1.0,
        "cache_sha256": hashlib.sha256(args.out_cache.read_bytes()).hexdigest(),
        "locked_test_read": False,
    }
    args.out_summary.parent.mkdir(parents=True, exist_ok=True)
    args.out_summary.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
