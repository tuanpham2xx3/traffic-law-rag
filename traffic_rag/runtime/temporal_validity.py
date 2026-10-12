"""Source-relative temporal resolution over independently reviewed event ledgers.

This module validates bindings, not legal meaning. ``verified`` must be supplied
by an independent source review. ``coverage_complete`` means that the caller
audited the event chain for this exact provision and query date. Neither flag
can be inferred from an LLM response or document publication metadata.
Document-wide events must be expanded into explicit provision targets upstream.
"""
from __future__ import annotations

from datetime import date
import hashlib
import re


def _date(value: str) -> date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Dates must use YYYY-MM-DD")
    return date.fromisoformat(value)


def resolve_temporal_validity(
    provision_id: str, as_of: str, events: list[dict], corpus: dict[str, dict],
    *, coverage_complete: bool = False,
) -> dict:
    """Resolve exact-target evidence using inclusive start/exclusive end dates.

    Malformed query dates raise ValueError. Invalid ledger evidence returns an
    explained unknown; irrelevant sibling events do not govern this target.
    Conditional events are unknown until a separate verified-facts API exists.
    Inputs are never modified.
    """
    queried = _date(as_of)
    if not isinstance(provision_id, str) or not provision_id.strip():
        raise ValueError("A nonempty exact provision ID is required")
    result = {
        "provision_id": provision_id, "as_of": as_of, "status": "unknown",
        "source_relative_status": "unknown", "legal_current_assurance": False,
        "evidence_ids": [], "trace": [], "reasons": [],
        "replacement_provision_id": None,
    }
    reasons = result["reasons"]

    def fail(reason):
        if reason not in reasons:
            reasons.append(reason)

    if coverage_complete is not True:
        fail("incomplete_coverage")
    relevant = []
    seen = set()
    for event in events:
        if not isinstance(event, dict):
            fail("malformed_event")
            continue
        if event.get("target_provision_id") != provision_id:
            result["trace"].append({"event_id": event.get("id"), "decision": "different_target"})
            continue
        event_id = event.get("id")
        trace = {"event_id": event_id, "decision": "invalid", "reasons": []}
        result["trace"].append(trace)

        def invalid(reason):
            fail(reason)
            trace["reasons"].append(reason)

        if not isinstance(event_id, str) or not event_id.strip():
            invalid("invalid_event_id")
        elif event_id in seen:
            invalid("duplicate_event_id")
        else:
            seen.add(event_id)
        kind = event.get("kind")
        if not isinstance(kind, str) or kind not in {"start", "repeal", "replace", "amend"}:
            invalid("unknown_event_kind")
        if event.get("verified") is not True:
            invalid("unverified_event")
        try:
            effective = _date(event.get("effective_date"))
        except (ValueError, TypeError):
            effective = None
            invalid("invalid_event_date")
        if event.get("conditions"):
            invalid("conditional_event")
        if kind == "replace":
            successor = event.get("replacement_provision_id")
            if not isinstance(successor, str) or not successor.strip() or successor == provision_id:
                invalid("invalid_replacement_target")
        source_id = event.get("source_chunk_id")
        source = corpus.get(source_id) if isinstance(source_id, str) else None
        if not isinstance(source, dict):
            invalid("missing_source")
        else:
            body = source.get("text", source.get("body"))
            if not isinstance(body, str):
                invalid("missing_source_body")
            else:
                digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
                if event.get("source_sha256") != digest:
                    invalid("source_hash_mismatch")
                start, end = event.get("source_start"), event.get("source_end")
                if type(start) is not int or type(end) is not int or not (0 <= start < end <= len(body)):
                    invalid("invalid_source_offsets")
                elif not isinstance(event.get("source_quote"), str) or body[start:end] != event["source_quote"]:
                    invalid("source_quote_mismatch")
        if not trace["reasons"]:
            trace["decision"] = "future" if effective > queried else "effective"
            relevant.append((effective, event))
    starts = [(when, event) for when, event in relevant if event["kind"] == "start"]
    if not starts:
        fail("missing_start_event")
    elif len(starts) > 1:
        fail("conflicting_start_events")
    by_date = {}
    for effective, event in relevant:
        by_date.setdefault(effective, []).append(event)
    for same_day in by_date.values():
        if len(same_day) > 1:
            fail("conflicting_events")
    if starts:
        start_date = starts[0][0]
        if any(when < start_date for when, event in relevant if event["kind"] != "start"):
            fail("event_before_start")
        terminal_seen = False
        for when, event in sorted(relevant, key=lambda item: (item[0], item[1]["id"])):
            if terminal_seen:
                fail("event_after_terminal")
            if event["kind"] in {"repeal", "replace"}:
                terminal_seen = True
    if reasons:
        return result
    status = "not_yet_effective"
    for when, event in sorted(relevant, key=lambda item: (item[0], item[1]["id"])):
        if when > queried:
            break
        result["evidence_ids"].append(event["id"])
        status = {"start": "active", "amend": "amended", "repeal": "repealed", "replace": "superseded"}[event["kind"]]
        if event["kind"] == "replace":
            result["replacement_provision_id"] = event["replacement_provision_id"]
    if status == "not_yet_effective":
        result["evidence_ids"] = [starts[0][1]["id"]]
    result["status"] = result["source_relative_status"] = status
    return result
