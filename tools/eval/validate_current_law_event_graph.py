"""Validate source-bound current-law event graph artifacts without certifying coverage."""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

from tools.eval.current_law_coverage import validate_url


REQUIRED = {
    "event_id", "kind", "source_doc", "target_doc", "target_provision",
    "effective_from", "source_url", "source_snapshot_sha256",
    "source_quote", "source_page", "review_status", "coverage_cutoff",
}
ALLOWED_REVIEW = {"reviewed_source_relative", "pending_independent_review"}


def validate(graph: dict) -> dict:
    errors: list[str] = []
    events = graph.get("events")
    if not isinstance(events, list):
        errors.append("events must be a list")
        events = []
    seen: set[str] = set()
    for index, event in enumerate(events):
        prefix = f"events[{index}]"
        if not isinstance(event, dict):
            errors.append(f"{prefix} must be an object")
            continue
        missing = sorted(REQUIRED - set(event))
        errors.extend(f"{prefix} missing {key}" for key in missing)
        event_id = event.get("event_id")
        if not isinstance(event_id, str) or not event_id.strip():
            errors.append(f"{prefix} invalid event_id")
        elif event_id in seen:
            errors.append(f"{prefix} duplicate event_id")
        else:
            seen.add(event_id)
        if event.get("review_status") not in ALLOWED_REVIEW:
            errors.append(f"{prefix} invalid review_status")
        if event.get("review_status") == "reviewed_source_relative":
            if not isinstance(event.get("source_quote"), str) or len(event["source_quote"].strip()) < 20:
                errors.append(f"{prefix} reviewed event needs source_quote")
            if not isinstance(event.get("source_page"), int) or event["source_page"] < 1:
                errors.append(f"{prefix} reviewed event needs positive source_page")
        digest = event.get("source_snapshot_sha256")
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest.lower()):
            errors.append(f"{prefix} invalid source_snapshot_sha256")
        if event.get("coverage_complete") is True:
            errors.append(f"{prefix} event cannot assert coverage_complete")
        if 'CÔNG BÁO/' in event.get('source_quote', ''):
            errors.append(f"{prefix} source_quote contains page furniture")
        for field in ("source_quote", "source_doc", "target_doc", "target_provision", "conditions"):
            value = event.get(field, "")
            if isinstance(value, str) and ("\ufffd" in value or re.search(r"\w\?\w|\?\?", value) or "Ã" in value or "Â" in value):
                errors.append(f"{prefix} corrupt encoding in {field}")
        for field in ("effective_from", "coverage_cutoff"):
            try:
                date.fromisoformat(event[field])
            except (KeyError, TypeError, ValueError):
                errors.append(f"{prefix} invalid {field}")
        try:
            validate_url(event.get("source_url", ""))
        except (ValueError, TypeError):
            errors.append(f"{prefix} invalid official source_url")
    if graph.get("current_law_certified") is True:
        errors.append("graph cannot certify current law at G2")
    if graph.get("gate") not in {"G2_PARTIAL_EVENT_GRAPH", "STOP_NOT_MET_SOURCE_COVERAGE"}:
        errors.append("invalid graph gate")
    return {"valid": not errors, "event_count": len(events), "errors": errors,
            "admitted_event_count": 0,
            "gate": "STOP_NOT_MET_SOURCE_COVERAGE",
            "admission_note": "Schema validation never admits events; independent source review and G3 closure are required."}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("graph", type=Path)
    args = parser.parse_args()
    result = validate(json.loads(args.graph.read_text(encoding="utf-8")))
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
