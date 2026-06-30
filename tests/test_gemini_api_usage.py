from datetime import datetime
from zoneinfo import ZoneInfo

from traffic_rag.api_usage import UsageTracker
from traffic_rag.runtime.gemini import (
    GeminiProviderResponse,
    GeminiRuntime,
    GeminiRuntimeConfig,
    MockGeminiProvider,
    redacted_key_id,
)


def test_tracker_enforces_rpm_and_rolls_window(tmp_path):
    clock = [120.0]
    tracker = UsageTracker(
        tmp_path / "usage.sqlite3",
        rpm_limit=2,
        daily_limit=10,
        clock=lambda: clock[0],
    )

    assert tracker.reserve(project_id="project-a", model_id="model-a").allowed
    assert tracker.reserve(project_id="project-a", model_id="model-a").allowed
    denied = tracker.reserve(project_id="project-a", model_id="model-a")
    assert denied.allowed is False
    assert denied.reason == "rpm_threshold"

    clock[0] = 180.0
    assert tracker.reserve(project_id="project-a", model_id="model-a").allowed


def test_daily_window_resets_at_pacific_midnight_with_dst(tmp_path):
    pacific = ZoneInfo("America/Los_Angeles")
    clock = [datetime(2026, 6, 30, 23, 59, 59, tzinfo=pacific).timestamp()]
    tracker = UsageTracker(
        tmp_path / "usage.sqlite3",
        rpm_limit=10,
        daily_limit=1,
        clock=lambda: clock[0],
    )

    assert tracker.reserve(project_id="project-a", model_id="model-a").allowed
    denied = tracker.reserve(project_id="project-a", model_id="model-a")
    assert denied.allowed is False
    assert denied.reason == "daily_threshold"
    assert denied.retry_after_seconds == 1

    clock[0] = datetime(2026, 7, 1, 0, 0, 0, tzinfo=pacific).timestamp()
    assert tracker.reserve(project_id="project-a", model_id="model-a").allowed


def test_tracker_blocks_tpm_and_reconciles_actual_usage(tmp_path):
    tracker = UsageTracker(
        tmp_path / "usage.sqlite3",
        rpm_limit=10,
        daily_limit=10,
        tpm_limit=100,
    )
    assert tracker.reserve(
        project_id="project-a", model_id="model-a", estimated_input_tokens=80
    ).allowed
    tracker.record_actual_usage(
        project_id="project-a",
        model_id="model-a",
        estimated_input_tokens=80,
        input_tokens=60,
        output_tokens=20,
        thought_tokens=10,
        total_tokens=90,
    )
    snapshot = tracker.snapshot(project_id="project-a", model_id="model-a")
    assert snapshot.minute_input_tokens == 60
    assert snapshot.daily_input_tokens == 60
    assert snapshot.daily_output_tokens == 20
    assert snapshot.daily_thought_tokens == 10
    assert snapshot.daily_total_tokens == 90

    denied = tracker.reserve(
        project_id="project-a", model_id="model-a", estimated_input_tokens=41
    )
    assert denied.allowed is False
    assert denied.reason == "tpm_threshold"


def test_tracker_allows_unlimited_tpm_but_still_counts_tokens(tmp_path):
    tracker = UsageTracker(
        tmp_path / "usage.sqlite3",
        rpm_limit=10,
        daily_limit=10,
        tpm_limit=None,
    )
    assert tracker.reserve(
        project_id="project-a",
        model_id="gemma-4-26b-a4b-it",
        estimated_input_tokens=10_000_000,
    ).allowed
    snapshot = tracker.snapshot(
        project_id="project-a",
        model_id="gemma-4-26b-a4b-it",
    )
    assert snapshot.tpm_limit is None
    assert snapshot.minute_input_tokens == 10_000_000


def test_two_phase_reservation_can_cancel_without_consuming_quota(tmp_path):
    tracker = UsageTracker(
        tmp_path / "usage.sqlite3", rpm_limit=1, daily_limit=1, tpm_limit=100
    )
    decision = tracker.reserve(
        project_id="project-a", model_id="model-a", estimated_input_tokens=20
    )
    assert decision.allowed and decision.reservation_id
    assert tracker.cancel(decision.reservation_id)
    assert tracker.cancel(decision.reservation_id) is False

    snapshot = tracker.snapshot(project_id="project-a", model_id="model-a")
    assert snapshot.minute_count == 0
    assert snapshot.daily_count == 0
    assert snapshot.minute_input_tokens == 0


def test_commit_uses_original_windows_when_response_crosses_reset(tmp_path):
    pacific = ZoneInfo("America/Los_Angeles")
    clock = [datetime(2026, 6, 30, 23, 59, 59, tzinfo=pacific).timestamp()]
    tracker = UsageTracker(
        tmp_path / "usage.sqlite3",
        rpm_limit=10,
        daily_limit=10,
        tpm_limit=1000,
        clock=lambda: clock[0],
    )
    decision = tracker.reserve(
        project_id="project-a", model_id="model-a", estimated_input_tokens=20
    )
    clock[0] = datetime(2026, 7, 1, 0, 0, 1, tzinfo=pacific).timestamp()
    assert tracker.commit(
        decision.reservation_id,
        input_tokens=12,
        output_tokens=4,
        thought_tokens=3,
        total_tokens=19,
    )
    # New day's active window stays empty; actual usage was reconciled to the
    # reservation's original windows.
    current = tracker.snapshot(project_id="project-a", model_id="model-a")
    assert current.daily_count == 0
    assert current.daily_total_tokens == 0


def test_status_uses_70_85_90_percent_alert_levels(tmp_path):
    tracker = UsageTracker(
        tmp_path / "usage.sqlite3", rpm_limit=10, daily_limit=100, tpm_limit=None
    )
    for _ in range(7):
        tracker.reserve(project_id="project-a", model_id="model-a")
    assert tracker.status(project_id="project-a", model_id="model-a")["alert_level"] == "notice"
    tracker.reserve(project_id="project-a", model_id="model-a")
    tracker.reserve(project_id="project-a", model_id="model-a")
    assert tracker.status(project_id="project-a", model_id="model-a")["alert_level"] == "critical"


def test_runtime_records_provider_usage_metadata(tmp_path):
    tracker = UsageTracker(
        tmp_path / "usage.sqlite3",
        rpm_limit=10,
        daily_limit=10,
        tpm_limit=1000,
    )

    class UsageProvider:
        def generate(self, **_kwargs):
            return GeminiProviderResponse(
                {"answer": "ok", "citations": []},
                usage={
                    "promptTokenCount": 12,
                    "candidatesTokenCount": 4,
                    "thoughtsTokenCount": 3,
                    "totalTokenCount": 19,
                },
            )

    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            api_keys=("key-1",),
            project_ids=("project-a",),
            model_id="model-a",
        ),
        provider=UsageProvider(),
        usage_tracker=tracker,
    )
    assert runtime.generate(prompt="test prompt", query="test")["ok"] is True
    snapshot = tracker.snapshot(project_id="project-a", model_id="model-a")
    assert snapshot.minute_input_tokens == 12
    assert snapshot.daily_output_tokens == 4
    assert snapshot.daily_thought_tokens == 3
    assert snapshot.daily_total_tokens == 19


def test_runtime_cancels_reservation_when_pre_provider_gate_rejects(tmp_path):
    tracker = UsageTracker(
        tmp_path / "usage.sqlite3", rpm_limit=10, daily_limit=10, tpm_limit=1000
    )

    def reject_before_provider():
        from traffic_rag.runtime.gemini import GeminiRuntimeError

        raise GeminiRuntimeError("provider_budget_exhausted")

    provider = MockGeminiProvider()
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            api_keys=("key-1",),
            project_ids=("project-a",),
            model_id="model-a",
        ),
        provider=provider,
        usage_tracker=tracker,
        provider_call_gate=reject_before_provider,
    )
    result = runtime.generate(prompt="test prompt", query="test")

    assert result["ok"] is False
    assert provider.calls == []
    snapshot = tracker.snapshot(project_id="project-a", model_id="model-a")
    assert snapshot.minute_count == 0
    assert snapshot.minute_input_tokens == 0


def test_tracker_shares_quota_between_keys_in_same_project(tmp_path):
    tracker = UsageTracker(tmp_path / "usage.sqlite3", rpm_limit=1, daily_limit=10)
    provider = MockGeminiProvider(responses=[{"answer": "ok", "citations": []}])
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            api_keys=("key-1", "key-2", "key-3"),
            project_ids=("shared-project", "shared-project", "other-project"),
            max_retries_per_key=1,
        ),
        provider=provider,
        usage_tracker=tracker,
    )

    assert runtime.generate(prompt="one", query="one")["ok"] is True
    second = runtime.generate(prompt="two", query="two")

    assert second["ok"] is True
    assert second["meta"]["key_rotation_count"] == 1
    assert [call["key_id"] for call in provider.calls] == [
        redacted_key_id("key-1"),
        redacted_key_id("key-3"),
    ]


def test_tracker_rotates_at_daily_threshold_and_persists(tmp_path):
    database = tmp_path / "usage.sqlite3"
    first_tracker = UsageTracker(database, rpm_limit=10, daily_limit=1)
    provider = MockGeminiProvider(responses=[{"answer": "ok", "citations": []}])
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            api_keys=("key-1", "key-2"),
            project_ids=("project-a", "project-b"),
            max_retries_per_key=1,
        ),
        provider=provider,
        usage_tracker=first_tracker,
    )

    assert runtime.generate(prompt="one", query="one")["ok"] is True

    restarted_tracker = UsageTracker(database, rpm_limit=10, daily_limit=1)
    restarted_runtime = GeminiRuntime(
        runtime.config,
        provider=provider,
        usage_tracker=restarted_tracker,
    )
    result = restarted_runtime.generate(prompt="two", query="two")

    assert result["ok"] is True
    assert result["meta"]["key_rotation_count"] == 1
    assert provider.calls[-1]["key_id"] == redacted_key_id("key-2")


def test_tracker_never_persists_raw_api_keys(tmp_path):
    database = tmp_path / "usage.sqlite3"
    tracker = UsageTracker(database, rpm_limit=10, daily_limit=10)
    secret = "super-secret-api-key"
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(api_keys=(secret,), max_retries_per_key=1),
        provider=MockGeminiProvider(),
        usage_tracker=tracker,
    )

    runtime.generate(prompt="one", query="one")

    assert secret.encode() not in database.read_bytes()
