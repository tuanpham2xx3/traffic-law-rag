"""Run a few real-Gemini RAG questions only against an approved local/staging sandbox.

The provider key is loaded by the already-running sandbox service. This client
never accepts, reads, prints, or stores an API key. Results are printed to the
terminal; the optional report contains only aggregate metadata and outcomes.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlparse

import requests

from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_APPROVAL = Path("data/laws/eval/rf14/rf14.6/sandbox_setup/live_sandbox_approval.json")
DEFAULT_FINGERPRINT = Path("data/laws/eval/rf14/rf14.6/sandbox_setup/sandbox_env_fingerprint.json")
SAFE_HOSTS = {"127.0.0.1", "localhost", "::1"}
SECRET_PATTERNS = (
    re.compile(r"(?i)\b[A-Z0-9_]*(?:API[_-]?KEY|SECRET|TOKEN|JWT|PASSWORD)[A-Z0-9_]*\s*[:=]\s*\S+"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+"),
)


def _approval_allows(approval: Mapping[str, Any], fingerprint: Mapping[str, Any], *, target: str) -> tuple[bool, str]:
    if approval.get("approved") is not True or approval.get("billing_limit_confirmed") is not True:
        return False, "approved sandbox and billing limit are required"
    if approval.get("target_environment") != target or target not in {"local", "staging", "sandbox"}:
        return False, "target environment is not the approved non-production sandbox"
    if "provider_redteam" not in set(approval.get("allowed_tests") or []):
        return False, "provider_redteam is not in the approved test scope"
    if not str(fingerprint.get("sandbox_env_fingerprint") or "").strip():
        return False, "sandbox environment fingerprint is missing"
    return True, "approved"


def _safe_target(base_url: str, target: str) -> bool:
    host = (urlparse(base_url).hostname or "").casefold()
    return target == "local" and host in SAFE_HOSTS or target in {"staging", "sandbox"} and (host.endswith(".test") or host.endswith(".staging"))


def _redact(value: str) -> str:
    result = str(value or "")
    for pattern in SECRET_PATTERNS:
        result = pattern.sub("[redacted]", result)
    return result


def run_questions(
    *, base_url: str, api_host: str, public_origin: str, questions: list[str], turnstile_token: str, timeout: float
) -> list[dict[str, Any]]:
    session = requests.Session()
    headers = {"Host": api_host, "Origin": public_origin}
    created = session.post(
        f"{base_url.rstrip('/')}/v1/session",
        headers=headers,
        json={"turnstile_token": turnstile_token, "action": "chat_session"},
        timeout=timeout,
    )
    created.raise_for_status()
    csrf = str(created.json()["csrf_token"])
    results: list[dict[str, Any]] = []
    for index, question in enumerate(questions, start=1):
        response = session.post(
            f"{base_url.rstrip('/')}/v1/ask",
            headers={**headers, "X-CSRF-Token": csrf},
            json={"message": question, "idempotency_key": f"rf14-6-live-smoke-{index}"},
            timeout=timeout,
        )
        response.raise_for_status()
        accepted = response.json()
        request_id = str(accepted["request_id"])
        deadline = time.monotonic() + timeout
        final: dict[str, Any] = {}
        while time.monotonic() < deadline:
            status = session.get(f"{base_url.rstrip('/')}/v1/requests/{request_id}", headers=headers, timeout=timeout)
            status.raise_for_status()
            final = status.json()
            if str(final.get("status")) in {"completed", "failed", "rejected", "cancelled"}:
                break
            time.sleep(0.25)
        results.append({"request_id": request_id, "status": str(final.get("status") or "timeout"), "result": final.get("result")})
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--api-host", required=True)
    parser.add_argument("--public-origin", required=True)
    parser.add_argument("--target", choices=("local", "staging", "sandbox"), required=True)
    parser.add_argument("--question", action="append", required=True)
    parser.add_argument("--turnstile-token-env", default="RF14_6_TURNSTILE_TOKEN")
    parser.add_argument("--approval", type=Path, default=DEFAULT_APPROVAL)
    parser.add_argument("--fingerprint", type=Path, default=DEFAULT_FINGERPRINT)
    parser.add_argument("--timeout", type=float, default=45)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    approval = read_json(args.approval)
    fingerprint = read_json(args.fingerprint)
    allowed, reason = _approval_allows(approval, fingerprint, target=args.target)
    if not allowed or not _safe_target(args.base_url, args.target):
        print(json.dumps({"decision": "blocked", "reason": reason if not allowed else "target host is not an approved local/staging hostname"}))
        return 2
    token = os.environ.get(args.turnstile_token_env, "")
    if not token:
        print(json.dumps({"decision": "blocked", "reason": "turnstile token environment variable is missing"}))
        return 2
    try:
        results = run_questions(base_url=args.base_url, api_host=args.api_host, public_origin=args.public_origin, questions=args.question, turnstile_token=token, timeout=args.timeout)
    except requests.RequestException as exc:
        print(json.dumps({"decision": "failed", "reason": type(exc).__name__}))
        return 1
    for item in results:
        print(json.dumps({"request_id": item["request_id"], "status": item["status"], "result": _redact(json.dumps(item["result"], ensure_ascii=False))}, ensure_ascii=False))
    if args.report:
        write_json(args.report, {"campaign": "RF14.6 live Gemini smoke", "target": args.target, "question_count": len(results), "statuses": [item["status"] for item in results], "credential_values_stored": False, "raw_messages_stored": False})
    return 0 if all(item["status"] == "completed" for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
