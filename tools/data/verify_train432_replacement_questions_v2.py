"""Verify corrected drafts and separately authored semantic review receipts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT
from tools.data.verify_train432_replacement_allocation import verify as verify_allocation

FLOW = ROOT / "reports/train432-ready-to-train-v1"
OUT = FLOW / "03-replacement-questions-v3"
REVIEWS = FLOW / "03-independent-review-v3/decisions.jsonl"


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def validate_receipts(questions: list[dict], reviews: list[dict], packet_sha256: str | None = None) -> dict:
    errors = []
    by_scope = {q["primary_scope_id"]: q for q in questions}
    seen = set()
    passes = 0
    holds = []
    for review in reviews:
        sid = review.get("scope_id")
        if sid not in by_scope or sid in seen:
            errors.append(f"unknown_or_duplicate_review_scope:{sid}")
            continue
        seen.add(sid)
        q = by_scope[sid]
        expected = {
            "query_sha256": sha(q["query"].encode("utf-8")),
            "expected_answer_sha256": sha(q["expected_answer"].encode("utf-8")),
            "required_facts_sha256": digest(q["required_facts"]),
            "quote_sha256": q["positive_evidence"][0]["quote_sha256"],
            "question_record_sha256": digest(q),
            "parent_context_witnesses_sha256": digest(q["positive_evidence"][0].get("parent_context_witnesses", [])),
        }
        for key, value in expected.items():
            if review.get(key) != value:
                errors.append(f"stale_review_{key}:{sid}")
        if packet_sha256 is not None and review.get("question_packet_sha256") != packet_sha256:
            errors.append(f"stale_review_question_packet_sha256:{sid}")
        reviewer = str(review.get("reviewer", ""))
        if not reviewer or reviewer.strip() == q.get("review_receipt", {}).get("author", "Codex /root") or review.get("independent_of_author") is not True or not review.get("reason"):
            errors.append(f"reviewer_not_independent_or_reason_missing:{sid}")
        if review.get("decision") == "PASS":
            passes += 1
        elif review.get("decision") == "HOLD":
            holds.append(sid)
        else:
            errors.append(f"invalid_review_decision:{sid}")
    missing = sorted(set(by_scope) - seen)
    if missing:
        errors.append(f"missing_independent_reviews:{len(missing)}")
    return {"independent_pass": passes, "holds": holds, "errors": errors, "complete": not errors and not holds and passes == len(questions)}


def verify() -> dict:
    errors = []
    paths = {name: OUT / name for name in ("questions.jsonl", "STATUS.json", "manifest.json", "review.html")}
    if not all(p.is_file() for p in paths.values()):
        return {"gate": "HOLD_REPLACEMENT_QUESTIONS_MISSING", "errors": ["question_artifacts_missing"]}
    if verify_allocation().get("gate") != "PASS_FROZEN_REPLACEMENT_ALLOCATION":
        errors.append("allocation_not_verified")
    allocations_path = FLOW / "02-allocation-v2/allocation.jsonl"
    scopes_path = FLOW / "01-source-effect-closure/replacement-scope-dispositions.jsonl"
    packet_path = ROOT / "reports/train432-pretrain-v3/11-reserve-alltrain-secondary-screen-v3/review-packets.jsonl"
    allocations = {r["allocation_id"]: r for r in load(allocations_path)}
    scopes = {r["scope_id"]: r for r in load(scopes_path)}
    packets = {r["scope_id"]: r["scope"] for r in load(packet_path)}
    questions = load(paths["questions.jsonl"])
    manifest = json.loads(paths["manifest.json"].read_text(encoding="utf-8"))
    status = json.loads(paths["STATUS.json"].read_text(encoding="utf-8"))
    inputs = {allocations_path, scopes_path, packet_path, FLOW / "03-replacement-questions/questions.jsonl", FLOW / "03-replacement-questions-v2/questions.jsonl"}
    inputs.update(ROOT / "data/laws/unified37/v1" / scopes[q["primary_scope_id"]]["source_markdown"] for q in questions if q.get("primary_scope_id") in scopes)
    if set(manifest.get("input_hashes", {})) != {p.relative_to(ROOT).as_posix() for p in inputs}:
        errors.append("manifest_input_set_mismatch")
    for path in inputs:
        rel = path.relative_to(ROOT).as_posix()
        if not path.is_file() or manifest.get("input_hashes", {}).get(rel) != sha(path.read_bytes()):
            errors.append(f"input_hash_mismatch:{rel}")
    for name in ("questions.jsonl", "STATUS.json", "review.html"):
        if manifest.get("output_hashes", {}).get(name) != sha(paths[name].read_bytes()):
            errors.append(f"output_hash_mismatch:{name}")
    if len(questions) != 14 or {q.get("id") for q in questions} != set(allocations):
        errors.append("question_allocation_set_mismatch")
    for q in questions:
        qid, sid = q.get("id"), q.get("primary_scope_id")
        allocation, scope = allocations.get(qid), scopes.get(sid)
        if not allocation or not scope:
            errors.append(f"unknown_question_or_scope:{qid}")
            continue
        if any(q.get(key) != allocation.get(key) for key in ("split", "component_id", "displaces_query_id")) or sid != allocation["scope_id"]:
            errors.append(f"allocation_binding_mismatch:{qid}")
        if not q.get("source_relative_only") or q.get("current_law_certified") is not False:
            errors.append(f"source_relative_guard_missing:{qid}")
        if not isinstance(q.get("required_facts"), list) or not q["required_facts"] or any(not isinstance(f, str) or not f.strip() for f in q["required_facts"]):
            errors.append(f"invalid_atomic_fact_array:{qid}")
        if not q.get("query") or not q.get("expected_answer") or len(q.get("positive_evidence", [])) != 1:
            errors.append(f"question_shape_invalid:{qid}")
            continue
        ev = q["positive_evidence"][0]
        quote = scope.get("raw_source_quote_corrected_for_eval") or scope["raw_source_quote"]
        if ev.get("quote") != quote or ev.get("quote_sha256") != sha(quote.encode("utf-8")) or ev.get("scope_digest") != scope["scope_digest"]:
            errors.append(f"exact_quote_mismatch:{qid}")
        if ev.get("parent_context_witnesses") != packets[sid]["parent_witnesses"]:
            errors.append(f"parent_witness_mismatch:{qid}")
        source_path = ROOT / "data/laws/unified37/v1" / scope["source_markdown"]
        raw = source_path.read_bytes()
        if sha(raw) != scope["source_markdown_sha256"]:
            errors.append(f"source_file_changed:{qid}")
        text = raw.decode("utf-8-sig")
        for parent in ev.get("parent_context_witnesses", []):
            if text[parent["char_start"]:parent["char_end"]] != parent["raw_quote"] or sha(parent["raw_quote"].encode("utf-8")) != parent["quote_sha256"]:
                errors.append(f"parent_source_offset_mismatch:{qid}")
        cite = ev.get("citation", {})
        for key, expected in {"instrument_id": scope["instrument_id"], "article": scope["article"], "clause": scope["clause"], "point": scope.get("point"), "official_pdf_pages": scope["physical_pdf_pages"], "official_pdf_url": scope["official_pdf_url"], "official_pdf_sha256": scope["official_pdf_sha256"], "source_markdown_sha256": scope["source_markdown_sha256"], "current_law_certified": False}.items():
            if cite.get(key) != expected:
                errors.append(f"citation_{key}_mismatch:{qid}")
    if status.get("gate") != "HOLD_INDEPENDENT_REVIEW_PENDING" or status.get("training_authorized") is not False:
        errors.append("draft_status_contract_changed")
    reviewed = validate_receipts(questions, load(REVIEWS), sha(paths["questions.jsonl"].read_bytes())) if REVIEWS.is_file() else {"independent_pass": 0, "holds": [], "complete": False, "errors": []}
    errors.extend(reviewed["errors"])
    gate = "HOLD_REPLACEMENT_QUESTION_REVIEW" if errors or reviewed["holds"] else ("PASS_INDEPENDENT_REPLACEMENT_QUESTION_REVIEW" if reviewed["complete"] else "PASS_DRAFT_SOURCE_BINDING_ONLY")
    return {"gate": gate, "questions": len(questions), "source_bound": len(questions) if not errors else None, "atomic_facts": sum(len(q["required_facts"]) for q in questions), "independent_pass": reviewed["independent_pass"], "independent_review_complete": reviewed["complete"], "holds": reviewed["holds"], "errors": errors, "training_authorized": False}


if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["gate"].startswith("PASS_") else 2)
