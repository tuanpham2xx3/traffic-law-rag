import hashlib

from tools.eval.validate_current_law_event_graph import validate


def event(**changes):
    row = {
        "event_id": "e1", "kind": "start", "source_doc": "A", "target_doc": "A",
        "target_provision": "all", "effective_from": "2026-01-01", "source_url": "https://vanban.chinhphu.vn/a",
        "source_snapshot_sha256": hashlib.sha256(b"source").hexdigest(), "source_quote": "Văn bản có hiệu lực từ ngày 01/01/2026.",
        "source_page": 1, "review_status": "reviewed_source_relative", "coverage_cutoff": "2026-10-13",
        "coverage_complete": False,
    }
    row.update(changes)
    return row


def test_valid_source_bound_event_graph():
    result = validate({"schema": "current-law-event-graph-v1", "events": [event()], "gate": "G2_PARTIAL_EVENT_GRAPH", "current_law_certified": False})
    assert result["valid"] is True


def test_reviewed_event_requires_quote_and_page():
    result = validate({"events": [event(source_quote="short", source_page=0)], "gate": "G2_PARTIAL_EVENT_GRAPH", "current_law_certified": False})
    assert result["valid"] is False
    assert any("source_quote" in error for error in result["errors"])


def test_graph_cannot_certify_current_law_or_coverage():
    result = validate({"events": [event(coverage_complete=True)], "gate": "G2_PARTIAL_EVENT_GRAPH", "current_law_certified": True})
    assert result["valid"] is False
