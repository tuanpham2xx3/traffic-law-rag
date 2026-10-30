import json
from pathlib import Path
from tools.data.question_pool_worker_route import load_config
from tools.data.question_pool_worker_route_v2 import make_sender


def test_http_failure_without_wire_preserves_provider_error(tmp_path):
    env = tmp_path / "worker.env"
    env.write_text("QUESTION_POOL_WORKER_MODEL=ag/test\nQUESTION_POOL_WORKER_ACTUAL_MODELS=test-wire\n", encoding="utf-8")
    cfg = load_config(env, environ={})

    def post(folder, prompt, name, **kwargs):
        assert kwargs["model"] == "ag/test"
        return {"ok": False, "model": "ag/test", "error": "HTTPError", "detail": "HTTP Error 404: Not Found", "seconds": 1.2}

    result = make_sender(tmp_path, cfg, post)("prompt", "attempt")
    assert result["ok"] is False
    assert result["error"] == "HTTPError"
    assert result["detail"] == "HTTP Error 404: Not Found"
    assert result["requested_model"] == "ag/test"
    assert result["error"] != "model_route_unverified"
    assert not (tmp_path / "attempt.wire.json").exists()


def test_success_without_wire_is_not_accepted(tmp_path):
    env = tmp_path / "worker.env"
    env.write_text("QUESTION_POOL_WORKER_MODEL=ag/test\nQUESTION_POOL_WORKER_ACTUAL_MODELS=test-wire\n", encoding="utf-8")
    cfg = load_config(env, environ={})
    result = make_sender(tmp_path, cfg, lambda *a, **k: {"ok": True, "response": {"verdicts": []}})("p", "n")
    assert result["ok"] is False and result["error"] == "wire_receipt_missing"
    assert "response" not in result
