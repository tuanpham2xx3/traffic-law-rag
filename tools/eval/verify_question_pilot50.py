"""Verify the actual pilot source, labels, current reviewer and token receipts."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from tokenizers import Tokenizer

from tools.data.question_pilot50_gate import validate_batch, source_contains

ROOT = Path("reports/unified37-question-pilot50-v1")
POOL_SHA = "715d87d2017dcbc3c0060128626796768ae598627b5609882a854b11fe5b00a8"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_hash(row: dict) -> str:
    return hashlib.sha256(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def readjl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify(root: Path = ROOT) -> dict:
    pool_path = root / "source-pool.json"
    if digest(pool_path) != POOL_SHA:
        raise ValueError("source_pool_frozen_hash_mismatch")
    pool = json.loads(pool_path.read_text(encoding="utf-8"))
    for pin in pool["inputs"]:
        if digest(Path(pin["path"])) != pin["sha256"]:
            raise ValueError("source_pool_input_drift:" + pin["path"])
    candidates = {c["chunk_id"]: c for c in pool["candidate_units"]}
    protected = set(pool["new_validation40_protected_families"])
    closure = json.loads(Path("reports/question-pool-train-v1-split-v4/source-relation-closure.json").read_text(encoding="utf-8"))
    protected.update(closure["protected_gold_families"])
    tokenizer = Tokenizer.from_file(pool["runtime_tokenizer_path"])
    tokenizer_hash = digest(Path(pool["runtime_tokenizer_path"]))
    if tokenizer_hash != "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7":
        raise ValueError("runtime_tokenizer_frozen_hash_mismatch")
    tokenizer.no_truncation()
    tokenizer.no_padding()
    reports, all_questions, token_rows = [], [], []
    prior_queries = set()
    for prior_path in ("reports/question-pool-train-v1-questions-v3/questions.jsonl",
        "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/train.jsonl"):
        prior_queries.update(q.get("query", "") for q in readjl(Path(prior_path)))
    active_ids = {r["id"] for r in readjl(Path("reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl")) if r["decision"] == "train"}
    active_registry = [r for r in readjl(Path("reports/question-pool-reconciliation-v2/registry.jsonl")) if r["id"] in active_ids]
    if len(active_registry) != len(active_ids):
        raise ValueError("active_train_registry_query_join_incomplete")
    prior_queries.update(r.get("query", "") for r in active_registry)
    review_path = root / "independent-reviews.jsonl"
    review_rows = readjl(review_path) if review_path.exists() else []
    reviewer_by_id = {r.get("question_id", r.get("id")): r for r in review_rows}
    for name in ("batch01", "batch02-v2"):
        path = root / name / "questions.jsonl"
        questions = readjl(path)
        report = validate_batch(questions, candidates, protected_families=protected, existing_queries=prior_queries)
        report.update({"batch": name, "question_artifact_sha256": digest(path)})
        for question in questions:
            prior_queries.add(question["query"])
            for passage in question["candidates"]:
                cid = passage["chunk_id"]
                source = candidates[cid]
                for match in source["selected37_markdown_matches"]:
                    if digest(Path(match["markdown_path"])) != match["markdown_sha256"]:
                        raise ValueError("selected_source_edition_drift:" + cid)
                if not any(source_contains(Path(m["markdown_path"]).read_text(encoding="utf-8"), source["passage"]) for m in source["selected37_markdown_matches"]):
                    raise ValueError("selected_source_passage_not_contiguous:" + cid)
                encoding = tokenizer.encode(question["query"], passage["passage"])
                if len(encoding.ids) > 384:
                    raise ValueError("runtime_pair384_failed:" + question["id"] + ":" + cid)
                token_rows.append({"question_id": question["id"], "chunk_id": cid, "label": passage["label"],
                    "tokens": len(encoding.ids), "query_sha256": hashlib.sha256(question["query"].encode()).hexdigest(),
                    "passage_sha256": hashlib.sha256(passage["passage"].encode()).hexdigest()})
        all_questions.extend(questions)
        reports.append(report)
    passed, pending = [], []
    for question in all_questions:
        review = reviewer_by_id.get(question["id"])
        expected = canonical_hash(question)
        if review and review.get("question_sha256") == expected and review.get("verdict") == "pass" and "Codex" in review.get("reviewer", "") and type(review.get("provider_calls")) is int and review["provider_calls"] == 0:
            passed.append(question["id"])
        else:
            pending.append(question["id"])
    return {"schema": "unified37-question-pilot50-verification-v1", "gate": "PASS_PILOT50_SOURCE_LABEL_TOKEN_REVIEW" if len(all_questions) == 50 and not pending else "HOLD_PILOT_SEMANTIC_REVIEW",
        "question_count": len(all_questions), "source_supported": len(all_questions),
        "independent_review_pass": len(passed), "pending_review_ids": pending,
        "pair_count": len(token_rows), "max_pair_tokens": max(t["tokens"] for t in token_rows),
        "batch_reports": reports, "token_rows": token_rows,
        "pool_sha256": digest(pool_path), "tokenizer_sha256": tokenizer_hash,
        "independent_review_sha256": digest(review_path) if review_path.exists() else None,
        "provider_calls": 0, "test_question_contents_opened": False, "train_model_started": False,
        "train_admitted": False, "scope": "Verified pilot draft; final dataset admission and top50 candidate relevance completeness remain separate. No claim of whole37 corpus coverage."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = verify()
    if args.output:
        if args.output.exists():
            raise FileExistsError("immutable_verification_receipt_exists")
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "token_rows"}, ensure_ascii=True, indent=2))
