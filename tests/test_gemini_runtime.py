from traffic_rag.runtime.gemini import (
    AntigravityProvider,
    GeminiRuntime,
    GeminiRuntimeConfig,
    MockGeminiProvider,
    UrlLibGeminiProvider,
    config_from_env,
    load_env_file,
    parse_key_pool,
    parse_json_object_text,
    redacted_key_id,
    final_response_text,
)


def test_antigravity_provider_parses_openai_compatible_json(monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return __import__("json").dumps({
                "choices": [{"message": {"content": '{"answer":"ok","citations":["LAW-1"]}'}}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18},
            }).encode()

    requests = []
    monkeypatch.setattr(
        "traffic_rag.runtime.gemini.urllib.request.urlopen",
        lambda request, **_kwargs: requests.append(request) or FakeResponse(),
    )
    provider = AntigravityProvider(base_url="http://127.0.0.1:8877/v1", max_output_tokens=2048)

    response = provider.generate(prompt="prompt", model_id="gemini-3.8-flash-high", api_key="", timeout_seconds=10)

    assert response == {"answer": "ok", "citations": ["LAW-1"]}
    assert response.usage == {"promptTokenCount": 11, "candidatesTokenCount": 7, "totalTokenCount": 18}
    assert requests[0].full_url == "http://127.0.0.1:8877/v1/chat/completions"


def test_antigravity_env_uses_no_google_api_key_pool():
    config = config_from_env({
        "GEMINI_PROVIDER": "antigravity",
        "GEMINI_PRIMARY_MODEL": "gemini-3.8-flash-high",
        "GEMINI_ANTIGRAVITY_BASE_URL": "http://127.0.0.1:8877/v1",
        "GEMINI_API_KEYS": "",
    })

    assert config.provider == "antigravity"
    assert config.api_keys == ()
    assert config.antigravity_base_url == "http://127.0.0.1:8877/v1"
    assert isinstance(GeminiRuntime(config).provider, AntigravityProvider)


def test_json_object_parser_accepts_gemma_markdown_fence():
    assert parse_json_object_text('```json\n{"route":"smalltalk"}\n```') == {
        "route": "smalltalk"
    }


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
                "GEMINI_RATE_LIMIT_COOLDOWN_SECONDS=30",
                "GEMINI_QUOTA_COOLDOWN_SECONDS=7200",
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
    assert config.rate_limit_cooldown_seconds == 30
    assert config.quota_cooldown_seconds == 7200
    assert config.max_output_tokens == 8192
    assert config.usage_daily_limit == 400
    assert config.usage_tpm_limit == 200_000


def test_model_specific_usage_profiles():
    flash = GeminiRuntimeConfig(model_id="gemini-3.1-flash-lite")
    gemma_26 = GeminiRuntimeConfig(model_id="gemma-4-26b-a4b-it")
    gemma_31 = GeminiRuntimeConfig(model_id="gemma-4-31b-it")

    assert (flash.usage_rpm_limit, flash.usage_daily_limit, flash.usage_tpm_limit) == (
        12,
        450,
        225_000,
    )
    assert (gemma_26.usage_rpm_limit, gemma_26.usage_daily_limit, gemma_26.usage_tpm_limit) == (
        12,
        1350,
        None,
    )
    assert (gemma_31.usage_rpm_limit, gemma_31.usage_daily_limit, gemma_31.usage_tpm_limit) == (
        12,
        1350,
        None,
    )


def test_final_response_text_excludes_gemma_thought_parts():
    body = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"thought": True, "text": "internal reasoning"},
                        {"text": '{"answer":"ok","citations":[]}'},
                    ]
                }
            }
        ]
    }

    assert final_response_text(body) == '{"answer":"ok","citations":[]}'


def test_url_provider_buffers_sse_and_exposes_only_structured_final(monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def __iter__(self):
            chunks = [
                {"candidates": [{"content": {"parts": [{"thought": True, "text": "secret reasoning"}, {"text": '{"answer":"Đã '} ]}}]},
                {"candidates": [{"content": {"parts": [{"text": 'xác minh","citations":["LAW-1"]}'}]}}], "usageMetadata": {"totalTokenCount": 12}},
            ]
            return iter([f"data: {__import__('json').dumps(chunk, ensure_ascii=False)}\n".encode("utf-8") for chunk in chunks])

    monkeypatch.setattr("traffic_rag.runtime.gemini.urllib.request.urlopen", lambda *_args, **_kwargs: FakeResponse())
    provider = UrlLibGeminiProvider(streaming_enabled=True)

    response = provider.generate(prompt="prompt", model_id="gemini-test", api_key="secret", timeout_seconds=3)

    assert response == {"answer": "Đã xác minh", "citations": ["LAW-1"]}
    assert response.usage["totalTokenCount"] == 12
    assert response.stream_metrics["enabled"] is True
    assert response.stream_metrics["chunk_count"] == 2
    assert "secret reasoning" not in str(response)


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


def test_transient_rotation_respects_max_key_attempts():
    provider = MockGeminiProvider(errors=["provider_error", "provider_error"])
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            provider="mock",
            api_keys=("key-a", "key-b", "key-c"),
            usage_tracking_enabled=False,
        ),
        provider=provider,
    )
    result = runtime.generate(
        prompt="prompt",
        query="query",
        rotate_on_errors=frozenset({"provider_error"}),
        max_key_attempts=2,
    )
    assert result["ok"] is False
    assert result["meta"]["provider_attempts"] == 2
    assert len(provider.calls) == 2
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


def test_structured_response_rejects_unknown_fields():
    provider = MockGeminiProvider(responses=[{"answer": "ok", "citations": [], "debug": "leak"}])
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(api_keys=("key-1",), max_retries_per_key=1),
        provider=provider,
    )

    result = runtime.generate(prompt="prompt", query="query")

    assert result["ok"] is False
    assert result["error"]["class"] == "malformed_response"


def test_round_robin_uses_next_key_after_success():
    provider = MockGeminiProvider(responses=[{"answer": "ok", "citations": []}])
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(api_keys=("key-1", "key-2"), max_retries_per_key=1),
        provider=provider,
    )

    assert runtime.generate(prompt="one", query="one")["ok"] is True
    assert runtime.generate(prompt="two", query="two")["ok"] is True

    assert [call["key_id"] for call in provider.calls] == [
        redacted_key_id("key-1"),
        redacted_key_id("key-2"),
    ]


def test_exhausted_key_is_skipped_until_cooldown_expires():
    clock = [100.0]
    provider = MockGeminiProvider(
        responses=[{"answer": "ok", "citations": []}],
        errors=["quota_exceeded"],
    )
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            api_keys=("key-1", "key-2"),
            max_retries_per_key=1,
            quota_cooldown_seconds=1000,
        ),
        provider=provider,
        monotonic=lambda: clock[0],
    )

    first = runtime.generate(prompt="one", query="one")
    second = runtime.generate(prompt="two", query="two")

    assert first["ok"] is True
    assert first["meta"]["key_rotation_count"] == 1
    assert second["ok"] is True
    assert [call["key_id"] for call in provider.calls] == [
        redacted_key_id("key-1"),
        redacted_key_id("key-2"),
        redacted_key_id("key-2"),
    ]


def test_all_keys_in_cooldown_fail_without_provider_call():
    clock = [100.0]
    provider = MockGeminiProvider(errors=["rate_limit", "quota_exceeded"])
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            api_keys=("key-1", "key-2"),
            max_retries_per_key=1,
            rate_limit_cooldown_seconds=60,
            quota_cooldown_seconds=1000,
        ),
        provider=provider,
        monotonic=lambda: clock[0],
    )

    first = runtime.generate(prompt="one", query="one")
    second = runtime.generate(prompt="two", query="two")

    assert first["error"]["class"] == "all_keys_exhausted"
    assert first["meta"]["provider_attempts"] == 2
    assert second["error"]["class"] == "all_keys_exhausted"
    assert second["meta"]["provider_attempts"] == 0
    assert len(provider.calls) == 2
