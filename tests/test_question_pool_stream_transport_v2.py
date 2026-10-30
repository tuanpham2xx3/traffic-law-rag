import hashlib
import io
import json

from tools.data import question_pool_stream_transport_v2 as stream


class FakeResponse:
    status = 200

    def __init__(self, body):
        self._body = io.BytesIO(body)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read1(self, size):
        return self._body.read1(size)


def _event(value):
    return b"data: " + json.dumps(value, separators=(",", ":")).encode() + b"\n\n"


def _success_sse():
    response = '{"units":[],"bodies":[]}'
    return b"".join(
        [
            _event({"model": "gemini-3.8-flash-n", "choices": [{"delta": {"content": response[:15]}, "finish_reason": None}]}),
            _event({"model": "gemini-3.8-flash-n", "choices": [{"delta": {"content": response[15:]}, "finish_reason": None}]}),
            _event({"model": "gemini-3.8-flash-n", "choices": [{"delta": {}, "finish_reason": "stop"}], "usage": {"total_tokens": 123}}),
            b"data: [DONE]\n\n",
        ]
    )


def test_stream_transport_reconstructs_json_and_preserves_exact_sse(tmp_path, monkeypatch):
    body = _success_sse()
    monkeypatch.setattr(stream, "load_router_key", lambda: "test-only")
    monkeypatch.setattr(stream.urllib.request, "urlopen", lambda *_a, **_k: FakeResponse(body))

    result = stream.stream_post(tmp_path, "prompt", "api-test", model="ag/gemini-3.8-flash-high")

    assert result["ok"] is True
    assert result["actual_model"] == "gemini-3.8-flash-n"
    assert result["finish_reason"] == "stop"
    assert result["response"] == {"units": [], "bodies": []}
    raw = tmp_path / "api-test.sse.raw"
    assert raw.read_bytes() == body
    assert result["raw_sse_sha256"] == hashlib.sha256(body).hexdigest()
    wire = json.loads((tmp_path / "api-test.wire.json").read_text(encoding="utf-8"))
    assert wire["_stream_reconstruction"]["raw_sse_sha256"] == hashlib.sha256(body).hexdigest()


def test_stream_accepts_clean_eof_after_stop_without_done_marker(tmp_path, monkeypatch):
    body = _event({"model": "gemini-3.8-flash-n", "choices": [{"delta": {"content": "{}"}, "finish_reason": "stop"}]})
    monkeypatch.setattr(stream, "load_router_key", lambda: "test-only")
    monkeypatch.setattr(stream.urllib.request, "urlopen", lambda *_a, **_k: FakeResponse(body))

    result = stream.stream_post(tmp_path, "prompt", "api-no-done")

    assert result["ok"] is True
    assert result["finish_reason"] == "stop"
    wire = json.loads((tmp_path / "api-no-done.wire.json").read_text(encoding="utf-8"))
    assert wire["_stream_reconstruction"]["done_marker"] is False
    assert wire["_stream_reconstruction"]["normal_eof"] is True
    assert (tmp_path / "api-no-done.sse.raw").read_bytes() == body


def test_stream_without_done_or_stop_is_invalid(tmp_path, monkeypatch):
    body = _event({"model": "gemini-3.8-flash-n", "choices": [{"delta": {"content": "{}"}, "finish_reason": None}]})
    monkeypatch.setattr(stream, "load_router_key", lambda: "test-only")
    monkeypatch.setattr(stream.urllib.request, "urlopen", lambda *_a, **_k: FakeResponse(body))

    result = stream.stream_post(tmp_path, "prompt", "api-incomplete")

    assert result["ok"] is False
    assert result["detail"] == "stream_missing_done_and_stop"
    assert (tmp_path / "api-incomplete.sse.raw").read_bytes() == body


def test_stream_rejects_non_stop_and_keeps_wire_truthful(tmp_path, monkeypatch):
    body = _event({"model": "gemini-3.8-flash-n", "choices": [{"delta": {"content": "{}"}, "finish_reason": "length"}]}) + b"data: [DONE]\n\n"
    monkeypatch.setattr(stream, "load_router_key", lambda: "test-only")
    monkeypatch.setattr(stream.urllib.request, "urlopen", lambda *_a, **_k: FakeResponse(body))

    result = stream.stream_post(tmp_path, "prompt", "api-length")

    assert result["ok"] is False
    assert result["finish_reason"] == "length"
    wire = json.loads((tmp_path / "api-length.wire.json").read_text(encoding="utf-8"))
    assert wire["choices"][0]["finish_reason"] == "length"


def test_stream_rejects_inconsistent_model_identity(tmp_path, monkeypatch):
    body = _event({"model": "gemini-3.8-flash-n", "choices": [{"delta": {"content": "{}"}, "finish_reason": None}]})
    body += _event({"model": "other-model", "choices": [{"delta": {}, "finish_reason": "stop"}]})
    body += b"data: [DONE]\n\n"
    monkeypatch.setattr(stream, "load_router_key", lambda: "test-only")
    monkeypatch.setattr(stream.urllib.request, "urlopen", lambda *_a, **_k: FakeResponse(body))

    result = stream.stream_post(tmp_path, "prompt", "api-model-drift")

    assert result["ok"] is False
    assert result["detail"] == "stream_model_missing_or_inconsistent"
    assert not (tmp_path / "api-model-drift.wire.json").exists()


def test_stream_rejects_invalid_json_content(tmp_path, monkeypatch):
    body = _event({"model": "gemini-3.8-flash-n", "choices": [{"delta": {"content": "not-json"}, "finish_reason": "stop"}]}) + b"data: [DONE]\n\n"
    monkeypatch.setattr(stream, "load_router_key", lambda: "test-only")
    monkeypatch.setattr(stream.urllib.request, "urlopen", lambda *_a, **_k: FakeResponse(body))

    result = stream.stream_post(tmp_path, "prompt", "api-invalid-json")

    assert result["ok"] is False
    assert result["error"] == "ValueError"
    assert (tmp_path / "api-invalid-json.sse.raw").read_bytes() == body
