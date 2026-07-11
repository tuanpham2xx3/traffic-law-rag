"""RF15 response metadata redaction/observability contract."""
from __future__ import annotations
from typing import Any

FORBIDDEN = ("query", "raw_span", "slot_value", "prompt", "payload", "secret")

def audit_metadata(result: dict[str, Any]) -> dict[str, Any]:
    rf15 = dict((result.get("meta") or {}).get("rf15") or {})
    keys = {str(key).casefold() for key in rf15}
    violations = [name for name in FORBIDDEN if name in keys]
    required = {"plan_decision", "branch_count", "vague_query_blocked"}
    missing = sorted(required - set(rf15))
    return {"passed": not violations and not missing, "violations": violations, "missing": missing}
