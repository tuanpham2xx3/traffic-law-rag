"""Partition changed visible candidates; carry only byte-identical judgments."""
import copy
import hashlib
import json
from collections import Counter
from tools.data.all33_answer_units import ROOT, load_jsonl
from tools.data.train432_readiness_artifacts import snapshot, jsonl, encode

FLOW = ROOT / "reports/train432-ready-to-train-v1"
OUT = FLOW / "11-context-label-review-v1"


def main() -> None:
    new_path = FLOW / "09-context-evaluation-pools-v3/pools.jsonl"
    old_path = FLOW / "05-frozen-evaluation-v1/pools.jsonl"
    old_labels_path = FLOW / "05-frozen-evaluation-v1/judgments.jsonl"
    old = {q["query_id"]: q for q in load_jsonl(old_path)}
    labels = {(r["query_id"], r["candidate_chunk_id"]): r for r in load_jsonl(old_labels_path)}
    packets, carried = [], []
    counts = Counter()
    pool_sha = hashlib.sha256(new_path.read_bytes()).hexdigest()
    for q in load_jsonl(new_path):
        previous = old[q["query_id"]]
        if any(previous[k] != q[k] for k in ("query", "required_facts", "split")):
            raise ValueError(f"query_changed:{q['query_id']}")
        old_by_id = {c["chunk_id"]: c for c in previous["candidates"]}
        changed = []
        for c in q["candidates"]:
            original_id = c["chunk_id"].removeprefix("context-v3::")
            prior = old_by_id.get(original_id)
            old_label = labels.get((q["query_id"], original_id))
            if prior and c["passage_sha256"] == prior["passage_sha256"] and c["pair_tokens"] == prior["pair_tokens"]:
                # Existing label is preserved as a historical receipt, not a new
                # independent review; old disputed cases must still be rejudged.
                carried.append({"query_id": q["query_id"], "candidate_chunk_id": c["chunk_id"], "prior_candidate_chunk_id": original_id, "passage_sha256": c["passage_sha256"], "prior_judgment": old_label, "disposition": "EXACT_BYTES_TRANSFER_REQUIRES_DISPUTED_CASE_OVERRIDE", "source_pool_sha256": pool_sha})
                counts["exact_visible_candidates"] += 1
            else:
                changed.append({"candidate": c, "prior_candidate": prior, "prior_judgment": old_label, "decision": "PENDING_NEW_VISIBLE_TEXT_REVIEW"})
                counts["changed_or_new_candidates"] += 1
        if changed:
            packets.append({"query_id": q["query_id"], "query": q["query"], "split": q["split"], "required_facts": q["required_facts"], "expected_answer": q["expected_answer"], "source_pool_sha256": pool_sha, "candidates": changed})
    status = {"gate": "HOLD_NEW_CONTEXT_LABEL_REVIEW", **dict(counts), "review_packets": len(packets), "model_training_authorized": False, "new_independent_labels": 0, "next_action": "Review changed visible passages against each atomic fact; explicitly override disputed old labels; refreeze only after all8500pairs and all170poolcoverage verified."}
    snapshot(OUT, {"review-packets.jsonl": jsonl(packets), "byte-identical-transfers.jsonl": jsonl(carried), "STATUS.json": encode(status)}, [new_path, old_path, old_labels_path])
    print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
