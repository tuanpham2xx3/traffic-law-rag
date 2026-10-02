"""Score live browser results with the canonical Gold v2 evaluator."""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

from traffic_eval.gold_v2.core import evaluate_answer, load_cases

from export_live_gold_playwright_cases import ALLOWED_SOURCES, PINNED


TERMINAL = {"completed", "refused", "failed", "expired", "cancelled", "rejected"}


def _legal_unit_id(citation_id: str) -> str:
    """Return the stable legal-unit part of a corpus chunk ID.

    Chunk sequence suffixes are build artefacts and the cleaned corpus splits
    the two-part traffic-safety law into ``-P1``/``-P2`` documents.  Neither
    changes the cited article/clause/point.  Live evaluation therefore compares
    the legal unit, while still requiring an exact document + location match.
    """
    parts = str(citation_id or "").split("::")
    if len(parts) < 2:
        return str(citation_id or "")
    doc_id = re.sub(r"-P[12]$", "", parts[0], flags=re.IGNORECASE)
    location = parts[1:]
    if location and re.fullmatch(r"\d{4,}", location[-1]):
        location = location[:-1]
    return "::".join((doc_id, *location))


def _citation_metrics(case: dict, citations: list[str]) -> tuple[float, float]:
    expected = {_legal_unit_id(item) for item in case.get("expected_citations") or []}
    actual = {_legal_unit_id(item) for item in citations}
    overlap = expected & actual
    recall = len(overlap) / len(expected) if expected else 1.0
    precision = len(overlap) / len(actual) if actual else (1.0 if not expected else 0.0)
    return recall, precision


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[rank]


def score(results_path: Path, output_dir: Path) -> dict:
    gold = {case["id"]: case for case in load_cases(ALLOWED_SOURCES) if case["id"] in PINNED}
    rows = [json.loads(line) for line in results_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_id = {row.get("caseId"): row for row in rows}
    scored = []
    failures = []

    for case_id in PINNED:
        live = by_id.get(case_id, {})
        status = str(live.get("status") or "")
        answer = str(live.get("answer") or "")
        citations = [str(item) for item in (live.get("citationIds") or [])]
        metrics = evaluate_answer(gold[case_id], answer, citations=citations, refused=status == "refused")
        # Gold was approved against an earlier chunk build.  Score citations by
        # stable legal-unit identity, not the build-local sequence suffix.
        metrics["citation_recall"], metrics["citation_precision"] = _citation_metrics(gold[case_id], citations)
        terminal = status in TERMINAL
        blank_success = status == "completed" and not answer.strip()
        unresolved = list(live.get("unresolvedCitationIds") or [])
        outside_pack = list(live.get("outsideEvidencePackCitationIds") or [])
        hard = []
        if not terminal:
            hard.append("no_terminal_state")
        if blank_success:
            hard.append("blank_successful_answer")
        if live.get("composerDisabled") is True:
            hard.append("composer_stuck_disabled")
        if not gold[case_id]["answerable"] and not metrics["refusal_correct"]:
            hard.append("refusal_incorrect")
        if metrics["forbidden_claim_rate"] > 0:
            hard.append("forbidden_claim")
        if unresolved:
            hard.append("unresolved_citation")
        if outside_pack:
            hard.append("citation_outside_evidence_pack")
        if live.get("skeletonCount", 0):
            hard.append("orphaned_skeleton")
        if live.get("stopButtonVisible") is True:
            hard.append("request_controls_stuck")
        if gold[case_id]["answerable"] and metrics["required_fact_recall"] < 0.5:
            hard.append("fact_recall_below_0_50")
        combined = {**live, **metrics, "hardFailures": hard}
        scored.append(combined)
        if hard or live.get("error"):
            failures.append({"caseId": case_id, "layer": live.get("failureLayer", "unknown"), "reasons": hard, "error": live.get("error")})

    fact = _mean([row["required_fact_recall"] for row in scored if gold[row["case_id"]]["answerable"]])
    citation_recall = _mean([row["citation_recall"] for row in scored if gold[row["case_id"]]["answerable"]])
    citation_precision = _mean([row["citation_precision"] for row in scored if gold[row["case_id"]]["answerable"]])
    refusal_ok = sum(row["refusal_correct"] for row in scored if not gold[row["case_id"]]["answerable"])
    success = sum(
        row.get("status") == ("completed" if gold[row["case_id"]]["answerable"] else "refused")
        for row in scored
    ) / len(PINNED)
    latencies = [float(row.get("terminalMs") or 0) for row in scored if row.get("terminalMs") is not None]
    hard_failure_count = sum(len(row["hardFailures"]) for row in scored)
    soft_misses = []
    if fact < 0.85:
        soft_misses.append("aggregate_fact_recall")
    if citation_recall < 0.80:
        soft_misses.append("aggregate_citation_recall")
    if citation_precision < 0.90:
        soft_misses.append("aggregate_citation_precision")
    if success < 0.93:
        soft_misses.append("successful_answer_or_refusal_rate")
    p95 = _percentile(latencies, 0.95)
    if p95 > 30_000:
        soft_misses.append("terminal_latency_p95")

    decision = "FAIL" if hard_failure_count else ("PASS_WITH_REVIEW" if soft_misses else "PASS")
    summary = {
        "decision": decision,
        "caseCount": len(scored),
        "terminalCount": sum(row.get("status") in TERMINAL for row in scored),
        "requiredFactRecall": fact,
        "citationRecall": citation_recall,
        "citationPrecision": citation_precision,
        "refusalCorrect": refusal_ok,
        "refusalTotal": 3,
        "successfulAnswerOrRefusalRate": success,
        "latencyP50Ms": _percentile(latencies, 0.50),
        "latencyP95Ms": p95,
        "hardFailureCount": hard_failure_count,
        "softMisses": soft_misses,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "gold-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output_dir / "gold-scored.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in scored), encoding="utf-8")
    (output_dir / "failures.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in failures), encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    summary = score(args.results, args.output_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["decision"] != "FAIL" else 1


if __name__ == "__main__":
    raise SystemExit(main())
