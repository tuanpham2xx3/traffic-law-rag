"""Temporal decisions use reviewed evidence; fixtures are synthetic, not legal oracles."""
import copy
import hashlib

import pytest


BODY = "Article 3 starts on 2025-01-01. Article 3 is repealed on 2026-01-01."
CORPUS = {"witness": {"text": BODY}}
TARGET = "DOC::dieu_3::khoan_1"


def event(kind="start", when="2025-01-01", **changes):
    row = {
        "id": kind, "target_provision_id": TARGET, "kind": kind,
        "effective_date": when, "source_chunk_id": "witness",
        "source_quote": BODY, "source_start": 0, "source_end": len(BODY),
        "source_sha256": hashlib.sha256(BODY.encode()).hexdigest(), "verified": True,
    }
    row.update(changes)
    return row


def resolve(rows, when="2025-01-01", **kwargs):
    from traffic_rag.runtime.temporal_validity import resolve_temporal_validity
    return resolve_temporal_validity(TARGET, when, rows, CORPUS, **kwargs)


@pytest.mark.parametrize("when,status", [
    ("2024-12-31", "not_yet_effective"), ("2025-01-01", "active"),
    ("2025-01-02", "active"),
])
def test_start_inclusive_boundary(when, status):
    assert resolve([event()], when, coverage_complete=True)["status"] == status


@pytest.mark.parametrize("when,status", [
    ("2025-12-31", "active"), ("2026-01-01", "repealed"),
])
def test_repeal_end_exclusive_boundary(when, status):
    assert resolve([event(), event("repeal", "2026-01-01")], when,
                   coverage_complete=True)["status"] == status


def test_future_amendment_does_not_change_current_version():
    assert resolve([event(), event("amend", "2026-01-01")],
                   coverage_complete=True)["status"] == "active"


def test_effective_amendment_is_not_original_active():
    result = resolve([event(), event("amend", "2025-02-01")], "2025-02-01",
                     coverage_complete=True)
    assert result["status"] == "amended"
    assert result["evidence_ids"] == ["start", "amend"]


def test_replacement_reports_successor():
    result = resolve([event(), event("replace", "2025-02-01",
                     replacement_provision_id="NEW::dieu_5")], "2025-02-01",
                     coverage_complete=True)
    assert result["status"] == "superseded"
    assert result["replacement_provision_id"] == "NEW::dieu_5"


def test_sibling_repeal_does_not_affect_target():
    assert resolve([event(), event("repeal", "2025-01-01",
                   target_provision_id="DOC::dieu_3::khoan_2")],
                   coverage_complete=True)["status"] == "active"


@pytest.mark.parametrize("changes,reason", [
    ({"source_chunk_id": "missing"}, "missing_source"),
    ({"source_sha256": "0" * 64}, "source_hash_mismatch"),
    ({"source_quote": "invented"}, "source_quote_mismatch"),
    ({"source_start": True}, "invalid_source_offsets"),
    ({"verified": "true"}, "unverified_event"),
    ({"effective_date": "2025-02-30"}, "invalid_event_date"),
])
def test_forged_or_malformed_evidence_is_unknown(changes, reason):
    result = resolve([event(**changes)], coverage_complete=True)
    assert result["status"] == "unknown"
    assert reason in result["reasons"]


def test_simultaneous_incompatible_events_fail_closed():
    result = resolve([event(), event("repeal", "2025-01-01")], coverage_complete=True)
    assert result["status"] == "unknown"
    assert "conflicting_events" in result["reasons"]


def test_duplicate_ids_fail_closed():
    result = resolve([event(), event()], coverage_complete=True)
    assert result["status"] == "unknown"
    assert "duplicate_event_id" in result["reasons"]


def test_partial_coverage_cannot_certify_active():
    result = resolve([event()])
    assert result["status"] == "unknown"
    assert "incomplete_coverage" in result["reasons"]


def test_conditions_need_independently_verified_facts():
    result = resolve([event(conditions={"registered_before": "2020-01-01"})],
                     coverage_complete=True)
    assert result["status"] == "unknown"
    assert "conditional_event" in result["reasons"]


def test_consolidated_document_without_start_is_unknown():
    result = resolve([], coverage_complete=True)
    assert result["status"] == "unknown"
    assert "missing_start_event" in result["reasons"]


@pytest.mark.parametrize("when", ["2025-02-30", "20250101", "2025-1-1"])
def test_invalid_query_dates_raise(when):
    with pytest.raises(ValueError):
        resolve([event()], when, coverage_complete=True)


def test_inputs_are_unchanged_and_trace_explains_source_relative_decision():
    rows = [event()]
    original = copy.deepcopy(rows)
    corpus_before = copy.deepcopy(CORPUS)
    result = resolve(rows, coverage_complete=True)
    assert rows == original and CORPUS == corpus_before
    assert result["source_relative_status"] == "active"
    assert result["trace"][0]["event_id"] == "start"
    assert result["legal_current_assurance"] is False


@pytest.mark.parametrize("row,reason", [
    (event(kind=["start"]), "unknown_event_kind"),
    (event(id=""), "invalid_event_id"),
    (event("replace", replacement_provision_id=TARGET), "invalid_replacement_target"),
    (event("replace"), "invalid_replacement_target"),
    (event(source_end=99999), "invalid_source_offsets"),
])
def test_malformed_ledger_fields_fail_closed(row, reason):
    result = resolve([row], coverage_complete=True)
    assert result["status"] == "unknown"
    assert reason in result["reasons"]


def test_document_target_is_not_implicitly_applied_to_provision():
    result = resolve([event(target_provision_id="DOC")], coverage_complete=True)
    assert result["status"] == "unknown"
    assert "missing_start_event" in result["reasons"]


def test_repeated_start_dates_do_not_reactivate_repealed_provision():
    result = resolve([event(), event("repeal", "2025-02-01"),
                      event(when="2025-03-01", id="new-start")],
                     "2025-03-01", coverage_complete=True)
    assert result["status"] == "unknown"
    assert "conflicting_start_events" in result["reasons"]


def test_amendment_after_repeal_has_no_valid_chain():
    result = resolve([event(), event("repeal", "2025-02-01"),
                      event("amend", "2025-03-01")], "2025-03-01", coverage_complete=True)
    assert result["status"] == "unknown"
    assert "event_after_terminal" in result["reasons"]


def test_pre_start_amendment_is_not_valid():
    result = resolve([event(), event("amend", "2024-12-31")], coverage_complete=True)
    assert result["status"] == "unknown"
    assert "event_before_start" in result["reasons"]


def test_invalid_future_repeal_prevents_claiming_chain_coverage():
    result = resolve([event(), event("repeal", "2026-01-01", verified=False)],
                     coverage_complete=True)
    assert result["status"] == "unknown"
    assert "unverified_event" in result["reasons"]
