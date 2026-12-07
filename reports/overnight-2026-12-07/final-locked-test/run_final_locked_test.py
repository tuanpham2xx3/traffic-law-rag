"""One-time locked-test evaluator (test_open_count=1) for frozen selection.json."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import importlib.util
import json
import statistics
import time
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker


REPO_ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parent
SELECTION_PATH = OUT_DIR / "selection.json"
RECEIPT_PATH = OUT_DIR / "locked_test_receipt.json"
EVAL_DIR = REPO_ROOT / "reports" / "train432-ready-to-train-v1" / "13-frozen-context-evaluation-v2"
BUNDLE_DIR = REPO_ROOT / "reports" / "train431-learning-curve-v1" / "01-harness-preflight" / "bundle-v5"


def load_core():
    spec = importlib.util.spec_from_file_location("frozen_core", BUNDLE_DIR / "train431_learning_curve.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def build_locked_test_rows(core: Any) -> tuple[list[dict[str, Any]], dict[str, dict[str, str]]]:
    lt_rows = core.read_jsonl(EVAL_DIR / "locked-test.jsonl")
    pools = core.read_jsonl(EVAL_DIR / "pools.jsonl")
    judg_rows = core.read_jsonl(EVAL_DIR / "judgments.jsonl")

    lt_meta = {str(r["id"]): r for r in lt_rows}
    test_pools = [p for p in pools if p.get("split") == "test"]
    if len(lt_rows) != 100 or len(test_pools) != 100 or set(lt_meta) != {str(p["query_id"]) for p in test_pools}:
        raise ValueError("locked_test_denominator_mismatch")

    judg_map: dict[tuple[str, str], dict[str, Any]] = {}
    for j in judg_rows:
        qid = str(j["query_id"])
        if qid in lt_meta:
            judg_map[(qid, str(j["candidate_chunk_id"]))] = j
    if len(judg_map) != 5000:
        raise ValueError(f"locked_test_judgments_count_mismatch:{len(judg_map)}")

    rows: list[dict[str, Any]] = []
    group_labels: dict[str, dict[str, str]] = {}
    for p in sorted(test_pools, key=lambda x: str(x["query_id"])):
        qid = str(p["query_id"])
        meta = lt_meta[qid]
        enriched_cands = []
        for c in p["candidates"]:
            cid = str(c["chunk_id"])
            j = judg_map[(qid, cid)]
            enriched_cands.append({
                **c,
                "relevance_verdict": str(j["verdict"]),
                "fully_supported_fact_indices": [int(x) for x in j.get("fully_supported_fact_indices", [])],
            })
        rows.append({
            "query_id": qid,
            "query": str(p["query"]),
            "required_facts": list(p["required_facts"]),
            "candidates": enriched_cands,
        })
        group_labels[qid] = {
            "style": str(meta.get("style") or "unspecified"),
            "source_edition": str(meta.get("source_edition") or "unspecified"),
        }
    return rows, group_labels


def eval_onnx_rows(model_path: Path, rows: list[dict[str, Any]], *, threads: int = 4, batch_size: int = 8) -> tuple[dict[tuple[str, str], float], float]:
    reranker = OnnxCrossEncoderReranker(
        model_path,
        tokenizer_dir=model_path.parent,
        batch_size=batch_size,
        max_length=384,
        intra_op_threads=threads,
    )
    scores: dict[tuple[str, str], float] = {}
    t0 = time.perf_counter()
    for row in rows:
        qid = str(row["query_id"])
        cands = row["candidates"]
        vals = reranker.score(str(row["query"]), [str(c["passage"]) for c in cands])
        for c, v in zip(cands, vals, strict=True):
            scores[(qid, str(c["chunk_id"]))] = float(v)
    return scores, time.perf_counter() - t0


def summarize_groups(per_query: list[dict[str, Any]], group_labels: dict[str, dict[str, str]], min_n: int = 5) -> dict[str, dict[str, dict[str, Any]]]:
    dims: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in per_query:
        qid = str(row["query_id"])
        lbls = group_labels[qid]
        for dim, val in lbls.items():
            dims.setdefault(dim, {}).setdefault(val, []).append(row)
    out: dict[str, dict[str, dict[str, Any]]] = {}
    for dim, groups in sorted(dims.items()):
        out[dim] = {}
        for val, items in sorted(groups.items()):
            if len(items) < min_n:
                continue
            out[dim][val] = {
                "query_count": len(items),
                "ndcg10": statistics.mean(x["ndcg10"] for x in items),
                "mrr10": statistics.mean(x["mrr10"] for x in items),
                "all_fact_coverage10": statistics.mean(x["all_fact_coverage10"] for x in items),
                "fact_recall10": statistics.mean(x["fact_recall10"] for x in items),
                "document_mismatch10": statistics.mean(x["document_mismatch10"] for x in items),
            }
    return out


def gate_vs_ref(core: Any, ref_res: dict[str, Any], cand_res: dict[str, Any], ref_groups: dict[str, Any], cand_groups: dict[str, Any]) -> dict[str, Any]:
    boot_ndcg = core.paired_bootstrap_delta(ref_res["per_query"], cand_res["per_query"], metric="ndcg10", iterations=5000, seed=20261105)
    boot_mrr = core.paired_bootstrap_delta(ref_res["per_query"], cand_res["per_query"], metric="mrr10", iterations=5000, seed=20261105)
    delta_cov = cand_res["macro"]["all_fact_coverage10"] - ref_res["macro"]["all_fact_coverage10"]
    delta_doc_mis = cand_res["macro"]["document_mismatch10"] - ref_res["macro"]["document_mismatch10"]

    group_drops: list[dict[str, Any]] = []
    min_group_delta_ndcg = 999.0
    for dim, groups in ref_groups.items():
        for label, rg in groups.items():
            cg = cand_groups[dim][label]
            d_ndcg = cg["ndcg10"] - rg["ndcg10"]
            d_cov = cg["all_fact_coverage10"] - rg["all_fact_coverage10"]
            min_group_delta_ndcg = min(min_group_delta_ndcg, d_ndcg)
            if d_ndcg < -0.02:
                group_drops.append({"dimension": dim, "label": label, "ref_ndcg10": rg["ndcg10"], "cand_ndcg10": cg["ndcg10"], "delta_ndcg10": d_ndcg, "delta_cov": d_cov})

    passed = (
        boot_ndcg["ci95_low"] >= -0.01
        and delta_cov >= -0.01
        and delta_doc_mis <= 0.0
        and len(group_drops) == 0
    )
    return {
        "passed": passed,
        "delta_ndcg10": boot_ndcg["mean_delta"],
        "ci95_delta_ndcg10": [boot_ndcg["ci95_low"], boot_ndcg["ci95_high"]],
        "delta_mrr10": boot_mrr["mean_delta"],
        "ci95_delta_mrr10": [boot_mrr["ci95_low"], boot_mrr["ci95_high"]],
        "delta_all_fact_coverage10": delta_cov,
        "delta_document_mismatch10": delta_doc_mis,
        "min_group_delta_ndcg10": min_group_delta_ndcg,
        "group_drops": group_drops,
    }


def main() -> None:
    if RECEIPT_PATH.exists():
        raise FileExistsError(f"one_time_locked_test_already_executed:{RECEIPT_PATH}")

    core = load_core()
    sel = core.read_json(SELECTION_PATH)
    if not sel.get("test_open_authorized") or sel.get("test_open_count_before") != 0:
        raise ValueError("selection_not_authorized_for_one_time_open")

    cand_path = REPO_ROOT / sel["candidate_onnx_path"]
    canon_path = REPO_ROOT / sel["canonical_onnx_path"]
    if core.sha256_file(cand_path) != sel["candidate_onnx_sha256"]:
        raise ValueError("candidate_onnx_sha256_mismatch")
    if core.sha256_file(canon_path) != sel["canonical_onnx_sha256"]:
        raise ValueError("canonical_onnx_sha256_mismatch")

    rows, group_labels = build_locked_test_rows(core)

    # 1. bundle-v5/base-model (PyTorch CUDA/CPU)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(BUNDLE_DIR / "tokenizer", local_files_only=True)
    base_model = AutoModelForSequenceClassification.from_pretrained(BUNDLE_DIR / "base-model", local_files_only=True).to(device).eval()
    t0 = time.perf_counter()
    base_scores = core.predict_validation(base_model, tok, rows, {"max_length": 384}, device)
    base_sec = time.perf_counter() - t0
    del base_model
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    # 2. Canonical INT8
    canon_scores, canon_sec = eval_onnx_rows(canon_path, rows, threads=4, batch_size=8)

    # 3. Frozen Selected Candidate v2 INT8
    cand_scores, cand_sec = eval_onnx_rows(cand_path, rows, threads=4, batch_size=8)

    base_res = core.score_validation(rows, base_scores)
    canon_res = core.score_validation(rows, canon_scores)
    cand_res = core.score_validation(rows, cand_scores)

    base_groups = summarize_groups(base_res["per_query"], group_labels, min_n=5)
    canon_groups = summarize_groups(canon_res["per_query"], group_labels, min_n=5)
    cand_groups = summarize_groups(cand_res["per_query"], group_labels, min_n=5)

    gate_vs_base = gate_vs_ref(core, base_res, cand_res, base_groups, cand_groups)
    gate_vs_canon = gate_vs_ref(core, canon_res, cand_res, canon_groups, cand_groups)

    receipt = {
        "schema": "train431-one-time-locked-test-receipt-v1",
        "executed_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "test_open_count": 1,
        "selected_run_id": sel["selected_run_id"],
        "selection_sha256": core.sha256_file(SELECTION_PATH),
        "locked_test_sha256": core.sha256_file(EVAL_DIR / "locked-test.jsonl"),
        "pools_sha256": core.sha256_file(EVAL_DIR / "pools.jsonl"),
        "judgments_sha256": core.sha256_file(EVAL_DIR / "judgments.jsonl"),
        "candidate_onnx_sha256": sel["candidate_onnx_sha256"],
        "canonical_onnx_sha256": sel["canonical_onnx_sha256"],
        "query_count": len(rows),
        "pair_count": sum(len(r["candidates"]) for r in rows),
        "timings_seconds": {"base_pytorch": round(base_sec, 2), "canonical_int8": round(canon_sec, 2), "candidate_v2_int8": round(cand_sec, 2)},
        "models": {
            "bundle_v5_base_pytorch": {"macro": base_res["macro"], "groups": base_groups},
            "canonical_int8": {"macro": canon_res["macro"], "groups": canon_groups},
            "candidate_v2_int8": {"macro": cand_res["macro"], "groups": cand_groups},
        },
        "locked_test_gate_vs_base": gate_vs_base,
        "locked_test_gate_vs_canonical": gate_vs_canon,
        "per_query_ids_metrics": [
            {
                "query_id": c["query_id"],
                "style": group_labels[str(c["query_id"])]["style"],
                "source_edition": group_labels[str(c["query_id"])]["source_edition"],
                "base": {"ndcg10": b["ndcg10"], "mrr10": b["mrr10"], "cov10": b["all_fact_coverage10"]},
                "canonical": {"ndcg10": k["ndcg10"], "mrr10": k["mrr10"], "cov10": k["all_fact_coverage10"]},
                "candidate_v2": {"ndcg10": c["ndcg10"], "mrr10": c["mrr10"], "cov10": c["all_fact_coverage10"]},
            }
            for b, k, c in zip(base_res["per_query"], canon_res["per_query"], cand_res["per_query"], strict=True)
        ],
    }
    core._write_json(RECEIPT_PATH, receipt)
    print(json.dumps({
        "test_open_count": 1,
        "base_macro": base_res["macro"],
        "canonical_macro": canon_res["macro"],
        "candidate_v2_macro": cand_res["macro"],
        "gate_vs_base": gate_vs_base,
        "gate_vs_canonical": gate_vs_canon,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
