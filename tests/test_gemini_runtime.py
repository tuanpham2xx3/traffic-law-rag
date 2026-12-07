from traffic_rag.runtime.gemini import (
    AntigravityProvider,
    GeminiRuntime,
    GeminiRuntimeConfig,
    MockGeminiProvider,
    config_from_env,
    load_env_file,
    parse_key_pool,
    parse_json_object_text,
    redacted_key_id,
    final_response_text,
)


def test_json_object_parser_accepts_gemma_markdown_fence():
    assert parse_json_object_text('```json\n{"route":"smalltalk"}\n```') == {
        "route": "smalltalk"
    }


def test_antigravity_provider_is_selected_from_environment():
    config = config_from_env(
        {
            "GEMINI_PROVIDER": "antigravity",
            "GEMINI_ANTIGRAVITY_BASE_URL": "http://127.0.0.1:8877/v1",
            "GEMINI_API_KEY": "local-antigravity",
        }
    )
    runtime = GeminiRuntime(config)
    assert isinstance(runtime.provider, AntigravityProvider)
    assert runtime.provider.base_url == "http://127.0.0.1:8877/v1"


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


def test_invalid_api_key_rotates_and_cools_down_without_stalling_pool(monkeypatch):
    import io
    import urllib.error
    from traffic_rag.runtime.gemini import UrlLibGeminiProvider

    seen_keys: list[str] = []

    class FakeResp:
        def __init__(self, body: bytes):
            self._body = body

        def read(self) -> bytes:
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout=30.0):
        url = request.full_url
        if "key=bad-key" in url:
            seen_keys.append("bad-key")
            err_body = io.BytesIO(
                b'{"error":{"code":400,"message":"API key not valid. Please pass a valid API key.","status":"INVALID_ARGUMENT","details":[{"reason":"API_KEY_INVALID"}]}}'
            )
            raise urllib.error.HTTPError(url, 400, "Bad Request", {}, err_body)
        seen_keys.append("good-key")
        return FakeResp(b'{"candidates":[{"content":{"parts":[{"text":"{\\"answer\\":\\"ok\\",\\"citations\\":[]}"}]}}]}')

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    clock = [100.0]
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            provider="google_gemini",
            api_keys=("bad-key", "good-key"),
            max_retries_per_key=2,
            quota_cooldown_seconds=1000,
            usage_tracking_enabled=False,
        ),
        provider=UrlLibGeminiProvider(),
        monotonic=lambda: clock[0],
    )

    first = runtime.generate(prompt="one", query="one")
    second = runtime.generate(prompt="two", query="two")

    assert first["ok"] is True
    assert first["meta"]["key_rotation_count"] == 1
    assert second["ok"] is True
    assert seen_keys == ["bad-key", "good-key", "good-key"]
    assert "bad-key" not in str(first)
    assert "API key not valid" not in str(first)
