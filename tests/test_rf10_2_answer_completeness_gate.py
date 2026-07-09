import json
from pathlib import Path

from traffic_eval.gates.rf10_2_answer_completeness_gate import DECISION_IMPROVED, build_report, write_artifacts


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def test_rf10_2_gate_compares_candidate_and_writes_triage(tmp_path: Path) -> None:
    baseline_report = tmp_path / "baseline_report.json"
    candidate_report = tmp_path / "candidate_report.json"
    baseline_results = tmp_path / "baseline_results.jsonl"
    candidate_results = tmp_path / "candidate_results.jsonl"
    _write_json(
        baseline_report,
        {
            "summary": {
                "cases": 2,
                "ok_rate": 1.0,
                "mean_required_fact_coverage": 0.5,
                "citation_faithfulness_rate": 1.0,
                "expected_citation_hit_rate": 0.5,
                "total_tokens": 100,
            }
        },
    )
    _write_json(
        candidate_report,
        {
            "inputs": {"prompt_variant": "gemini_answer_completeness_v2", "context_chunks": 10, "context_chars": 1200},
            "summary": {
                "cases": 2,
                "ok_rate": 1.0,
                "mean_required_fact_coverage": 0.75,
                "citation_faithfulness_rate": 1.0,
                "expected_citation_hit_rate": 1.0,
                "total_tokens": 120,
            },
        },
    )
    _write_jsonl(
        baseline_results,
        [
            {
                "case_id": "case-1",
                "query_group": "guard",
                "query": "q1",
                "required_fact_coverage": 0.0,
                "expected_citation_hit": False,
                "citation_faithful": True,
                "expected_citations": ["A"],
                "retrieved_citations": ["B"],
                "citations": ["B"],
            },
            {
                "case_id": "case-2",
                "query_group": "validity",
                "query": "q2",
                "required_fact_coverage": 1.0,
                "expected_citation_hit": True,
                "citation_faithful": True,
                "expected_citations": ["C"],
                "retrieved_citations": ["C"],
                "citations": ["C"],
            },
        ],
    )
    _write_jsonl(
        candidate_results,
        [
            {
                "case_id": "case-1",
                "query_group": "guard",
                "query": "q1",
                "required_fact_coverage": 0.5,
                "expected_citation_hit": True,
                "citation_faithful": True,
                "expected_citations": ["A"],
                "retrieved_citations": ["A"],
                "citations": ["A"],
            },
            {
                "case_id": "case-2",
                "query_group": "validity",
                "query": "q2",
                "required_fact_coverage": 1.0,
                "expected_citation_hit": True,
                "citation_faithful": True,
                "expected_citations": ["C"],
                "retrieved_citations": ["C"],
                "citations": ["C"],
            },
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
    assert report["coverage_delta"] == 0.25
    assert report["improved_case_count"] == 1
    assert report["baseline_low_coverage"][0]["suspected_cause"] == "retrieval_missing_expected_citation"
    assert (tmp_path / "out" / "low_coverage_cases_baseline.jsonl").is_file()
    assert (tmp_path / "out" / "coverage_delta_cases.jsonl").is_file()
