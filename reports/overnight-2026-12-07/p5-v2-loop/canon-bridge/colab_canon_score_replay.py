"""Step 0 on Colab GPU: Score S431 + 920 Runtime-Replay with Canonical FP32 and BAAI/bge-reranker-v2-m3."""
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
    use_fp16: bool = False,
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
            if idx % 100 == 0 or idx == len(groups):
                print(f"  scored {idx}/{len(groups)} groups", flush=True)
    return all_scores


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--canon-dir", type=Path, required=True)
    parser.add_argument("--s431-cache", type=Path, required=True)
    parser.add_argument("--replay", type=Path, required=True)
    parser.add_argument("--out-s431", type=Path, required=True)
    parser.add_argument("--out-s431-summary", type=Path, required=True)
    parser.add_argument("--out-replay", type=Path, required=True)
    parser.add_argument("--out-replay-summary", type=Path, required=True)
    parser.add_argument("--teacher-model", default="BAAI/bge-reranker-v2-m3")
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA_REQUIRED")

    t0 = time.perf_counter()
    canon_tok = AutoTokenizer.from_pretrained(args.canon_dir, local_files_only=True)
    canon_model = AutoModelForSequenceClassification.from_pretrained(args.canon_dir, local_files_only=True).to("cuda").eval()

    # 1. Score S431 with Canonical FP32 (preserving base_logit and teacher_logit)
    if not args.out_s431_summary.is_file() or not args.out_s431.is_file():
        s431_groups = [json.loads(l) for l in args.s431_cache.read_text(encoding="utf-8").splitlines() if l.strip()]
        print(f"Scoring S431 ({len(s431_groups)} groups) with Canonical FP32...", flush=True)
        canon_s431_scores = score_groups(canon_model, canon_tok, s431_groups, max_length=384, batch_size=32, use_fp16=False)
        flat_c, flat_t = [], []
        out_lines = []
        for g, c_sc in zip(s431_groups, canon_s431_scores, strict=True):
            new_cands = []
            for c, c_val in zip(g["candidates"], c_sc, strict=True):
                cc = dict(c)
                cc["canon_fp32_logit"] = c_val
                new_cands.append(cc)
                flat_c.append(c_val)
                flat_t.append(float(cc["teacher_logit"]))
            gc = dict(g)
            gc["candidates"] = new_cands
            out_lines.append(json.dumps(gc, ensure_ascii=False))
        args.out_s431.parent.mkdir(parents=True, exist_ok=True)
        args.out_s431.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        c_std = statistics.pstdev(flat_c)
        t_std = statistics.pstdev(flat_t)
        s431_sum = {
            "schema": "s431-canon-fp32-step0-v1",
            "query_count": len(s431_groups),
            "total_candidates": len(flat_c),
            "canon_fp32_mean": statistics.mean(flat_c),
            "canon_fp32_std": c_std,
            "teacher_mean": statistics.mean(flat_t),
            "teacher_std": t_std,
            "scale_ratio_canon_over_teacher": c_std / t_std if t_std > 0 else 1.0,
            "cache_sha256": hashlib.sha256(args.out_s431.read_bytes()).hexdigest(),
            "locked_test_read": False,
        }
        args.out_s431_summary.parent.mkdir(parents=True, exist_ok=True)
        args.out_s431_summary.write_text(json.dumps(s431_sum, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("S431 Step0:", json.dumps(s431_sum, indent=2), flush=True)

    # 2. Score 920 Runtime-Replay with Canonical FP32 and BAAI/bge-reranker-v2-m3
    if not args.out_replay_summary.is_file() or not args.out_replay.is_file():
        replay_groups = [json.loads(l) for l in args.replay.read_text(encoding="utf-8").splitlines() if l.strip()]
        print(f"Scoring Replay ({len(replay_groups)} groups) with Canonical FP32...", flush=True)
        canon_rep_scores = score_groups(canon_model, canon_tok, replay_groups, max_length=384, batch_size=32, use_fp16=False)
        del canon_model
        torch.cuda.empty_cache()

        print(f"Scoring Replay ({len(replay_groups)} groups) with {args.teacher_model} FP16...", flush=True)
        teacher_tok = AutoTokenizer.from_pretrained(args.teacher_model)
        teacher_model = AutoModelForSequenceClassification.from_pretrained(args.teacher_model, torch_dtype=torch.float16).to("cuda").eval()
        teacher_rep_scores = score_groups(teacher_model, teacher_tok, replay_groups, max_length=384, batch_size=32, use_fp16=True)
        del teacher_model
        torch.cuda.empty_cache()

        flat_cfp32, flat_t, flat_cint8 = [], [], []
        out_lines = []
        for g, c_sc, t_sc in zip(replay_groups, canon_rep_scores, teacher_rep_scores, strict=True):
            new_cands = []
            for c, c_val, t_val in zip(g["candidates"], c_sc, t_sc, strict=True):
                cc = dict(c)
                assert "canon_logit" in cc and cc["canon_logit"] is not None, "Missing canon_logit"
                cc["canon_fp32_logit"] = c_val
                cc["teacher_logit"] = t_val
                new_cands.append(cc)
                flat_cfp32.append(c_val)
                flat_t.append(t_val)
                flat_cint8.append(float(cc["canon_logit"]))
            gc = dict(g)
            gc["candidates"] = new_cands
            out_lines.append(json.dumps(gc, ensure_ascii=False))

        args.out_replay.parent.mkdir(parents=True, exist_ok=True)
        args.out_replay.write_text("\n".join(out_lines) + "\n", encoding="utf-8")

        cf_std = statistics.pstdev(flat_cfp32)
        t_std = statistics.pstdev(flat_t)
        ci_std = statistics.pstdev(flat_cint8)
        rep_sum = {
            "schema": "runtime-replay-canon-fp32-dual-teacher-step0-v1",
            "query_count": len(replay_groups),
            "total_candidates": len(flat_cfp32),
            "teacher_model": args.teacher_model,
            "gpu": torch.cuda.get_device_name(0),
            "elapsed_seconds": round(time.perf_counter() - t0, 2),
            "canon_fp32_mean": statistics.mean(flat_cfp32),
            "canon_fp32_std": cf_std,
            "teacher_mean": statistics.mean(flat_t),
            "teacher_std": t_std,
            "canon_int8_mean": statistics.mean(flat_cint8),
            "canon_int8_std": ci_std,
            "scale_ratio_canon_over_teacher": cf_std / t_std if t_std > 0 else 1.0,
            "cache_sha256": hashlib.sha256(args.out_replay.read_bytes()).hexdigest(),
            "locked_test_read": False,
        }
        args.out_replay_summary.parent.mkdir(parents=True, exist_ok=True)
        args.out_replay_summary.write_text(json.dumps(rep_sum, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("Replay Step0:", json.dumps(rep_sum, indent=2), flush=True)
    else:
        del canon_model
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
