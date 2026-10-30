import hashlib
import json
from pathlib import Path

from tools.data.question_pool_provider_recovery import verified_completed_response


def _write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8", newline="")


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_recovery(result_path: Path, model="ag/gemini-3.8-flash-high"):
    request_path = result_path.with_suffix(".request.json")
    sse_path = result_path.with_suffix(".sse.raw")
    wire_path = result_path.with_suffix(".wire.json")
    parsed_path = result_path.with_suffix(".parsed.json")
    evidence_path = result_path.with_suffix(".evidence.json")
    prompt = "strict test prompt"
    prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()
    content = '{"ok":true}'
    wire_model = "gemini-3.8-flash-n"
    sse = (
        'data: ' + json.dumps({"model": wire_model, "choices": [{"delta": {"content": content}, "finish_reason": None}]}) + "\n\n"
        + 'data: ' + json.dumps({"model": wire_model, "choices": [{"delta": {}, "finish_reason": "stop"}]}) + "\n\n"
    ).encode()
    sse_path.write_bytes(sse)
    _write_json(request_path, {"model": model, "prompt": prompt, "prompt_sha256": prompt_hash, "reservation": 1000, "probe": False})
    _write_json(result_path, {"ok": False, "error": "client_parse_failure"})
    _write_json(parsed_path, {"ok": True})
    _write_json(wire_path, {"model": wire_model, "choices": [{"message": {"content": content}, "finish_reason": "stop"}]})
    _write_json(evidence_path, {"prompt_sha256": prompt_hash, "verified_wire_model": wire_model})
    index = {
        "status": "VERIFIED_COMPLETE_RESPONSE",
        "request_path": str(request_path), "result_path": str(result_path), "sse_path": str(sse_path),
        "wire_path": str(wire_path), "parsed_response_path": str(parsed_path), "evidence_receipt_path": str(evidence_path),
        "hashes": {"request_path": _sha(request_path), "result_path": _sha(result_path), "sse_path": _sha(sse_path),
                   "wire_path": _sha(wire_path), "parsed_response_path": _sha(parsed_path), "evidence_receipt_path": _sha(evidence_path)},
        "prompt_sha256": prompt_hash, "verified_wire_model": wire_model, "finish_reason": "stop", "sse_sha256": _sha(sse_path),
    }
    _write_json(result_path.with_suffix(".recovery.json"), index)
    return result_path


def test_recovery_requires_complete_replayable_evidence(tmp_path):
    result = _make_recovery(tmp_path / "api-607.json")
    assert verified_completed_response(result, "ag/gemini-3.8-flash-high") is True
    assert verified_completed_response(result, "different-requested-model") is False


def test_recovery_rejects_hash_drift(tmp_path):
    result = _make_recovery(tmp_path / "api-607.json")
    result.with_suffix(".sse.raw").write_bytes(b"changed")
    assert verified_completed_response(result, "ag/gemini-3.8-flash-high") is False


def test_recovery_resets_only_counter_and_does_not_admit_data(tmp_path):
    from tools.data.question_pool_recovery_aware_client import RecoveryAwareBoundedClient

    worker = tmp_path / "worker"
    worker.mkdir()
    for index in range(3):
        path = tmp_path / f"api-old-{index}.json"
        _write_json(path, {"ok": False, "error": "transport"})
        if index != 2:
            _write_json(tmp_path / f"api-old-{index}.request.json", {"reservation": 1000, "probe": False})
    _make_recovery(tmp_path / "api-old-2.json")
    client = RecoveryAwareBoundedClient(
        worker,
        "ag/gemini-3.8-flash-high",
        send=lambda _prompt, _name: {"ok": True, "model": "ag/gemini-3.8-flash-high"},
        budget_root=tmp_path,
        policy={"request_limit": 10, "token_reservation_limit": 100000, "authorization": "unit test only"},
    )
    result, request_id = client.request("a bounded test prompt")
    assert result["ok"] is True
    assert request_id.startswith("api-003-")


def test_current_route_factory_can_use_recovery_adapter(tmp_path):
    from tools.data.question_pool_recovery_aware_client import RecoveryAwareBoundedClient, bind_recovery_aware_counter
    from tools.data.question_pool_worker_route import make_client

    env = tmp_path / ".env"
    env.write_text("QUESTION_POOL_WORKER_MODEL=ag/gemini-3.8-flash-high\nQUESTION_POOL_WORKER_ACTUAL_MODELS=gemini-3.8-flash-n\nQUESTION_POOL_WORKER_TIMEOUT_SECONDS=90\n", encoding="utf-8")
    client = make_client(
        tmp_path / "raw", tmp_path, {"request_limit": 5, "token_reservation_limit": 100000, "authorization": "test"},
        env_file=env, post=lambda *_a, **_k: {"ok": True},
    )
    client = bind_recovery_aware_counter(client)
    assert client.request.__func__ is RecoveryAwareBoundedClient.request

