"""Run the reviewed Gold-150 set through the deployed public chat API."""

from __future__ import annotations

import argparse
import json
import re
import statistics
import time
import unicodedata
import uuid
from pathlib import Path
from typing import Any

import requests

try:
    from .benchmark_public_backend import ask, create_session
except ImportError:  # Direct script execution.
    from benchmark_public_backend import ask, create_session


def evaluation_mode(case: dict[str, Any]) -> str:
    """Resolve legacy refusal labels against the reviewed conditional answer."""
    if not bool(case.get("expected_refusal")):
        return "answer"
    if case.get("expected_citations") or case.get("expected_required_facts") or str(case.get("expected_answer") or "").strip():
        return "conditional_answer"
    return "strict_refusal"


def score_result(case: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    mode = evaluation_mode(case)
    status = str(result.get("status") or "")
    citations = [str(item) for item in result.get("citations") or []]
    expected = [str(item) for item in case.get("expected_citations") or []]
    actual_locations = {_location(item) for item in citations}
    expected_locations = {_location(item) for item in expected}
    response_success = status == "completed" and bool(result.get("answer")) and bool(citations)
    facts = [str(item) for item in case.get("expected_required_facts") or []]
    covered_facts = [fact for fact in facts if _fact_covered(str(result.get("answer") or ""), fact)]
    if mode == "strict_refusal":
        outcome_pass = status in {"refused", "clarification_pending"} and not citations
        citation_any_hit = True
        citation_all_hit = True
    else:
        citation_any_hit = bool(actual_locations & expected_locations)
        citation_all_hit = bool(expected_locations) and expected_locations <= actual_locations
        outcome_pass = response_success and (citation_any_hit if expected_locations else True)
    return {
        "evaluation_mode": mode,
        "response_success": response_success,
        "outcome_pass": outcome_pass,
        "citation_any_hit": citation_any_hit,
        "citation_all_hit": citation_all_hit,
        "required_fact_coverage": len(covered_facts) / len(facts) if facts else 1.0,
        "covered_required_fact_count": len(covered_facts),
        "required_fact_count": len(facts),
    }


def _fact_tokens(value: str) -> set[str]:
    decomposed = unicodedata.normalize("NFD", str(value).lower())
    folded = "".join(char for char in decomposed if unicodedata.category(char) != "Mn").replace("đ", "d")
    return {token for token in re.findall(r"[a-z0-9]+", folded) if len(token) >= 2 or token.isdigit()}


def _fact_covered(answer: str, fact: str) -> bool:
    fact_tokens = _fact_tokens(fact)
    if not fact_tokens:
        return True
    return len(fact_tokens & _fact_tokens(answer)) / len(fact_tokens) >= 0.90


def _location(chunk_id: str) -> str:
    parts = str(chunk_id).split("::")
    if len(parts) < 2:
        return str(chunk_id)
    doc_id = parts[0]
    if doc_id.endswith("-P1") or doc_id.endswith("-P2"):
        doc_id = doc_id[:-3]
    location = parts[1:-1] if parts[-1].isdigit() else parts[1:]
    return "::".join((doc_id, *location))


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))
    return ordered[index]


def summarize_scores(rows: list[dict[str, Any]]) -> dict[str, Any]:
    answer_rows = [row for row in rows if row.get("evaluation_mode") != "strict_refusal"]
    covered = sum(int(row.get("covered_required_fact_count") or 0) for row in answer_rows)
    required = sum(int(row.get("required_fact_count") or 0) for row in answer_rows)
    return {
        "response_success": sum(bool(row.get("response_success")) for row in answer_rows),
        "outcome_pass": sum(bool(row.get("outcome_pass")) for row in rows),
        "citation_any_hit": sum(bool(row.get("citation_any_hit")) for row in answer_rows),
        "citation_all_hit": sum(bool(row.get("citation_all_hit")) for row in answer_rows),
        "covered_required_fact_count": covered,
        "required_fact_count": required,
        "required_fact_coverage": covered / required if required else 1.0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-url", default="https://apipl.tuanpq.com")
    parser.add_argument("--origin", default="https://pl.tuanpq.com")
    parser.add_argument("--pace-seconds", type=float, default=8.0)
    parser.add_argument("--session-batch-size", type=int, default=4)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--max-cases", type=int)
    parser.add_argument("--case-id", action="append", default=[], help="Run only selected Gold case IDs.")
    args = parser.parse_args()

    cases = json.loads(args.fixture.read_text(encoding="utf-8"))
    selected_ids = set(map(str, args.case_id))
    if selected_ids:
        cases = [case for case in cases if str(case["case_id"]) in selected_ids]
        missing_ids = selected_ids - {str(case["case_id"]) for case in cases}
        if missing_ids:
            parser.error(f"unknown --case-id values: {', '.join(sorted(missing_ids))}")
    if args.max_cases:
        cases = cases[: args.max_cases]
    rows: list[dict[str, Any]] = []
    if args.resume and args.out.is_file():
        rows = list(json.loads(args.out.read_text(encoding="utf-8")).get("rows") or [])
    completed = {str(row.get("case_id")) for row in rows}
    pending = [case for case in cases if str(case["case_id"]) not in completed]
    http = requests.Session()
    csrf = create_session(http, args.base_url.rstrip("/"), args.origin)
    tab_id = str(uuid.uuid4())

    def checkpoint(incomplete: bool) -> None:
        latencies = [float(row["latency_ms"]) for row in rows if row.get("latency_ms") is not None]
        score_summary = summarize_scores(rows)
        payload = {
            "base_url": args.base_url,
            "fixture": str(args.fixture),
            "case_count": len(cases),
            "completed_count": len(rows),
            "incomplete": incomplete,
            **score_summary,
            "answer_case_count": sum(row.get("evaluation_mode") != "strict_refusal" for row in rows),
            "strict_refusal_case_count": sum(row.get("evaluation_mode") == "strict_refusal" for row in rows),
            "rate_limit_retries": sum(int(row.get("throttle_retries") or 0) for row in rows),
            "avg_latency_ms": statistics.fmean(latencies) if latencies else 0.0,
            "p50_latency_ms": _percentile(latencies, 0.50),
            "p95_latency_ms": _percentile(latencies, 0.95),
            "rows": rows,
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for index, case in enumerate(pending):
        if index and args.session_batch_size > 0 and index % args.session_batch_size == 0:
            http = requests.Session()
            csrf = create_session(http, args.base_url.rstrip("/"), args.origin)
            tab_id = str(uuid.uuid4())
        result = ask(
            http,
            base_url=args.base_url.rstrip("/"),
            origin=args.origin,
            csrf=csrf,
            tab_id=tab_id,
            message=str(case["query"]),
            timeout=60,
        )
        status = str(result.get("status") or "")
        citations = [str(item) for item in result.get("citations") or []]
        expected = [str(item) for item in case.get("expected_citations") or []]
        scores = score_result(case, result)
        row = {
            "case_id": case["case_id"],
            "query_group": case.get("query_group"),
            "query": case["query"],
            "expected_refusal": bool(case.get("expected_refusal")),
            "expected_citations": expected,
            **result,
            **scores,
        }
        rows.append(row)
        checkpoint(True)
        print(
            f"[{len(rows)}/{len(cases)}] {case['case_id']} status={status} "
            f"outcome={int(row['outcome_pass'])} any={int(row['citation_any_hit'])} all={int(row['citation_all_hit'])}",
            flush=True,
        )
        time.sleep(max(0.0, args.pace_seconds))

    checkpoint(False)
    final = json.loads(args.out.read_text(encoding="utf-8"))
    print(json.dumps({key: value for key, value in final.items() if key != "rows"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
