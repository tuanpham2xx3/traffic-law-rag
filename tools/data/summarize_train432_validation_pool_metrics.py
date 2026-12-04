"""Compute validation-only retrieval metrics from the frozen human judgments.

Locked-test labels are deliberately not aggregated by this tool.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
POOLS = V3 / "05-independent-eval-pools-v2/pools.jsonl"
REVIEW_DIR = V3 / "06-independent-pool-reviews"
OUT = V3 / "07-validation-pool-metrics-v1"


def selected_review_paths() -> list[Path]:
    all_paths = sorted(REVIEW_DIR.glob("reviewer-*.jsonl"))
    corrected = {p.stem.split("-corrected", 1)[0]: p for p in all_paths if "-corrected" in p.stem}
    base = [p for p in all_paths if "-corrected" not in p.stem]
    selected = [corrected.get(p.stem, p) for p in base]
    selected.extend(p for name, p in corrected.items() if not any(x.stem == name for x in base))
    return sorted(set(selected))


def summarize(pool_rows: list[dict], review_rows: list[dict]) -> dict:
    pools = {q["query_id"]: q for q in pool_rows if q["query_id"].startswith("v3-val-")}
    reviews: dict[str, list[dict]] = {qid: [] for qid in pools}
    for row in review_rows:
        qid = row.get("query_id", "")
        # The locked test is not used to compute any statistic here.
        if qid.startswith("v3-val-"):
            if qid not in reviews:
                raise ValueError(f"unexpected_validation_query:{qid}")
            reviews[qid].append(row)
    if len(pools) != 70:
        raise ValueError(f"expected_70_validation_queries:{len(pools)}")

    per_query = []
    for qid, pool in sorted(pools.items()):
        candidates = pool["candidates"]
        order = {c["chunk_id"]: i for i, c in enumerate(candidates)}
        judgments = reviews[qid]
        if len(candidates) != 50 or len(judgments) != 50:
            raise ValueError(f"validation_pool_shape:{qid}:{len(candidates)}:{len(judgments)}")
        by_chunk = {r["candidate_chunk_id"]: r for r in judgments}
        if len(by_chunk) != 50 or set(by_chunk) != set(order):
            raise ValueError(f"validation_judgment_identity:{qid}")
        ranked = [by_chunk[c["chunk_id"]] for c in candidates]
        fact_count = len(pool["required_facts"])
        if fact_count == 0:
            raise ValueError(f"no_required_facts:{qid}")
        if any(r["verdict"] == "UNCERTAIN" for r in ranked):
            raise ValueError(f"unresolved_validation_judgment:{qid}")

        all_fact_coverage = {}
        mean_fact_coverage = {}
        conditional_candidate_recall = {}
        for k in (10, 20, 50):
            seen = {i for r in ranked[:k] for i in r["supported_fact_indices"]}
            all_fact_coverage[k] = len(seen) == fact_count
            mean_fact_coverage[k] = len(seen) / fact_count
            denom = sum(r["verdict"] in {"SUPPORTS_ALL", "SUPPORTS_PARTIAL"} for r in ranked)
            numer = sum(r["verdict"] in {"SUPPORTS_ALL", "SUPPORTS_PARTIAL"} for r in ranked[:k])
            conditional_candidate_recall[k] = numer / denom if denom else 0.0

        first_support = next((i + 1 for i, r in enumerate(ranked[:10]) if r["supported_fact_indices"]), None)
        mrr10 = 1 / first_support if first_support else 0.0
        grades = {"SUPPORTS_ALL": 2, "SUPPORTS_PARTIAL": 1, "ZERO_FACT": 0}
        gains = [2 ** grades[r["verdict"]] - 1 for r in ranked]
        dcg = sum(g / math.log2(i + 2) for i, g in enumerate(gains[:10]))
        ideal = sorted(gains, reverse=True)[:10]
        idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal))
        ndcg10 = dcg / idcg if idcg else 0.0
        missed_facts = sorted(set(range(fact_count)) - {i for r in ranked for i in r["supported_fact_indices"]})
        per_query.append({
            "query_id": qid,
            "all_required_facts_found_by_k": {str(k): all_fact_coverage[k] for k in (10, 20, 50)},
            "required_fact_coverage_by_k": {str(k): mean_fact_coverage[k] for k in (10, 20, 50)},
            "conditional_candidate_pool_recall_by_k": {str(k): conditional_candidate_recall[k] for k in (10, 20, 50)},
            "mrr10_first_candidate_touching_any_required_fact": mrr10,
            "ndcg10_exponential_gain_all2_partial1_zero0": ndcg10,
            "required_fact_indices_missing_in_top50": missed_facts,
        })

    n = len(per_query)
    mean = lambda key: sum(r[key] for r in per_query) / n
    coverage_mean = lambda k: sum(r["required_fact_coverage_by_k"][str(k)] for r in per_query) / n
    recall_mean = lambda k: sum(r["conditional_candidate_pool_recall_by_k"][str(k)] for r in per_query) / n
    allhit = lambda k: sum(r["all_required_facts_found_by_k"][str(k)] for r in per_query)
    misses = [r for r in per_query if r["required_fact_indices_missing_in_top50"]]
    return {
        "schema": "train432-validation-pool-metrics-v1",
        "gate": "PASS_VALIDATION_ONLY_FIXED_POOL_METRICS",
        "queries": n,
        "candidates_per_query": 50,
        "candidate_order": "frozen runtime BM25 safe-router order; no reranker/model scores",
        "all_fact_query_coverage": {str(k): {"count": allhit(k), "total": n, "rate": allhit(k) / n} for k in (10, 20, 50)},
        "mean_required_fact_coverage": {str(k): coverage_mean(k) for k in (10, 20, 50)},
        "conditional_candidate_pool_recall": {str(k): recall_mean(k) for k in (10, 20, 50)},
        "mrr10_first_candidate_touching_any_required_fact": mean("mrr10_first_candidate_touching_any_required_fact"),
        "ndcg10_gain_2powgrade_minus1": mean("ndcg10_exponential_gain_all2_partial1_zero0"),
        "pool_recall_limit": "Conditional on relevant candidates present in the fixed top-50 pool; not corpus-wide recall.",
        "retrieval_misses": misses,
        "locked_test_aggregated": False,
        "model_scoring_runs": 0,
        "current_law_certified": False,
        "per_query": per_query,
    }


def build() -> dict:
    pools = load_jsonl(POOLS)
    paths = selected_review_paths()
    receipts = [r for p in paths for r in load_jsonl(p) if r.get("query_id", "").startswith("v3-val-")]
    payload = summarize(pools, receipts)
    inputs = [POOLS, *(paths)]
    write_stage(OUT, {"summary.json": payload}, schema=payload["schema"], inputs=inputs, passed=True)
    return payload


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
