"""Iter 1: WiSE-FT Weight Interpolation (Model Soup) between frozen base-model and P5 checkpoints on local CUDA."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import gc
import json
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from eval_gate1 import DEFAULT_BASE_METRICS, DEFAULT_BUNDLE, evaluate_gate1, load_core


REPO_ROOT = Path(__file__).resolve().parents[4]


def predict_validation_fast(model: Any, tokenizer: Any, validation: list[dict[str, Any]], device: str, batch_size: int = 8) -> dict[tuple[str, str], float]:
    model.eval()
    score_map: dict[tuple[str, str], float] = {}
    with torch.inference_mode():
        for row in validation:
            candidates = row["candidates"]
            qid = str(row["query_id"])
            for start in range(0, len(candidates), batch_size):
                batch = candidates[start : start + batch_size]
                encoded = tokenizer(
                    [row["query"]] * len(batch),
                    [x["passage"] for x in batch],
                    padding=True,
                    truncation=True,
                    max_length=384,
                    return_tensors="pt",
                ).to(device)
                logits = model(**encoded).logits.reshape(-1).float().cpu().tolist()
                for item, score in zip(batch, logits):
                    score_map[(qid, item["chunk_id"])] = float(score)
    return score_map


def interpolate_state_dicts(
    base_sd: dict[str, torch.Tensor],
    ft_sd: dict[str, torch.Tensor],
    lam: float,
) -> dict[str, torch.Tensor]:
    if set(base_sd) != set(ft_sd):
        missing = set(base_sd) ^ set(ft_sd)
        raise ValueError(f"State dict key mismatch: {missing}")
    soup_sd: dict[str, torch.Tensor] = {}
    for k in base_sd:
        t_base = base_sd[k]
        t_ft = ft_sd[k]
        if torch.is_floating_point(t_base):
            soup_sd[k] = ((1.0 - lam) * t_base.float() + lam * t_ft.float()).to(t_base.dtype)
        else:
            soup_sd[k] = t_base.clone()
    return soup_sd


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, default=DEFAULT_BUNDLE)
    parser.add_argument(
        "--checkpoints",
        nargs="+",
        type=Path,
        default=[
            REPO_ROOT / "reports" / "overnight-2026-12-07" / "colab-p5" / "checkpoints" / "A1_3_sharper_distill-epoch1",
            REPO_ROOT / "reports" / "overnight-2026-12-07" / "colab-p5" / "checkpoints" / "A1_3_sharper_distill-epoch2",
        ],
    )
    parser.add_argument("--lambdas", nargs="+", type=float, default=[0.15, 0.25, 0.35, 0.50])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    core = load_core(args.bundle)
    validation = core.read_jsonl(args.bundle / "validation.jsonl")
    roles = core.read_jsonl(args.bundle / "validation-roles.jsonl")
    baseline_metrics = json.loads(DEFAULT_BASE_METRICS.read_text(encoding="utf-8"))["baseline"]

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(args.bundle / "tokenizer", local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(args.bundle / "base-model", local_files_only=True)
    base_sd = {k: v.cpu().clone() for k, v in model.state_dict().items()}
    model = model.to(device).eval()

    args.output.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []

    for ckpt_dir in args.checkpoints:
        ckpt_name = ckpt_dir.name
        ft_model = AutoModelForSequenceClassification.from_pretrained(ckpt_dir, local_files_only=True)
        ft_sd = {k: v.cpu().clone() for k, v in ft_model.state_dict().items()}
        del ft_model
        gc.collect()
        for lam in args.lambdas:
            run_id = f"soup-{ckpt_name}-lam{int(round(lam * 100)):02d}"
            soup_sd = interpolate_state_dicts(base_sd, ft_sd, lam)
            model.load_state_dict(soup_sd, strict=True)

            scores = predict_validation_fast(model, tok, validation, device, batch_size=8)
            rep = evaluate_gate1(
                run_id=run_id,
                scores=scores,
                validation=validation,
                roles=roles,
                core=core,
                baseline_metrics=baseline_metrics,
            )
            rep["lambda"] = lam
            rep["source_checkpoint"] = str(ckpt_dir)

            if rep["gate1_pass"]:
                ckpt_out = args.output / "checkpoints" / run_id
                ckpt_out.mkdir(parents=True, exist_ok=True)
                # Save directly via a CPU clone of state_dict without moving GPU model
                save_model = AutoModelForSequenceClassification.from_pretrained(args.bundle / "base-model", local_files_only=True)
                save_model.load_state_dict(soup_sd, strict=True)
                save_model.save_pretrained(ckpt_out, safe_serialization=True)
                tok.save_pretrained(ckpt_out)
                del save_model
                rep["checkpoint_dir"] = str(ckpt_out)
            else:
                rep["checkpoint_dir"] = None

            del soup_sd
            results.append(rep)
            m = rep["macro"]
            print(
                f"[{run_id}] gate1={rep['gate1_pass']} MRR={m['mrr10']:.4f} nDCG={m['ndcg10']:.4f} "
                f"AllFact={m['all_fact_coverage10']:.4f} Drops={len(rep['role_group_drops'])} "
                f"007={rep['diag_ranks']['v3-val-007']} 026={rep['diag_ranks']['v3-val-026']}",
                flush=True,
            )
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    (args.output / "soup_val70_results.json").write_text(
        json.dumps({"results": results, "locked_test_read": False}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
