"""Check all 700 labels and explicit in-pool contextual evidence groups."""
import json
import hashlib
import re
from tokenizers import Tokenizer
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl
from tools.data.train432_readiness_artifacts import verify_snapshot
from tools.data.verify_train432_eval_pool_reviews import verify as verify_labels
from tools.data.verify_train432_replacement_questions_v2 import digest
from tools.data.finalize_train432_replacement_questions import verify_reviewed_handoff
from tools.data.build_train432_independent_eval_pools import model_visible_prefix

FLOW = ROOT / "reports/train432-ready-to-train-v1"
RAW = FLOW / "04-replacement-pools-v1"
REVIEWS = FLOW / "04-pool-reviews-v1"
ACCEPTED = FLOW / "04-reviewed-replacement-pools-v1"


def verify() -> dict:
    if not (RAW / "pools.jsonl").is_file():
        return {"gate": "HOLD_REPLACEMENT_POOLS_MISSING", "errors": ["pools_missing"]}
    errors = verify_snapshot(RAW, {"pools.jsonl", "summary.json"}) + verify_reviewed_handoff()
    pools = load_jsonl(RAW / "pools.jsonl")
    questions = {q["id"]: q for q in load_jsonl(FLOW / "03-reviewed-replacements-v1/questions.jsonl")}
    corpus_path = ROOT / "reports/train432-pretrain-v3/05-independent-eval-corpus-v2/chunks.jsonl"
    corpus = {c["chunk_id"]: c for c in load_jsonl(corpus_path)}
    tokenizer = Tokenizer.from_file(str(ROOT / "reports/train332-colab-v2/tokenizer/tokenizer.json"))
    paths = [REVIEWS / "reviewer-validation.jsonl", REVIEWS / "reviewer-test.jsonl"]
    reviews = [load_jsonl(p) for p in paths if p.is_file()]
    checked = verify_labels(pools, reviews)
    errors.extend(checked["errors"])
    if len(pools) != 14 or {p["query_id"] for p in pools} != set(questions):
        errors.append("pool_question_set_mismatch")
    coverage = {p["query_id"]: set() for p in pools}
    by_id = {p["query_id"]: p for p in pools}
    pool_sha = hashlib.sha256((RAW / "pools.jsonl").read_bytes()).hexdigest()
    for pool in pools:
        qid = pool["query_id"]
        question = questions.get(qid, {})
        if any(pool.get(key) != question.get(key) for key in ("query", "split", "required_facts", "expected_answer")):
            errors.append(f"pool_question_content_mismatch:{qid}")
        if len(pool["candidates"]) != 50 or len({c["chunk_id"] for c in pool["candidates"]}) != 50:
            errors.append(f"pool_not50:{qid}")
        if sorted(c["rank"] for c in pool["candidates"]) != list(range(1, 51)):
            errors.append(f"pool_rank_invalid:{qid}")
        if any(c["pair_tokens"] > 384 for c in pool["candidates"]):
            errors.append(f"pool_pair_budget_exceeded:{qid}")
        for candidate in pool["candidates"]:
            cid = candidate["chunk_id"]
            source = corpus.get(cid)
            if not source:
                errors.append(f"candidate_outside_pinned_corpus:{qid}:{cid}")
                continue
            full = str(source.get("text") or "").strip()
            visible, tokens = model_visible_prefix(tokenizer, pool["query"], full)
            if candidate["passage"] != visible or candidate["passage_sha256"] != hashlib.sha256(visible.encode("utf-8")).hexdigest() or candidate["pair_tokens"] != tokens or candidate["full_passage_sha256"] != hashlib.sha256(full.encode("utf-8")).hexdigest():
                errors.append(f"model_visible_corpus_witness_mismatch:{qid}:{cid}")
            for key in ("doc_id", "source_id", "source_file_sha256", "article_path", "page_start", "page_end"):
                if candidate.get(key) != source.get(key):
                    errors.append(f"candidate_provenance_{key}_mismatch:{qid}:{cid}")
    for group in reviews:
        for review in group:
            qid = review.get("query_id")
            if qid not in by_id:
                continue
            bound_pool_sha = review.get("source_pool_sha256") or review.get("reviewed_pool_sha256")
            if bound_pool_sha != pool_sha:
                errors.append(f"review_pool_binding_mismatch:{qid}:{review.get('candidate_chunk_id')}")
            if "query_sha256" in review and review["query_sha256"] != hashlib.sha256(by_id[qid]["query"].encode("utf-8")).hexdigest():
                errors.append(f"review_query_binding_mismatch:{qid}")
            if "required_facts_sha256" in review and review["required_facts_sha256"] != digest(by_id[qid]["required_facts"]):
                errors.append(f"review_fact_binding_mismatch:{qid}")
            all_facts = set(range(len(by_id[qid]["required_facts"])))
            complete = review.get("fully_supported_fact_indices")
            touched = review.get("supported_fact_indices", [])
            if not isinstance(complete, list) or any(type(i) is not int for i in complete) or not set(complete).issubset(set(touched) & all_facts):
                errors.append(f"invalid_complete_fact_indices:{qid}:{review.get('candidate_chunk_id')}")
                continue
            verdict = review.get("verdict")
            if verdict == "SUPPORTS_ALL" and set(complete) != all_facts:
                errors.append(f"all_support_not_complete:{qid}")
            if verdict == "SUPPORTS_PARTIAL" and set(complete) == all_facts:
                errors.append(f"partial_support_is_actually_complete:{qid}")
            if verdict in {"ZERO_FACT", "UNCERTAIN"} and complete:
                errors.append(f"non_support_has_complete_fact:{qid}")
            coverage[qid].update(complete)
    context_groups = []
    for path in sorted(REVIEWS.glob("context-groups-*.jsonl")):
        context_groups.extend(load_jsonl(path))
    for group in context_groups:
        qid = group.get("query_id")
        if qid not in by_id:
            errors.append("context_group_unknown_query")
            continue
        pool = {c["chunk_id"]: c for c in by_id[qid]["candidates"]}
        if group.get("source_pool_sha256") != pool_sha:
            errors.append(f"context_group_pool_binding_mismatch:{qid}")
        ids = group.get("candidate_chunk_ids", [])
        if len(ids) != 2 or len(set(ids)) != 2 or any(cid not in pool for cid in ids):
            errors.append(f"context_group_not_retrieved:{qid}")
            continue
        hashes = group.get("passage_sha256s", {})
        if isinstance(hashes, list):
            hashes = dict(zip(ids, hashes))
        if hashes != {cid: pool[cid]["passage_sha256"] for cid in ids}:
            errors.append(f"context_group_passage_hash_mismatch:{qid}")
        provenance = {(pool[cid]["source_id"], pool[cid]["source_file_sha256"], pool[cid].get("article_path", {}).get("article")) for cid in ids}
        if len(provenance) != 1:
            errors.append(f"context_group_cross_source_or_article:{qid}")
        parents = [pool[cid] for cid in ids if pool[cid].get("article_path", {}).get("clause") is None and pool[cid].get("article_path", {}).get("point") is None]
        leaves = [pool[cid] for cid in ids if pool[cid].get("article_path", {}).get("clause") is not None]
        if len(parents) != 1 or len(leaves) != 1:
            errors.append(f"context_group_missing_actual_parent_leaf:{qid}")
        elif not re.search(r"(?:^|\n)(?:##\s*)?" + re.escape(str(parents[0]["article_path"]["article"])) + r"\b", parents[0]["passage"]):
            errors.append(f"context_group_header_text_missing:{qid}")
        indices = group.get("fully_supported_fact_indices", [])
        if not indices or any(type(i) is not int for i in indices) or len(set(indices)) != len(indices) or not set(indices).issubset(range(len(by_id[qid]["required_facts"]))) or not group.get("reviewer") or group.get("reviewer") == "Codex /root" or not group.get("reason") or group.get("decision") != "SUPPORTS_COMPLETE_FACTS":
            errors.append(f"context_group_review_invalid:{qid}")
        else:
            coverage[qid].update(indices)
    missing = {p["query_id"]: sorted(set(range(len(p["required_facts"]))) - coverage[p["query_id"]]) for p in pools}
    missing = {qid: indices for qid, indices in missing.items() if indices}
    if missing:
        errors.append(f"required_fact_pool_miss:{len(missing)}")
    passed = not errors and checked["passed"]
    return {"gate": "PASS_REPLACEMENT_POOL_REVIEW" if passed else "HOLD_REPLACEMENT_POOL_REVIEW", "queries": len(pools), "reviewed_pairs": checked["reviewed_pairs"], "uncertain": checked["unresolved"], "context_groups": len(context_groups), "all_required_facts_retrieved": not missing, "missing_required_fact_indices": missing, "errors": errors, "model_training_authorized": False, "test_metrics_locked": True}


if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["gate"] == "PASS_REPLACEMENT_POOL_REVIEW" else 2)
