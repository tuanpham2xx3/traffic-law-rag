"""Evaluate answer, citation and refusal outputs against Gold Question v2."""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

from research.gold_v2 import evaluate_answer, load_cases


def load_responses(path: Path) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                rows[str(row["id"])] = row
    return rows


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"cases": 0}
    return {
        "cases": len(rows),
        "required_fact_recall": statistics.fmean(row["required_fact_recall"] for row in rows),
        "forbidden_claim_rate": statistics.fmean(row["forbidden_claim_rate"] for row in rows),
        "citation_recall": statistics.fmean(row["citation_recall"] for row in rows),
        "citation_precision": statistics.fmean(row["citation_precision"] for row in rows),
        "refusal_accuracy": statistics.fmean(1.0 if row["refusal_correct"] else 0.0 for row in rows),
    }


def run(gold_paths: list[Path], response_path: Path) -> dict[str, Any]:
    cases = load_cases(gold_paths)
    responses = load_responses(response_path)
    results: list[dict[str, Any]] = []
    missing: list[str] = []
    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_reasoning: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        response = responses.get(str(case["id"]))
        if response is None:
            missing.append(str(case["id"]))
            continue
        row = evaluate_answer(
            case,
            str(response.get("answer") or ""),
            citations=response.get("citations") or [],
            refused=response.get("refused"),
        )
        row["domain"] = case["domain"]
        row["reasoning_type"] = case["reasoning_type"]
        results.append(row)
        by_domain[case["domain"]].append(row)
        by_reasoning[case["reasoning_type"]].append(row)
    return {
        "gold_cases": len(cases),
        "evaluated_cases": len(results),
        "missing_response_ids": missing,
        "overall": summarize(results),
        "by_domain": {key: summarize(value) for key, value in sorted(by_domain.items())},
        "by_reasoning_type": {key: summarize(value) for key, value in sorted(by_reasoning.items())},
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, nargs="+", default=[Path("evals/gold/dev.yaml")])
    parser.add_argument("--responses", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = run(args.gold, args.responses)
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    print(rendered)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    return 1 if report["missing_response_ids"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

