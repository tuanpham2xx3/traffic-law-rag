"""Production smoke for BE-12A product analytics and feedback.

Requires two real Supabase user JWTs and an ops Cloudflare Access JWT. The
script verifies:

1. user A can complete a history-backed ask and receives assistant message id;
2. user A can submit authoritative message-scoped feedback;
3. user B cannot submit feedback for user A's message;
4. protected ops summary is reachable and reports a non-content summary.

The script never prints tokens, cookies, feedback comments, or response bodies
on failure.
"""

from __future__ import annotations

import argparse
import os
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

import httpx

from traffic_rag.runtime.gemini import load_env_file


TERMINAL = {"completed", "refused", "failed", "expired", "cancelled", "rejected"}


def _env(name: str, env: dict[str, str], default: str = "") -> str:
    return os.environ.get(name) or env.get(name) or default


def _require(name: str, env: dict[str, str]) -> str:
    value = _env(name, env).strip()
    if not value:
        raise SystemExit(f"missing {name}")
    return value


def _require_any(names: tuple[str, ...], env: dict[str, str]) -> str:
    for name in names:
        value = _env(name, env).strip()
        if value:
            return value
    raise SystemExit(f"missing {' or '.join(names)}")


def _host(url: str, env_name: str, env: dict[str, str]) -> str:
    return _env(env_name, env) or urlparse(url).netloc


def _safe_json(response: httpx.Response) -> dict:
    try:
        body = response.json()
    except ValueError:
        body = {}
    return body if isinstance(body, dict) else {}


def _raise_safe(step: str, response: httpx.Response) -> None:
    if response.status_code >= 400:
        raise SystemExit(f"{step} failed with HTTP {response.status_code}")


def _number(value: object, *, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise SystemExit(f"ops reports summary field {field} is not numeric")
    return float(value)


def _api_headers(api_base: str, env: dict[str, str], jwt: str, *, csrf: str | None = None) -> dict[str, str]:
    headers = {
        "host": _host(api_base, "TRAFFIC_RAG_API_HOST", env),
        "authorization": f"Bearer {jwt}",
        "accept": "application/json",
    }
    origin = _env("TRAFFIC_RAG_ALLOWED_ORIGIN", env)
    if origin:
        headers["origin"] = origin
    if csrf:
        headers["x-csrf-token"] = csrf
    return headers


def _create_or_load_session(client: httpx.Client, api_base: str, env: dict[str, str]) -> str:
    cookie_name = _env("TRAFFIC_RAG_SESSION_COOKIE_NAME", env, "__Host-traffic_rag_session")
    cookie = _env("TRAFFIC_RAG_BE12A_SESSION_COOKIE", env) or _env("TRAFFIC_RAG_BE11_SESSION_COOKIE", env)
    csrf = _env("TRAFFIC_RAG_BE12A_CSRF_TOKEN", env) or _env("TRAFFIC_RAG_BE11_CSRF_TOKEN", env)
    if cookie and csrf:
        client.cookies.set(cookie_name, cookie, domain=urlparse(api_base).hostname, path="/")
        return csrf

    token = _env("TRAFFIC_RAG_BE12A_TURNSTILE_TOKEN", env) or _env("TRAFFIC_RAG_BE11_TURNSTILE_TOKEN", env)
    if not token:
        raise SystemExit(
            "missing TRAFFIC_RAG_BE12A_SESSION_COOKIE/TRAFFIC_RAG_BE12A_CSRF_TOKEN "
            "or TRAFFIC_RAG_BE12A_TURNSTILE_TOKEN"
        )
    response = client.post(
        f"{api_base}/v1/session",
        headers={"host": _host(api_base, "TRAFFIC_RAG_API_HOST", env), "origin": _env("TRAFFIC_RAG_ALLOWED_ORIGIN", env)},
        json={"turnstile_token": token, "action": "chat_session"},
    )
    _raise_safe("create session", response)
    csrf = str(_safe_json(response).get("csrf_token") or "")
    if not csrf:
        raise SystemExit("create session returned no CSRF token")
    return csrf


def _ops_report(ops_base: str, env: dict[str, str], ops_access_jwt: str) -> dict:
    with httpx.Client(timeout=10.0, follow_redirects=False) as ops:
        report = ops.get(
            f"{ops_base}/ops/reports/summary",
            headers={
                "host": _host(ops_base, "TRAFFIC_RAG_OPS_HOST", env),
                "cf-access-jwt-assertion": ops_access_jwt,
                "accept": "application/json",
            },
        )
        _raise_safe("ops reports summary", report)
        body = _safe_json(report)
        if "summary" not in body or "retry" not in body:
            raise SystemExit("ops reports summary missing summary or retry fields")
        summary = body.get("summary")
        if not isinstance(summary, dict):
            raise SystemExit("ops reports summary field is not an object")
        _number(summary.get("questions"), field="questions")
        _number(summary.get("feedback_count"), field="feedback_count")
        return body


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--timeout-seconds", type=float, default=90.0)
    parser.add_argument("--poll-seconds", type=float, default=1.0)
    args = parser.parse_args(argv)

    env = load_env_file(args.env_file)
    default_api = f"https://{_host('https://api.invalid', 'TRAFFIC_RAG_API_HOST', env)}"
    default_ops = f"https://{_host('https://ops.invalid', 'TRAFFIC_RAG_OPS_HOST', env)}"
    api_base = _env("TRAFFIC_RAG_BE12A_API_BASE", env, default_api).rstrip("/")
    ops_base = _env("TRAFFIC_RAG_BE12A_OPS_BASE", env, default_ops).rstrip("/")
    user_a_jwt = _require_any(("TRAFFIC_RAG_BE12A_USER_A_JWT", "TRAFFIC_RAG_BE11_USER_A_JWT"), env)
    user_b_jwt = _require_any(("TRAFFIC_RAG_BE12A_USER_B_JWT", "TRAFFIC_RAG_BE11_USER_B_JWT"), env)
    ops_access_jwt = _require_any(
        ("TRAFFIC_RAG_BE12A_OPS_ACCESS_JWT", "TRAFFIC_RAG_BE12A_CF_ACCESS_JWT_ASSERTION"),
        env,
    )
    if user_a_jwt == user_b_jwt:
        raise SystemExit("BE-12A smoke requires two different user JWTs")

    trace = uuid.uuid4().hex[:12]
    prompt = f"BE-12A production smoke {trace}"
    idempotency_key = f"be12a-smoke-{trace}"
    before = _ops_report(ops_base, env, ops_access_jwt)
    before_summary = before["summary"]
    before_questions = _number(before_summary.get("questions"), field="questions")
    before_feedback = _number(before_summary.get("feedback_count"), field="feedback_count")

    with httpx.Client(timeout=10.0, follow_redirects=False) as client:
        csrf = _create_or_load_session(client, api_base, env)
        ask = client.post(
            f"{api_base}/v1/ask",
            headers={**_api_headers(api_base, env, user_a_jwt, csrf=csrf), "idempotency-key": idempotency_key},
            json={"message": prompt},
        )
        _raise_safe("ask", ask)
        ask_body = _safe_json(ask)
        request_id = str(ask_body.get("request_id") or "")
        conversation_id = str(ask_body.get("conversation_id") or "")
        if not request_id or not conversation_id:
            raise SystemExit("ask response did not include request_id and conversation_id")

        result: dict = {}
        deadline = time.monotonic() + args.timeout_seconds
        status = ""
        while time.monotonic() < deadline:
            response = client.get(
                f"{api_base}/v1/requests/{request_id}",
                headers={"host": _host(api_base, "TRAFFIC_RAG_API_HOST", env), "accept": "application/json"},
            )
            _raise_safe("request status", response)
            body = _safe_json(response)
            status = str(body.get("status") or "")
            if status in TERMINAL:
                result = body.get("result") if isinstance(body.get("result"), dict) else {}
                break
            time.sleep(args.poll_seconds)
        if status != "completed":
            raise SystemExit(f"ask did not complete successfully; terminal_status={status or 'timeout'}")
        message_id = str(result.get("assistant_message_id") or result.get("message_id") or "")
        if not message_id:
            raise SystemExit("completed result did not include assistant message id")

        feedback = client.post(
            f"{api_base}/v1/feedback",
            headers=_api_headers(api_base, env, user_a_jwt, csrf=csrf),
            json={"message_id": message_id, "rating": "like", "categories": ["helpful"]},
        )
        _raise_safe("user A feedback", feedback)

        foreign = client.post(
            f"{api_base}/v1/feedback",
            headers=_api_headers(api_base, env, user_b_jwt, csrf=csrf),
            json={"message_id": message_id, "rating": "dislike", "categories": ["incorrect"]},
        )
        if foreign.status_code < 400:
            raise SystemExit("user B feedback unexpectedly succeeded")

    after = _ops_report(ops_base, env, ops_access_jwt)
    after_summary = after["summary"]
    after_questions = _number(after_summary.get("questions"), field="questions")
    after_feedback = _number(after_summary.get("feedback_count"), field="feedback_count")
    if after_questions < before_questions + 1:
        raise SystemExit("ops reports summary did not include the smoke usage row")
    if after_feedback < before_feedback + 1:
        raise SystemExit("ops reports summary did not include the smoke feedback row")
    rendered = str(after)
    if prompt in rendered:
        raise SystemExit("ops reports summary leaked smoke prompt")

    print(f"BE-12A product smoke passed: conversation_id={conversation_id} request_id={request_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
