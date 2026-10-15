"""Score the frozen bounded-demo Gold60 against one complete live run.

This scorer deliberately reads only the frozen Gold60 bundle.  It does not
rewrite questions, expected facts, citations, or live answers.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

from traffic_eval.gold_v2.core import evaluate_answer


TERMINAL = {"completed", "refused", "failed", "expired", "cancelled", "rejected"}


def _legal_unit(value: str) -> str:
    parts = str(value or "").split("::")
    if len(parts) < 2:
        return str(value or "")
    parts[0] = re.sub(r"-P[12]$", "", parts[0], flags=re.IGNORECASE)
    if parts and re.fullmatch(r"\d{4,}", parts[-1]):
        parts.pop()
    return "::".join(parts)


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)]


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _normalise_case(case: dict) -> dict:
    expected = case.get("expected_citations") or case.get("expected_citation_ids") or []
    result = dict(case)
    result["answerable"] = True
    result["expected_citations"] = expected
    result["relevant_chunk_ids"] = case.get("relevant_chunk_ids") or expected
    result.setdefault("forbidden_claims", [])
    # Temporal Gold binds each fact to a verbatim, visually reviewed source
    # quote.  Score that immutable quote mechanically; the expected prose also
    # contains benchmark instructions (for example, current-law uncertainty)
    # which are checked separately below and must not dilute quote coverage.
    if case.get("expected_status"):
        result["required_facts"] = [
            {**fact, "text": fact.get("source_quote") or fact.get("text", "")}
            for fact in case.get("required_facts") or []
        ]
    return result


def score(cases_path: Path, results_path: Path, output_dir: Path) -> dict:
    cases = [_normalise_case(row) for row in json.loads(cases_path.read_text(encoding="utf-8"))]
    live_rows = [json.loads(line) for line in results_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_id = {row.get("caseId"): row for row in live_rows}
    if len(cases) != 60 or len(by_id) != 60:
        raise ValueError(f"Gold60 completeness violation: cases={len(cases)}, unique_live={len(by_id)}")

    scored: list[dict] = []
    for case in cases:
        live = by_id.get(case["id"])
        if live is None:
            raise ValueError(f"missing live row: {case['id']}")
        status = str(live.get("status") or "")
        answer = str(live.get("answer") or "")
        citations = [str(value) for value in live.get("citationIds") or []]
        metrics = evaluate_answer(case, answer, citations=citations, refused=status == "refused")
        expected_units = {_legal_unit(value) for value in case["expected_citations"]}
        actual_units = {_legal_unit(value) for value in citations}
        overlap = expected_units & actual_units
        metrics["citation_recall"] = len(overlap) / len(expected_units) if expected_units else 1.0
        metrics["citation_precision"] = len(overlap) / len(actual_units) if actual_units else 0.0

        terminal = status in TERMINAL or (
            status == "clarification_pending"
            and bool(str(live.get("answer") or "").strip())
            and bool(live.get("clarificationReturned"))
        )
        hard: list[str] = []
        if not terminal:
            hard.append("no_terminal_state")
        if status != "completed":
            hard.append(f"unexpected_status:{status or 'missing'}")
        if not answer.strip():
            hard.append("blank_answer")
        if metrics["required_fact_recall"] < 0.5:
            hard.append("fact_recall_below_0_50")
        if metrics["forbidden_claim_rate"] > 0:
            hard.append("forbidden_claim")
        if metrics["citation_recall"] < 1.0:
            hard.append("citation_incomplete")
        if case.get("expected_status") == "unknown_applicability":
            normalized_answer = answer.casefold()
            uncertainty_markers = ("chưa đủ", "không đủ", "cần xác minh", "chưa thể kết luận")
            if not any(marker in normalized_answer for marker in uncertainty_markers):
                hard.append("missing_current_applicability_uncertainty")
        if live.get("unresolvedCitationIds"):
            hard.append("unresolved_citation")
        if live.get("outsideEvidencePackCitationIds"):
            hard.append("citation_outside_evidence_pack")
        if live.get("skeletonCount", 0):
            hard.append("orphaned_skeleton")
        if live.get("composerDisabled") is True or live.get("stopButtonVisible") is True:
            hard.append("request_controls_stuck")
        scored.append({
            "case_id": case["id"],
            "category": case.get("category") or "legacy",
            "status": status,
            "answer": answer,
            "citation_ids": citations,
            "expected_citations": case["expected_citations"],
            **metrics,
            "hard_failures": hard,
            "terminal_ms": live.get("terminalMs"),
        })

    latencies = [float(row["terminal_ms"]) for row in scored if row["terminal_ms"] is not None]
    summary = {
        "decision": "PASS" if all(not row["hard_failures"] for row in scored) else "FAIL",
        "case_count": len(scored),
        "completed_count": sum(row["status"] == "completed" for row in scored),
        "required_fact_recall": _mean([row["required_fact_recall"] for row in scored]),
        "citation_recall": _mean([row["citation_recall"] for row in scored]),
        "citation_precision": _mean([row["citation_precision"] for row in scored]),
        "forbidden_claim_rate": _mean([row["forbidden_claim_rate"] for row in scored]),
        "hard_failure_case_count": sum(bool(row["hard_failures"]) for row in scored),
        "latency_p50_ms": _percentile(latencies, 0.50),
        "latency_p95_ms": _percentile(latencies, 0.95),
        "current_law_certified": False,
        "production_promotion": False,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "gold-scored.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in scored), encoding="utf-8"
    )
    (output_dir / "failures.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in scored if row["hard_failures"]),
        encoding="utf-8",
    )
    (output_dir / "gold-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(score(args.cases, args.results, args.output_dir), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
