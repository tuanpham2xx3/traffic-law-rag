import json
from pathlib import Path

from traffic_eval.gates.rf10_5_reviewed_answer_triage_gate import (
    DECISION_BLOCKED,
    DECISION_COMPLETE,
    build_report,
    write_artifacts,
)


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def test_rf10_5_triages_metadata_only_required_facts(tmp_path: Path) -> None:
    report_path = tmp_path / "benchmark_report.json"
    results_path = tmp_path / "results.jsonl"
    delta_path = tmp_path / "delta.jsonl"
    _write_json(
        report_path,
        {
            "candidate": {
                "cases": 100,
                "mean_required_fact_coverage": 0.964,
                "citation_faithfulness_rate": 1.0,
            }
        },
    )
    _write_jsonl(
        results_path,
        [
            {
                "case_id": "case-metadata",
                "query_group": "scenario_validity",
                "query": "q",
                "required_fact_coverage": 0.0,
                "expected_citation_hit": True,
                "citation_faithful": True,
                "expected_citations": ["LAW::1"],
                "retrieved_citations": ["LAW::1"],
                "citations": ["LAW::1"],
                "expected_required_facts": [
                    json.dumps(
                        {
                            "effective_date": "2025-01-01",
                            "effective_date_verified": True,
                            "status_hint": "in_force",
                        }
                    )
                ],
                "answer": "answer",
            }
        ],
    )
    _write_jsonl(
        delta_path,
        [
            {
                "case_id": "case-metadata",
                "baseline_coverage": 1.0,
                "candidate_coverage": 0.0,
                "coverage_delta": -1.0,
            }
        ],
    )

    report = build_report(
        benchmark_report=report_path,
        benchmark_results=results_path,
        rf10_3_delta=delta_path,
        low_threshold=0.5,
    )
    write_artifacts(tmp_path / "out", report)

    assert report["decision"] == DECISION_COMPLETE
    assert report["low_coverage_by_cause"] == {"gold_metadata_fact_not_answer_requirement": 1}
    assert report["regression_by_cause"] == {"gold_metadata_fact_not_answer_requirement": 1}
    assert (tmp_path / "out" / "low_coverage_triage.jsonl").is_file()
    assert (tmp_path / "out" / "rf10_5_reviewed_answer_triage_summary.md").is_file()


def test_rf10_5_blocks_when_required_inputs_are_missing(tmp_path: Path) -> None:
    report = build_report(
        benchmark_report=tmp_path / "missing_report.json",
        benchmark_results=tmp_path / "missing_results.jsonl",
        rf10_3_delta=tmp_path / "missing_delta.jsonl",
        low_threshold=0.5,
    )

    assert report["decision"] == DECISION_BLOCKED
    assert {item["requirement"] for item in report["missing"]} == {"benchmark_report", "benchmark_results"}
