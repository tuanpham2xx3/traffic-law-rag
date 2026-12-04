"""Reproducible P4 evaluation: Claim-Wise Evidence Union on frozen validation70.

Strictly additive architecture/orchestration evaluation on top of the retained
frozen baseline reranker. Never mutates bundle-v5, never trains weights, and
never reads locked test labels.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import importlib.util
import json
import statistics
import time
from pathlib import Path
from typing import Any

from traffic_rag.runtime.claim_evidence_union import (
    EvidenceUnionResult,
    UnionConfig,
    run_claim_evidence_union,
)

BLIND_CANDIDATE_KEYS = ("chunk_id", "passage", "doc_id", "source_doc_id", "article_path")


def _load_frozen_core(bundle: Path) -> Any:
    spec = importlib.util.spec_from_file_location("frozen_core", bundle / "train431_learning_curve.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load train431_learning_curve.py from bundle")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.verify_bundle(bundle)
    return module


def _make_blind_candidates(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: cand[k] for k in BLIND_CANDIDATE_KEYS if k in cand} for cand in candidates]


def _tight_budget_metrics(
    validation_rows: list[dict[str, Any]],
    scores: dict[tuple[str, str], float],
    multi_claim_qids: set[str],
) -> dict[str, Any]:
    per_q: list[dict[str, Any]] = []
    for row in validation_rows:
        qid = str(row["query_id"])
        cands = row["candidates"]
        facts = row["required_facts"]
        all_facts = set(range(len(facts)))
        ranked = sorted(cands, key=lambda c: (-float(scores[(qid, c["chunk_id"])]), int(c.get("rank", 10**9)), c["chunk_id"]))
        cov3: set[int] = set()
        cov5: set[int] = set()
        for c in ranked[:3]:
            cov3.update(int(x) for x in c.get("fully_supported_fact_indices", []))
        for c in ranked[:5]:
            cov5.update(int(x) for x in c.get("fully_supported_fact_indices", []))
        per_q.append(
            {
                "query_id": qid,
                "is_multi_claim": qid in multi_claim_qids,
                "all_fact_coverage3": int(all_facts.issubset(cov3)),
                "all_fact_coverage5": int(all_facts.issubset(cov5)),
                "fact_recall5": len(all_facts.intersection(cov5)) / len(all_facts),
            }
        )

    def _agg(items: list[dict[str, Any]]) -> dict[str, Any]:
        if not items:
            return {"count": 0}
        return {
            "count": len(items),
            "all_fact_coverage3": statistics.mean(x["all_fact_coverage3"] for x in items),
            "all_fact_coverage5": statistics.mean(x["all_fact_coverage5"] for x in items),
            "fact_recall5": statistics.mean(x["fact_recall5"] for x in items),
        }

    return {
        "overall": _agg(per_q),
        "multi_claim": _agg([x for x in per_q if x["is_multi_claim"]]),
        "single_claim": _agg([x for x in per_q if not x["is_multi_claim"]]),
        "per_query": per_q,
    }


def _supporting_ranks(
    row: dict[str, Any],
    scores: dict[tuple[str, str], float],
) -> list[dict[str, Any]]:
    qid = str(row["query_id"])
    cands = row["candidates"]
    ranked = sorted(cands, key=lambda c: (-float(scores[(qid, c["chunk_id"])]), int(c.get("rank", 10**9)), c["chunk_id"]))
    out = []
    for rank, cand in enumerate(ranked, start=1):
        full_idx = cand.get("fully_supported_fact_indices") or []
        supp_idx = cand.get("supported_fact_indices") or []
        if full_idx or supp_idx or cand.get("relevance_verdict") != "ZERO_FACT":
            out.append(
                {
                    "rank": rank,
                    "chunk_id": cand["chunk_id"],
                    "verdict": cand.get("relevance_verdict"),
                    "fully_supported_fact_indices": full_idx,
                    "supported_fact_indices": supp_idx,
                }
            )
    return out


def _strip_bootstrap_samples(delta: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in delta.items() if k != "bootstrap_samples"}


def evaluate(bundle: Path, output: Path, *, batch_size: int = 16, device_arg: str = "auto") -> dict[str, Any]:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    core = _load_frozen_core(bundle)
    device = "cuda" if (device_arg == "auto" and torch.cuda.is_available()) else ("cuda" if device_arg == "cuda" else "cpu")

    validation = core.read_jsonl(bundle / "validation.jsonl")
    roles = core.read_jsonl(bundle / "validation-roles.jsonl")
    tokenizer = AutoTokenizer.from_pretrained(bundle / "tokenizer", local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(bundle / "base-model", local_files_only=True).to(device)
    model.eval()

    score_cache: dict[tuple[str, str], float] = {}
    model_forward_calls = 0

    def make_scorer(cands: list[dict[str, Any]]):
        cids = [c["chunk_id"] for c in cands]

        def scorer(query_text: str, passages: list[str] | tuple[str, ...]) -> list[float]:
            nonlocal model_forward_calls
            missing_indices = [i for i, cid in enumerate(cids) if (query_text, cid) not in score_cache]
            if missing_indices:
                with torch.no_grad():
                    for start in range(0, len(missing_indices), batch_size):
                        batch_idxs = missing_indices[start : start + batch_size]
                        encoded = tokenizer(
                            [query_text] * len(batch_idxs),
                            [passages[i] for i in batch_idxs],
                            padding=True,
                            truncation=True,
                            max_length=384,
                            return_tensors="pt",
                        ).to(device)
                        logits = model(**encoded).logits.reshape(-1).float().cpu().tolist()
                        for idx, score in zip(batch_idxs, logits, strict=True):
                            score_cache[(query_text, cids[idx])] = float(score)
                        model_forward_calls += 1
            return [score_cache[(query_text, cid)] for cid in cids]

        return scorer

    arm_configs = {
        "P4-A": UnionConfig(top_k=10, anchor_global_k=1, per_claim_slots=2, max_same_appendix_in_top_k=1, enable_article_clause_expansion=False),
        "P4-B": UnionConfig(top_k=10, anchor_global_k=1, per_claim_slots=2, max_same_appendix_in_top_k=1, enable_article_clause_expansion=True, max_sibling_slots=1),
    }

    arm_scores: dict[str, dict[tuple[str, str], float]] = {"Base": {}, "P4-A": {}, "P4-B": {}}
    multi_claim_qids: set[str] = set()
    trace_records: list[dict[str, Any]] = []
    started = time.perf_counter()

    for row in validation:
        qid = str(row["query_id"])
        query = str(row["query"])
        blind_cands = _make_blind_candidates(row["candidates"])
        scorer = make_scorer(blind_cands)

        base_logits = scorer(query, [c["passage"] for c in blind_cands])
        for cand, sc in zip(blind_cands, base_logits, strict=True):
            arm_scores["Base"][(qid, cand["chunk_id"])] = float(sc)

        for arm_name, cfg in arm_configs.items():
            res: EvidenceUnionResult = run_claim_evidence_union(query, blind_cands, scorer, config=cfg)
            if res.decomposition.is_multi_claim:
                multi_claim_qids.add(qid)
            for cid, syn in res.synthetic_scores.items():
                arm_scores[arm_name][(qid, cid)] = float(syn)
            if res.decomposition.is_multi_claim or qid in {"v3-val-007", "v3-val-026"}:
                trace_records.append(
                    {
                        "query_id": qid,
                        "arm": arm_name,
                        "original_query": query,
                        "is_multi_claim": res.decomposition.is_multi_claim,
                        "claims": [
                            {
                                "claim_id": c.claim_id,
                                "focus_text": c.focus_text,
                                "retrieval_query": c.retrieval_query,
                                "split_reason": c.split_reason,
                            }
                            for c in res.decomposition.claims
                        ],
                        "claim_to_citations": {k: list(v) for k, v in res.claim_to_citations.items()},
                        "top10": [
                            {
                                "final_rank": t.final_rank,
                                "global_rank": t.global_rank,
                                "chunk_id": t.chunk_id,
                                "selection_reason": t.selection_reason,
                                "admitted_by_claims": list(t.admitted_by_claims),
                            }
                            for t in res.traces[:10]
                        ],
                        "stats": res.stats,
                    }
                )

    elapsed = time.perf_counter() - started
    base_eval = core.score_validation(validation, arm_scores["Base"], roles)
    base_tight = _tight_budget_metrics(validation, arm_scores["Base"], multi_claim_qids)

    arms_summary: dict[str, Any] = {
        "Base": {
            "macro": base_eval["macro"],
            "tight_budget": {k: v for k, v in base_tight.items() if k != "per_query"},
        }
    }
    for arm_name in ("P4-A", "P4-B"):
        arm_eval = core.score_validation(validation, arm_scores[arm_name], roles)
        arm_tight = _tight_budget_metrics(validation, arm_scores[arm_name], multi_claim_qids)
        ndcg_delta = _strip_bootstrap_samples(core.paired_bootstrap_delta(base_eval["per_query"], arm_eval["per_query"], metric="ndcg10"))
        mrr_delta = _strip_bootstrap_samples(core.paired_bootstrap_delta(base_eval["per_query"], arm_eval["per_query"], metric="mrr10"))
        gate_check = core.choose_validation_winner(
            base_eval,
            [{"run_id": arm_name, "metrics": arm_eval, "train_query_count": 0, "epoch": 0}],
        )
        # Collect per-group nDCG deltas on guarded groups (n>=5)
        guarded_group_drops = []
        for dim, labels in base_eval["role_groups"].items():
            for label, bgrp in labels.items():
                if bgrp["query_count"] >= 5 and label not in {"unknown", "R0"}:
                    cgrp = arm_eval["role_groups"][dim][label]
                    diff = cgrp["ndcg10"] - bgrp["ndcg10"]
                    if diff < -0.02:
                        guarded_group_drops.append({"dimension": dim, "label": label, "delta_ndcg10": diff})

        arms_summary[arm_name] = {
            "macro": arm_eval["macro"],
            "tight_budget": {k: v for k, v in arm_tight.items() if k != "per_query"},
            "bootstrap_vs_base": {"ndcg10": ndcg_delta, "mrr10": mrr_delta},
            "gate_check": gate_check,
            "guarded_group_drops": guarded_group_drops,
        }

    # Multi-claim slice macro metrics
    multi_slice: dict[str, Any] = {}
    for arm_name in ("Base", "P4-A", "P4-B"):
        arm_eval = core.score_validation(validation, arm_scores[arm_name], roles)
        mc_rows = [q for q in arm_eval["per_query"] if q["query_id"] in multi_claim_qids]
        multi_slice[arm_name] = {
            "count": len(mc_rows),
            "ndcg10": statistics.mean(q["ndcg10"] for q in mc_rows) if mc_rows else 0.0,
            "mrr10": statistics.mean(q["mrr10"] for q in mc_rows) if mc_rows else 0.0,
            "all_fact_coverage10": statistics.mean(q["all_fact_coverage10"] for q in mc_rows) if mc_rows else 0.0,
            "fact_recall10": statistics.mean(q["fact_recall10"] for q in mc_rows) if mc_rows else 0.0,
        }

    diagnostics = {}
    for row in validation:
        if row["query_id"] in {"v3-val-007", "v3-val-026"}:
            diagnostics[row["query_id"]] = {
                arm_name: _supporting_ranks(row, arm_scores[arm_name]) for arm_name in ("Base", "P4-A", "P4-B")
            }

    summary = {
        "schema": "p4-claim-evidence-union-eval-v1",
        "architecture_experiment_only": True,
        "locked_test_read": False,
        "optimizer_steps": 0,
        "device": device,
        "gpu_name": torch.cuda.get_device_name(0) if device == "cuda" else None,
        "elapsed_seconds": round(elapsed, 2),
        "model_forward_batches": model_forward_calls,
        "cached_pair_scores": len(score_cache),
        "bundle_manifest_sha256": core.sha256_file(bundle / "manifest.json"),
        "validation_query_count": len(validation),
        "multi_claim_query_count": len(multi_claim_qids),
        "multi_claim_query_ids": sorted(multi_claim_qids),
        "arms": arms_summary,
        "multi_claim_slice_macro": multi_slice,
        "diagnostic_cases": diagnostics,
    }

    output.mkdir(parents=True, exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (output / "traces.jsonl").write_text(
        "".join(json.dumps(rec, ensure_ascii=False) + "\n" for rec in trace_records),
        encoding="utf-8",
    )

    lines = [
        "# P4 Evaluation — Label-Blind Claim-Wise Evidence Union (Validation70)",
        "",
        "> **Scope note:** Architecture/orchestration experiment on top of the frozen baseline reranker (`optimizer_steps=0`, `locked_test_read=false`).",
        "",
        f"- **Device:** `{summary['gpu_name'] or device}` (`{summary['elapsed_seconds']}s`, {model_forward_calls} forward batches)",
        f"- **Bundle manifest SHA-256:** `{summary['bundle_manifest_sha256']}`",
        f"- **Multi-claim queries detected:** {len(multi_claim_qids)}/{len(validation)} ({', '.join(sorted(multi_claim_qids))})",
        "",
        "## Overall Validation70 Results",
        "",
        "| Arm | MRR@10 | nDCG@10 | All-fact@10 | All-fact@5 | All-fact@3 | Fact recall@5 | Doc mismatch@10 | Guarded drops |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm in ("Base", "P4-A", "P4-B"):
        m = arms_summary[arm]["macro"]
        tb = arms_summary[arm]["tight_budget"]["overall"]
        drops = len(arms_summary[arm].get("guarded_group_drops", []))
        lines.append(
            f"| {arm} | {m['mrr10']:.6f} | {m['ndcg10']:.6f} | {m['all_fact_coverage10']:.4f} "
            f"| {tb['all_fact_coverage5']:.4f} | {tb['all_fact_coverage3']:.4f} | {tb['fact_recall5']:.4f} "
            f"| {int(m['document_mismatch10'])} | {drops} |"
        )

    lines.extend(
        [
            "",
            "## Multi-Claim Slice Results",
            "",
            f"| Arm (n={len(multi_claim_qids)}) | MRR@10 | nDCG@10 | All-fact@10 | All-fact@5 | All-fact@3 | Fact recall@5 |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for arm in ("Base", "P4-A", "P4-B"):
        ms = multi_slice[arm]
        tb = arms_summary[arm]["tight_budget"]["multi_claim"]
        lines.append(
            f"| {arm} | {ms['mrr10']:.6f} | {ms['ndcg10']:.6f} | {ms['all_fact_coverage10']:.4f} "
            f"| {tb['all_fact_coverage5']:.4f} | {tb['all_fact_coverage3']:.4f} | {tb['fact_recall5']:.4f} |"
        )

    lines.extend(["", "## Paired Bootstrap 95% CI vs Base", ""])
    for arm in ("P4-A", "P4-B"):
        nd = arms_summary[arm]["bootstrap_vs_base"]["ndcg10"]
        mr = arms_summary[arm]["bootstrap_vs_base"]["mrr10"]
        lines.append(
            f"- **{arm}**: nDCG@10 delta `{nd['mean_delta']:+.6f}` (CI95 `[{nd['ci95_low']:+.6f}, {nd['ci95_high']:+.6f}]`), "
            f"MRR@10 delta `{mr['mean_delta']:+.6f}` (CI95 `[{mr['ci95_low']:+.6f}, {mr['ci95_high']:+.6f}]`), "
            f"gate `{arms_summary[arm]['gate_check']['decision']}`"
        )

    lines.extend(["", "## Diagnostic Ranks (`v3-val-007` and `v3-val-026`)", ""])
    for qid in ("v3-val-007", "v3-val-026"):
        if qid not in diagnostics:
            continue
        lines.append(f"### {qid}")
        for arm in ("Base", "P4-A", "P4-B"):
            top_items = [
                f"r{x['rank']}:{x['chunk_id'].split('::')[-2]}({x['verdict']},full={x['fully_supported_fact_indices']})"
                for x in diagnostics[qid][arm][:6]
            ]
            lines.append(f"- **{arm}**: " + ", ".join(top_items))
        lines.append("")

    (output / "comparison.md").write_text("\n".join(lines), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--device", default="auto", choices=("auto", "cuda", "cpu"))
    args = parser.parse_args()
    summary = evaluate(args.bundle, args.output, batch_size=args.batch_size, device_arg=args.device)
    print(json.dumps({k: summary[k] for k in ("device", "gpu_name", "elapsed_seconds", "multi_claim_query_count", "arms", "multi_claim_slice_macro")}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
