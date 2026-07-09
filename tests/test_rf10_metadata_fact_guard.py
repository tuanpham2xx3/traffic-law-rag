import json
from pathlib import Path

from traffic_eval.gates.rf10_metadata_fact_guard import DECISION_BLOCKED, DECISION_PASS, build_report, write_artifacts


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def test_metadata_fact_guard_blocks_metadata_only_facts(tmp_path: Path) -> None:
    cases = tmp_path / "cases.json"
    _write_json(
        cases,
        [
            {
                "case_id": "case-1",
                "query_group": "scenario_validity",
                "expected_required_facts": [json.dumps({"effective_date": "2025-01-01", "status_hint": "in_force"})],
            }
        ],
    )

    report = build_report(cases)
    write_artifacts(tmp_path / "out", report)

    assert report["decision"] == DECISION_BLOCKED
    assert report["violation_count"] == 1
    assert (tmp_path / "out" / "missing_requirements.json").is_file()


def test_metadata_fact_guard_passes_answer_level_facts(tmp_path: Path) -> None:
    cases = tmp_path / "cases.json"
    _write_json(
        cases,
        [
            {
                "case_id": "case-1",
                "expected_required_facts": ["Người lái phải kèm giấy biên nhận còn hiệu lực."],
                "expected_issues": [{"required_facts": ["Được dùng bản sao chứng nhận đăng ký xe có chứng thực."]}],
            }
        ],
    )

    report = build_report(cases)

    assert report["decision"] == DECISION_PASS
    assert report["violation_count"] == 0


def test_metadata_fact_guard_can_scope_to_answer_results(tmp_path: Path) -> None:
    cases = tmp_path / "cases.json"
    results = tmp_path / "results.jsonl"
    _write_json(
        cases,
        [
            {
                "case_id": "case-selected",
                "expected_required_facts": ["Answer-level fact."],
            },
            {
                "case_id": "case-outside-answer-run",
                "expected_required_facts": [json.dumps({"effective_date": "2025-01-01", "status_hint": "in_force"})],
            },
        ],
    )
    results.write_text(json.dumps({"case_id": "case-selected"}) + "\n", encoding="utf-8")

    report = build_report(cases, answer_results=results)

    assert report["decision"] == DECISION_PASS
    assert report["scoped_case_count"] == 1
