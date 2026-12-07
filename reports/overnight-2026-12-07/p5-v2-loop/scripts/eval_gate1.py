"""Gate 1 evaluator for PyTorch checkpoints and ONNX models on frozen bundle-v5 validation70."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import hashlib
import importlib.util
import json
import statistics
import time
from pathlib import Path
from typing import Any

import numpy as np

from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker


REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_BUNDLE = REPO_ROOT / "reports" / "train431-learning-curve-v1" / "01-harness-preflight" / "bundle-v5"
DEFAULT_BASE_METRICS = (
    REPO_ROOT
    / "reports"
    / "train431-learning-curve-v1"
    / "anchoring-v1"
    / "colab-result-2026-12-04"
    / "extracted"
    / "anchored-runs"
    / "runs.json"
)


def load_core(bundle: Path):
    spec = importlib.util.spec_from_file_location("frozen_core", bundle / "train431_learning_curve.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    module.verify_bundle(bundle)
    return module


def spearman_corr(a: list[float], b: list[float]) -> float:
    def rankdata(x: list[float]) -> np.ndarray:
        arr = np.asarray(x, dtype=np.float64)
        order = np.argsort(arr, kind="mergesort")
        ranks = np.empty(len(arr), dtype=np.float64)
        ranks[order] = np.arange(len(arr), dtype=np.float64)
        return ranks

    ra = rankdata(a)
    rb = rankdata(b)
    ra -= ra.mean()
    rb -= rb.mean()
    denom = float(np.sqrt((ra * ra).sum() * (rb * rb).sum()))
    return float((ra * rb).sum() / denom) if denom > 0 else 0.0


def compute_parity(
    validation: list[dict[str, Any]],
    ref_scores: dict[tuple[str, str], float],
    test_scores: dict[tuple[str, str], float],
) -> dict[str, Any]:
    keys = sorted(ref_scores)
    diffs = [abs(ref_scores[k] - test_scores[k]) for k in keys]
    spearmans: list[float] = []
    top1_eq: list[int] = []
    top10_jacc: list[float] = []
    for row in validation:
        qid = str(row["query_id"])
        cids = [str(c["chunk_id"]) for c in row["candidates"]]
        rv = [ref_scores[(qid, cid)] for cid in cids]
        tv = [test_scores[(qid, cid)] for cid in cids]
        spearmans.append(spearman_corr(rv, tv))
        r_order = [cids[i] for i in sorted(range(len(cids)), key=lambda i: (-rv[i], i))]
        t_order = [cids[i] for i in sorted(range(len(cids)), key=lambda i: (-tv[i], i))]
        top1_eq.append(int(r_order[0] == t_order[0]))
        top10_jacc.append(len(set(r_order[:10]) & set(t_order[:10])) / len(set(r_order[:10]) | set(t_order[:10])))
    return {
        "max_abs_diff": max(diffs),
        "mean_abs_diff": statistics.mean(diffs),
        "min_spearman": min(spearmans),
        "mean_spearman": statistics.mean(spearmans),
        "top1_agreement": statistics.mean(top1_eq),
        "mean_top10_jaccard": statistics.mean(top10_jacc),
    }


def diag_ranks(validation: list[dict[str, Any]], scores: dict[tuple[str, str], float]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for qid in ("v3-val-007", "v3-val-026"):
        row = next(r for r in validation if str(r["query_id"]) == qid)
        ranked = sorted(
            row["candidates"],
            key=lambda c: (-float(scores[(qid, c["chunk_id"])]), int(c.get("rank", 10**9)), c["chunk_id"]),
        )
        fact_ranks: dict[str, int] = {}
        for idx, c in enumerate(ranked, 1):
            for fi in c.get("fully_supported_fact_indices", []):
                fact_ranks.setdefault(str(fi), idx)
        out[qid] = fact_ranks
    return out


def eval_onnx_validation(
    model_path: Path,
    tokenizer_dir: Path,
    validation: list[dict[str, Any]],
    *,
    batch_size: int = 4,
    threads: int = 2,
) -> tuple[dict[tuple[str, str], float], list[float]]:
    reranker = OnnxCrossEncoderReranker(
        model_path,
        tokenizer_dir=tokenizer_dir,
        batch_size=batch_size,
        max_length=384,
        intra_op_threads=threads,
    )
    scores: dict[tuple[str, str], float] = {}
    latencies_ms: list[float] = []
    for row in validation:
        qid = str(row["query_id"])
        cands = row["candidates"]
        t0 = time.perf_counter()
        vals = reranker.score(str(row["query"]), [str(c["passage"]) for c in cands])
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        for c, v in zip(cands, vals, strict=True):
            scores[(qid, str(c["chunk_id"]))] = float(v)
    return scores, latencies_ms


def eval_pytorch_validation(
    checkpoint_dir: Path,
    tokenizer_dir: Path,
    validation: list[dict[str, Any]],
    core: Any,
    device: str = "cuda",
) -> dict[tuple[str, str], float]:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    if device == "cuda" and not torch.cuda.is_available():
        device = "cpu"
    tok = AutoTokenizer.from_pretrained(tokenizer_dir, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(checkpoint_dir, local_files_only=True).to(device).eval()
    return core.predict_validation(model, tok, validation, {"max_length": 384}, device)


def evaluate_gate1(
    *,
    run_id: str,
    scores: dict[tuple[str, str], float],
    validation: list[dict[str, Any]],
    roles: list[dict[str, Any]],
    core: Any,
    baseline_metrics: dict[str, Any],
    ref_scores: dict[tuple[str, str], float] | None = None,
    latencies_ms: list[float] | None = None,
) -> dict[str, Any]:
    metrics = core.score_validation(validation, scores, roles)
    gate = core.choose_validation_winner(
        baseline_metrics,
        [{"run_id": run_id, "train_query_count": 431, "epoch": 1, "metrics": metrics}],
    )
    guarded = [
        (dim, lbl, grp)
        for dim, labels in baseline_metrics["role_groups"].items()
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
    macro = metrics["macro"]
    diag = diag_ranks(validation, scores)
    val007_in_top10 = bool(diag["v3-val-007"]) and all(r <= 10 for r in diag["v3-val-007"].values())
    val026_in_top10 = bool(diag["v3-val-026"]) and all(r <= 10 for r in diag["v3-val-026"].values())
    gate1_pass = (
        macro["all_fact_coverage10"] >= 1.0 - 1e-9
        and val007_in_top10
        and val026_in_top10
        and macro["mrr10"] > 0.8643
        and macro["ndcg10"] > 0.8911
        and macro["document_mismatch10"] == 0
        and len(drops) == 0
        and gate.get("decision") == "SELECT_VALIDATION_WINNER"
    )
    delta_ci = core.paired_bootstrap_delta(baseline_metrics["per_query"], metrics["per_query"])
    result: dict[str, Any] = {
        "run_id": run_id,
        "gate1_pass": gate1_pass,
        "role_group_decision": gate.get("decision"),
        "role_group_drops": drops,
        "guarded_group_count": len(guarded),
        "macro": macro,
        "delta_ndcg10_ci95": {
            "mean_delta": delta_ci["mean_delta"],
            "ci95_low": delta_ci["ci95_low"],
            "ci95_high": delta_ci["ci95_high"],
        },
        "diag_ranks": diag,
        "locked_test_read": False,
        "model_promoted": False,
    }
    if ref_scores is not None:
        result["parity_vs_ref"] = compute_parity(validation, ref_scores, scores)
    if latencies_ms:
        ordered = sorted(latencies_ms)
        result["cpu_latency_50cands_ms"] = {
            "p50": round(statistics.median(ordered), 2),
            "p95": round(ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))], 2),
        }
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--onnx", type=Path)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--tokenizer-dir", type=Path, default=DEFAULT_BUNDLE / "tokenizer")
    parser.add_argument("--bundle", type=Path, default=DEFAULT_BUNDLE)
    parser.add_argument("--ref-scores", type=Path)
    parser.add_argument("--save-scores", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()

    core = load_core(args.bundle)
    validation = core.read_jsonl(args.bundle / "validation.jsonl")
    roles = core.read_jsonl(args.bundle / "validation-roles.jsonl")
    baseline_metrics = json.loads(DEFAULT_BASE_METRICS.read_text(encoding="utf-8"))["baseline"]

    latencies_ms: list[float] | None = None
    if args.onnx is not None:
        scores, latencies_ms = eval_onnx_validation(
            args.onnx,
            args.tokenizer_dir,
            validation,
            batch_size=args.batch_size,
            threads=args.threads,
        )
    elif args.checkpoint is not None:
        scores = eval_pytorch_validation(args.checkpoint, args.tokenizer_dir, validation, core, device=args.device)
    else:
        raise ValueError("Specify either --onnx or --checkpoint")

    ref_scores = None
    if args.ref_scores is not None and args.ref_scores.is_file():
        ref_scores = {
            (str(r["query_id"]), str(r["chunk_id"])): float(r["score"])
            for r in map(json.loads, args.ref_scores.read_text(encoding="utf-8").splitlines())
            if r
        }

    report = evaluate_gate1(
        run_id=args.run_id,
        scores=scores,
        validation=validation,
        roles=roles,
        core=core,
        baseline_metrics=baseline_metrics,
        ref_scores=ref_scores,
        latencies_ms=latencies_ms,
    )
    if args.save_scores is not None:
        args.save_scores.parent.mkdir(parents=True, exist_ok=True)
        args.save_scores.write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in core.score_rows(validation, scores)),
            encoding="utf-8",
        )
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
