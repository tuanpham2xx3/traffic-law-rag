"""Fail-closed audit for RF15 grouped branch answers."""
from __future__ import annotations
from typing import Any

from .rf15_schema import LeafProvenance

def audit_branch_result(result: dict[str, Any]) -> dict[str, Any]:
    rf15 = dict((result.get("meta") or {}).get("rf15") or {})
    branches = list(rf15.get("branches") or [])
    issues: list[str] = []
    if rf15.get("plan_decision") == "branch_scenarios":
        if int(rf15.get("branch_count") or 0) != len(branches) or not branches:
            issues.append("branch_count_mismatch")
        for branch in branches:
            if not branch.get("citations"):
                issues.append("branch_missing_citations")
            if branch.get("source_verdict") in {None, "", "not_required"}:
                issues.append("branch_invalid_source_verdict")
            if branch.get("verifier_pass") is not True:
                issues.append("branch_verifier_failed")
    return {"passed": not issues, "issue_count": len(issues), "issues": sorted(set(issues)), "branch_count": len(branches)}

def audit_leaf_provenance(leaves: tuple[LeafProvenance, ...]) -> dict[str, Any]:
    issues: list[str] = []
    seen: set[tuple[str, str]] = set()
    for leaf in leaves:
        key = (leaf.case_id, leaf.issue_id)
        if key in seen: issues.append("duplicate_case_issue_leaf")
        seen.add(key)
        if not leaf.query_sha256 or not leaf.retrieval_trace_id: issues.append("leaf_missing_retrieval_provenance")
        if not leaf.citation_ids: issues.append("leaf_missing_citations")
        if leaf.source_verdict in {"", "not_required"} or not leaf.verifier_pass: issues.append("leaf_unverified")
    return {"passed": not issues, "leaf_count": len(leaves), "issues": sorted(set(issues))}
