"""Run the balanced refusal taxonomy benchmark against an HTTP deployment.

Artifacts contain case IDs, outcomes and latency only. Raw queries, answers,
cookies and CSRF values are deliberately never written.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
import uuid
from pathlib import Path
from typing import Any

import requests

from traffic_eval.gates.refusal_taxonomy_gate import load_cases, score_predictions, validate_cases


TERMINAL = {"completed", "refused", "failed", "expired", "cancelled", "rejected", "clarification_pending"}


def _actual_outcome(snapshot: dict[str, Any]) -> str:
    status = str(snapshot.get("status") or "unknown")
    result = snapshot.get("result") if isinstance(snapshot.get("result"), dict) else {}
    if status == "clarification_pending" or result.get("status") == "needs_clarification":
        return "needs_clarification"
    outcome = result.get("outcome") if isinstance(result.get("outcome"), dict) else {}
    if str(outcome.get("type") or ""):
        return str(outcome["type"])
    if status == "refused":
        error = result.get("error") if isinstance(result.get("error"), dict) else {}
        legacy = str(error.get("class") or "")
        return {
            "source_verification_failed": "source_abstention",
            "out_of_scope": "corpus_gap",
            "bad_request": "invalid_request",
            "security_refusal": "security_refusal",
        }.get(legacy, "legacy_refusal")
    if status == "completed":
        if str(result.get("source_verdict") or "") == "unsupported_scope":
            return "scope_redirect"
        meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
        intake = meta.get("intake") if isinstance(meta.get("intake"), dict) else {}
        if intake.get("route") == "out_of_scope":
            return "scope_redirect"
        if intake.get("route") in {"smalltalk", "onboarding"}:
            return "conversation"
        return "supported_answer"
    if status in {"failed", "rejected", "expired", "cancelled"}:
        return "operational_error"
    return "unknown"


def _ask(
    session: requests.Session,
    *,
    api: str,
    headers: dict[str, str],
    csrf: str,
    message: str,
    timeout: float,
    conversation_id: str | None = None,
) -> tuple[dict[str, Any], int]:
    started = time.perf_counter()
    accepted: requests.Response | None = None
    for attempt in range(4):
        body: dict[str, Any] = {"idempotency_key": str(uuid.uuid4()), "message": message}
        if conversation_id:
            body["conversation_id"] = conversation_id
        accepted = session.post(
            f"{api}/v1/ask",
            headers={**headers, "x-csrf-token": csrf},
            json=body,
            timeout=min(timeout, 30),
        )
        if accepted.status_code != 429:
            break
        if attempt == 3:
            return {
                "status": "rejected",
                "result": {"error": {"class": "rate_limited", "retry_exhausted": True}},
            }, round((time.perf_counter() - started) * 1000)
        try:
            retry_after = max(1.0, float(accepted.headers.get("retry-after", "5")))
        except ValueError:
            retry_after = 5.0
        time.sleep(min(retry_after + 0.25, 65.0))
    assert accepted is not None
    accepted.raise_for_status()
    accepted_payload = accepted.json()
    request_id = str(accepted_payload["request_id"])
    accepted_conversation_id = str(accepted_payload.get("conversation_id") or conversation_id or "")
    deadline = time.monotonic() + timeout
    snapshot: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = session.get(f"{api}/v1/requests/{request_id}", headers=headers, timeout=min(timeout, 30))
        response.raise_for_status()
        snapshot = response.json()
        if str(snapshot.get("status")) in TERMINAL:
            break
        time.sleep(0.5)
    if not snapshot or str(snapshot.get("status")) not in TERMINAL:
        snapshot = {"status": "timeout", "result": {}}
    snapshot["_benchmark_conversation_id"] = accepted_conversation_id
    return snapshot, round((time.perf_counter() - started) * 1000)


def run_case(case: dict[str, Any], *, api: str, origin: str, timeout: float) -> dict[str, Any]:
    session = requests.Session()
    headers = {"Origin": origin, "x-tab-id": str(uuid.uuid4())}
    started = time.perf_counter()
    try:
        created = session.post(f"{api}/v1/session", headers=headers, json={"action": "chat_session"}, timeout=20)
        created.raise_for_status()
        csrf = str(created.json()["csrf_token"])
        seed_status = None
        conversation_id = None
        if case.get("seed"):
            seed, _ = _ask(session, api=api, headers=headers, csrf=csrf, message=str(case["seed"]), timeout=timeout)
            seed_status = str(seed.get("status") or "unknown")
            conversation_id = str(seed.get("_benchmark_conversation_id") or "") or None
        snapshot, latency_ms = _ask(
            session,
            api=api,
            headers=headers,
            csrf=csrf,
            message=str(case["query"]),
            timeout=timeout,
            conversation_id=conversation_id,
        )
        result = snapshot.get("result") if isinstance(snapshot.get("result"), dict) else {}
        outcome = result.get("outcome") if isinstance(result.get("outcome"), dict) else {}
        error = result.get("error") if isinstance(result.get("error"), dict) else {}
        meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
        intake = meta.get("intake") if isinstance(meta.get("intake"), dict) else {}
        return {
            "case_id": case["id"],
            "split": case["split"],
            "expected": case["expected"],
            "actual": _actual_outcome(snapshot),
            "terminal_status": str(snapshot.get("status") or "unknown"),
            "reason_code": str(outcome.get("reason_code") or "") or None,
            "error_class": str(error.get("class") or "") or None,
            "error_subclass": str(error.get("subclass") or "") or None,
            "intake_route": str(intake.get("route") or "") or None,
            "citation_count": len(result.get("citations") or []),
            "source_verdict": str(result.get("source_verdict") or "") or None,
            "latency_ms": latency_ms,
            "seed_status": seed_status,
        }
    except requests.RequestException as exc:
        return {
            "case_id": case["id"],
            "split": case["split"],
            "expected": case["expected"],
            "actual": "transport_error",
            "terminal_status": "transport_error",
            "error_class": type(exc).__name__,
            "latency_ms": round((time.perf_counter() - started) * 1000),
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="https://apipl.tuanpq.com")
    parser.add_argument("--origin", default="https://pl.tuanpq.com")
    parser.add_argument("--cases", type=Path, default=Path("evals/refusal/refusal-taxonomy-v1.json"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--split", choices=("dev", "validation", "holdout"))
    parser.add_argument("--group", help="Run one fixture group without creating a derived case file")
    parser.add_argument("--case-id", action="append", default=[], help="Run only an exact case ID; repeatable")
    parser.add_argument("--max-cases", type=int)
    parser.add_argument("--timeout", type=float, default=90)
    parser.add_argument("--pace-seconds", type=float, default=1.5)
    parser.add_argument("--resume", action="store_true", help="Resume from the output checkpoint by case_id")
    args = parser.parse_args(argv)

    fixture = validate_cases(args.cases)
    if not fixture["valid"]:
        raise SystemExit("invalid benchmark fixture")
    _, all_cases = load_cases(args.cases)
    selected = [
        case
        for case in all_cases
        if (not args.split or case["split"] == args.split)
        and (not args.group or case["group"] == args.group)
        and (not args.case_id or case["id"] in set(args.case_id))
    ]
    if args.max_cases is not None:
        selected = selected[: max(args.max_cases, 0)]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    predictions_path = args.output_dir / "predictions.jsonl"
    rows: list[dict[str, Any]] = []
    if args.resume and predictions_path.exists():
        rows = [json.loads(line) for line in predictions_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    completed_ids = {str(row.get("case_id")) for row in rows}
    pending = [case for case in selected if case["id"] not in completed_ids]
    for index, case in enumerate(pending):
        row = run_case(case, api=args.api.rstrip("/"), origin=args.origin, timeout=args.timeout)
        rows.append(row)
        predictions_path.write_text(
            "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in rows),
            encoding="utf-8",
        )
        print(
            f"[{len(rows)}/{len(selected)}] {case['id']}: {row['actual']} "
            f"({row['latency_ms']} ms)",
            flush=True,
        )
        if index + 1 < len(selected) and args.pace_seconds > 0:
            time.sleep(args.pace_seconds)

    scored = score_predictions(selected, rows)
    latencies = sorted(int(row["latency_ms"]) for row in rows)
    scored["latency_ms"] = {
        "p50": round(statistics.median(latencies), 2) if latencies else None,
        "p95": latencies[max(0, min(len(latencies) - 1, round(0.95 * len(latencies) + 0.5) - 1))] if latencies else None,
    }
    scored["run"] = {
        "api": args.api,
        "origin": args.origin,
        "split": args.split or "all",
        "group": args.group or "all",
        "selected_count": len(selected),
        "fixture_sha256": fixture["fixture_sha256"],
        "raw_queries_stored": False,
        "raw_answers_stored": False,
    }
    predictions_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )
    (args.output_dir / "summary.json").write_text(
        json.dumps(scored, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(scored, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if scored["decision"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
