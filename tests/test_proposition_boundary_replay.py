"""Boundary recovery is exact provenance repair, never semantic verification."""

import copy
import json

import pytest

from test_proposition_numeric_report import make_run
from tools.eval.proposition_boundary_replay import normalize_quote_boundaries, replay
from tools.eval.proposition_shadow import main
from traffic_rag.runtime.proposition_review import validate_partition, validate_review


BODY = "21 điểm"
SOURCES = [{"chunk_id": "c", "text": BODY}]


def payload(quote=BODY, cid="c"):
    return {"checks": [{"id": "p1", "status": "supported", "bindings": [
        {"chunk_id": cid, "source_quote": quote}], "reason": "fixture"}]}


@pytest.mark.parametrize("quote", ["21 điểm ", " 21 điểm", "\n\t21 điểm\r\n", "\u00a021 điểm\u00a0"])
def test_only_inexact_outer_whitespace_is_trimmed_and_raw_is_deep_copied(quote):
    raw = payload(quote)
    before = copy.deepcopy(raw)
    effective, changes = normalize_quote_boundaries(raw, ["c"], SOURCES)
    assert raw == before
    assert effective == payload()
    assert effective is not raw
    assert effective["checks"][0]["bindings"][0] is not raw["checks"][0]["bindings"][0]
    assert changes == [{"check_index": 0, "binding_index": 0, "chunk_id": "c",
                        "raw_quote": quote, "exact_effective_quote": BODY}]
    effective["checks"][0]["reason"] = "changed"
    assert raw == before


def test_exact_quote_preserves_original_boundary_representation_and_offsets():
    quote = " 21 điểm "
    sources = [{"chunk_id": "c", "text": "prefix" + quote + "suffix"}]
    raw = payload(quote)
    raw["checks"][0]["bindings"][0].update(start=6, end=15)
    effective, changes = normalize_quote_boundaries(raw, ["c"], sources)
    assert changes == []
    assert effective == raw
    assert effective["checks"][0]["bindings"][0]["source_quote"] == quote
    assert effective["checks"][0]["bindings"][0]["start"] == 6
    assert effective["checks"][0]["bindings"][0]["end"] == 15


@pytest.mark.parametrize("quote", ["21  điểm ", "21\nđiểm ", "21 điểm. ", "21 Điểm ", "22 điểm ", "điểm 21 "])
def test_internal_whitespace_punctuation_case_and_words_are_never_repaired(quote):
    raw = payload(quote)
    assert normalize_quote_boundaries(raw, ["c"], SOURCES) == (raw, [])


@pytest.mark.parametrize("quote", ["", " \n\t", None, 21, [], {}, "x" * 20003])
def test_empty_whitespace_only_wrong_type_and_overbudget_quotes_are_unchanged(quote):
    raw = payload(quote)
    before = copy.deepcopy(raw)
    assert normalize_quote_boundaries(raw, ["c"], SOURCES) == (before, [])
    assert raw == before


def test_overbudget_quote_is_not_trimmed_even_when_trimmed_body_would_match():
    raw = payload(" " * 20003 + BODY)
    assert normalize_quote_boundaries(raw, ["c"], SOURCES) == (raw, [])


def test_quote_budget_accepts_exact_maximum():
    body = "x" * 20000
    raw = payload(" " + body + " ")
    effective, changes = normalize_quote_boundaries(raw, ["c"], [{"chunk_id": "c", "text": body}])
    assert effective["checks"][0]["bindings"][0]["source_quote"] == body
    assert len(changes) == 1


@pytest.mark.parametrize("cid,citations", [("unknown", ["unknown"]), ("c", []), (None, ["c"]), (5, ["c"])])
def test_unknown_uncited_and_wrong_type_chunk_ids_are_unchanged(cid, citations):
    raw = payload("21 điểm ", cid)
    assert normalize_quote_boundaries(raw, citations, SOURCES) == (raw, [])


def test_quote_must_match_its_actually_cited_body_not_another_source():
    raw = payload("21 điểm ")
    chunks = [{"chunk_id": "c", "text": "22 điểm"}, {"chunk_id": "other", "text": BODY}]
    assert normalize_quote_boundaries(raw, ["c", "other"], chunks) == (raw, [])


@pytest.mark.parametrize("raw", [None, [], "payload", {}, {"checks": None}, {"checks": {}},
                                     {"checks": [None, {}, {"bindings": None}, {"bindings": [None, []]}]}])
def test_malformed_payload_shapes_remain_unchanged(raw):
    original = copy.deepcopy(raw)
    assert normalize_quote_boundaries(raw, ["c"], SOURCES) == (original, [])
    assert raw == original


def test_effective_payload_is_idempotent():
    effective, changes = normalize_quote_boundaries(payload("21 điểm "), ["c"], SOURCES)
    assert changes
    assert normalize_quote_boundaries(effective, ["c"], SOURCES) == (effective, [])


def test_semantically_wrong_supported_vote_stays_advisory_after_boundary_repair():
    draft = "Drivers may ignore all rules."
    partition = validate_partition({"segments": [{"quote": draft, "kind": "factual",
        "subject": "Drivers", "action": "ignore rules", "conditions": "", "quantities": []}]}, draft)
    effective, changes = normalize_quote_boundaries(payload("21 điểm "), ["c"], SOURCES)
    checked = validate_review(effective, draft, ["c"], SOURCES, partition)
    assert changes
    assert checked["shadow_only"] is True
    assert checked["semantic_votes_advisory"] is True
    # Exact source spans do not adjudicate the deliberately unrelated draft.
    assert checked["supported_advisory"] is True


def failed_run(tmp_path, results_mutation=None):
    parent = make_run(tmp_path)
    path = parent / "review-results.json"
    results = json.loads(path.read_text(encoding="utf-8"))
    results["results"][0]["response"]["checks"][0]["bindings"][0]["source_quote"] += " "
    if results_mutation:
        results_mutation(results)
    path.write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
    main("report", parent, tmp_path / "fixture.json")
    return parent


def test_replay_recovers_exact_boundary_failure_without_mutating_parent(tmp_path):
    parent = failed_run(tmp_path)
    raw_files = {p.name: p.read_bytes() for p in parent.iterdir() if p.is_file()}
    parent_report = json.loads(raw_files["report.json"])
    assert parent_report["evaluated"] == 0
    assert parent_report["rows"][0]["error"] == "extraction_or_review_failure"
    output = tmp_path / "boundary-replay"
    assert replay(parent, output) == {"boundary_recovered": 1, "remaining_errors": 0, "new_model_calls": 0}
    assert {p.name: p.read_bytes() for p in parent.iterdir() if p.is_file()} == raw_files
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    assert report["shadow_only"] is True
    assert report["promoted"] is False
    assert report["parent_raw_report_unchanged"] is True
    recovered = report["recovered"][0]
    assert recovered["raw_initial_failure"] is True
    assert recovered["review"]["semantic_votes_advisory"] is True
    assert recovered["normalization"][0]["raw_quote"] == "21 điểm "
    assert recovered["normalization"][0]["exact_effective_quote"] == BODY


@pytest.mark.parametrize("name,error", [("contracts.json", "parent_input_drift"),
                                        ("partitions.json", "parent_review_drift"),
                                        ("review-jobs.json", "parent_review_drift")])
def test_replay_rejects_pinned_hash_drift_before_creating_output(tmp_path, name, error):
    parent = failed_run(tmp_path)
    path = parent / name
    path.write_bytes(path.read_bytes() + b" ")
    output = tmp_path / "replay"
    with pytest.raises(ValueError, match=error):
        replay(parent, output)
    assert not output.exists()


def test_replay_never_overwrites_existing_output(tmp_path):
    parent = failed_run(tmp_path)
    output = tmp_path / "replay"
    output.mkdir()
    marker = output / "report.json"
    marker.write_bytes(b"preserve this")
    with pytest.raises(ValueError, match="replay_exists"):
        replay(parent, output)
    assert marker.read_bytes() == b"preserve this"


@pytest.mark.parametrize("mutation", [
    lambda results: results.update(results=[]),
    lambda results: results["results"][0].update(ok=False),
    lambda results: results["results"][0].update(prompt_sha256="wrong"),
])
def test_missing_or_failed_provider_and_prompt_failure_cannot_be_recovered(tmp_path, mutation):
    parent = failed_run(tmp_path, mutation)
    output = tmp_path / "replay"
    assert replay(parent, output) == {"boundary_recovered": 0, "remaining_errors": 1, "new_model_calls": 0}
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    assert report["recovered"] == []
    assert report["remaining_errors"] == [{"id": "a", "error_class": "ValueError"}]
