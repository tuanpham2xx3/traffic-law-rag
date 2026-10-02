"""Deterministic Gold-v2 gate for the RF15 legal-candidate route."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from traffic_eval.gold_v2.core import load_cases
from traffic_rag.query_understanding.rf15_multi_planner import build_legal_answer_plan
from traffic_rag.query_understanding.rf15_planner import extract_situation, plan_situation
from traffic_rag.query_understanding.rf15_scope_policy import classify_legal_scope
from traffic_rag.runtime.legal_candidate_gate import (
    evaluate_legal_candidate_gate,
    verify_legal_candidate_answer,
)
from traffic_rag.runtime.retriever import RuntimeRetriever, config_from_env


DEFAULT_GOLD_PATHS = (
    Path("evals/gold/dev.yaml"),
    Path("evals/gold/validation.yaml"),
    Path("evals/gold/test.yaml"),
)
DECISION_PASS = "rf15_legal_candidate_coverage_pass"
DECISION_FAIL = "rf15_legal_candidate_coverage_blocked"
MIN_EXPECTED_CITATION_RECOVERY = 20
MIN_EXPECTED_CITATION_RECALL = 0.50


def scope_decision(query: str) -> Any:
    situation = extract_situation(query)
    multi = build_legal_answer_plan(query, assisted_vehicle_type=situation.vehicle_type)
    plan = plan_situation(query, situation_override=situation)
    return classify_legal_scope(
        query=query,
        violation_type=situation.violation_type,
        issue_count=len(multi.issues),
        bypass=multi.decision == "bypass",
        plan_action=plan.action,
    )


def evaluate(*, paths: tuple[Path, ...] = DEFAULT_GOLD_PATHS) -> dict[str, Any]:
    cases = load_cases(paths)
    retriever = RuntimeRetriever(config_from_env())
    _ = retriever.index
    counts: Counter[str] = Counter()
    failures: list[dict[str, Any]] = []

    for case in cases:
        decision = scope_decision(str(case.get("question") or ""))
        answerable = bool(case.get("answerable"))
        if decision.disposition != "evidence_candidate":
            if not answerable and decision.disposition == "unsupported_scope":
                counts["unanswerable_hard_blocked"] += 1
            continue

        counts["candidate_total"] += 1
        counts["candidate_answerable" if answerable else "candidate_unanswerable"] += 1
        if not answerable:
            failures.append({
                "case_id": case.get("id"),
                "reason": "unanswerable_case_reached_candidate_route",
            })
            continue

        query = str(case.get("question") or "")
        retrieval = retriever.retrieve(query)
        chunks = [
            retriever.chunks_by_id[chunk_id]
            for chunk_id in retrieval.get("retrieved_chunk_ids") or []
            if chunk_id in retriever.chunks_by_id
        ]
        # Evaluate the bounded candidate pool, not only the final top-k list.
        # The pool is already produced by the same safe router and capped by
        # the retriever; using it here measures whether the candidate route can
        # recover evidence before the later reranker/selector truncation.
        candidate_pool_chunks = [
            retriever.chunks_by_id[str(row.get("chunk_id") or "")]
            for row in retrieval.get("candidate_pool") or []
            if isinstance(row, dict) and str(row.get("chunk_id") or "") in retriever.chunks_by_id
        ]
        gate = evaluate_legal_candidate_gate(
            query,
            retrieval,
            chunks,
            candidate_pool_chunks=candidate_pool_chunks or None,
        )
        if not gate.passed:
            counts["candidate_pre_generation_rejected"] += 1
            continue
        counts["candidate_pre_generation_admitted"] += 1

        admitted = set(gate.admitted_chunk_ids)
        expected = tuple(
            chunk_id
            for chunk_id in (case.get("expected_citations") or case.get("relevant_chunk_ids") or [])
            if str(chunk_id) in admitted
        )
        if not expected:
            counts["candidate_expected_citation_missed"] += 1
            continue
        counts["candidate_expected_citation_recovered"] += 1
        admitted_chunks = [retriever.chunks_by_id[chunk_id] for chunk_id in gate.admitted_chunk_ids]
        report = verify_legal_candidate_answer(
            answer=str(case.get("expected_answer") or ""),
            citations=expected,
            admitted_chunks=admitted_chunks,
        )
        if report.get("verdict") == "passed":
            counts["candidate_gold_answer_verifier_passed"] += 1
        else:
            counts["candidate_gold_answer_verifier_rejected"] += 1

    answerable = counts["candidate_answerable"]
    recovered = counts["candidate_expected_citation_recovered"]
    recall = recovered / answerable if answerable else 0.0
    checks = {
        "gold_case_count_120": len(cases) == 120,
        "candidate_answerable_present": answerable > 0,
        "unanswerable_candidate_zero": counts["candidate_unanswerable"] == 0,
        "expected_citation_recovery_minimum": recovered >= MIN_EXPECTED_CITATION_RECOVERY,
        "expected_citation_recall_minimum": recall >= MIN_EXPECTED_CITATION_RECALL,
        "gold_answer_verifier_pass_present": counts["candidate_gold_answer_verifier_passed"] > 0,
    }
    passed = all(checks.values())
    return {
        "campaign": "RF15-legal-candidate-coverage",
        "decision": DECISION_PASS if passed else DECISION_FAIL,
        "checks": checks,
        "metrics": {
            **dict(counts),
            "candidate_expected_citation_recall": round(recall, 6),
        },
        "failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = evaluate()
    payload = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if report["decision"] == DECISION_PASS else 1


if __name__ == "__main__":
    raise SystemExit(main())
