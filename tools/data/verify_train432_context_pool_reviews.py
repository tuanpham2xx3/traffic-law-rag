"""Verify all new visible-text labels and complete fact coverage per pool."""
from __future__ import annotations
import hashlib
import json
from tools.data.all33_answer_units import ROOT, load_jsonl
from tools.data.verify_train432_eval_pool_reviews import verify as verify_labels
from tools.data.verify_train432_replacement_questions_v2 import digest
from tools.data.train432_readiness_artifacts import verify_snapshot
from tools.data.build_train432_independent_eval_pools import model_visible_prefix
from tokenizers import Tokenizer

FLOW = ROOT / "reports/train432-ready-to-train-v1"
POOLS = FLOW / "16-soft-topic-pools-v4"
REVIEWS = FLOW / "17-soft-topic-reviews-v1"
INDEPENDENT = FLOW / "18-independent-changed-review-v1"
REVIEW_PATHS = (
    REVIEWS / "reviewer-validation.jsonl",
    REVIEWS / "reviewer-test-a.jsonl",
    REVIEWS / "reviewer-test-b.jsonl",
    INDEPENDENT / "reviewer-first-four.jsonl",
    INDEPENDENT / "reviewer-test-changed-a.jsonl",
    INDEPENDENT / "reviewer-test-changed-b.jsonl",
)


def verify() -> dict:
    if not (POOLS / "pools.jsonl").is_file():
        return {"gate": "HOLD_CONTEXT_POOLS_MISSING", "errors": ["pools_missing"]}
    errors = verify_snapshot(POOLS, {"pools.jsonl", "summary.json", "changed-queries.jsonl"})
    pools = load_jsonl(POOLS / "pools.jsonl")
    by_id = {q["query_id"]: q for q in pools}
    corpus_dir = FLOW / "08-context-corpus-v3"
    errors.extend(verify_snapshot(corpus_dir, {"chunks.jsonl", "summary.json"}))
    corpus = {c["chunk_id"]: c for c in load_jsonl(corpus_dir / "chunks.jsonl")}
    tokenizer = Tokenizer.from_file(str(ROOT / "reports/train332-colab-v2/tokenizer/tokenizer.json"))
    for q in pools:
        if len(q["candidates"]) != 50 or len({c["chunk_id"] for c in q["candidates"]}) != 50:
            errors.append(f"context_pool_shape:{q['query_id']}")
        for c in q["candidates"]:
            source = corpus.get(c["chunk_id"])
            if not source:
                errors.append(f"context_candidate_not_in_corpus:{c['chunk_id']}")
                continue
            full = str(source.get("text") or "").strip()
            visible, tokens = model_visible_prefix(tokenizer, q["query"], full)
            if c["passage"] != visible or c["passage_sha256"] != hashlib.sha256(visible.encode()).hexdigest() or c["pair_tokens"] != tokens:
                errors.append(f"context_visible_witness_changed:{q['query_id']}:{c['chunk_id']}")
    paths = list(REVIEW_PATHS)
    missing_paths = [str(p.relative_to(ROOT)).replace("\\", "/") for p in paths if not p.is_file()]
    errors.extend(f"context_review_receipt_missing:{p}" for p in missing_paths)
    reviews = [load_jsonl(p) for p in paths if p.is_file()]
    checked = verify_labels(pools, reviews)
    errors.extend(checked["errors"])
    pool_sha = hashlib.sha256((POOLS / "pools.jsonl").read_bytes()).hexdigest()
    changed_ids = {r["query_id"] for r in load_jsonl(POOLS / "changed-queries.jsonl")}
    changed_receipts = [r for group in reviews for r in group if r.get("query_id") in changed_ids]
    changed_keys = {(r.get("query_id"), r.get("candidate_chunk_id")) for r in changed_receipts}
    expected_changed_keys = {
        (q["query_id"], c["chunk_id"])
        for q in pools if q["query_id"] in changed_ids
        for c in q["candidates"]
    }
    if len(changed_receipts) != 550 or changed_keys != expected_changed_keys:
        errors.append(f"changed_pool_direct_review_coverage:{len(changed_keys)}/{len(expected_changed_keys)}")
    direct_review_bases = {"DIRECT_VISIBLE_READ", "DIRECT_MODEL_VISIBLE_PASSAGE_READ"}
    for r in changed_receipts:
        if r.get("review_basis") not in direct_review_bases or r.get("model_visible_passage_reviewed") is not True:
            errors.append(f"changed_pool_not_directly_reviewed:{r.get('query_id')}:{r.get('candidate_chunk_id')}")
    coverage = {qid: set() for qid in by_id}
    for group in reviews:
        for r in group:
            qid = r.get("query_id")
            q = by_id.get(qid)
            if not q:
                continue
            if r.get("source_pool_sha256") != pool_sha or r.get("query_sha256") != hashlib.sha256(q["query"].encode("utf-8")).hexdigest() or r.get("required_facts_sha256") != digest(q["required_facts"]):
                errors.append(f"context_label_content_binding:{qid}:{r.get('candidate_chunk_id')}")
            complete = r.get("fully_supported_fact_indices")
            allfacts = set(range(len(q["required_facts"])))
            if not isinstance(complete, list) or any(type(i) is not int for i in complete) or len(set(complete)) != len(complete) or not set(complete).issubset(set(r.get("supported_fact_indices", [])) & allfacts):
                errors.append(f"context_label_complete_indices:{qid}:{r.get('candidate_chunk_id')}")
                continue
            if r["verdict"] == "SUPPORTS_ALL" and set(complete) != allfacts or r["verdict"] == "SUPPORTS_PARTIAL" and set(complete) == allfacts:
                errors.append(f"context_label_complete_verdict:{qid}:{r.get('candidate_chunk_id')}")
            if r["verdict"] in {"ZERO_FACT", "UNCERTAIN"} and complete:
                errors.append(f"context_label_nonsupport_complete:{qid}")
            coverage[qid].update(complete)
    missing = {qid: sorted(set(range(len(q["required_facts"]))) - coverage[qid]) for qid, q in by_id.items()}
    missing = {qid: indices for qid, indices in missing.items() if indices}
    if missing:
        errors.append(f"context_pool_missing_complete_facts:{len(missing)}")
    passed = not errors and checked["passed"] and len(pools) == 170 and checked["reviewed_pairs"] == 8500
    return {"gate": "PASS_CONTEXT_POOL_REVIEW" if passed else "HOLD_CONTEXT_POOL_REVIEW", "queries": len(pools), "reviewed_pairs": checked["reviewed_pairs"], "expected_pairs": 8500, "uncertain": checked["unresolved"], "missing_fact_indices": missing, "errors": errors, "test_metrics_locked": True, "model_training_authorized": False}


if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["gate"] == "PASS_CONTEXT_POOL_REVIEW" else 2)
