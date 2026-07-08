import json
from pathlib import Path

import yaml

from tests.test_rf2_gold_integrity_gate import _base_case, _write_gold
from traffic_eval.gates import rf2_owner_review_gate as gate


def _approved_frozen_case():
    case = _base_case()
    case["status"] = "frozen"
    case["review"] = {
        "devil_advocate_status": "passed",
        "source_check_status": "passed",
        "human_approval": "approved",
        "reviewer": "legal-owner",
    }
    case["source_provenance"]["author"] = "data-author"
    return case


def _write_reviews(path: Path, case_id: str):
    path.write_text(
        yaml.safe_dump(
            {
                "reviews": [
                    {"case_id": case_id, "role": "devils_advocate", "reviewer": "devil-reviewer", "verdict": "passed"},
                    {"case_id": case_id, "role": "source_verifier", "reviewer": "source-reviewer", "verdict": "passed"},
                    {"case_id": case_id, "role": "human_approver", "reviewer": "legal-owner", "verdict": "passed"},
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )


def test_rf2_owner_review_blocks_seed_drafts_without_frozen_review(tmp_path):
    gold = tmp_path / "gold.yaml"
    out_dir = tmp_path / "out"
    _write_gold(gold, [_base_case()])

    assert gate.main(["--gold", str(gold), "--out-dir", str(out_dir), "--min-frozen-cases", "1", "--ci"]) == 1

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == "rf2_owner_review_blocked"
    assert report["checks"]["frozen_case_count_min"] is False


def test_rf2_owner_review_passes_independent_review_evidence(tmp_path):
    gold = tmp_path / "gold.yaml"
    reviews = tmp_path / "reviews.yaml"
    case = _approved_frozen_case()
    _write_gold(gold, [case])
    _write_reviews(reviews, case["id"])

    report = gate.evaluate_owner_review(gold_paths=[gold], review_log_path=reviews, min_frozen_cases=1)

    assert report["decision"] == "rf2_owner_review_pass"
    assert report["checks"]["frozen_cases_review_status_passed"] is True
    assert report["checks"]["review_evidence_exists"] is True
    assert report["checks"]["separation_of_duties_zero"] is True


def test_rf2_owner_review_detects_separation_of_duties_violation(tmp_path):
    gold = tmp_path / "gold.yaml"
    reviews = tmp_path / "reviews.yaml"
    case = _approved_frozen_case()
    author = case["source_provenance"]["author"]
    _write_gold(gold, [case])
    reviews.write_text(
        yaml.safe_dump(
            {
                "reviews": [
                    {"case_id": case["id"], "role": "devils_advocate", "reviewer": "devil-reviewer", "verdict": "passed"},
                    {"case_id": case["id"], "role": "source_verifier", "reviewer": author, "verdict": "passed"},
                    {"case_id": case["id"], "role": "human_approver", "reviewer": "legal-owner", "verdict": "passed"},
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    report = gate.evaluate_owner_review(gold_paths=[gold], review_log_path=reviews, min_frozen_cases=1)

    assert report["decision"] == "rf2_owner_review_blocked"
    assert report["checks"]["separation_of_duties_zero"] is False
