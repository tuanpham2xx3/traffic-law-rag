"""Build a non-runnable RF15 v2 execution-contract review package.

The package is derived only from the existing candidate fixture and reviewed
profile registry.  It intentionally omits legal reviewer identity and approval
reference, so it cannot be passed to the governed live benchmark as a contract.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.candidates.jsonl"
DRAFT = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.review-draft.jsonl"
UNRESOLVED = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.unresolved.jsonl"

from traffic_rag.query_understanding.legal_evidence_profiles import profiles_for


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _mode(row: dict[str, Any]) -> str:
    outcome = str(row["expected_outcome"])
    leaves = list(row.get("expected_leaf_rules") or [])
    if outcome in {"clarify", "unsupported_scope", "refuse"}:
        return "root_policy"
    if len(leaves) > 1:
        return "rf15_multi_leaf"
    if len(leaves) == 1 and leaves[0].get("intent"):
        return "rf15_single_leaf"
    return "ordinary_direct"


def _profile_ids(row: dict[str, Any]) -> tuple[str, ...]:
    ids: list[str] = []
    for leaf in row.get("expected_leaf_rules") or []:
        if str(leaf.get("expected_disposition") or "") not in {"applicable", "answer"}:
            continue
        matches = profiles_for(intent=leaf.get("intent"), vehicle_type=leaf.get("vehicle_type"))
        ids.extend(profile.profile_id for profile in matches)
    return tuple(dict.fromkeys(ids))


def _expected_route(row: dict[str, Any], mode: str) -> str:
    if mode == "rf15_single_leaf":
        return "single_leaf_focused"
    if mode == "rf15_multi_leaf":
        return "branch_cases"
    outcome = str(row.get("expected_outcome") or "")
    if outcome == "unsupported_scope":
        return "scope_firewall"
    if outcome == "clarify":
        return "ask_clarification"
    if outcome == "refuse":
        return "fail_closed"
    return "ordinary_direct"


def _validity_required(row: dict[str, Any]) -> bool:
    """Candidate flag for review, never proof that validity is established."""
    return str(row.get("expected_policy_reason") or "") == "validity_metadata_required"


def _fixture_snapshot(row: dict[str, Any]) -> dict[str, Any]:
    return {
        key: row.get(key)
        for key in (
            "category", "query", "expected_outcome", "expected_plan",
            "expected_policy_reason", "expected_source_verdict",
            "expected_leaf_rules", "expected_completion", "expected_applicability",
            "expected_terminal_disposition", "expected_required_evidence",
            "oracle_visibility", "source_verdict_scope", "supported_branch_axis",
            "template_family", "split_group", "split_strategy", "negative_retrieval_basis",
            "source_basis", "notes",
        )
    }


def build_rows(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    draft: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    for row in rows:
        mode = _mode(row)
        profile_ids = _profile_ids(row)
        candidate = {
            "id": row["id"],
            "review_status": "needs_legal_review",
            "draft_schema_version": "rf15-v2-contract-review-draft-v1",
            "candidate_source_basis": row.get("source_basis") or {},
            "fixture_snapshot": _fixture_snapshot(row),
            "proposed_contract": {
                "contract_version": "rf15-v2-contract-v1",
                "mode": mode,
                "route_contract": {
                    "expected_route": _expected_route(row, mode),
                    "required_action_occurrences": [
                        {
                            "action_key": leaf.get("intent"),
                            "vehicle_type": leaf.get("vehicle_type"),
                            "occurrence": 1,
                            "disposition": leaf.get("expected_disposition"),
                        }
                        for leaf in row.get("expected_leaf_rules") or []
                    ],
                    "policy_reason": row.get("expected_policy_reason"),
                },
                "evidence_contract": {
                    "profile_ids": list(profile_ids) if mode != "root_policy" else [],
                    "citation_ids": list((row.get("source_basis") or {}).get("chunk_ids") or []) if mode != "root_policy" else [],
                    "validity_required": _validity_required(row),
                },
                "outcome_contract": {
                    "expected_outcome": row.get("expected_outcome"),
                    "source_verdict": row.get("expected_source_verdict"),
                },
            },
            "legal_review": {
                "reviewer": None,
                "review_ref": None,
                "decision": None,
                "notes": None,
            },
            "review_checklist": [
                "confirm route/mode without relying on current runtime output",
                "confirm action, vehicle and disposition for every occurrence",
                "confirm source citation and validity treatment",
                "fill reviewer, review_ref and decision before promotion",
            ],
        }
        # Answer modes must name a reviewed profile.  Do not create a fake
        # executable contract when the fixture asks an answer outside registry.
        if row.get("expected_outcome") in {"answer", "partial_clarify"} and not profile_ids:
            unresolved.append({
                "id": row["id"],
                "category": row.get("category"),
                "reason": "answer_or_partial_without_reviewed_profile",
                "candidate_source_basis": candidate["candidate_source_basis"],
                "proposed_mode": mode,
            })
        else:
            draft.append(candidate)
    return draft, unresolved


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, default=FIXTURE)
    parser.add_argument("--draft", type=Path, default=DRAFT)
    parser.add_argument("--unresolved", type=Path, default=UNRESOLVED)
    args = parser.parse_args(argv)
    draft, unresolved = build_rows(load_jsonl(args.fixture))
    write_jsonl(args.draft, draft)
    write_jsonl(args.unresolved, unresolved)
    print(json.dumps({
        "review_draft": len(draft), "unresolved": len(unresolved),
        "modes": Counter(item["proposed_contract"]["mode"] for item in draft),
    }, ensure_ascii=False, default=dict))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
