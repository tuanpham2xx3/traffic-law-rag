from traffic_rag.runtime.gemini import GeminiProviderResponse, GeminiRuntime, GeminiRuntimeConfig
from tools.benchmark_gemini_runtime import (
    BenchmarkCase,
    benchmark_response_validator,
    extract_response_json,
    run_case,
    summarize_rows,
)


class UsageProvider:
    def generate(self, **_kwargs):
        return GeminiProviderResponse(
            {"remaining": 36},
            usage={
                "promptTokenCount": 11,
                "candidatesTokenCount": 3,
                "thoughtsTokenCount": 0,
                "totalTokenCount": 14,
            },
        )


def test_extract_response_json_recovers_nested_runtime_answer():
    answer_text = '{"answer": "```json\\n{\\"label\\": \\"penalty\\"}\\n```", "citations": []}'

    assert extract_response_json(answer_text) == {"label": "penalty"}


def test_run_case_uses_runtime_metadata_without_raw_prompt():
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            provider="mock",
            api_keys=("key-1",),
            model_id="model-a",
            usage_tracking_enabled=False,
        ),
        provider=UsageProvider(),
    )
    case = BenchmarkCase(
        case_id="arithmetic",
        prompt="secret-ish prompt body",
        expected_json={"remaining": 36},
    )

    row = run_case(
        runtime=runtime,
        model="model-a",
        case=case,
        repeat_index=0,
        max_key_attempts=1,
        include_answers=False,
    )

    assert row["ok"] is True
    assert row["correct"] is True
    assert row["parsed"] == {"remaining": 36}
    assert row["usage"]["input_tokens"] == 11
    assert "answer" not in row
    assert "secret-ish prompt body" not in str(row)


def test_summary_counts_accuracy_and_tokens():
    rows = [
        {
            "model": "model-a",
            "ok": True,
            "correct": True,
            "strict_json": True,
            "json_recovered": True,
            "latency_ms": 100.0,
            "usage": {"input_tokens": 10, "output_tokens": 2, "thought_tokens": 0, "total_tokens": 12},
            "error": None,
            "provider_error_class": None,
        },
        {
            "model": "model-a",
            "ok": False,
            "correct": False,
            "strict_json": False,
            "json_recovered": False,
            "latency_ms": 0.0,
            "usage": {},
            "error": {"class": "local_usage_threshold"},
            "provider_error_class": "local_usage_threshold",
        },
    ]

    summary = summarize_rows(rows)["model-a"]

    assert summary["cases"] == 2
    assert summary["ok"] == 1
    assert summary["accuracy"] == 0.5
    assert summary["input_tokens"] == 10
    assert summary["errors"] == {"local_usage_threshold": 1}


def test_benchmark_response_validator_accepts_arbitrary_json_shape():
    assert benchmark_response_validator({"label": "penalty"}) == {
        "answer": '{"label": "penalty"}',
        "citations": [],
    }
