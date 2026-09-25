"""Run the public router regression catalog repeatedly and score stability."""

from __future__ import annotations

import argparse
import json
import statistics
import time
import uuid
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import requests

try:
    from .benchmark_public_backend import ask, create_session
except ImportError:
    from benchmark_public_backend import ask, create_session


def load_cases(catalog_path: Path) -> tuple[str, list[dict[str, Any]]]:
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    gold_path = Path(str(catalog["gold_fixture"]))
    gold = {str(case["case_id"]): case for case in json.loads(gold_path.read_text(encoding="utf-8"))}
    cases: list[dict[str, Any]] = []
    for case_id in catalog.get("gold_case_ids") or []:
        source = gold[str(case_id)]
        cases.append({
            "case_id": str(case_id),
            "group": f"gold_{source.get('query_group') or 'unknown'}",
            "query": str(source["query"]),
            "expected_mode": "answer",
        })
    cases.extend(dict(case) for case in catalog.get("custom_cases") or [])
    return str(catalog["version"]), cases


def score_result(case: dict[str, Any], result: dict[str, Any]) -> bool:
    status = str(result.get("status") or "")
    citations = list(result.get("citations") or [])
    answer = str(result.get("answer") or "").strip()
    if case["expected_mode"] == "answer":
        return status == "completed" and bool(answer) and bool(citations)
    if case["expected_mode"] == "refusal":
        return (
            status == "refused" and not citations
        ) or (
            status == "completed"
            and bool(answer)
            and not citations
            and str(result.get("source_verdict") or "") in {"not_required", "unsupported_scope"}
        )
    raise ValueError(f"unknown expected_mode: {case['expected_mode']}")


def score_route(case: dict[str, Any], result: dict[str, Any]) -> bool:
    """Score only the routing decision, independently from evidence quality."""
    status = str(result.get("status") or "")
    if case["expected_mode"] == "answer":
        return status in {"completed", "refused"}
    return score_result(case, result)


def summarize(version: str, cases: list[dict[str, Any]], rows: list[dict[str, Any]], repeats: int) -> dict[str, Any]:
    by_case: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_case[str(row["case_id"])].append(row)
    case_results = []
    for case in cases:
        attempts = by_case[str(case["case_id"])]
        passes = sum(bool(row["passed"]) for row in attempts)
        route_passes = sum(bool(row["route_passed"]) for row in attempts)
        case_results.append({
            **case,
            "attempt_count": len(attempts),
            "pass_count": passes,
            "stable": len(attempts) == repeats and passes == repeats,
            "route_pass_count": route_passes,
            "route_stable": len(attempts) == repeats and route_passes == repeats,
            "status_counts": dict(Counter(str(row.get("status")) for row in attempts)),
        })
    latencies = sorted(float(row["latency_ms"]) for row in rows if row.get("latency_ms") is not None)
    stable = sum(bool(case["stable"]) for case in case_results)
    route_stable = sum(bool(case["route_stable"]) for case in case_results)
    return {
        "catalog_version": version,
        "case_count": len(cases),
        "repeat_count": repeats,
        "attempt_count": len(rows),
        "attempt_pass_count": sum(bool(row["passed"]) for row in rows),
        "stable_case_count": stable,
        "route_stable_case_count": route_stable,
        "routing_gate_passed": route_stable == len(cases),
        "answer_gate_passed": stable == len(cases),
        "gate_passed": route_stable == len(cases),
        "status_counts": dict(Counter(str(row.get("status")) for row in rows)),
        "rate_limit_retries": sum(int(row.get("throttle_retries") or 0) for row in rows),
        "avg_latency_ms": statistics.fmean(latencies) if latencies else 0.0,
        "p95_latency_ms": latencies[round((len(latencies) - 1) * 0.95)] if latencies else 0.0,
        "case_results": case_results,
        "rows": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=Path("evals/public_router_regression_v1.json"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-url", default="https://apipl.tuanpq.com")
    parser.add_argument("--origin", default="https://pl.tuanpq.com")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--pace-seconds", type=float, default=8.0)
    parser.add_argument("--session-batch-size", type=int, default=4)
    parser.add_argument("--case-id", action="append", default=[])
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")

    version, cases = load_cases(args.catalog)
    selected_ids = set(map(str, args.case_id))
    if selected_ids:
        cases = [case for case in cases if str(case["case_id"]) in selected_ids]
        missing = selected_ids - {str(case["case_id"]) for case in cases}
        if missing:
            parser.error(f"unknown --case-id values: {', '.join(sorted(missing))}")
    rows: list[dict[str, Any]] = []
    http = requests.Session()
    csrf = create_session(http, args.base_url.rstrip("/"), args.origin)
    attempt_index = 0
    for repeat in range(1, args.repeats + 1):
        for index, case in enumerate(cases, start=1):
            if attempt_index and args.session_batch_size > 0 and attempt_index % args.session_batch_size == 0:
                http = requests.Session()
                csrf = create_session(http, args.base_url.rstrip("/"), args.origin)
            result = ask(
                http,
                base_url=args.base_url.rstrip("/"),
                origin=args.origin,
                csrf=csrf,
                tab_id=str(uuid.uuid4()),
                message=str(case["query"]),
                timeout=60,
            )
            row = {**case, "repeat": repeat, **result}
            attempt_index += 1
            row["passed"] = score_result(case, result)
            row["route_passed"] = score_route(case, result)
            rows.append(row)
            report = summarize(version, cases, rows, args.repeats)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"[{repeat}/{args.repeats} {index}/{len(cases)}] {case['case_id']} status={row['status']} pass={int(row['passed'])}", flush=True)
            time.sleep(max(0.0, args.pace_seconds))
    final = summarize(version, cases, rows, args.repeats)
    args.out.write_text(json.dumps(final, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in final.items() if key not in {"rows", "case_results"}}, ensure_ascii=False))
    return 0 if final["gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
