import csv
from pathlib import Path

from traffic_eval.gold_v2.human_review import export_workbook, import_decisions


def source_verified_case():
    return {
        "id": "x",
        "split": "dev",
        "domain": "traffic_rules",
        "reasoning_type": "single_hop",
        "difficulty": "easy",
        "question": "Q?",
        "expected_answer": "A",
        "expected_doc_ids": ["DOC"],
        "relevant_chunk_ids": ["DOC::1"],
        "status": "source_verified",
        "review": {"devil_advocate_status": "passed", "source_check_status": "passed", "human_approval": "pending", "reviewer": None},
    }


def test_human_approval_requires_explicit_reviewer(tmp_path: Path):
    case = source_verified_case()
    workbook = tmp_path / "review.csv"
    export_workbook([case], workbook)
    rows = list(csv.DictReader(workbook.open(encoding="utf-8-sig")))
    rows[0]["decision"] = "approved"
    with workbook.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    try:
        import_decisions([{"cases": [case]}], workbook, {"reviews": []})
    except ValueError as exc:
        assert "reviewer required" in str(exc)
    else:
        raise AssertionError("approval without reviewer must fail")


def test_human_approval_writes_review_evidence(tmp_path: Path):
    case = source_verified_case()
    workbook = tmp_path / "review.csv"
    export_workbook([case], workbook)
    rows = list(csv.DictReader(workbook.open(encoding="utf-8-sig")))
    rows[0]["decision"] = "approved"
    rows[0]["reviewer"] = "domain-expert"
    with workbook.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    datasets, log = import_decisions([{"cases": [case]}], workbook, {"reviews": []})
    assert datasets[0]["cases"][0]["status"] == "human_approved"
    assert log["reviews"][0]["role"] == "human_approver"

