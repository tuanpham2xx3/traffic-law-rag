import json
from pathlib import Path

from traffic_eval.gates.rf10_4_scale_answer_benchmark_gate import DECISION_BLOCKED, DECISION_PASS, build_report, write_artifacts


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def _report(path: Path, *, cases: int, coverage: float = 0.95, faithfulness: float = 0.98) -> None:
    _write_json(
        path,
        {
            "inputs": {"prompt_variant": "gemini_answer_fact_slot_planner_v4", "selected_case_count": cases, "max_cases": 100},
            "summary": {
                "cases": cases,
                "ok_rate": 1.0,
                "mean_required_fact_coverage": coverage,
                "citation_faithfulness_rate": faithfulness,
                "expected_citation_hit_rate": 0.9,
                "latency_ms_avg": 100.0,
                "latency_ms_p95": 150.0,
                "total_tokens": 1000,
            },
        },
    )


def _rows(count: int) -> list[dict]:
    return [
        {
            "case_id": f"case-{index}",
            "query_group": "scenario_validity",
            "required_fact_coverage": 1.0,
            "citation_faithful": True,
            "expected_citations": ["A"],
            "retrieved_citations": ["A"],
            "citations": ["A"],
        }
        for index in range(count)
    ]


def test_rf10_4_gate_blocks_when_less_than_100_cases(tmp_path: Path) -> None:
    candidate_report = tmp_path / "candidate_report.json"
    candidate_results = tmp_path / "candidate_results.jsonl"
    _report(candidate_report, cases=56)
    _write_jsonl(candidate_results, _rows(56))

    report = build_report(
        candidate_report=candidate_report,
        candidate_results=candidate_results,
        rf10_3_report=None,
        rf10_3_results=None,
        eval_cases=None,
        min_cases=100,
        min_coverage=0.90,
        min_citation_faithfulness=0.97,
        min_ok_rate=0.90,
        low_threshold=0.5,
        regression_case_id="case-1",
    )
    write_artifacts(tmp_path / "out", report)

    assert report["decision"] == DECISION_BLOCKED
    assert report["missing"][0]["requirement"] == "min_cases"
    assert (tmp_path / "out" / "missing_requirements.json").is_file()


def test_rf10_4_gate_blocks_on_provider_capacity_errors(tmp_path: Path) -> None:
    candidate_report = tmp_path / "candidate_report.json"
    candidate_results = tmp_path / "candidate_results.jsonl"
    _report(candidate_report, cases=100)
    rows = _rows(100)
    rows[0]["ok"] = False
    rows[0]["error"] = {"class": "all_keys_exhausted", "message": "failed closed"}
    _write_jsonl(candidate_results, rows)

    report = build_report(
        candidate_report=candidate_report,
        candidate_results=candidate_results,
        rf10_3_report=None,
        rf10_3_results=None,
        eval_cases=None,
        min_cases=100,
        min_coverage=0.90,
        min_citation_faithfulness=0.97,
        min_ok_rate=0.90,
        low_threshold=0.5,
        regression_case_id="case-1",
    )

    assert report["decision"] == DECISION_BLOCKED
    assert {item["requirement"] for item in report["missing"]} == {"provider_capacity"}
    assert report["candidate"]["error_counts"]["all_keys_exhausted"] == 1


def test_rf10_4_gate_passes_when_scale_targets_are_met(tmp_path: Path) -> None:
    candidate_report = tmp_path / "candidate_report.json"
    candidate_results = tmp_path / "candidate_results.jsonl"
    _report(candidate_report, cases=100)
    _write_jsonl(candidate_results, _rows(100))

    report = build_report(
        candidate_report=candidate_report,
        candidate_results=candidate_results,
        rf10_3_report=None,
        rf10_3_results=None,
        eval_cases=None,
        min_cases=100,
        min_coverage=0.90,
        min_citation_faithfulness=0.97,
        min_ok_rate=0.90,
        low_threshold=0.5,
        regression_case_id="case-1",
    )

    assert report["decision"] == DECISION_PASS
