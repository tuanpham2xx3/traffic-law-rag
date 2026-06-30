"""Production smoke for BE-11 Supabase-backed chat history.

The smoke intentionally needs two real Supabase user JWTs. It verifies:

1. user A can create a history-backed ask through the production API;
2. a second client using user A's JWT can read the same conversation/messages;
3. user B receives a not-found response for user A's conversation.

The script never prints tokens, cookies, or response bodies on failure.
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


def _api_host(api_base: str, env: dict[str, str]) -> str:
    return _env("TRAFFIC_RAG_API_HOST", env) or urlparse(api_base).netloc


def _headers(api_base: str, env: dict[str, str], jwt: str, *, csrf: str | None = None) -> dict[str, str]:
    headers = {
        "host": _api_host(api_base, env),
        "authorization": f"Bearer {jwt}",
        "accept": "application/json",
    }
    origin = _env("TRAFFIC_RAG_ALLOWED_ORIGIN", env)
    if origin:
        headers["origin"] = origin
    if csrf:
        headers["x-csrf-token"] = csrf
    return headers


def _safe_json(response: httpx.Response) -> dict:
    try:
        body = response.json()
    except ValueError:
        body = {}
    return body if isinstance(body, dict) else {}


def _raise_safe(step: str, response: httpx.Response) -> None:
    if response.status_code >= 400:
        raise SystemExit(f"{step} failed with HTTP {response.status_code}")


def _create_or_load_session(client: httpx.Client, api_base: str, env: dict[str, str]) -> tuple[str, str | None]:
    cookie_name = _env("TRAFFIC_RAG_SESSION_COOKIE_NAME", env, "__Host-traffic_rag_session")
    cookie = _env("TRAFFIC_RAG_BE11_SESSION_COOKIE", env)
    csrf = _env("TRAFFIC_RAG_BE11_CSRF_TOKEN", env)
    if cookie and csrf:
        client.cookies.set(cookie_name, cookie, domain=urlparse(api_base).hostname, path="/")
        return csrf, cookie

    token = _env("TRAFFIC_RAG_BE11_TURNSTILE_TOKEN", env)
    if not token:
        raise SystemExit(
            "missing TRAFFIC_RAG_BE11_SESSION_COOKIE/TRAFFIC_RAG_BE11_CSRF_TOKEN "
            "or TRAFFIC_RAG_BE11_TURNSTILE_TOKEN"
        )
    response = client.post(
        f"{api_base}/v1/session",
        headers={"host": _api_host(api_base, env), "origin": _env("TRAFFIC_RAG_ALLOWED_ORIGIN", env)},
        json={"turnstile_token": token, "action": "chat_session"},
    )
    _raise_safe("create session", response)
    body = _safe_json(response)
    csrf = str(body.get("csrf_token") or "")
    if not csrf:
        raise SystemExit("create session returned no CSRF token")
    return csrf, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--timeout-seconds", type=float, default=90.0)
    parser.add_argument("--poll-seconds", type=float, default=1.0)
    args = parser.parse_args(argv)

    env = load_env_file(args.env_file)
    default_api = f"https://{_api_host('https://api.invalid', env)}"
    api_base = _env("TRAFFIC_RAG_BE11_API_BASE", env, default_api).rstrip("/")
    user_a_jwt = _require("TRAFFIC_RAG_BE11_USER_A_JWT", env)
    user_b_jwt = _require("TRAFFIC_RAG_BE11_USER_B_JWT", env)
    if user_a_jwt == user_b_jwt:
        raise SystemExit("BE-11 smoke requires two different user JWTs")

    trace = uuid.uuid4().hex[:12]
    idempotency_key = f"be11-smoke-{trace}"
    prompt = f"BE-11 production smoke {trace}"

    with httpx.Client(timeout=10.0, follow_redirects=False) as client:
        csrf, _cookie = _create_or_load_session(client, api_base, env)
        ask = client.post(
            f"{api_base}/v1/ask",
            headers={
                **_headers(api_base, env, user_a_jwt, csrf=csrf),
                "idempotency-key": idempotency_key,
            },
            json={"message": prompt},
        )
        _raise_safe("ask", ask)
        ask_body = _safe_json(ask)
        request_id = str(ask_body.get("request_id") or "")
        conversation_id = str(ask_body.get("conversation_id") or "")
        if not request_id or not conversation_id:
            raise SystemExit("ask response did not include request_id and conversation_id")

        deadline = time.monotonic() + args.timeout_seconds
        status = ""
        while time.monotonic() < deadline:
            response = client.get(
                f"{api_base}/v1/requests/{request_id}",
                headers={"host": _api_host(api_base, env), "accept": "application/json"},
            )
            _raise_safe("request status", response)
            status_body = _safe_json(response)
            status = str(status_body.get("status") or "")
            if status in TERMINAL:
                break
            time.sleep(args.poll_seconds)
        if status != "completed":
            raise SystemExit(f"ask did not complete successfully; terminal_status={status or 'timeout'}")

    with httpx.Client(timeout=10.0, follow_redirects=False) as device_two:
        conversations = device_two.get(
            f"{api_base}/v1/conversations",
            headers=_headers(api_base, env, user_a_jwt),
        )
        _raise_safe("list conversations as user A", conversations)
        conv_body = _safe_json(conversations)
        ids = {str(item.get("conversation_id")) for item in conv_body.get("conversations", []) if isinstance(item, dict)}
        if conversation_id not in ids:
            raise SystemExit("conversation was not visible to user A on a second client")

        messages = device_two.get(
            f"{api_base}/v1/conversations/{conversation_id}/messages",
            headers=_headers(api_base, env, user_a_jwt),
        )
        _raise_safe("list messages as user A", messages)
        msg_body = _safe_json(messages)
        contents = [str(item.get("content") or "") for item in msg_body.get("messages", []) if isinstance(item, dict)]
        if prompt not in contents:
            raise SystemExit("user A history did not include the smoke prompt")

    with httpx.Client(timeout=10.0, follow_redirects=False) as attacker:
        leaked = attacker.get(
            f"{api_base}/v1/conversations/{conversation_id}/messages",
            headers=_headers(api_base, env, user_b_jwt),
        )
        if leaked.status_code != 404:
            raise SystemExit(f"user B isolation failed; expected 404 got HTTP {leaked.status_code}")

    print(f"BE-11 history smoke passed: conversation_id={conversation_id} request_id={request_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
