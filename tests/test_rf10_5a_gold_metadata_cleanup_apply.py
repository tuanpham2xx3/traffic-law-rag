import csv
import json
from pathlib import Path

from traffic_rag.eval_ablation.gold_metadata_cleanup_apply import DECISION_APPLIED, build_report, write_artifacts


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _write_review_csv(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["review_status", "owner_note", "case_id", "proposed_required_facts"],
        )
        writer.writeheader()
        writer.writerow(
            {
                "review_status": "approved",
                "owner_note": "",
                "case_id": "case-1",
                "proposed_required_facts": "Fact one | Fact two",
            }
        )


def test_metadata_cleanup_apply_replaces_metadata_facts(tmp_path: Path) -> None:
    cases_path = tmp_path / "cases.json"
    review_csv = tmp_path / "review.csv"
    _write_json(
        cases_path,
        [
            {
                "case_id": "case-1",
                "expected_required_facts": ['{"effective_date":"2025-01-01"}'],
                "expected_issues": [{"required_facts": ['{"effective_date":"2025-01-01"}']}],
                "notes": "",
            }
        ],
    )
    _write_review_csv(review_csv)

    report = build_report(reviewed_cases_path=cases_path, review_csv=review_csv)
    write_artifacts(tmp_path / "out", report)

    assert report["decision"] == DECISION_APPLIED
    assert report["changed_cases"] == 1
    case = report["cleaned_cases"][0]
    assert case["expected_required_facts"] == ["Fact one", "Fact two"]
    assert case["expected_issues"][0]["required_facts"] == ["Fact one", "Fact two"]
    assert (tmp_path / "out" / "eval_cases_reviewed_cleaned.json").is_file()
