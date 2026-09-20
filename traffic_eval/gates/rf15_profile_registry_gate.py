"""Validate RF15 reviewed profile and applicability registry invariants."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from traffic_eval.rf15_coverage.manifest import DEFAULT_MANIFEST, load_cases
from traffic_rag.query_understanding.legal_evidence_profiles import (
    APPLICABILITY_RULES,
    PROFILES,
    applicability_for,
    profile_by_id,
)


def build_report(manifest: Path = DEFAULT_MANIFEST) -> dict[str, Any]:
    issues: list[str] = []
    profile_ids = {profile.profile_id for profile in PROFILES}
    target_owners: dict[str, set[tuple[str, str | None]]] = {}
    for profile in PROFILES:
        for target in profile.target_chunk_ids:
            target_owners.setdefault(target, set()).add((profile.intent, profile.vehicle_type))
    if len(profile_ids) != len(PROFILES):
        issues.append("duplicate_profile_id")
    # Alternative phrase/band profiles may legitimately resolve to the same
    # legal provision. A duplicate is unsafe only when the same chunk is used
    # across different legal intents or vehicle scopes.
    if any(len(owners) > 1 for owners in target_owners.values()):
        issues.append("duplicate_profile_target")
    for profile in PROFILES:
        if not profile.target_chunk_ids:
            issues.append(f"missing_target:{profile.profile_id}")
        if applicability_for(intent=profile.intent, vehicle_type=profile.vehicle_type) != "applicable":
            issues.append(f"profile_without_applicability:{profile.profile_id}")
    for rule in APPLICABILITY_RULES:
        if rule.disposition == "not_applicable" and any(
            profile.intent == rule.intent and profile.vehicle_type == rule.vehicle_type for profile in PROFILES
        ):
            issues.append(f"not_applicable_has_profile:{rule.intent}:{rule.vehicle_type}")
    for fixture in load_cases(manifest):
        for assertion in dict(fixture.get("leaves") or {}).values():
            profile_id = assertion.get("profile")
            if profile_id and profile_by_id(str(profile_id)) is None:
                issues.append(f"fixture_unknown_profile:{fixture['id']}:{profile_id}")
    return {
        "campaign": "RF15-profile-registry",
        "profile_count": len(PROFILES),
        "applicability_rule_count": len(APPLICABILITY_RULES),
        "issue_count": len(set(issues)),
        "issues": sorted(set(issues)),
        "decision": "rf15_profile_registry_pass" if not issues else "rf15_profile_registry_blocked",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    report = build_report()
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if report["decision"] == "rf15_profile_registry_pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
