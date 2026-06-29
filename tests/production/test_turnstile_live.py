from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from urllib.parse import parse_qs

import httpx
import pytest

from traffic_rag.auth.security import (
    AuthError,
    AuthUnavailable,
    TurnstileVerifier,
    trusted_cloudflare_client_ip,
)


NOW = datetime(2026, 6, 29, 9, 0, tzinfo=timezone.utc).timestamp()


def _verify(verifier: TurnstileVerifier, **overrides: str | None) -> None:
    values: dict[str, str | None] = {
        "token": "valid-token",
        "expected_action": "create_session",
        "expected_hostname": "app.example.com",
        "remote_ip": "203.0.113.7",
    }
    values.update(overrides)
    asyncio.run(verifier.verify(**values))  # type: ignore[arg-type]


def _verifier(handler: httpx.MockTransport, **kwargs: object) -> TurnstileVerifier:
    return TurnstileVerifier(
        secret="turnstile-secret",
        transport=handler,
        now=lambda: NOW,
        **kwargs,
    )


def test_verify_accepts_exact_action_hostname_and_fresh_challenge_time() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "success": True,
                "action": "create_session",
                "hostname": "app.example.com",
                "challenge_ts": "2026-06-29T08:59:00Z",
            },
        )

    _verify(_verifier(httpx.MockTransport(handler)))

    assert len(requests) == 1
    assert requests[0].url == TurnstileVerifier.SITEVERIFY_URL
    form = parse_qs(requests[0].content.decode())
    assert form["secret"] == ["turnstile-secret"]
    assert form["response"] == ["valid-token"]
    assert form["remoteip"] == ["203.0.113.7"]
    assert len(form["idempotency_key"]) == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"success": False, "error-codes": ["invalid-input-response"]},
        {
            "success": True,
            "action": "other_action",
            "hostname": "app.example.com",
            "challenge_ts": "2026-06-29T08:59:00Z",
        },
        {
            "success": True,
            "action": "create_session",
            "hostname": "evil.example.com",
            "challenge_ts": "2026-06-29T08:59:00Z",
        },
        {
            "success": True,
            "action": "create_session",
            "hostname": "app.example.com",
            "challenge_ts": "2026-06-29T08:53:29Z",
        },
    ],
    ids=["invalid-response", "wrong-action", "wrong-hostname", "stale"],
)
def test_verify_rejects_invalid_or_mismatched_payload(payload: dict[str, object]) -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=payload))

    with pytest.raises(AuthError, match="turnstile rejected"):
        _verify(_verifier(transport))


@pytest.mark.parametrize("first_result", ["timeout", "server-error"])
def test_verify_retries_transient_failure_exactly_once(first_result: str) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            if first_result == "timeout":
                raise httpx.ReadTimeout("timed out", request=request)
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "success": True,
                "action": "create_session",
                "hostname": "app.example.com",
                "challenge_ts": "2026-06-29T08:59:00Z",
            },
        )

    _verify(_verifier(httpx.MockTransport(handler)))

    assert calls == 2


def test_verify_reports_unavailable_after_single_retry() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(500)

    with pytest.raises(AuthUnavailable, match="turnstile unavailable"):
        _verify(_verifier(httpx.MockTransport(handler)))

    assert calls == 2


def test_verify_retries_provider_internal_error_once() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(200, json={"success": False, "error-codes": ["internal-error"]})
        return httpx.Response(
            200,
            json={
                "success": True,
                "action": "create_session",
                "hostname": "app.example.com",
                "challenge_ts": "2026-06-29T08:59:00Z",
            },
        )

    _verify(_verifier(httpx.MockTransport(handler)))
    assert calls == 2


def test_failure_does_not_expose_token_or_secret() -> None:
    verifier = _verifier(httpx.MockTransport(lambda request: httpx.Response(500)))

    with pytest.raises(AuthUnavailable) as captured:
        _verify(verifier, token="sensitive-turnstile-token")

    rendered = repr(captured.value)
    assert "sensitive-turnstile-token" not in rendered
    assert "turnstile-secret" not in rendered


@pytest.mark.parametrize("peer", ["127.0.0.1", "::1"])
def test_trusted_cloudflare_client_ip_accepts_header_from_loopback(peer: str) -> None:
    assert (
        trusted_cloudflare_client_ip(
            peer_host=peer,
            header_value=" 203.0.113.9 ",
        )
        == "203.0.113.9"
    )


@pytest.mark.parametrize(
    ("peer", "header"),
    [
        ("198.51.100.4", "203.0.113.9"),
        (None, "203.0.113.9"),
        ("127.0.0.1", None),
        ("127.0.0.1", "not-an-ip"),
    ],
)
def test_trusted_cloudflare_client_ip_rejects_spoofed_or_invalid_header(
    peer: str | None,
    header: str | None,
) -> None:
    assert trusted_cloudflare_client_ip(peer_host=peer, header_value=header) is None
