"""Bounded P5 training runner on Colab GPU (strictly TRAIN431 only, frozen validation70 selection)."""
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
        fact_ranks: dict[int, int] = {}
        for idx, c in enumerate(ranked, 1):
            for fi in c.get("fully_supported_fact_indices", []):
                fact_ranks.setdefault(int(fi), idx)
        top12 = [
            {
                "rank": idx,
                "chunk_id": c["chunk_id"],
                "score": float(scores[(qid, c["chunk_id"])]),
                "verdict": c["relevance_verdict"],
                "full_facts": c.get("fully_supported_fact_indices", []),
            }
            for idx, c in enumerate(ranked[:12], 1)
        ]
        out[qid] = {"fact_first_ranks": fact_ranks, "top12": top12}
    return out


def compute_query_loss(
    mode: str,
    logits: torch.Tensor,
    cands: list[dict[str, Any]],
    scale_ratio: float,
) -> tuple[torch.Tensor, dict[str, float]]:
    base_logits = torch.tensor([float(c["base_logit"]) for c in cands], device=logits.device, dtype=torch.float32)
    teacher_logits = torch.tensor([float(c["teacher_logit"]) for c in cands], device=logits.device, dtype=torch.float32)

    aud_idx = [i for i, c in enumerate(cands) if c["label"] is not None]
    pos_idx = [i for i, c in enumerate(cands) if c["label"] == 1.0]
    neg_idx = [i for i, c in enumerate(cands) if c["label"] == 0.0]
    bm25_idx = [i for i, c in enumerate(cands) if c["label"] is None]

    aud_logits = logits[aud_idx]
    aud_labels = torch.tensor([float(cands[i]["label"]) for i in aud_idx], device=logits.device, dtype=torch.float32)
    aud_base = base_logits[aud_idx]

    s_pos = logits[pos_idx[0]]
    s_negs = logits[neg_idx]

    if mode == "A1_1_listkl":
        T = 2.0
        p_teacher = F.softmax(teacher_logits / T, dim=0)
        log_p_student = F.log_softmax(logits / T, dim=0)
        l_kl = (T * T) * F.kl_div(log_p_student, p_teacher, reduction="sum")
        l_sup = F.binary_cross_entropy_with_logits(aud_logits, aud_labels)
        l_anch = F.mse_loss(aud_logits, aud_base)
        loss = l_kl + 0.25 * l_sup + 0.05 * l_anch
        return loss, {"kl": float(l_kl.detach()), "sup": float(l_sup.detach()), "anch": float(l_anch.detach())}

    if mode == "A1_2_marginmse":
        # Scale-matched teacher pairwise margin MSE over all pairs in query group
        s_diff = logits.unsqueeze(1) - logits.unsqueeze(0)
        t_diff = (teacher_logits.unsqueeze(1) - teacher_logits.unsqueeze(0)) * scale_ratio
        l_mmse = F.mse_loss(s_diff, t_diff)
        T = 2.0
        l_kl = (T * T) * F.kl_div(F.log_softmax(logits / T, dim=0), F.softmax(teacher_logits / T, dim=0), reduction="sum")
        l_pair = F.softplus(2.5 - (s_pos - s_negs)).mean()
        l_anch = F.mse_loss(aud_logits, aud_base)
        loss = 0.25 * l_mmse + 0.5 * l_kl + 0.25 * l_pair + 0.05 * l_anch
        return loss, {"mmse": float(l_mmse.detach()), "kl": float(l_kl.detach()), "pair": float(l_pair.detach())}

    if mode == "A2_1_pairmargin_rankanchor":
        # Smooth margin on audited pairs (stops pushing once gap >= 3.0) + shift-invariant base margin preservation on hard candidates
        l_pair = F.softplus(3.0 - (s_pos - s_negs)).mean()
        # Preserve relative margins among BM25 hard candidates from frozen base model
        if len(bm25_idx) >= 2:
            hs = logits[bm25_idx]
            hb = base_logits[bm25_idx]
            h_diff_s = hs.unsqueeze(1) - hs.unsqueeze(0)
            h_diff_b = hb.unsqueeze(1) - hb.unsqueeze(0)
            l_rank_guard = F.mse_loss(h_diff_s, h_diff_b)
        else:
            l_rank_guard = torch.tensor(0.0, device=logits.device)
        # Ensure audited positive beats BM25 candidates that base already scored lower than positive
        b_pos = base_logits[pos_idx[0]]
        lower_bm25 = [i for i in bm25_idx if base_logits[i] < b_pos]
        if lower_bm25:
            l_pos_guard = F.softplus(1.5 - (s_pos - logits[lower_bm25])).mean()
        else:
            l_pos_guard = torch.tensor(0.0, device=logits.device)
        l_anch = F.mse_loss(logits, base_logits)
        loss = l_pair + 0.25 * l_rank_guard + 0.2 * l_pos_guard + 0.1 * l_anch
        return loss, {"pair": float(l_pair.detach()), "guard": float(l_rank_guard.detach()), "anch": float(l_anch.detach())}

    if mode == "A2_2_hybrid_lowlr":
        # 50/50 ensemble distribution of teacher and base + bounded pairwise margin on audited pairs
        T = 2.0
        p_mix = 0.5 * F.softmax(teacher_logits / T, dim=0) + 0.5 * F.softmax(base_logits / T, dim=0)
        l_kl = (T * T) * F.kl_div(F.log_softmax(logits / T, dim=0), p_mix, reduction="sum")
        l_pair = F.softplus(3.0 - (s_pos - s_negs)).mean()
        l_anch = F.mse_loss(logits, base_logits)
        loss = l_kl + 0.25 * l_pair + 0.1 * l_anch
        return loss, {"kl": float(l_kl.detach()), "pair": float(l_pair.detach()), "anch": float(l_anch.detach())}

    if mode == "A1_3_sharper_distill":
        s_diff = logits.unsqueeze(1) - logits.unsqueeze(0)
        t_diff = (teacher_logits.unsqueeze(1) - teacher_logits.unsqueeze(0)) * scale_ratio
        l_mmse = F.mse_loss(s_diff, t_diff)
        T = 1.5
        l_kl = (T * T) * F.kl_div(F.log_softmax(logits / T, dim=0), F.softmax(teacher_logits / T, dim=0), reduction="sum")
        l_pair = F.softplus(2.5 - (s_pos - s_negs)).mean()
        l_anch = F.mse_loss(aud_logits, aud_base)
        loss = 0.35 * l_mmse + 0.65 * l_kl + 0.25 * l_pair + 0.03 * l_anch
        return loss, {"mmse": float(l_mmse.detach()), "kl": float(l_kl.detach()), "pair": float(l_pair.detach())}

    raise ValueError(f"unsupported_mode:{mode}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=("A1_1_listkl", "A1_2_marginmse", "A1_3_sharper_distill", "A2_1_pairmargin_rankanchor", "A2_2_hybrid_lowlr"))
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--step0-summary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--seed", type=int, default=20261105)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA_REQUIRED")

    core = load_core(args.bundle)
    validation = core.read_jsonl(args.bundle / "validation.jsonl")
    roles = core.read_jsonl(args.bundle / "validation-roles.jsonl")
    val_qids = {str(r["query_id"]) for r in validation}

    groups = [json.loads(line) for line in args.cache.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(groups) == 431
    assert not (val_qids & {str(g["query_id"]) for g in groups})
    step0 = json.loads(args.step0_summary.read_text(encoding="utf-8"))
    scale_ratio = float(step0["train_logit_stats"]["scale_ratio_base_over_teacher"])

    args.output.mkdir(parents=True, exist_ok=True)
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)

    tokenizer = AutoTokenizer.from_pretrained(args.bundle / "tokenizer", local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(args.bundle / "base-model", local_files_only=True).to("cuda")

    base_scores = core.predict_validation(model, tokenizer, validation, {"max_length": 384}, "cuda")
    baseline = core.score_validation(validation, base_scores, roles)

    grad_accum = 8
    total_steps = args.epochs * math.ceil(len(groups) / grad_accum)
    warmup_steps = max(1, int(0.1 * total_steps))
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    scheduler = get_cosine_schedule_with_warmup(optimizer, num_warmup_steps=warmup_steps, num_training_steps=total_steps)

    runs = []
    opt_steps = 0
    for epoch in range(1, args.epochs + 1):
        started = time.perf_counter()
        model.train()
        order = list(range(len(groups)))
        random.Random(args.seed + epoch).shuffle(order)
        optimizer.zero_grad(set_to_none=True)
        epoch_losses = []
        for idx_in_epoch, g_idx in enumerate(order):
            g = groups[g_idx]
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
            loss, parts = compute_query_loss(args.mode, logits, cands, scale_ratio)
            if not torch.isfinite(loss):
                raise ValueError(f"nonfinite_loss:{args.mode}:epoch{epoch}")
            window = min(grad_accum, len(order) - (idx_in_epoch // grad_accum) * grad_accum)
            (loss / window).backward()
            epoch_losses.append(float(loss.detach()))
            if (idx_in_epoch + 1) % grad_accum == 0 or idx_in_epoch + 1 == len(order):
                norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)
                opt_steps += 1

        model.eval()
        scores = core.predict_validation(model, tokenizer, validation, {"max_length": 384}, "cuda")
        metrics = core.score_validation(validation, scores, roles)
        diag = diag_ranks(validation, scores)

        run_id = f"{args.mode}-epoch{epoch}"
        run_dir = args.output / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "validation-scores.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in core.score_rows(validation, scores)),
            encoding="utf-8",
        )
        # Check role-group selection gate on this single checkpoint
        gate = core.choose_validation_winner(
            baseline,
            [{"run_id": run_id, "train_query_count": 431, "epoch": epoch, "metrics": metrics}],
        )
        delta_ci = core.paired_bootstrap_delta(baseline["per_query"], metrics["per_query"])
        delta_ci_summary = {k: delta_ci[k] for k in ("mean_delta", "ci95_low", "ci95_high")}
        guarded = [
            (dim, lbl, grp)
            for dim, labels in baseline["role_groups"].items()
            for lbl, grp in labels.items()
            if grp["query_count"] >= 5 and lbl not in {"unknown", "R0"}
        ]
        drops = [
            {
                "dimension": dim,
                "label": lbl,
                "n": grp["query_count"],
                "base_ndcg10": grp["ndcg10"],
                "cand_ndcg10": metrics["role_groups"][dim][lbl]["ndcg10"],
                "delta": metrics["role_groups"][dim][lbl]["ndcg10"] - grp["ndcg10"],
            }
            for dim, lbl, grp in guarded
            if metrics["role_groups"][dim][lbl]["ndcg10"] < grp["ndcg10"] - 0.02
        ]
        strict_pass = (
            gate.get("decision") == "SELECT_VALIDATION_WINNER"
            and metrics["macro"]["all_fact_coverage10"] >= 1.0 - 1e-9
            and metrics["macro"]["mrr10"] > baseline["macro"]["mrr10"]
            and metrics["macro"]["ndcg10"] > baseline["macro"]["ndcg10"]
            and metrics["macro"]["document_mismatch10"] <= baseline["macro"]["document_mismatch10"]
        )
        # Save checkpoint if strict_pass OR all_fact==1.0 OR epoch == epochs
        ckpt_saved = False
        if strict_pass or metrics["macro"]["all_fact_coverage10"] >= 1.0 - 1e-9 or epoch == args.epochs:
            ckpt = run_dir / "checkpoint"
            model.save_pretrained(ckpt, safe_serialization=True)
            tokenizer.save_pretrained(ckpt)
            ckpt_saved = True

        summary = {
            "run_id": run_id,
            "mode": args.mode,
            "epoch": epoch,
            "lr": args.lr,
            "train_query_count": 431,
            "optimizer_steps": opt_steps,
            "mean_loss": sum(epoch_losses) / len(epoch_losses),
            "elapsed_seconds": time.perf_counter() - started,
            "macro": metrics["macro"],
            "delta_ndcg10_ci95": delta_ci_summary,
            "role_group_drops": drops,
            "role_group_decision": gate.get("decision"),
            "strict_promotion_gate_pass": strict_pass,
            "diag_ranks": diag,
            "checkpoint_saved": ckpt_saved,
            "locked_test_read": False,
        }
        (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (run_dir / "full_metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        runs.append(summary)
        print(
            f"[{run_id}] MRR={metrics['macro']['mrr10']:.4f} nDCG={metrics['macro']['ndcg10']:.4f} "
            f"AllFact={metrics['macro']['all_fact_coverage10']:.4f} DocMis={metrics['macro']['document_mismatch10']:.4f} "
            f"Gate={gate.get('decision')} Drops={len(drops)} Strict={strict_pass} "
            f"007={diag['v3-val-007']['fact_first_ranks']} 026={diag['v3-val-026']['fact_first_ranks']}",
            flush=True,
        )
        if drops:
            print("  Drops:", json.dumps(drops, ensure_ascii=False), flush=True)

    (args.output / "run_summary.json").write_text(
        json.dumps({"mode": args.mode, "baseline_macro": baseline["macro"], "runs": runs}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
