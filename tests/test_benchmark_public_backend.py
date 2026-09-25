from unittest.mock import Mock, patch

from scripts.benchmark_public_backend import ask


def test_ask_does_not_sleep_or_retry_long_quota_window() -> None:
    response = Mock(status_code=429, text="daily quota")
    response.headers = {"Retry-After": "3600"}
    http = Mock()
    http.post.return_value = response

    with patch("scripts.benchmark_public_backend.time.sleep") as sleep:
        result = ask(
            http,
            base_url="https://example.invalid",
            origin="https://example.invalid",
            csrf="csrf",
            tab_id="tab",
            message="test",
        )

    assert result["status"] == "http_429"
    assert result["retry_after_seconds"] == 3600
    assert result["throttle_retries"] == 1
    assert http.post.call_count == 1
    sleep.assert_not_called()
