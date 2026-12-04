"""Split semantic-overlap packets into balanced query-isolated review shards."""
from __future__ import annotations

import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
PACKETS = V3 / "07-train-exposure-review-packets-v1"
OUT = V3 / "07-train-exposure-review-shards-v1"
REVIEWERS = ("reviewer-a", "reviewer-b", "reviewer-c")


def build() -> dict:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    cases = load_jsonl(PACKETS / "review-packets.jsonl")
    if len(cases) != 170 or len({r["query_id"] for r in cases}) != 170:
        raise ValueError("expected_170_unique_eval_cases")
    bins = {name: [] for name in REVIEWERS}
    # Greedy, deterministic assignment keeps every candidate for one query with
    # one reviewer and balances total pair workload.
    for case in sorted(cases, key=lambda r: (-len(r["candidates"]), r["query_id"])):
        name = min(REVIEWERS, key=lambda r: (sum(len(x["candidates"]) for x in bins[r]), r))
        bins[name].append(case)
    payload = {f"{name}.jsonl": rows for name, rows in bins.items()}
    summary = {
        "schema": "train432-evaluation-to-train-exposure-review-shards-v1",
        "gate": "PASS_BALANCED_QUERY_ISOLATED_REVIEW_SHARDS",
        "reviewers": {name: {"queries": len(rows), "candidate_pairs": sum(len(x["candidates"]) for x in rows),
                              "splits": {s: sum(x["split"] == s for x in rows) for s in ("validation", "test")}}
                      for name, rows in bins.items()},
        "total_queries": sum(len(x) for x in bins.values()),
        "total_candidate_pairs": sum(sum(len(x["candidates"]) for x in rows) for rows in bins.values()),
        "evaluation_authorized": False,
        "review_schema": {
            "verdicts": ["POTENTIAL_FULL_EXPOSURE", "POTENTIAL_PARTIAL_EXPOSURE", "RELATED_DISTINCT_SCOPE", "NO_MATERIAL_OVERLAP", "UNCERTAIN"],
            "supported_eval_fact_indices": "Facts from the evaluation query touched by this TRAIN passage; may be partial within a compound fact.",
            "required_fields": ["query_id", "candidate_id", "passage_sha256", "verdict", "supported_eval_fact_indices", "reason", "reviewer", "actual_content_read"],
        },
    }
    inputs = [PACKETS / "manifest.json", PACKETS / "review-packets.jsonl", Path(__file__)]
    write_stage(OUT, {**payload, "summary.json": summary}, schema=summary["schema"], inputs=inputs, passed=True)
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
