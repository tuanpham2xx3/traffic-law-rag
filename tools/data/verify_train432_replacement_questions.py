"""Read-only structural/source-binding audit of the 14 replacement drafts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.all33_answer_units import ROOT
from tools.data.build_train432_replacement_questions import FACTS_AND_ANSWERS, PROMPTS
from tools.data.verify_train432_replacement_allocation import verify as verify_allocation

FLOW = ROOT / "reports/train432-ready-to-train-v1"
OUT = FLOW / "03-replacement-questions"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify() -> dict[str, Any]:
    errors: list[str] = []
    allocation_verification = verify_allocation()
    qpath, status_path, manifest_path, review_path = OUT / "questions.jsonl", OUT / "STATUS.json", OUT / "manifest.json", OUT / "review.html"
    if any(not p.is_file() for p in (qpath, status_path, manifest_path, review_path)):
        return {"gate": "HOLD_REPLACEMENT_QUESTIONS_MISSING", "errors": ["question_artifacts_missing"]}
    status = json.loads(status_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    allocations = {r["allocation_id"]: r for r in read_rows(FLOW / "02-allocation/allocation.jsonl")}
    scopes = {r["scope_id"]: r for r in read_rows(FLOW / "01-source-effect-closure/replacement-scope-dispositions.jsonl")}
    questions = read_rows(qpath)
    if allocation_verification.get("gate") != "PASS_FROZEN_REPLACEMENT_ALLOCATION":
        errors.append("allocation_not_verified")
    if len(questions) != 14 or len({q.get("id") for q in questions}) != 14:
        errors.append("question_count_or_duplicate_id")
    if set(manifest.get("input_hashes", {})) != {
        "reports/train432-ready-to-train-v1/02-allocation/allocation.jsonl",
        "reports/train432-ready-to-train-v1/01-source-effect-closure/replacement-scope-dispositions.jsonl",
    }:
        errors.append("manifest_input_set_mismatch")
    for rel, path in (("reports/train432-ready-to-train-v1/02-allocation/allocation.jsonl", FLOW / "02-allocation/allocation.jsonl"), ("reports/train432-ready-to-train-v1/01-source-effect-closure/replacement-scope-dispositions.jsonl", FLOW / "01-source-effect-closure/replacement-scope-dispositions.jsonl")):
        if manifest.get("input_hashes", {}).get(rel) != sha(path.read_bytes()):
            errors.append(f"input_hash_mismatch:{rel}")
    if (manifest.get("output_hashes", {}).get("questions.jsonl") != sha(qpath.read_bytes())
            or manifest.get("output_hashes", {}).get("STATUS.json") != sha(status_path.read_bytes())
            or manifest.get("output_hashes", {}).get("review.html") != sha(review_path.read_bytes())):
        errors.append("output_hash_mismatch")
    scope_ids: set[str] = set()
    split_counts = {"validation": 0, "test": 0}
    for q in questions:
        qid, sid = q.get("id"), q.get("primary_scope_id")
        alloc = allocations.get(qid)
        scope = scopes.get(sid)
        if not alloc or not scope:
            errors.append(f"unknown_allocation_or_scope:{qid}")
            continue
        scope_ids.add(sid)
        split_counts[q.get("split")] = split_counts.get(q.get("split"), 0) + 1
        if q.get("split") != alloc.get("split") or sid != alloc.get("scope_id") or q.get("component_id") != alloc.get("component_id"):
            errors.append(f"allocation_binding_mismatch:{qid}")
        if q.get("displaces_query_id") != alloc.get("displaces_query_id"):
            errors.append(f"displacement_binding_mismatch:{qid}")
        if q.get("source_relative_only") is not True or q.get("current_law_certified") is not False:
            errors.append(f"source_relative_guard_missing:{qid}")
        if len(q.get("query", "").strip()) < 20 or len(q.get("expected_answer", "").strip()) < 10 or len(q.get("required_facts", [])) != 1:
            errors.append(f"question_answer_shape_invalid:{qid}")
        if q.get("query") != PROMPTS.get(sid) or q.get("required_facts") != [FACTS_AND_ANSWERS.get(sid, (None, None))[0]] or q.get("expected_answer") != FACTS_AND_ANSWERS.get(sid, (None, None))[1]:
            errors.append(f"authored_content_witness_mismatch:{qid}")
        evidence = q.get("positive_evidence", [])
        if len(evidence) != 1:
            errors.append(f"evidence_count_invalid:{qid}")
            continue
        ev = evidence[0]
        quote = scope.get("raw_source_quote_corrected_for_eval") or scope.get("raw_source_quote", "")
        if ev.get("scope_id") != sid or ev.get("scope_digest") != scope.get("scope_digest") or ev.get("quote") != quote or ev.get("quote_sha256") != hashlib.sha256(quote.encode("utf-8")).hexdigest():
            errors.append(f"exact_quote_binding_invalid:{qid}")
        cite = ev.get("citation", {})
        if cite.get("instrument_id") != scope.get("instrument_id") or cite.get("article") != scope.get("article") or cite.get("clause") != scope.get("clause") or cite.get("official_pdf_page") not in scope.get("physical_pdf_pages", []):
            errors.append(f"citation_locator_invalid:{qid}")
        if cite.get("source_markdown_sha256") != scope.get("source_markdown_sha256") or cite.get("official_pdf_sha256") != scope.get("official_pdf_sha256") or cite.get("current_law_certified") is not False:
            errors.append(f"citation_hash_or_scope_guard_invalid:{qid}")
        if not q.get("review_receipt", {}).get("source_quote_hash_verified") or q.get("review_receipt", {}).get("independent_review") is not False:
            errors.append(f"review_receipt_invalid:{qid}")
    if len(scope_ids) != 14 or split_counts != {"validation": 8, "test": 6}:
        errors.append("scope_or_split_coverage_invalid")
    if status.get("gate") != "HOLD_INDEPENDENT_REVIEW_PENDING" or status.get("independent_pass") != 0 or status.get("training_authorized") is not False:
        errors.append("review_status_overclaim_or_authority")
    return {
        "gate": "PASS_DRAFT_SOURCE_BINDING_ONLY" if not errors else "HOLD_REPLACEMENT_DRAFT_AUDIT",
        "questions": len(questions),
        "source_bound": len(scope_ids) if not errors else None,
        "independent_pass": 0,
        "independent_review_complete": False,
        "training_authorized": False,
        "errors": errors,
    }


if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["gate"] == "PASS_DRAFT_SOURCE_BINDING_ONLY" else 2)
