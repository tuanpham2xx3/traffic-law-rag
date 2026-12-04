import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tools.eval import semantic_shadow_worker as worker
from traffic_rag.runtime.gemini import GeminiProviderResponse, GeminiRuntimeError


@pytest.fixture
def setup_worker(tmp_path, monkeypatch):
    jobs = tmp_path / "jobs.json"
    output = tmp_path / "output.json"
    jobs.write_text(json.dumps([{"id": "job-a", "prompt": "classify this evidence"}]), encoding="utf-8")
    cfg = SimpleNamespace(
        provider="antigravity", model_id=worker.MODEL_ID,
        antigravity_base_url="http://127.0.0.1:8877/v1",
        api_keys=("private-test-token",),
    )
    config_loader = Mock(return_value=cfg)
    provider = Mock()
    provider.generate.return_value = GeminiProviderResponse(
        {"accepted": True}, usage={"promptTokenCount": 11, "candidatesTokenCount": 7, "totalTokenCount": 18},
    )
    factory = Mock(return_value=provider)
    monkeypatch.setattr(worker, "config_from_env", config_loader)
    monkeypatch.setattr(worker, "AntigravityProvider", factory)
    return SimpleNamespace(jobs=jobs, output=output, cfg=cfg, provider=provider, factory=factory, loader=config_loader)


@pytest.mark.parametrize("field,value", [
    ("provider", "google_gemini"),
    ("model_id", "other-model"),
    ("antigravity_base_url", "http://example.com:8877/v1"),
    ("antigravity_base_url", "http://127.0.0.1:8888/v1"),
    ("antigravity_base_url", "http://private-user:private-password@127.0.0.1:8877/v1"),
    ("antigravity_base_url", "http://127.0.0.1:8877/v1?token=private-token"),
    ("antigravity_base_url", "https://127.0.0.1:8877/v1"),
])
def test_rejects_provider_drift_before_generation(setup_worker, field, value):
    state = setup_worker
    setattr(state.cfg, field, value)
    with pytest.raises(ValueError, match="configuration drift"):
        worker.run(state.jobs, state.output)
    state.factory.assert_not_called()
    state.provider.generate.assert_not_called()
    assert not state.output.exists()


@pytest.mark.parametrize("exception,error_class", [
    (GeminiRuntimeError("rate_limit", "private-test-token raw-provider-body"), "rate_limit"),
    (GeminiRuntimeError("private-test-token", "raw-provider-body"), "provider_error"),
    (RuntimeError("private-test-token raw-provider-body"), "worker_error"),
])
def test_failure_has_one_attempt_and_sanitized_output(setup_worker, capsys, exception, error_class):
    state = setup_worker
    state.provider.generate.side_effect = exception
    assert worker.run(state.jobs, state.output) == 1
    assert state.provider.generate.call_count == 1
    result = json.loads(state.output.read_text(encoding="utf-8"))["results"][0]
    assert result["ok"] is False
    assert result["response"] is None
    assert result["error_class"] == error_class
    captured = capsys.readouterr()
    emitted = state.output.read_text(encoding="utf-8") + captured.out + captured.err
    assert "private-test-token" not in emitted
    assert "raw-provider-body" not in emitted


def test_success_projects_usage_and_enforces_call_limits(setup_worker, capsys):
    state = setup_worker
    assert worker.run(state.jobs, state.output) == 0
    state.loader.assert_called_once_with(env_path="/dev/null")
    state.factory.assert_called_once_with(base_url=state.cfg.antigravity_base_url, max_output_tokens=3072)
    state.provider.generate.assert_called_once_with(
        prompt="classify this evidence", model_id=worker.MODEL_ID,
        api_key="private-test-token", timeout_seconds=60.0,
    )
    payload = json.loads(state.output.read_text(encoding="utf-8"))
    result = payload["results"][0]
    assert result["response"] == {"accepted": True}
    assert result["ok"] is True
    assert result["error_class"] is None
    assert result["usage"]["input_tokens"] == 11
    assert result["usage"]["output_tokens"] == 7
    assert result["usage"]["total_tokens"] == 18
    assert result["elapsed_ms"] >= 0
    assert not list(state.output.parent.glob("output.json.*.tmp"))
    assert "private-test-token" not in state.output.read_text(encoding="utf-8") + capsys.readouterr().out


@pytest.mark.parametrize("failed", [False, True])
def test_resume_does_not_repeat_completed_attempts(setup_worker, failed):
    state = setup_worker
    if failed:
        state.provider.generate.side_effect = GeminiRuntimeError("timeout")
    expected_code = 1 if failed else 0
    assert worker.run(state.jobs, state.output) == expected_code
    previous = json.loads(state.output.read_text(encoding="utf-8"))
    assert worker.run(state.jobs, state.output) == expected_code
    assert state.provider.generate.call_count == 1
    assert json.loads(state.output.read_text(encoding="utf-8")) == previous


def test_resume_rejects_changed_prompt_without_generation(setup_worker):
    state = setup_worker
    assert worker.run(state.jobs, state.output) == 0
    prior_output = state.output.read_bytes()
    state.jobs.write_text(json.dumps([{"id": "job-a", "prompt": "changed prompt"}]), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid partial output"):
        worker.run(state.jobs, state.output)
    assert state.provider.generate.call_count == 1
    assert state.output.read_bytes() == prior_output


def test_duplicate_jobs_rejected_before_provider_loading(setup_worker):
    state = setup_worker
    state.jobs.write_text(json.dumps([
        {"id": "job-a", "prompt": "first"}, {"id": "job-a", "prompt": "second"},
    ]), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid jobs"):
        worker.run(state.jobs, state.output)
    state.loader.assert_not_called()
    state.provider.generate.assert_not_called()
    assert not state.output.exists()
