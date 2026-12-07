"""Exp2 Colab GPU Trainer: Dual-Teacher (Canonical INT8 + BGE-M3) Runtime-Replay + S431."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import importlib.util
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


def load_core(bundle: Path):
    spec = importlib.util.spec_from_file_location("frozen_core", bundle / "train431_learning_curve.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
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
        fact_ranks: dict[int, int] = {}
        for idx, c in enumerate(ranked, 1):
            for fi in c.get("fully_supported_fact_indices", []):
                fact_ranks.setdefault(int(fi), idx)
        out[qid] = {"fact_first_ranks": fact_ranks}
    return out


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
    use_base_anchor: bool = True,
) -> torch.Tensor:
    base_logits = torch.tensor([float(c["base_logit"]) for c in cands], device=logits.device, dtype=torch.float32)
    teacher_logits = torch.tensor([float(c["teacher_logit"]) for c in cands], device=logits.device, dtype=torch.float32)

    pos_idx = [i for i, c in enumerate(cands) if c.get("label") == 1.0]
    neg_idx = [i for i, c in enumerate(cands) if c.get("label") == 0.0]

    s_diff = logits.unsqueeze(1) - logits.unsqueeze(0)
    t_diff = (teacher_logits.unsqueeze(1) - teacher_logits.unsqueeze(0)) * scale_ratio
    l_mmse = F.mse_loss(s_diff, t_diff)

    T = 1.5
    l_kl = (T * T) * F.kl_div(F.log_softmax(logits / T, dim=0), F.softmax(teacher_logits / T, dim=0), reduction="sum")
    l_pair = F.softplus(2.5 - (logits[pos_idx[0]] - logits[neg_idx])).mean()
    loss = 0.35 * l_mmse + 0.65 * l_kl + 0.25 * l_pair
    if use_base_anchor and anch_weight > 0:
        loss = loss + anch_weight * F.mse_loss(logits, base_logits)
    return loss


def compute_dual_replay_loss(
    logits: torch.Tensor,
    cands: list[dict[str, Any]],
    stats: dict[str, float],
    canon_weight: float,
    anch_weight: float,
    target_std_mode: str = "canon",
    kl_temp: float = 1.5,
    canon_pair_weight: float = 0.0,
    use_base_anchor: bool = True,
) -> torch.Tensor:
    base_logits = torch.tensor([float(c["base_logit"]) for c in cands], device=logits.device, dtype=torch.float32)
    bge_logits = torch.tensor([float(c["teacher_logit"]) for c in cands], device=logits.device, dtype=torch.float32)
    canon_logits = torch.tensor([float(c["canon_logit"]) for c in cands], device=logits.device, dtype=torch.float32)

    canon_z = (canon_logits - stats["canon_mean"]) / stats["canon_std"]
    bge_z = (bge_logits - stats["teacher_mean"]) / stats["teacher_std"]
    ens_z = canon_weight * canon_z + (1.0 - canon_weight) * bge_z

    if target_std_mode == "canon":
        target_std = stats["canon_std"]
    elif target_std_mode == "base":
        target_std = stats["base_std"]
    else:
        target_std = 0.5 * stats["canon_std"] + 0.5 * stats["base_std"]

    target_logits = stats["base_mean"] + target_std * ens_z

    s_diff = logits.unsqueeze(1) - logits.unsqueeze(0)
    t_diff = target_logits.unsqueeze(1) - target_logits.unsqueeze(0)
    l_mmse = F.mse_loss(s_diff, t_diff)

    l_kl = (kl_temp * kl_temp) * F.kl_div(
        F.log_softmax(logits / kl_temp, dim=0),
        F.softmax(target_logits / kl_temp, dim=0),
        reduction="sum",
    )

    loss = 0.40 * l_mmse + 0.60 * l_kl
    if canon_pair_weight > 0.0:
        # Pairwise margin preservation on pairs where ensemble target prefers i over j by >= 0.8 logit
        margin_mask = t_diff > 0.8
        if margin_mask.any():
            desired = torch.clamp(t_diff[margin_mask], max=4.0)
            l_pair = F.softplus(desired - s_diff[margin_mask]).mean()
            loss = loss + canon_pair_weight * l_pair

    if use_base_anchor and anch_weight > 0:
        loss = loss + anch_weight * F.mse_loss(logits, base_logits)
    return loss


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--init-model", type=str, required=True, help="Local checkpoint dir or HF model ID")
    parser.add_argument("--tokenizer-dir", type=str, default=None, help="Defaults to bundle/tokenizer or init-model")
    parser.add_argument("--s431-cache", type=Path, required=True)
    parser.add_argument("--s431-summary", type=Path, required=True)
    parser.add_argument("--replay-cache", type=Path, required=True)
    parser.add_argument("--replay-summary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--freeze-layers", type=int, default=0)
    parser.add_argument("--s431-anch", type=float, default=0.04)
    parser.add_argument("--replay-anch", type=float, default=0.01)
    parser.add_argument("--canon-weight", type=float, default=0.70)
    parser.add_argument("--replay-weight", type=float, default=1.3)
    parser.add_argument("--runtime-s431-weight", type=float, default=1.3)
    parser.add_argument("--target-std-mode", default="canon", choices=("base", "canon", "blend"))
    parser.add_argument("--kl-temp", type=float, default=1.5)
    parser.add_argument("--canon-pair-weight", type=float, default=0.0)
    parser.add_argument("--replay-repeat", type=int, default=1)
    parser.add_argument("--use-base-anchor", action="store_true", default=True)
    parser.add_argument("--no-base-anchor", dest="use_base_anchor", action="store_false")
    parser.add_argument("--seed", type=int, default=202612079)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA_REQUIRED")

    core = load_core(args.bundle)
    validation = core.read_jsonl(args.bundle / "validation.jsonl")
    roles = core.read_jsonl(args.bundle / "validation-roles.jsonl")
    val_qids = {str(r["query_id"]) for r in validation}

    s431_groups = [json.loads(l) for l in args.s431_cache.read_text(encoding="utf-8").splitlines() if l.strip()]
    replay_groups = [json.loads(l) for l in args.replay_cache.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(s431_groups) == 431
    assert not (val_qids & {str(g["query_id"]) for g in s431_groups})
    assert not (val_qids & {str(g["query_id"]) for g in replay_groups})

    s431_scale = float(json.loads(args.s431_summary.read_text(encoding="utf-8"))["train_logit_stats"]["scale_ratio_base_over_teacher"])
    rep_sum = json.loads(args.replay_summary.read_text(encoding="utf-8"))
    replay_stats = {
        "base_mean": float(rep_sum["base_mean"]),
        "base_std": float(rep_sum["base_std"]),
        "teacher_mean": float(rep_sum["teacher_mean"]),
        "teacher_std": float(rep_sum["teacher_std"]),
        "canon_mean": float(rep_sum["canon_mean"]),
        "canon_std": float(rep_sum["canon_std"]),
    }

    combined: list[tuple[str, dict[str, Any]]] = [("s431", g) for g in s431_groups]
    for _ in range(args.replay_repeat):
        combined.extend([("replay", g) for g in replay_groups])

    args.output.mkdir(parents=True, exist_ok=True)
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)

    base_tok = AutoTokenizer.from_pretrained(args.bundle / "tokenizer", local_files_only=True)
    base_model_for_val = AutoModelForSequenceClassification.from_pretrained(args.bundle / "base-model", local_files_only=True).to("cuda")
    base_scores = core.predict_validation(base_model_for_val, base_tok, validation, {"max_length": 384}, "cuda")
    baseline = core.score_validation(validation, base_scores, roles)
    del base_model_for_val
    torch.cuda.empty_cache()

    init_is_local = Path(args.init_model).exists()
    tok_source = args.tokenizer_dir if args.tokenizer_dir else (str(args.bundle / "tokenizer") if init_is_local else args.init_model)
    tokenizer = AutoTokenizer.from_pretrained(tok_source, local_files_only=Path(tok_source).exists())
    model = AutoModelForSequenceClassification.from_pretrained(
        args.init_model,
        local_files_only=init_is_local,
    ).to("cuda")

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
                loss = compute_s431_loss(logits, cands, s431_scale, args.s431_anch, use_base_anchor=args.use_base_anchor)
                if g.get("doc_id") in RUNTIME_DOC_IDS:
                    loss = loss * args.runtime_s431_weight
            else:
                loss = compute_dual_replay_loss(
                    logits,
                    cands,
                    replay_stats,
                    canon_weight=args.canon_weight,
                    anch_weight=args.replay_anch,
                    target_std_mode=args.target_std_mode,
                    kl_temp=args.kl_temp,
                    canon_pair_weight=args.canon_pair_weight,
                    use_base_anchor=args.use_base_anchor,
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
            if (idx_in_epoch + 1) % 350 == 0:
                print(
                    f"  [{args.run_name} ep{epoch}] {idx_in_epoch + 1}/{len(order)} loss={sum(epoch_losses[-350:])/len(epoch_losses[-350:]):.4f}",
                    flush=True,
                )

        model.eval()
        scores = core.predict_validation(model, tokenizer, validation, {"max_length": 384}, "cuda")
        metrics = core.score_validation(validation, scores, roles)
        diag = diag_ranks(validation, scores)

        run_id = f"{args.run_name}-epoch{epoch}"
        run_dir = args.output / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "validation-scores.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in core.score_rows(validation, scores)),
            encoding="utf-8",
        )
        gate = core.choose_validation_winner(
            baseline,
            [{"run_id": run_id, "train_query_count": 431, "epoch": epoch, "metrics": metrics}],
        )
        guarded = [
            (dim, lbl, grp)
            for dim, labels in baseline["role_groups"].items()
            for lbl, grp in labels.items()
            if grp["query_count"] >= 5 and lbl not in {"unknown", "R0"}
        ]
        drops = [
            {"dimension": dim, "label": lbl, "delta": metrics["role_groups"][dim][lbl]["ndcg10"] - grp["ndcg10"]}
            for dim, lbl, grp in guarded
            if metrics["role_groups"][dim][lbl]["ndcg10"] < grp["ndcg10"] - 0.02
        ]
        val007_ok = bool(diag["v3-val-007"]["fact_first_ranks"]) and all(r <= 10 for r in diag["v3-val-007"]["fact_first_ranks"].values())
        val026_ok = bool(diag["v3-val-026"]["fact_first_ranks"]) and all(r <= 10 for r in diag["v3-val-026"]["fact_first_ranks"].values())
        strict_pass = (
            gate.get("decision") == "SELECT_VALIDATION_WINNER"
            and metrics["macro"]["all_fact_coverage10"] >= 1.0 - 1e-9
            and metrics["macro"]["mrr10"] > baseline["macro"]["mrr10"]
            and metrics["macro"]["ndcg10"] > baseline["macro"]["ndcg10"]
            and metrics["macro"]["document_mismatch10"] <= baseline["macro"]["document_mismatch10"]
            and len(drops) == 0
            and val007_ok
            and val026_ok
        )

        ckpt = run_dir / "checkpoint"
        model.save_pretrained(ckpt, safe_serialization=True)
        tokenizer.save_pretrained(ckpt)

        summary = {
            "run_id": run_id,
            "init_model": str(args.init_model),
            "epoch": epoch,
            "lr": args.lr,
            "freeze_info": freeze_info,
            "s431_anch": args.s431_anch,
            "replay_anch": args.replay_anch,
            "canon_weight": args.canon_weight,
            "replay_weight": args.replay_weight,
            "runtime_s431_weight": args.runtime_s431_weight,
            "target_std_mode": args.target_std_mode,
            "kl_temp": args.kl_temp,
            "canon_pair_weight": args.canon_pair_weight,
            "replay_repeat": args.replay_repeat,
            "optimizer_steps": opt_steps,
            "mean_loss": sum(epoch_losses) / len(epoch_losses),
            "elapsed_seconds": time.perf_counter() - started,
            "macro": metrics["macro"],
            "role_group_drops": drops,
            "role_group_decision": gate.get("decision"),
            "strict_promotion_gate_pass": strict_pass,
            "diag_ranks": diag,
            "locked_test_read": False,
        }
        (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        runs.append(summary)
        print(
            f"[{run_id}] MRR={metrics['macro']['mrr10']:.4f} nDCG={metrics['macro']['ndcg10']:.4f} "
            f"AllFact={metrics['macro']['all_fact_coverage10']:.4f} Gate={gate.get('decision')} "
            f"Drops={len(drops)} Strict={strict_pass} 007={diag['v3-val-007']['fact_first_ranks']} 026={diag['v3-val-026']['fact_first_ranks']}",
            flush=True,
        )

    (args.output / f"{args.run_name}_summary.json").write_text(
        json.dumps({"run_name": args.run_name, "baseline_macro": baseline["macro"], "runs": runs}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
