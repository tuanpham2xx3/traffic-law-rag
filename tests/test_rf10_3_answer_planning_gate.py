import json
from pathlib import Path

from traffic_eval.gates.rf10_3_answer_planning_gate import DECISION_IMPROVED, build_report, write_artifacts


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def test_rf10_3_gate_renames_improvement_decision(tmp_path: Path) -> None:
    baseline_report = tmp_path / "baseline_report.json"
    candidate_report = tmp_path / "candidate_report.json"
    baseline_results = tmp_path / "baseline_results.jsonl"
    candidate_results = tmp_path / "candidate_results.jsonl"
    _write_json(
        baseline_report,
        {"summary": {"cases": 1, "ok_rate": 1.0, "mean_required_fact_coverage": 0.0, "citation_faithfulness_rate": 1.0}},
    )
    _write_json(
        candidate_report,
        {
            "inputs": {"prompt_variant": "gemini_answer_fact_slot_planner_v4"},
            "summary": {"cases": 1, "ok_rate": 1.0, "mean_required_fact_coverage": 1.0, "citation_faithfulness_rate": 1.0},
        },
    )
    _write_jsonl(
        baseline_results,
        [
            {
                "case_id": "case-1",
                "query_group": "scenario_validity",
                "required_fact_coverage": 0.0,
                "citation_faithful": True,
                "expected_citations": ["A"],
                "retrieved_citations": ["A"],
                "citations": ["A"],
            }
        ],
    )
    _write_jsonl(
        candidate_results,
        [
            {
                "case_id": "case-1",
                "query_group": "scenario_validity",
                "required_fact_coverage": 1.0,
                "citation_faithful": True,
                "expected_citations": ["A"],
                "retrieved_citations": ["A"],
                "citations": ["A"],
            }
        ],
    )

    report = build_report(
        baseline_report=baseline_report,
        baseline_results=baseline_results,
        candidate_report=candidate_report,
        candidate_results=candidate_results,
        eval_cases=None,
        low_threshold=0.5,
        min_coverage_delta=0.05,
    )
    write_artifacts(tmp_path / "out", report)

    assert report["decision"] == DECISION_IMPROVED
    assert report["campaign"] == "RF10.3"
    assert (tmp_path / "out" / "rf10_3_answer_planning_report.json").is_file()
