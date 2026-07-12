"""Fail-closed audit for RF15 grouped branch answers."""
from __future__ import annotations
from typing import Any

from .rf15_schema import LeafProvenance
from .legal_evidence_profiles import profile_citation_issue


def vehicle_family_evidence_issue(*, profile_id: str | None, citations: list[str]) -> str | None:
    """Validate a branch only when it has an approved evidence profile."""
    return profile_citation_issue(profile_id, citations)

def audit_branch_result(result: dict[str, Any]) -> dict[str, Any]:
    rf15 = dict((result.get("meta") or {}).get("rf15") or {})
    branches = list(rf15.get("branches") or [])
    issues: list[str] = []
    partial = bool(rf15.get("partial"))
    verified_count = 0
    if rf15.get("plan_decision") == "branch_scenarios":
        if int(rf15.get("branch_count") or 0) != len(branches) or not branches:
            issues.append("branch_count_mismatch")
        for branch in branches:
            verified = branch.get("verifier_pass") is True
            if not verified and partial:
                # A rejected branch is permitted only when it contributes no
                # legal answer or citations to the grouped result.
                if branch.get("citations"):
                    issues.append("partial_branch_retained_citations")
                if branch.get("included_in_answer") is True:
                    issues.append("partial_branch_included_in_answer")
                continue
            if verified:
                verified_count += 1
            if not branch.get("citations"):
                issues.append("branch_missing_citations")
            if branch.get("source_verdict") in {None, "", "not_required"}:
                issues.append("branch_invalid_source_verdict")
            if not verified:
                issues.append("branch_verifier_failed")
            family_issue = vehicle_family_evidence_issue(
                profile_id=str(branch.get("evidence_profile_id") or "") or None,
                citations=[str(value) for value in branch.get("citations") or []],
            )
            if family_issue:
                issues.append(family_issue)
        if partial and verified_count == 0:
            issues.append("partial_response_without_verified_branch")
    return {"passed": not issues, "issue_count": len(issues), "issues": sorted(set(issues)), "branch_count": len(branches), "verified_branch_count": verified_count, "partial": partial}

def audit_leaf_provenance(leaves: tuple[LeafProvenance, ...], *, allow_partial: bool = False) -> dict[str, Any]:
    issues: list[str] = []
    seen: set[tuple[str, str]] = set()
    verified_leaf_count = 0
    for leaf in leaves:
        key = (leaf.case_id, leaf.issue_id)
        if key in seen: issues.append("duplicate_case_issue_leaf")
        seen.add(key)
        # Policy-only leaves intentionally never reach retrieval/provider.
        # They remain in provenance for glass-box audit but are not evidence
        # failures and cannot affect citation isolation.
        if leaf.disposition != "answer":
            if leaf.citation_ids:
                issues.append("non_answer_leaf_retained_citations")
            continue
        if not leaf.query_sha256 or not leaf.retrieval_trace_id:
            issues.append("leaf_missing_retrieval_provenance")
        if allow_partial and not leaf.verifier_pass:
            continue
        if not leaf.citation_ids:
            issues.append("leaf_missing_citations")
        if leaf.source_verdict in {"", "not_required"} or not leaf.verifier_pass:
            issues.append("leaf_unverified")
        else:
            verified_leaf_count += 1
        if leaf.required_action and leaf.action_evidence_verdict not in {"passed", "not_required"}:
            issues.append("leaf_action_evidence_unverified")
        profile_issue = vehicle_family_evidence_issue(
            profile_id=leaf.evidence_profile_id,
            citations=list(leaf.citation_ids),
        )
        if profile_issue:
            issues.append(profile_issue)
    if allow_partial and verified_leaf_count == 0:
        issues.append("partial_response_without_verified_leaf")
    return {"passed": not issues, "leaf_count": len(leaves), "verified_leaf_count": verified_leaf_count, "issues": sorted(set(issues)), "partial": allow_partial}
