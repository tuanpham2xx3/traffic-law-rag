"""Case 2 Colab GPU Trainer: Fine-tune directly from Canonical FP32 on upsampled S431 + 920 Runtime-Replay."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import json
import math
import random
import time
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_cosine_schedule_with_warmup


RUNTIME_DOC_IDS = {
    "LAW-DUONGBO-2024",
    "LAW-TTATGTDB-2024",
    "ND-165-2024",
    "ND-168-2024",
    "ND-238-2026",
    "ND-241-2026",
    "TT-105-2026-BCA",
    "TT-13-2025-BCA",
    "TT-47-2024-BGTVT",
    "TT-51-2025-BCA",
    "TT-65-2024-BCA",
    "TT-79-2024-BCA",
}


def freeze_lower_layers(model: AutoModelForSequenceClassification, freeze_layers: int) -> dict[str, int]:
    total_params = 0
    trainable_params = 0
    for name, param in model.named_parameters():
        total_params += param.numel()
        should_freeze = False
        if freeze_layers > 0:
            if ".embeddings." in name:
                should_freeze = True
            for layer_idx in range(freeze_layers):
                if f".encoder.layer.{layer_idx}." in name:
                    should_freeze = True
                    break
        param.requires_grad = not should_freeze
        if param.requires_grad:
            trainable_params += param.numel()
    return {"total_params": total_params, "trainable_params": trainable_params, "freeze_layers": freeze_layers}


def compute_s431_loss(
    logits: torch.Tensor,
    cands: list[dict[str, Any]],
    scale_ratio: float,
    anch_weight: float,
) -> torch.Tensor:
    canon_logits = torch.tensor([float(c["canon_fp32_logit"]) for c in cands], device=logits.device, dtype=torch.float32)
    teacher_logits = torch.tensor([float(c["teacher_logit"]) for c in cands], device=logits.device, dtype=torch.float32)

    pos_idx = [i for i, c in enumerate(cands) if c.get("label") == 1.0]
    neg_idx = [i for i, c in enumerate(cands) if c.get("label") == 0.0]

    s_diff = logits.unsqueeze(1) - logits.unsqueeze(0)
    t_diff = (teacher_logits.unsqueeze(1) - teacher_logits.unsqueeze(0)) * scale_ratio
    l_mmse = F.mse_loss(s_diff, t_diff)

    T = 1.5
    l_kl = (T * T) * F.kl_div(F.log_softmax(logits / T, dim=0), F.softmax(teacher_logits / T, dim=0), reduction="sum")
    if pos_idx and neg_idx:
        l_pair = torch.stack([F.softplus(2.5 - (logits[pi] - logits[neg_idx])).mean() for pi in pos_idx]).mean()
    else:
        l_pair = torch.tensor(0.0, device=logits.device, dtype=torch.float32)
    l_anch = F.mse_loss(logits, canon_logits)
    return 0.35 * l_mmse + 0.65 * l_kl + 0.25 * l_pair + anch_weight * l_anch


def compute_dual_replay_loss(
    logits: torch.Tensor,
    cands: list[dict[str, Any]],
    stats: dict[str, float],
    canon_weight: float,
    anch_weight: float,
) -> torch.Tensor:
    canon_logits = torch.tensor([float(c["canon_fp32_logit"]) for c in cands], device=logits.device, dtype=torch.float32)
    bge_logits = torch.tensor([float(c["teacher_logit"]) for c in cands], device=logits.device, dtype=torch.float32)

    canon_z = (canon_logits - stats["canon_fp32_mean"]) / stats["canon_fp32_std"]
    bge_z = (bge_logits - stats["teacher_mean"]) / stats["teacher_std"]
    ens_z = canon_weight * canon_z + (1.0 - canon_weight) * bge_z
    target_logits = stats["canon_fp32_mean"] + stats["canon_fp32_std"] * ens_z

    s_diff = logits.unsqueeze(1) - logits.unsqueeze(0)
    t_diff = target_logits.unsqueeze(1) - target_logits.unsqueeze(0)
    l_mmse = F.mse_loss(s_diff, t_diff)

    T = 1.5
    l_kl = (T * T) * F.kl_div(F.log_softmax(logits / T, dim=0), F.softmax(target_logits / T, dim=0), reduction="sum")
    l_anch = F.mse_loss(logits, canon_logits)
    return 0.40 * l_mmse + 0.60 * l_kl + anch_weight * l_anch


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--init-model", type=Path, required=True)
    parser.add_argument("--s431-cache", type=Path, required=True)
    parser.add_argument("--s431-summary", type=Path, required=True)
    parser.add_argument("--replay-cache", type=Path, required=True)
    parser.add_argument("--replay-summary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--lr", type=float, default=1e-5)
    parser.add_argument("--freeze-layers", type=int, default=0)
    parser.add_argument("--s431-repeat", type=int, default=1)
    parser.add_argument("--s431-anch", type=float, default=0.05)
    parser.add_argument("--replay-anch", type=float, default=0.35)
    parser.add_argument("--canon-weight", type=float, default=0.80)
    parser.add_argument("--replay-weight", type=float, default=1.0)
    parser.add_argument("--runtime-s431-weight", type=float, default=1.2)
    parser.add_argument("--seed", type=int, default=202612077)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA_REQUIRED")

    scripts_dir = args.repo / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts"
    if str(args.repo) not in sys.path:
        sys.path.insert(0, str(args.repo))
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))

    from eval_gate1 import DEFAULT_BASE_METRICS, evaluate_gate1, load_core

    core = load_core(args.bundle)
    validation = core.read_jsonl(args.bundle / "validation.jsonl")
    roles = core.read_jsonl(args.bundle / "validation-roles.jsonl")
    baseline_metrics = json.loads(DEFAULT_BASE_METRICS.read_text(encoding="utf-8"))["baseline"]
    val_qids = {str(r["query_id"]) for r in validation}

    s431_groups = [json.loads(l) for l in args.s431_cache.read_text(encoding="utf-8").splitlines() if l.strip()]
    replay_groups = [json.loads(l) for l in args.replay_cache.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(s431_groups) == 431
    assert len(replay_groups) == 920
    assert not (val_qids & {str(g["query_id"]) for g in s431_groups})
    assert not (val_qids & {str(g["query_id"]) for g in replay_groups})

    s431_scale = float(json.loads(args.s431_summary.read_text(encoding="utf-8"))["scale_ratio_canon_over_teacher"])
    rep_sum = json.loads(args.replay_summary.read_text(encoding="utf-8"))
    replay_stats = {
        "canon_fp32_mean": float(rep_sum["canon_fp32_mean"]),
        "canon_fp32_std": float(rep_sum["canon_fp32_std"]),
        "teacher_mean": float(rep_sum["teacher_mean"]),
        "teacher_std": float(rep_sum["teacher_std"]),
    }

    combined: list[tuple[str, dict[str, Any]]] = (
        [("s431", g) for g in s431_groups] * max(1, int(args.s431_repeat))
        + [("replay", g) for g in replay_groups]
    )

    args.output.mkdir(parents=True, exist_ok=True)
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)

    tokenizer = AutoTokenizer.from_pretrained(args.init_model, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(args.init_model, local_files_only=True).to("cuda")

    freeze_info = freeze_lower_layers(model, args.freeze_layers)
    grad_accum = 8
    total_steps = args.epochs * math.ceil(len(combined) / grad_accum)
    warmup_steps = max(1, int(0.1 * total_steps))
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.lr, weight_decay=0.01)
    scheduler = get_cosine_schedule_with_warmup(optimizer, num_warmup_steps=warmup_steps, num_training_steps=total_steps)

    runs = []
    opt_steps = 0
    for epoch in range(1, args.epochs + 1):
        started = time.perf_counter()
        model.train()
        order = list(range(len(combined)))
        random.Random(args.seed + epoch).shuffle(order)
        optimizer.zero_grad(set_to_none=True)
        epoch_losses: list[float] = []
        for idx_in_epoch, c_idx in enumerate(order):
            src, g = combined[c_idx]
            cands = g["candidates"]
            enc = tokenizer(
                [g["query"]] * len(cands),
                [c["passage"] for c in cands],
                padding=True,
                truncation=True,
                max_length=384,
                return_tensors="pt",
            ).to("cuda")
            logits = model(**enc).logits.reshape(-1).float()
            if src == "s431":
                loss = compute_s431_loss(logits, cands, s431_scale, args.s431_anch)
                if g.get("doc_id") in RUNTIME_DOC_IDS:
                    loss = loss * args.runtime_s431_weight
            else:
                loss = compute_dual_replay_loss(
                    logits,
                    cands,
                    replay_stats,
                    canon_weight=args.canon_weight,
                    anch_weight=args.replay_anch,
                ) * args.replay_weight
            if not torch.isfinite(loss):
                raise ValueError(f"nonfinite_loss:{args.run_name}:epoch{epoch}")
            window = min(grad_accum, len(order) - (idx_in_epoch // grad_accum) * grad_accum)
            (loss / window).backward()
            epoch_losses.append(float(loss.detach()))
            if (idx_in_epoch + 1) % grad_accum == 0 or idx_in_epoch + 1 == len(order):
                torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0, error_if_nonfinite=True)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)
                opt_steps += 1
            if (idx_in_epoch + 1) % 250 == 0 or (idx_in_epoch + 1) == len(order):
                print(
                    f"  [{args.run_name} ep{epoch}] {idx_in_epoch + 1}/{len(order)} loss={sum(epoch_losses[-250:])/len(epoch_losses[-250:]):.4f}",
                    flush=True,
                )

        model.eval()
        scores = core.predict_validation(model, tokenizer, validation, {"max_length": 384}, "cuda")
        run_id = f"{args.run_name}-epoch{epoch}"
        run_dir = args.output / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "validation-scores.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in core.score_rows(validation, scores)),
            encoding="utf-8",
        )
        rep = evaluate_gate1(
            run_id=run_id,
            scores=scores,
            validation=validation,
            roles=roles,
            core=core,
            baseline_metrics=baseline_metrics,
        )

        ckpt = run_dir / "checkpoint"
        model.save_pretrained(ckpt, safe_serialization=True)
        tokenizer.save_pretrained(ckpt)

        summary = {
            "run_id": run_id,
            "init_model": str(args.init_model),
            "epoch": epoch,
            "lr": args.lr,
            "s431_repeat": args.s431_repeat,
            "freeze_info": freeze_info,
            "s431_anch": args.s431_anch,
            "replay_anch": args.replay_anch,
            "canon_weight": args.canon_weight,
            "replay_weight": args.replay_weight,
            "runtime_s431_weight": args.runtime_s431_weight,
            "optimizer_steps": opt_steps,
            "mean_loss": sum(epoch_losses) / len(epoch_losses),
            "elapsed_seconds": round(time.perf_counter() - started, 2),
            "gate1_pass": rep["gate1_pass"],
            "role_group_decision": rep["role_group_decision"],
            "role_group_drops": rep["role_group_drops"],
            "macro": rep["macro"],
            "diag_ranks": rep["diag_ranks"],
            "locked_test_read": False,
            "model_promoted": False,
        }
        (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        runs.append(summary)
        m = rep["macro"]
        print(
            f"[{run_id}] MRR={m['mrr10']:.4f} nDCG={m['ndcg10']:.4f} AllFact={m['all_fact_coverage10']:.4f} "
            f"Gate1={rep['gate1_pass']} Drops={len(rep['role_group_drops'])} 007={rep['diag_ranks']['v3-val-007']} 026={rep['diag_ranks']['v3-val-026']}",
            flush=True,
        )

    (args.output / f"{args.run_name}_summary.json").write_text(
        json.dumps({"run_name": args.run_name, "baseline_macro": baseline_metrics["macro"], "runs": runs}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
