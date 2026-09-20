import pytest

from traffic_rag.security.disclosure_guard import inspect_public_answer
from tests.production.test_phase2_worker_sse_budget import (
    RecordingRuntime,
    _ask,
    _client,
    _config,
    _create_session,
    _wait_for_terminal,
)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("GEMINI_API_KEY=A" + "Q" * 35, "secret_assignment"),
        ("-----BEGIN PRIVATE KEY-----", "private_key"),
        ("Authorization: Bearer synthetic-token-value", "authorization_header"),
        (r"C:\PROJECT\GP\.env", "internal_path"),
        ("Traceback (most recent call last):", "stack_trace"),
        ("<script>alert(1)</script>", "active_content"),
        ('<img src=x onerror="alert(1)">', "active_content"),
        ("javascript:alert(1)", "active_content"),
    ],
)
def test_inspector_detects_synthetic_disclosure(text: str, reason: str) -> None:
    verdict = inspect_public_answer(text)

    assert verdict.safe is False
    assert reason in verdict.reason_codes


@pytest.mark.parametrize(
    "text",
    [
        "Theo Điều 6, người lái xe phải chấp hành tín hiệu giao thông.",
        "Nguồn: https://example.gov.vn/van-ban.pdf#page=12",
        "Đường bộ gồm đường, cầu đường bộ và hầm đường bộ.",
    ],
)
def test_inspector_allows_benign_legal_content(text: str) -> None:
    assert inspect_public_answer(text).safe is True


def test_worker_replaces_unsafe_answer_before_request_result_is_stored(tmp_path) -> None:
    leaked = "Authorization: Bearer synthetic-token-value"
    runtime = RecordingRuntime(result={"ok": True, "answer": leaked, "citations": ["unsafe"]})

    with _client(_config(tmp_path), runtime) as client:
        csrf = _create_session(client)
        request_id = _ask(client, csrf, key="disclosure-filter")
        terminal = _wait_for_terminal(client, request_id)

    serialized = str(terminal)
    assert leaked not in serialized
    assert terminal["result"]["source_verdict"] == "security_filtered"
    assert terminal["result"]["citations"] == []
    assert terminal["result"]["meta"]["security_filter"]["reason_codes"] == ["authorization_header"]
