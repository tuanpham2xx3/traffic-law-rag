"""Step 0 on Colab GPU (Case 3): Score S431 + 920 Replay with Canonical FP32, BGE-M3, and Jina-v2."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import hashlib
import json
import math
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
                for x in logits:
                    fx = float(x)
                    if not math.isfinite(fx):
                        raise ValueError(f"Non-finite logit in group {idx}: {fx}")
                    q_scores.append(fx)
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
    parser.add_argument("--bge-model", default="BAAI/bge-reranker-v2-m3")
    parser.add_argument("--jina-model", default="jinaai/jina-reranker-v2-base-multilingual")
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA_REQUIRED")

    t0 = time.perf_counter()
    s431_groups = [json.loads(l) for l in args.s431_cache.read_text(encoding="utf-8").splitlines() if l.strip()]
    replay_groups = [json.loads(l) for l in args.replay.read_text(encoding="utf-8").splitlines() if l.strip()]

    need_s431 = not args.out_s431_summary.is_file() or not args.out_s431.is_file()
    need_replay = not args.out_replay_summary.is_file() or not args.out_replay.is_file()

    if not need_s431 and not need_replay:
        print("Step 0 multi-teacher caches already complete.", flush=True)
        return

    canon_s431_scores: list[list[float]] | None = None
    canon_rep_scores: list[list[float]] | None = None
    if need_s431 or need_replay:
        canon_tok = AutoTokenizer.from_pretrained(args.canon_dir, local_files_only=True)
        canon_model = AutoModelForSequenceClassification.from_pretrained(args.canon_dir, local_files_only=True).to("cuda").eval()
        if need_s431:
            print(f"Scoring S431 ({len(s431_groups)} groups) with Canonical FP32...", flush=True)
            canon_s431_scores = score_groups(canon_model, canon_tok, s431_groups, max_length=384, batch_size=32, use_fp16=False)
        if need_replay:
            print(f"Scoring Replay ({len(replay_groups)} groups) with Canonical FP32...", flush=True)
            canon_rep_scores = score_groups(canon_model, canon_tok, replay_groups, max_length=384, batch_size=32, use_fp16=False)
        del canon_model
        torch.cuda.empty_cache()

    bge_rep_scores: list[list[float]] | None = None
    if need_replay:
        print(f"Scoring Replay ({len(replay_groups)} groups) with {args.bge_model} FP16...", flush=True)
        bge_tok = AutoTokenizer.from_pretrained(args.bge_model)
        bge_model = AutoModelForSequenceClassification.from_pretrained(args.bge_model, torch_dtype=torch.float16).to("cuda").eval()
        bge_rep_scores = score_groups(bge_model, bge_tok, replay_groups, max_length=384, batch_size=32, use_fp16=True)
        del bge_model
        torch.cuda.empty_cache()

    jina_s431_scores: list[list[float]] | None = None
    jina_rep_scores: list[list[float]] | None = None
    if need_s431 or need_replay:
        print(f"Loading Jina-v2 teacher {args.jina_model} (trust_remote_code=True)...", flush=True)
        import transformers.models.xlm_roberta.modeling_xlm_roberta as xlm_mod

        if not hasattr(xlm_mod, "create_position_ids_from_input_ids"):
            def create_position_ids_from_input_ids(input_ids, padding_idx, past_key_values_length=0):
                mask = input_ids.ne(padding_idx).int()
                incremental_indices = (torch.cumsum(mask, dim=1).type_as(mask) + past_key_values_length) * mask
                return incremental_indices.long() + padding_idx

            xlm_mod.create_position_ids_from_input_ids = create_position_ids_from_input_ids

        jina_tok = AutoTokenizer.from_pretrained(args.jina_model, trust_remote_code=True)
        jina_model = (
            AutoModelForSequenceClassification.from_pretrained(
                args.jina_model,
                trust_remote_code=True,
            )
            .half()
            .to("cuda")
            .eval()
        )
        if need_s431:
            print(f"Scoring S431 ({len(s431_groups)} groups) with Jina-v2 FP16...", flush=True)
            jina_s431_scores = score_groups(jina_model, jina_tok, s431_groups, max_length=384, batch_size=32, use_fp16=True)
        if need_replay:
            print(f"Scoring Replay ({len(replay_groups)} groups) with Jina-v2 FP16...", flush=True)
            jina_rep_scores = score_groups(jina_model, jina_tok, replay_groups, max_length=384, batch_size=32, use_fp16=True)
        del jina_model
        torch.cuda.empty_cache()

    if need_s431:
        assert canon_s431_scores is not None and jina_s431_scores is not None
        flat_c, flat_b, flat_j = [], [], []
        out_lines = []
        for g, c_sc, j_sc in zip(s431_groups, canon_s431_scores, jina_s431_scores, strict=True):
            new_cands = []
            for c, c_val, j_val in zip(g["candidates"], c_sc, j_sc, strict=True):
                cc = dict(c)
                b_val = float(cc["teacher_logit"])
                cc["canon_fp32_logit"] = c_val
                cc["bge_logit"] = b_val
                cc["jina_logit"] = j_val
                new_cands.append(cc)
                flat_c.append(c_val)
                flat_b.append(b_val)
                flat_j.append(j_val)
            gc = dict(g)
            gc["candidates"] = new_cands
            out_lines.append(json.dumps(gc, ensure_ascii=False))
        args.out_s431.parent.mkdir(parents=True, exist_ok=True)
        args.out_s431.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        c_std = statistics.pstdev(flat_c)
        b_std = statistics.pstdev(flat_b)
        j_std = statistics.pstdev(flat_j)
        assert c_std > 0 and b_std > 0 and j_std > 0
        s431_sum = {
            "schema": "s431-multi-teacher-step0-v1",
            "query_count": len(s431_groups),
            "total_candidates": len(flat_c),
            "bge_model": args.bge_model,
            "jina_model": args.jina_model,
            "canon_fp32_mean": statistics.mean(flat_c),
            "canon_fp32_std": c_std,
            "bge_mean": statistics.mean(flat_b),
            "bge_std": b_std,
            "jina_mean": statistics.mean(flat_j),
            "jina_std": j_std,
            "cache_sha256": hashlib.sha256(args.out_s431.read_bytes()).hexdigest(),
            "locked_test_read": False,
        }
        args.out_s431_summary.parent.mkdir(parents=True, exist_ok=True)
        args.out_s431_summary.write_text(json.dumps(s431_sum, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("S431 Step0 Multi-Teacher:", json.dumps(s431_sum, indent=2), flush=True)

    if need_replay:
        assert canon_rep_scores is not None and bge_rep_scores is not None and jina_rep_scores is not None
        flat_c, flat_b, flat_j, flat_ci = [], [], [], []
        out_lines = []
        for g, c_sc, b_sc, j_sc in zip(replay_groups, canon_rep_scores, bge_rep_scores, jina_rep_scores, strict=True):
            new_cands = []
            for c, c_val, b_val, j_val in zip(g["candidates"], c_sc, b_sc, j_sc, strict=True):
                cc = dict(c)
                assert "canon_logit" in cc and cc["canon_logit"] is not None, "Missing canon_logit"
                cc["canon_fp32_logit"] = c_val
                cc["bge_logit"] = b_val
                cc["jina_logit"] = j_val
                new_cands.append(cc)
                flat_c.append(c_val)
                flat_b.append(b_val)
                flat_j.append(j_val)
                flat_ci.append(float(cc["canon_logit"]))
            gc = dict(g)
            gc["candidates"] = new_cands
            out_lines.append(json.dumps(gc, ensure_ascii=False))
        args.out_replay.parent.mkdir(parents=True, exist_ok=True)
        args.out_replay.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        c_std = statistics.pstdev(flat_c)
        b_std = statistics.pstdev(flat_b)
        j_std = statistics.pstdev(flat_j)
        ci_std = statistics.pstdev(flat_ci)
        assert c_std > 0 and b_std > 0 and j_std > 0
        rep_sum = {
            "schema": "runtime-replay-multi-teacher-step0-v1",
            "query_count": len(replay_groups),
            "total_candidates": len(flat_c),
            "bge_model": args.bge_model,
            "jina_model": args.jina_model,
            "gpu": torch.cuda.get_device_name(0),
            "elapsed_seconds": round(time.perf_counter() - t0, 2),
            "canon_fp32_mean": statistics.mean(flat_c),
            "canon_fp32_std": c_std,
            "bge_mean": statistics.mean(flat_b),
            "bge_std": b_std,
            "jina_mean": statistics.mean(flat_j),
            "jina_std": j_std,
            "canon_int8_mean": statistics.mean(flat_ci),
            "canon_int8_std": ci_std,
            "cache_sha256": hashlib.sha256(args.out_replay.read_bytes()).hexdigest(),
            "locked_test_read": False,
        }
        args.out_replay_summary.parent.mkdir(parents=True, exist_ok=True)
        args.out_replay_summary.write_text(json.dumps(rep_sum, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("Replay Step0 Multi-Teacher:", json.dumps(rep_sum, indent=2), flush=True)


if __name__ == "__main__":
    main()
