import json
from pathlib import Path

from traffic_eval.gates.rf10_retrieval_decision_triage_gate import (
    DECISION_SELECT_B,
    VARIANT_A,
    VARIANT_B,
    VARIANT_C,
    VARIANT_D,
    run_triage,
)


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def _row(case_id: str, variant: str, *, hit: bool, fallback: bool, group: str = "natural_scenario") -> dict:
    return {
        "case_id": case_id,
        "variant": variant,
        "query_group": group,
        "expected_route_family": "scenario",
        "served_route": "framework_scenario_candidate" if variant in {VARIANT_C, VARIANT_D} else "bm25_safe_router",
        "hit_at_k": hit,
        "rank": 1 if hit else None,
        "mrr": 1.0 if hit else 0.0,
        "fallback_used": fallback,
        "fallback_reason": "protected_validity_or_location_delegate" if fallback else None,
        "expected_citations": ["DOC::dieu_1::0001"],
        "trace": {"filters": {"scenario_route": {"decision": "fallback_safe_router" if fallback else "scenario_decomposed", "confidence": "low" if fallback else "high"}}},
    }


def test_rf10_retrieval_decision_triage_selects_b_and_writes_artifacts(tmp_path: Path) -> None:
    report = tmp_path / "rf10_retrieval_benchmark_report.json"
    results = tmp_path / "rf10_retrieval_benchmark_results.jsonl"
    eval_cases = tmp_path / "eval_cases.json"
    manifest = tmp_path / "manifest.json"
    _write_json(
        report,
        {
            "mode": "retrieval-only",
            "decision": "rf10_retrieval_only_benchmark_complete",
            "best_variant": VARIANT_B,
            "answer_generation_enabled": False,
            "graphiti_frozen_evidence": {"rebuild_attempted": False},
            "inputs": {"case_count": 100, "original_case_count": 101, "excluded_case_count": 1, "excluded_cases": [{"case_id": "stale", "unresolved_expected_citations": ["X"]}]},
            "summary": {
                VARIANT_A: {"cases": 2, "hit_at_k": 0.5, "mrr": 0.5, "fallback_rate": 0.0},
                VARIANT_B: {"cases": 2, "hit_at_k": 1.0, "mrr": 1.0, "fallback_rate": 0.0},
                VARIANT_C: {"cases": 2, "hit_at_k": 0.5, "mrr": 0.5, "fallback_rate": 0.5},
                VARIANT_D: {"cases": 2, "hit_at_k": 0.5, "mrr": 0.5, "fallback_rate": 0.5},
            },
        },
    )
    rows = []
    for case_id in ("case-1", "case-2"):
        rows.extend(
            [
                _row(case_id, VARIANT_A, hit=case_id == "case-1", fallback=False),
                _row(case_id, VARIANT_B, hit=True, fallback=False),
                _row(case_id, VARIANT_C, hit=case_id == "case-1", fallback=case_id == "case-2"),
                _row(case_id, VARIANT_D, hit=case_id == "case-1", fallback=case_id == "case-2"),
            ]
        )
    _write_jsonl(results, rows)
    _write_json(eval_cases, [{"case_id": "case-1", "query": "q1"}, {"case_id": "case-2", "query": "q2"}])
    _write_json(manifest, {"files": [{"path": "x"}]})

    decision = run_triage(report, tmp_path / "out", eval_cases, manifest, tmp_path / "final.md")

    assert decision["decision"] == DECISION_SELECT_B
    assert decision["selected_rf10_1_control"] == VARIANT_B
    assert (tmp_path / "out" / "group_breakdown.json").is_file()
    assert (tmp_path / "out" / "cases_B_hit_C_miss.jsonl").is_file()
    assert (tmp_path / "out" / "framework_fallback_analysis.md").is_file()
    assert (tmp_path / "out" / "decision.md").is_file()
    assert (tmp_path / "final.md").is_file()
