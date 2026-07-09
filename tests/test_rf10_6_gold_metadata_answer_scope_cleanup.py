import json
from pathlib import Path

from traffic_rag.eval_ablation.gold_metadata_answer_scope_cleanup import DECISION_APPLIED, build_report, write_artifacts


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def test_answer_scope_cleanup_replaces_metadata_only_facts_from_faithful_answer(tmp_path: Path) -> None:
    cases = tmp_path / "cases.json"
    results = tmp_path / "results.jsonl"
    metadata = json.dumps({"effective_date": "2025-01-01", "status_hint": "in_force"})
    _write_json(
        cases,
        [
            {
                "case_id": "case-1",
                "expected_required_facts": [metadata],
                "expected_issues": [{"required_facts": [metadata]}],
            }
        ],
    )
    _write_jsonl(
        results,
        [
            {
                "case_id": "case-1",
                "ok": True,
                "citation_faithful": True,
                "answer": "Luật có hiệu lực từ ngày 01/01/2025. Một số khoản có hiệu lực sớm hơn từ ngày 01/01/2026.",
            }
        ],
    )

    report = build_report(eval_cases=cases, answer_results=results)
    write_artifacts(tmp_path / "out", report)

    assert report["decision"] == DECISION_APPLIED
    assert report["changed_cases"] == 1
    cleaned = report["cleaned_cases"][0]
    assert cleaned["expected_required_facts"][0].startswith("Luật có hiệu lực")
    assert cleaned["expected_issues"][0]["required_facts"][0].startswith("Luật có hiệu lực")
    assert (tmp_path / "out" / "eval_cases_answer_gold_cleaned.json").is_file()
