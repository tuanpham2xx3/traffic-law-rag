"""Build a review queue for the exact 50 authoring facts and frozen reference pools."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.all33_slot_review import old_facts, similarity


def main(*, seed_path=None, out=None) -> None:
    seed_path = seed_path or ROOT / "reports/all33-authoring-fact-seeds-v1/fact-seeds.jsonl"
    train_path = ROOT / "reports/train332-freeze-v1/train.jsonl"
    baseline_path = ROOT / "reports/all33-baseline-lineage-v1/raw/train.jsonl"
    units_path = ROOT / "reports/all33-coverage-v2-r5/02-answer-units/answer-units.jsonl"
    split_path = ROOT / "reports/all33-lineage-repaired-split-v2/component-split.jsonl"
    seeds = load_jsonl(seed_path)
    training = old_facts(load_jsonl(train_path))
    baseline = load_jsonl(baseline_path)
    assigned = {family: row["split"] for row in load_jsonl(split_path) for family in row["families"]}
    evaluation = [unit for unit in load_jsonl(units_path) if unit["disposition"] == "eligible" and assigned[unit["family"]] in {"validation", "test"}]
    pools = {
        "train332_fact": [{"reference_id": f"{row['query_id']}::fact{row['fact_index']}", "text": row["fact"], "quote": row["quote"]} for row in training],
        "baseline73_query": [{"reference_id": row["id"], "text": row["query"], "quote": row["positive"]["text"]} for row in baseline],
        "reserved_eval_source": [{"reference_id": row["unit_id"], "text": "\n".join([row["heading_context"], row["inherited_clause_context"], row["quote"]]),
                                  "quote": row["quote"], "family": row["family"]} for row in evaluation],
        "same_wave_fact": [{"reference_id": row["slot_id"], "text": row["required_facts"][0]["fact"], "quote": row["required_facts"][0]["quote"]} for row in seeds],
    }
    comparisons = []
    queue = []
    for seed in seeds:
        fact = seed["required_facts"][0]["fact"]
        for kind, pool in pools.items():
            scores = sorted(((similarity(fact, row["text"]), row) for row in pool if row["reference_id"] != seed["slot_id"]),
                            key=lambda item: (-item[0], item[1]["reference_id"]))
            for rank, (score, reference) in enumerate(scores[:3], 1):
                pair = {"pair_id": "pair::" + sha_bytes(f"{seed['slot_id']}:{kind}:{reference['reference_id']}".encode())[:24],
                        "slot_id": seed["slot_id"], "review_id": seed["review_id"], "target_fact": fact,
                        "reference_kind": kind, "reference_id": reference["reference_id"], "reference_text": reference["text"],
                        "reference_quote": reference["quote"], "reference_family": reference.get("family"),
                        "lexical_score": round(score, 6), "rank": rank,
                        "manual_review_required": score >= .45,
                        "manual_verdict": "pending", "authoring_authorized": False}
                comparisons.append(pair)
                if pair["manual_review_required"]:
                    queue.append(pair)
    summary = {"schema": "reviewed50-authoring-novelty-review-queue-v1", "passed": True,
               "target_fact_seeds": len(seeds), "train332_facts": len(training), "baseline_training_queries": len(baseline),
               "reserved_evaluation_source_units": len(evaluation), "nearest_comparisons": len(comparisons),
               "manual_queue_pairs": len(queue), "manual_queue_by_kind": dict(Counter(row["reference_kind"] for row in queue)),
               "manual_reviewed": 0, "semantic_novelty_certified": False, "authoring_authorized": False,
               "scope": "Lexical nearest-neighbor review prioritization; scores alone cannot grant semantic approval or independent-test status."}
    write_stage(out or ROOT / "reports/all33-authoring-novelty-v1", {"comparisons.jsonl": comparisons,
                "manual-review-queue.jsonl": queue, "summary.json": summary}, schema="reviewed50-authoring-novelty-manifest-v1",
                inputs=[seed_path, train_path, baseline_path, units_path, split_path, Path(__file__)], passed=True)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
