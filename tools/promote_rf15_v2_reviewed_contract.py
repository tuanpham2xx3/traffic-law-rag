"""Promote only legally approved RF15 v2 review-draft rows.

This tool never supplies a reviewer, review reference, mode, citation or
validity decision.  It converts explicit approved review records into the
strict contract schema and leaves every other row in an auditable side output.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.candidates.jsonl"
DRAFT = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.review-draft.jsonl"
OUT = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.jsonl"
AUDIT = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.review-audit.jsonl"
MANIFEST = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.promotion-manifest.json"

from traffic_eval.rf15_coverage.execution_contract import (
    load_jsonl,
    sha256_canonical_text_file,
    validate_contract_rows,
    write_text_lf,
)
from traffic_rag.query_understanding.legal_evidence_profiles import profile_by_id


def _stable(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _review_text(review: dict[str, Any], key: str) -> str:
    value = review.get(key)
    return value.strip() if isinstance(value, str) else ""


def _strict_contract(draft: dict[str, Any]) -> dict[str, Any]:
    proposed = dict(draft.get("proposed_contract") or {})
    review = dict(draft.get("legal_review") or {})
    return {
        "id": draft["id"],
        "contract_version": proposed.get("contract_version"),
        "mode": proposed.get("mode"),
        "route_contract": dict(proposed.get("route_contract") or {}),
        "evidence_contract": dict(proposed.get("evidence_contract") or {}),
        "outcome_contract": dict(proposed.get("outcome_contract") or {}),
        "source_basis": {"reviewer": _review_text(review, "reviewer"), "review_ref": _review_text(review, "review_ref")},
    }


def _semantic_errors(contract: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    mode = str(contract.get("mode") or "")
    route = dict(contract.get("route_contract") or {})
    evidence = dict(contract.get("evidence_contract") or {})
    outcome = dict(contract.get("outcome_contract") or {})
    profiles = list(evidence.get("profile_ids") or [])
    citations = list(evidence.get("citation_ids") or [])
    occurrences = list(route.get("required_action_occurrences") or [])
    if not str(route.get("expected_route") or "").strip():
        errors.append("expected_route_missing")
    if mode in {"rf15_single_leaf", "rf15_multi_leaf"}:
        if not isinstance(evidence.get("validity_required"), bool):
            errors.append("leaf_validity_required_not_boolean")
        if not citations:
            errors.append("leaf_citations_missing")
        if any(profile_by_id(str(profile)) is None for profile in profiles):
            errors.append("unknown_or_stale_profile")
        if mode == "rf15_single_leaf" and len(occurrences) != 1:
            errors.append("single_leaf_occurrence_count_invalid")
        if mode == "rf15_multi_leaf" and len(occurrences) < 2:
            errors.append("multi_leaf_occurrence_count_invalid")
        for occurrence in occurrences:
            if not isinstance(occurrence, dict) or not str(occurrence.get("action_key") or "").strip() or not isinstance(occurrence.get("occurrence"), int) or int(occurrence["occurrence"]) < 1:
                errors.append("invalid_action_occurrence")
                break
    if mode == "root_policy":
        if outcome.get("expected_outcome") not in {"clarify", "unsupported_scope", "refuse"}:
            errors.append("root_policy_outcome_invalid")
        if profiles or citations:
            errors.append("root_policy_evidence_not_empty")
    return sorted(set(errors))


def promote_rows(
    fixture_rows: tuple[dict[str, Any], ...], draft_rows: tuple[dict[str, Any], ...]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    fixtures = {str(row["id"]): row for row in fixture_rows}
    seen: set[str] = set()
    approved: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    errors: list[str] = []
    for draft in draft_rows:
        case_id = str(draft.get("id") or "")
        if not case_id or case_id in seen:
            errors.append(f"{case_id or '<missing>'}:duplicate_or_missing_draft_id")
            continue
        seen.add(case_id)
        fixture = fixtures.get(case_id)
        if fixture is None:
            errors.append(f"{case_id}:draft_id_not_in_fixture")
            continue
        if _stable(draft.get("candidate_source_basis") or {}) != _stable(fixture.get("source_basis") or {}):
            audit.append({"id": case_id, "decision": "invalid", "reason": "candidate_source_basis_changed"})
            errors.append(f"{case_id}:candidate_source_basis_changed")
            continue
        review = dict(draft.get("legal_review") or {})
        decision = _review_text(review, "decision").casefold()
        audit_row = {"id": case_id, "decision": decision or "pending", "reason": None}
        if decision != "approved":
            audit_row["reason"] = "rejected" if decision == "rejected" else "review_pending_or_needs_changes"
            audit.append(audit_row)
            continue
        contract = _strict_contract(draft)
        validation = validate_contract_rows((fixture,), (contract,))
        validation.extend(_semantic_errors(contract))
        if validation:
            audit_row["reason"] = "approved_row_invalid:" + ",".join(sorted(set(validation)))
            audit.append(audit_row)
            errors.append(f"{case_id}:approved_contract_invalid")
            continue
        approved.append(contract)
        audit.append(audit_row)
    for case_id in sorted(set(fixtures) - seen):
        audit.append({"id": case_id, "decision": "missing", "reason": "draft_row_missing"})
    return approved, sorted(audit, key=lambda row: row["id"]), sorted(set(errors))


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    write_text_lf(path, "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, default=FIXTURE)
    parser.add_argument("--draft", type=Path, default=DRAFT)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--audit", type=Path, default=AUDIT)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args(argv)
    fixture_rows, draft_rows = load_jsonl(args.fixture), load_jsonl(args.draft)
    approved, audit, errors = promote_rows(fixture_rows, draft_rows)
    complete = len(approved) == len(fixture_rows) and not errors
    if args.require_complete and not complete:
        raise ValueError("governed contract requires every fixture row to be validly approved")
    _write_jsonl(args.out, approved)
    _write_jsonl(args.audit, audit)
    write_text_lf(args.manifest, json.dumps({
        "hash_mode": "canonical_lf_sha256",
        "fixture_sha256": sha256_canonical_text_file(args.fixture),
        "draft_sha256": sha256_canonical_text_file(args.draft),
        "fixture_case_count": len(fixture_rows), "approved_count": len(approved),
        "audit_decisions": dict(Counter(row["decision"] for row in audit)),
        "errors": errors, "governed_complete": complete,
    }, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"approved": len(approved), "audit": len(audit), "errors": errors, "governed_complete": complete}, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
