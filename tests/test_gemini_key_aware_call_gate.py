import pytest

from traffic_rag.runtime.gemini import (
    GeminiRuntime,
    GeminiRuntimeConfig,
    MockGeminiProvider,
)


def test_key_aware_gate_receives_the_exact_selected_key_per_provider_attempt() -> None:
    seen: list[str] = []
    provider = MockGeminiProvider(
        responses=[
            {"answer": "first", "citations": []},
            {"answer": "second", "citations": []},
        ]
    )
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            api_keys=("test-key-a", "test-key-b"),
            max_retries_per_key=1,
        ),
        provider=provider,
        key_aware_provider_call_gate=seen.append,
    )

    assert runtime.generate(prompt="p1", query="q1")["ok"] is True
    assert runtime.generate(prompt="p2", query="q2")["ok"] is True

    assert seen == ["test-key-a", "test-key-b"]


def test_key_aware_gate_runs_for_each_rotated_provider_attempt() -> None:
    seen: list[str] = []
    provider = MockGeminiProvider(
        responses=[{"answer": "safe", "citations": []}],
        errors=["rate_limit"],
    )
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            api_keys=("test-key-a", "test-key-b"),
            max_retries_per_key=1,
        ),
        provider=provider,
        key_aware_provider_call_gate=seen.append,
    )

    result = runtime.generate(prompt="prompt", query="query")

    assert result["ok"] is True
    assert result["meta"]["provider_attempts"] == 2
    assert seen == ["test-key-a", "test-key-b"]


def test_legacy_and_key_aware_gates_cannot_be_configured_together() -> None:
    with pytest.raises(ValueError, match="either provider_call_gate"):
        GeminiRuntime(
            GeminiRuntimeConfig(api_keys=("test-key",)),
            provider_call_gate=lambda: None,
            key_aware_provider_call_gate=lambda _key: None,
        )
