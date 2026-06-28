from research.gemini_runtime import (
    GeminiRuntime,
    GeminiRuntimeConfig,
    MockGeminiProvider,
    config_from_env,
    load_env_file,
    parse_key_pool,
    redacted_key_id,
)


def test_env_loader_and_key_pool_parser(tmp_path):
    env_path = tmp_path / "gemini.keys.env"
    env_path.write_text(
        "\n".join(
            [
                "# local secrets",
                "GEMINI_PROVIDER=google_gemini",
                "GEMINI_PRIMARY_MODEL=gemini-test",
                "GEMINI_API_KEYS=key-a, key-b;key-a",
                "GEMINI_REQUEST_TIMEOUT_SECONDS=7",
                "GEMINI_MAX_RETRIES_PER_KEY=1",
            ]
        ),
        encoding="utf-8",
    )

    loaded = load_env_file(env_path)
    config = config_from_env({}, env_path=env_path)

    assert loaded["GEMINI_API_KEYS"] == "key-a, key-b;key-a"
    assert parse_key_pool(loaded["GEMINI_API_KEYS"]) == ("key-a", "key-b")
    assert config.provider == "google_gemini"
    assert config.model_id == "gemini-test"
    assert config.api_keys == ("key-a", "key-b")
    assert config.request_timeout_seconds == 7
    assert config.max_retries_per_key == 1


def test_mock_runtime_returns_structured_response_without_raw_query_or_key():
    provider = MockGeminiProvider(responses=[{"answer": "Safe answer", "citations": ["chunk-1"]}])
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(api_keys=("secret-key",), model_id="gemini-test"),
        provider=provider,
    )

    result = runtime.generate(
        prompt="full prompt that must stay provider-local",
        query="raw user query",
        request_id="req-1",
        retriever_variant="bm25_safe_router",
        answer_generator_variant="deterministic_context_expanded_v1",
        cache_key_sha256="abc123",
        cache_hit=True,
    )

    assert result["ok"] is True
    assert result["answer"] == "Safe answer"
    assert result["citations"] == ["chunk-1"]
    assert result["meta"]["query_sha256"]
    assert result["meta"]["cache_hit"] is True
    assert result["meta"]["cache_key_sha256"] == "abc123"
    assert "raw user query" not in str(result)
    assert "secret-key" not in str(result)
    assert provider.calls[0]["key_id"] == redacted_key_id("secret-key")


def test_rate_limit_rotates_keys_and_succeeds_with_mock_provider():
    provider = MockGeminiProvider(
        responses=[{"answer": "second key answer", "citations": []}],
        errors=["rate_limit"],
    )
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(api_keys=("key-1", "key-2"), max_retries_per_key=1),
        provider=provider,
    )

    result = runtime.generate(prompt="prompt", query="query")

    assert result["ok"] is True
    assert result["answer"] == "second key answer"
    assert result["meta"]["key_rotation_count"] == 1
    assert result["meta"]["provider_attempts"] == 2
    assert len(provider.calls) == 2


def test_all_keys_exhausted_fails_closed():
    provider = MockGeminiProvider(errors=["quota_exceeded", "rate_limit"])
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(api_keys=("key-1", "key-2"), max_retries_per_key=1),
        provider=provider,
    )

    result = runtime.generate(prompt="prompt", query="query")

    assert result["ok"] is False
    assert result["answer"] == ""
    assert result["citations"] == []
    assert result["error"]["class"] == "all_keys_exhausted"
    assert result["meta"]["provider_error_class"] == "all_keys_exhausted"
    assert "key-1" not in str(result)
    assert "key-2" not in str(result)


def test_malformed_response_fails_closed_without_retrying_other_keys():
    provider = MockGeminiProvider(responses=[{"answer": "", "citations": []}])
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(api_keys=("key-1", "key-2"), max_retries_per_key=1),
        provider=provider,
    )

    result = runtime.generate(prompt="prompt", query="query")

    assert result["ok"] is False
    assert result["error"]["class"] == "malformed_response"
    assert result["meta"]["provider_attempts"] == 1
    assert result["meta"]["key_rotation_count"] == 0
