import json

import pytest

from tools.data import question_pool_coverage_execution_v3_1 as coverage


def _request_folder(tmp_path):
    folder = tmp_path / "raw"
    folder.mkdir()
    (folder / "api-000.request.json").write_text(
        json.dumps({"model": coverage.MODEL, "prompt": "test", "prompt_sha256": "unused"}),
        encoding="utf-8",
    )
    return folder


def test_timeout_without_wire_is_unverified_not_alias_mismatch(tmp_path, monkeypatch):
    folder = _request_folder(tmp_path)
    monkeypatch.setattr(coverage, "load_router_key", lambda: "test-key")
    calls = []

    def timeout(request, timeout):
        calls.append(timeout)
        raise TimeoutError("upstream did not return before deadline")

    monkeypatch.setattr(coverage.urllib.request, "urlopen", timeout)
    send = coverage.coverage_safe_sender(folder)

    raw = send("test", "api-000")
    status = coverage.identity_status(
        {"model": coverage.MODEL}, raw, None
    )

    assert calls == [180]
    assert raw["error"] == "TimeoutError"
    assert "deadline" in raw["detail"]
    assert status == "unverified"
    packets = [{"id": "timeout"}, {"id": "must-not-run"}]
    seen = []

    def perform(packet):
        seen.append(packet["id"])
        return {
            "identity_valid": None,
            "identity_status": status,
            "provider_error": raw["error"],
            "provider_detail": raw["detail"],
        }

    sequence = coverage.run_control_sequence(packets, perform)
    assert seen == ["timeout"]
    assert sequence["stop_reason"] == "STOP_REQUEST_OR_IDENTITY_UNVERIFIED"


def test_wire_alias_contradiction_is_confirmed_and_circuit_breaks():
    packets = [{"id": "a"}, {"id": "b"}]
    calls = []

    def perform(packet):
        calls.append(packet["id"])
        status = coverage.identity_status(
            {"model": coverage.MODEL},
            {"model": coverage.MODEL, "ok": True},
            {"model": "gemini-3-flash"},
        )
        return {
            "packet_id": packet["id"],
            "identity_valid": status == "valid",
            "identity_status": status,
            "validation_errors": [],
        }

    result = coverage.run_control_sequence(packets, perform)

    assert calls == ["a"]
    assert result["stop_reason"] == "STOP_PROVIDER_MODEL_IDENTITY_MISMATCH"
    assert result["unlabeled_packet_ids"] == ["a", "b"]


def test_missing_wire_does_not_overwrite_timeout_with_alias_error():
    status = coverage.identity_status(
        {"model": coverage.MODEL},
        {"ok": False, "model": coverage.MODEL, "error": "TimeoutError"},
        None,
    )

    assert status == "unverified"

