import hashlib
import json

from tools.data.question_pool_historical_negative_deficit_v2 import (
    MODEL,
    adjudicate_with_provenance,
    guarded_batch_results,
    guarded_sender,
    assert_live_budget_snapshot,
    verify_raw_file_unchanged,
    verify_candidate_source_quote,
    _implementation_hashes,
)
from tools.data.question_pool_proposition_pilot_v2 import safe_sender
from tools.data.question_pool_campaign import digest
from tools.data.verify_reranker_negatives import PROMPT


def _packet():
    packet = {
        "id": "q::candidate-1",
        "query": "Q?",
        "required_facts": ["Fact"],
        "candidate_doc_id": "LAW-X",
        "candidate_passage_visible": "unrelated source passage",
        "fact_revision_sha256": "fact-hash",
        "parent_positive_packet_sha256": "positive-hash",
        "candidate_source_sha256": "source-hash",
    }
    packet["packet_sha256"] = digest(packet)
    return packet


def _request(packet, model=MODEL):
    batch = [packet]
    prompt = PROMPT + json.dumps(batch, ensure_ascii=False)
    return {
        "model": model,
        "prompt": prompt,
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
    }, batch


def _verdict(packet):
    return {
        "id": packet["id"],
        "support": "none",
        "supported_fact_indices": [],
        "uncertain": False,
        "needs_external_context": False,
        "reason": "The passage does not address the requested fact.",
    }


def test_approved_response_alias_can_receive_negative_label():
    packet = _packet()
    request, batch = _request(packet)
    raw = {"ok": True, "model": MODEL, "response": {"verdicts": [_verdict(packet)]}}
    wire = {"model": "gemini-3.8-flash-n"}

    result = adjudicate_with_provenance(packet, raw, request, wire, batch)

    assert result["decision"]["verified_negative"] is True
    assert result["reviewer"] == "9router/" + MODEL
    assert result["provider_provenance"]["actual_response_model"] == "gemini-3.8-flash-n"


def test_wrong_response_alias_stays_unlabeled_without_reviewer():
    packet = _packet()
    request, batch = _request(packet)
    raw = {"ok": True, "model": MODEL, "response": {"verdicts": [_verdict(packet)]}}
    wire = {"model": "gemini-3-flash"}

    result = adjudicate_with_provenance(packet, raw, request, wire, batch)

    assert result["decision"]["label"] == "unlabeled"
    assert result["decision"]["verified_negative"] is False
    assert result["reviewer"] is None
    assert result["provider_provenance"]["actual_response_model"] == "gemini-3-flash"


def test_timeout_or_missing_wire_never_receives_a_label():
    packet = _packet()
    request, batch = _request(packet)
    timed_out = {"ok": False, "model": MODEL, "error": "TimeoutError"}

    for raw, wire in ((timed_out, None), ({"ok": True, "model": MODEL, "response": {"verdicts": [_verdict(packet)]}}, None)):
        result = adjudicate_with_provenance(packet, raw, request, wire, batch)
        assert result["decision"]["label"] == "unlabeled"
        assert result["reviewer"] is None


def test_missing_response_verdict_never_receives_a_label_even_with_approved_alias():
    packet = _packet()
    request, batch = _request(packet)
    raw = {"ok": True, "model": MODEL, "response": {"verdicts": []}}
    wire = {"model": "gemini-3.8-flash-n"}

    result = adjudicate_with_provenance(packet, raw, request, wire, batch)

    assert result["decision"]["label"] == "unlabeled"
    assert result["decision"]["verified_negative"] is False


def test_request_model_mismatch_is_blocked_before_sender(tmp_path):
    name = "api-test"
    (tmp_path / (name + ".request.json")).write_text(
        json.dumps({"model": "ag/gemini-3-flash"}), encoding="utf-8"
    )
    calls = []

    send = guarded_sender(tmp_path, MODEL, sender=lambda prompt, request_name: calls.append(request_name))
    result = send("prompt", name)

    assert calls == []
    assert result["ok"] is False
    assert result["error"] == "request_model_mismatch"
    assert result["request_model"] == "ag/gemini-3-flash"


def test_explicit_high_route_is_the_model_in_the_outbound_request(tmp_path, monkeypatch):
    import os
    import sqlite3
    import urllib.request

    class FakeDb:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, _query):
            return self

        def fetchone(self):
            return ("test-key",)

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps({
                "model": "gemini-3.8-flash-n",
                "choices": [{
                    "message": {"content": json.dumps({"verdicts": []})},
                    "finish_reason": "stop",
                }],
                "usage": {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3},
            }).encode()

    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(sqlite3, "connect", lambda *_args, **_kwargs: FakeDb())
    captured = {}

    def fake_urlopen(request, timeout):
        captured["body"] = json.loads(request.data)
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    name = "api-test"
    (tmp_path / (name + ".request.json")).write_text(
        json.dumps({"model": MODEL}), encoding="utf-8"
    )
    sender = guarded_sender(tmp_path, MODEL, sender=safe_sender(tmp_path, model=MODEL))

    result = sender("prompt", name)

    assert captured["body"]["model"] == MODEL
    assert captured["body"]["model"] != "ag/gemini-3-flash"
    assert result["ok"] is True
    assert result["model"] == MODEL
    assert json.loads((tmp_path / (name + ".wire.json")).read_text(encoding="utf-8"))["model"] == "gemini-3.8-flash-n"


def test_wrong_or_missing_wire_identity_stops_before_the_next_batch():
    first_request, _ = _request(_packet())
    bad_raw = {"ok": True, "model": MODEL, "response": {"verdicts": []}}
    submitted = []

    def submit(batch):
        submitted.append(batch)
        return {
            "request": first_request,
            "raw": bad_raw,
            "wire": {"model": "gemini-3-flash"},
        }

    batches = [["batch-1"], ["batch-2"]]
    outcomes = list(guarded_batch_results(batches, submit))

    assert submitted == [["batch-1"]]
    assert len(outcomes) == 1


def test_missing_wire_identity_stops_before_the_next_batch():
    first_request, _ = _request(_packet())
    failed_raw = {"ok": False, "model": MODEL, "error": "TimeoutError"}
    submitted = []

    def submit(batch):
        submitted.append(batch)
        return {"request": first_request, "raw": failed_raw, "wire": None}

    outcomes = list(guarded_batch_results([["batch-1"], ["batch-2"]], submit))

    assert submitted == [["batch-1"]]
    assert len(outcomes) == 1


def test_request_route_mismatch_stops_before_the_next_batch():
    wrong_request, _ = _request(_packet(), model="ag/gemini-3-flash")
    raw = {"ok": True, "model": MODEL, "response": {"verdicts": []}}
    submitted = []

    def submit(batch):
        submitted.append(batch)
        return {
            "request": wrong_request,
            "raw": raw,
            "wire": {"model": "gemini-3.8-flash-n"},
        }

    outcomes = list(guarded_batch_results([["batch-1"], ["batch-2"]], submit))

    assert submitted == [["batch-1"]]
    assert len(outcomes) == 1


def test_raw_request_model_disagreement_is_unlabeled():
    packet = _packet()
    request, batch = _request(packet)
    raw = {"ok": True, "model": "ag/gemini-3-flash", "response": {"verdicts": [_verdict(packet)]}}
    result = adjudicate_with_provenance(packet, raw, request, {"model": "gemini-3.8-flash-n"}, batch)

    assert result["decision"]["label"] == "unlabeled"
    assert result["reviewer"] is None
    assert result["provider_provenance"]["valid"] is False


def test_live_budget_must_match_preflight_plus_our_completed_reservations():
    preflight = {"prior_requests": 290, "prior_reservation": 6_340_082}

    assert assert_live_budget_snapshot(preflight, 290, 6_340_082, 0, 0)["matched"] is True
    assert assert_live_budget_snapshot(preflight, 291, 6_354_373, 1, 14_291)["matched"] is True
    try:
        assert_live_budget_snapshot(preflight, 292, 6_354_373, 1, 14_291)
    except RuntimeError as error:
        assert "shared_budget_changed" in str(error)
    else:
        raise AssertionError("unexpected concurrent request must invalidate preflight")


def test_raw_receipt_bytes_are_not_rewritten_after_review(tmp_path):
    path = tmp_path / "api.json"
    original = b'{"model":"ag/gemini-3.8-flash-high","ok":true}\n'
    path.write_bytes(original)

    actual_sha = verify_raw_file_unchanged(path, original)

    assert actual_sha == hashlib.sha256(original).hexdigest()
    assert path.read_bytes() == original
    path.write_bytes(original + b" ")
    try:
        verify_raw_file_unchanged(path, original)
    except RuntimeError as error:
        assert "raw_trace_changed" in str(error)
    else:
        raise AssertionError("changed raw bytes must be detected")


def test_historical_packet_schema_binds_excerpt_and_full_chunk_separately():
    quote = "c) Exact source clause with legal meaning."
    passage = "1. Parent context.\n\n" + quote + " Additional visible sentence."
    quote_sha = hashlib.sha256(quote.encode()).hexdigest()
    passage_sha = hashlib.sha256(passage.encode()).hexdigest()
    candidate = {
        "source_quote": quote,
        "source_quote_sha256": quote_sha,
        "candidate_passage_visible": passage,
        "candidate_source_sha256": passage_sha,
        "source": {"chunk_text_sha256": passage_sha},
    }

    result = verify_candidate_source_quote(candidate, "Source begins.\n" + passage + "\nSource ends.")

    assert result == {"source_quote_sha256": quote_sha, "chunk_text_sha256": passage_sha}
    assert quote_sha != passage_sha


def test_preflight_pins_code_paths_that_control_requests_and_labels():
    from pathlib import Path

    hashes = _implementation_hashes(Path.cwd())
    assert any(path.endswith("question_pool_historical_negative_deficit_v2.py") for path in hashes)
    assert any(path.endswith("question_pool_proposition_pilot_v2.py") for path in hashes)
    assert any(path.endswith("question_pool_negative_review.py") for path in hashes)
