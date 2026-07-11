"""Fail-closed audit for RF15 grouped branch answers."""
from __future__ import annotations
from typing import Any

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
