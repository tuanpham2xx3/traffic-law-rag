import hashlib
import json

import pytest

from tools.data.question_pool_coverage_execution_v2 import project_prompt, projection
from tools.data.question_pool_coverage_execution_v3 import (
    MODEL,
    APPROVED_RESPONSE_MODELS,
    authorize_execution,
    assert_live_budget,
    control_is_reusable,
    verify_attempt,
    run_control_sequence,
)


def _packet():
    packet = {
        "id": "LAW-X::dieu_1::coverage_batch_1",
        "canonical_family": "LAW-X::dieu_1",
        "bodies": [{"unit_id": "sourcebody:abc123", "text": "1. Chủ thể thực hiện đúng nghĩa vụ."}],
        "parent_locators": [],
        "dependency_context": [],
        "dependency_context_complete": True,
        "instrument_scope": None,
        "source_relative": True,
        "train_admitted": False,
        "source_hash": "source-hash",
    }
    return packet


def _response(packet):
    p = projection(packet)
    return {
        "id": p["id"],
        "source_hash": p["source_hash"],
        "units": [
            {
                "id": "p1",
                "fact": "Chủ thể thực hiện đúng nghĩa vụ.",
                "source_unit_id": "b1",
                "road_domain": True,
                "classification": "normative",
                "conditions": [],
                "thresholds": [],
                "exceptions": [],
            }
        ],
        "body_dispositions": [
            {"source_unit_id": "b1", "status": "extracted", "reason": "Substantive rule."}
        ],
    }


def _receipts(tmp_path, packet, wire_model="gemini-3.8-flash-n"):
    prompt = project_prompt(packet)
    request = {
        "model": MODEL,
        "prompt": prompt,
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
    }
    raw = {"ok": True, "model": MODEL, "response": _response(packet)}
    wire = {"model": wire_model, "choices": [{"message": {"content": "{}"}}]}
    # Match BoundedClient / safe_sender sibling naming: <stem>.json,
    # <stem>.request.json and <stem>.wire.json.
    paths = {
        "request": tmp_path / "attempt.request.json",
        "raw": tmp_path / "attempt.json",
        "wire": tmp_path / "attempt.wire.json",
    }
    for name, value in (("request", request), ("raw", raw), ("wire", wire)):
        paths[name].write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    attempt = {
        "request": str(paths["request"]),
        "request_sha256": hashlib.sha256(paths["request"].read_bytes()).hexdigest(),
        "raw": str(paths["raw"]),
        "raw_sha256": hashlib.sha256(paths["raw"].read_bytes()).hexdigest(),
        "wire": str(paths["wire"]),
        "wire_sha256": hashlib.sha256(paths["wire"].read_bytes()).hexdigest(),
        "prompt_sha256": request["prompt_sha256"],
        "packet_sha256": __import__("tools.data.question_pool_campaign", fromlist=["digest"]).digest(packet),
        "validation_errors": [],
    }
    return request, raw, wire, attempt


def test_attempt_verification_requires_approved_actual_wire_alias(tmp_path):
    packet = _packet()
    _, _, _, attempt = _receipts(tmp_path, packet)
    raw_path = tmp_path / "attempt.json"
    raw_before = raw_path.read_bytes()

    verified = verify_attempt(packet, attempt)

    assert verified["model"] == MODEL
    assert APPROVED_RESPONSE_MODELS == {"gemini-3.8-flash-n"}
    assert raw_path.read_bytes() == raw_before


@pytest.mark.parametrize("wire_model", ["gemini-3-flash", None])
def test_wrong_or_missing_wire_alias_is_rejected(tmp_path, wire_model):
    packet = _packet()
    _, _, _, attempt = _receipts(tmp_path, packet, wire_model=wire_model)

    with pytest.raises(ValueError, match="provider_model_identity_mismatch"):
        verify_attempt(packet, attempt)


def test_control_reuse_requires_exact_packet_and_prompt_lineage(tmp_path):
    packet = _packet()
    request, raw, wire, attempt = _receipts(tmp_path, packet)
    assert control_is_reusable(packet, attempt, request, raw, wire)

    old_prompt_request = {**request, "prompt": request["prompt"] + "\nold prompt suffix"}
    assert not control_is_reusable(packet, attempt, old_prompt_request, raw, wire)


def test_first_wire_identity_failure_breaks_sequence_before_second_call():
    packets = [_packet(), {**_packet(), "id": "LAW-X::dieu_2::coverage_batch_1"}]
    calls = []

    def perform(packet):
        calls.append(packet["id"])
        return {"packet_id": packet["id"], "identity_valid": False, "label": "unlabeled"}

    result = run_control_sequence(packets, perform)

    assert calls == [packets[0]["id"]]
    assert result["stop_reason"] == "STOP_PROVIDER_MODEL_IDENTITY_MISMATCH"
    assert result["unlabeled_packet_ids"] == [p["id"] for p in packets]


def test_unverified_request_is_stopped_without_claiming_identity_mismatch():
    packets = [_packet(), {**_packet(), "id": "LAW-X::dieu_2::coverage_batch_1"}]
    calls = []

    def perform(packet):
        calls.append(packet["id"])
        return {"packet_id": packet["id"], "identity_valid": None, "label": "unlabeled"}

    result = run_control_sequence(packets, perform)

    assert calls == [packets[0]["id"]]
    assert result["stop_reason"] == "STOP_REQUEST_OR_IDENTITY_UNVERIFIED"
    assert result["unlabeled_packet_ids"] == [p["id"] for p in packets]


def test_execution_requires_explicit_execute_and_exact_preflight_hash(tmp_path):
    preflight_path = tmp_path / "preflight.json"
    preflight_path.write_text('{"feasible": true}', encoding="utf-8")
    expected = hashlib.sha256(preflight_path.read_bytes()).hexdigest()

    with pytest.raises(RuntimeError, match="STOP_EXPLICIT_EXECUTE_REQUIRED"):
        authorize_execution(preflight_path, expected, execute=False)
    with pytest.raises(RuntimeError, match="STOP_PREFLIGHT_HASH_MISMATCH"):
        authorize_execution(preflight_path, "0" * 64, execute=True)

    assert authorize_execution(preflight_path, expected, execute=True)["feasible"] is True


def test_live_request_ledger_must_exactly_match_preflight_baseline(tmp_path):
    (tmp_path / "one.request.json").write_text(
        json.dumps({"reservation": 123}), encoding="utf-8"
    )

    assert_live_budget(tmp_path, expected_calls=1, expected_reserved=123)
    with pytest.raises(RuntimeError, match="STOP_BUDGET_LEDGER_DRIFT"):
        assert_live_budget(tmp_path, expected_calls=0, expected_reserved=123)
