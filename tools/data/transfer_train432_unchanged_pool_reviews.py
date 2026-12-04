"""Transfer reviewed labels only for159 whole query pools unchanged in v4."""
import copy
import hashlib
import json
from tools.data.all33_answer_units import ROOT, load_jsonl
from tools.data.train432_readiness_artifacts import jsonl

FLOW = ROOT / "reports/train432-ready-to-train-v1"


def main() -> None:
    oldpath = FLOW / "09-context-evaluation-pools-v3/pools.jsonl"
    newpath = FLOW / "16-soft-topic-pools-v4/pools.jsonl"
    old = {q["query_id"]: q for q in load_jsonl(oldpath)}
    new = {q["query_id"]: q for q in load_jsonl(newpath)}
    unchanged = {qid for qid in old if old[qid] == new[qid]}
    changed = {r["query_id"] for r in load_jsonl(FLOW / "16-soft-topic-pools-v4/changed-queries.jsonl")}
    if len(unchanged) != 159 or set(old) - unchanged != changed:
        raise ValueError("unchanged_pool_set_mismatch")
    oldsha = hashlib.sha256(oldpath.read_bytes()).hexdigest()
    newsha = hashlib.sha256(newpath.read_bytes()).hexdigest()
    directory = FLOW / "17-soft-topic-reviews-v1"
    directory.mkdir(parents=True, exist_ok=True)
    count = 0
    for name in ("reviewer-validation.jsonl", "reviewer-test-a.jsonl", "reviewer-test-b.jsonl"):
        source = FLOW / "12-context-pool-reviews-v1" / name
        output = directory / name
        if output.exists():
            raise FileExistsError(output)
        source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
        rows = []
        for r in load_jsonl(source):
            if r["query_id"] not in unchanged:
                continue
            if r["source_pool_sha256"] != oldsha:
                raise ValueError("prior_review_pool_hash_mismatch")
            candidate = next(c for c in new[r["query_id"]]["candidates"] if c["chunk_id"] == r["candidate_chunk_id"])
            if candidate["passage_sha256"] != r["passage_sha256"]:
                raise ValueError("prior_visible_text_changed")
            row = copy.deepcopy(r)
            row.update(source_pool_sha256=newsha, transferred_from_pool_sha256=oldsha, transfer_basis="ENTIRE_QUERY_FACT_AND_CANDIDATE_POOL_BYTE_EQUIVALENT", prior_review_file_sha256=source_sha)
            rows.append(row)
        output.write_bytes(jsonl(rows))
        count += len(rows)
    if count != 7950:
        raise ValueError(f"unchanged_review_count:{count}")
    print(json.dumps({"transferred_pairs": count, "unchanged_queries": 159, "pending_changed_pairs": 550}))


if __name__ == "__main__":
    main()
