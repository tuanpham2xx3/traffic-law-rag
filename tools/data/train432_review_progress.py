"""Cheap pair-count report for the current TRAIN432 v4 context-pool review.

This reports receipt counts only; semantic acceptance is decided by
``verify_train432_context_pool_reviews``.
"""
from __future__ import annotations

import json
from collections import Counter

from tools.data.all33_answer_units import load_jsonl
from tools.data.verify_train432_context_pool_reviews import POOLS, REVIEW_PATHS


def inspect() -> dict:
    pools = load_jsonl(POOLS / "pools.jsonl") if (POOLS / "pools.jsonl").is_file() else []
    expected = {(q["query_id"], c["chunk_id"]) for q in pools for c in q["candidates"]}
    receipts: dict[tuple[str, str], dict] = {}
    duplicate_count = 0
    shards = []
    for path in REVIEW_PATHS:
        rows = load_jsonl(path) if path.is_file() else []
        keys = [(r.get("query_id"), r.get("candidate_chunk_id")) for r in rows]
        local_unique = set(keys)
        duplicate_count += len(keys) - len(local_unique)
        for row, key in zip(rows, keys):
            if key in receipts:
                duplicate_count += 1
            else:
                receipts[key] = row
        shards.append({
            "file": str(path).replace("\\", "/"),
            "reviewed_pairs_recorded": len(local_unique),
            "queries": len({qid for qid, _ in local_unique}),
            "missing_file": not path.is_file(),
            "uncertain": sum(r.get("verdict") == "UNCERTAIN" for r in rows),
            "verdicts": dict(Counter(r.get("verdict") for r in rows)),
        })
    missing = expected - set(receipts)
    unexpected = set(receipts) - expected
    return {
        "review_revision": "16-soft-topic-pools-v4 / independent-changed-review-v1",
        "recorded_pairs": len(set(receipts) & expected),
        "expected_pairs": len(expected),
        "missing_pairs": len(missing),
        "unexpected_pairs": len(unexpected),
        "duplicate_pairs": duplicate_count,
        "uncertain": sum(r.get("verdict") == "UNCERTAIN" for r in receipts.values()),
        "shards": shards,
        "counts_certify_acceptance": False,
        "semantic_gate_command": "py -3.12 -m tools.data.verify_train432_context_pool_reviews",
        "training_authorized": False,
    }


if __name__ == "__main__":
    print(json.dumps(inspect(), ensure_ascii=False, indent=2))
