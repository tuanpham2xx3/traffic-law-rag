from pathlib import Path
import json

from tools.data.question_controller_v2_next20 import build_next20_rows, select_next20_ids
from tools.data.question_controller_v2_pilot5_admission import build_admission_derivative


TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")


def test_next_twenty_selection_skips_current_admissions_in_parent_order():
    root = Path.cwd()
    parents = [
        json.loads(line)
        for line in (root / "reports/unified37-merged100-v3/questions.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    current_train = [
        json.loads(line)
        for line in (root / "reports/question-pool-controller-v2/merged100-r4/current-r4/train-admitted.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    expected = [f"unified37-pilot50-{n:03d}" for n in range(28, 38)] + [
        f"unified37-pilot50-{n:03d}" for n in range(39, 49)
    ]
    admitted_ids = {row["id"] for row in current_train}
    assert select_next20_ids(parents, admitted_ids) == expected


def test_next_twenty_source_labels_units_and_exact_admission_gates():
    root = Path.cwd()
    parent_path = root / "reports/unified37-merged100-v3/questions.jsonl"
    parent_bytes = parent_path.read_bytes()
    rows, receipt = build_next20_rows(root, tokenizer_path=TOKENIZER)
    admitted, evidence = build_admission_derivative(root, rows)

    assert parent_path.read_bytes() == parent_bytes
    assert len(rows) == len(admitted) == 20
    assert receipt["provider_calls"] == 0
    assert receipt["gold_test_text_opened"] is False
    assert len(receipt["source_pages_visually_reviewed"]) == 15
    assert all(row["source_valid"] is True and row["gate_results"]["unit"] is True
               and row["gate_valid"] is True for row in admitted)
    assert evidence["report"]["exact_split_rows"] >= 70
    assert evidence["report"]["protected_clear_group_count"] == evidence["report"]["protected_group_count"]
    assert all(row["train_admitted"] is False for row in admitted)

    for row in rows:
        assert row["pair384_audit"]["passed"] is True
        assert row["label_counts"]["positive"] == 1
        assert row["label_counts"]["negative"] >= 2
        assert row["label_counts"].get("partial", 0) == {
            "unified37-pilot50-029": 2,
            "unified37-pilot50-030": 2,
            "unified37-pilot50-031": 2,
            "unified37-pilot50-032": 2,
            "unified37-pilot50-033": 2,
            "unified37-pilot50-042": 1,
            "unified37-pilot50-048": 1,
        }.get(row["id"], 0)
        for candidate in row["candidates"]:
            if candidate["label"] == "partial":
                assert candidate["supported_fact_indices"]
                assert all(0 <= index < len(row["required_facts"])
                           for index in candidate["supported_fact_indices"])
        assert all(candidate["fact_revision_sha256"] == row["fact_revision_sha256"]
                   for candidate in row["candidates"])

    reviews = {row["question_id"]: row for row in receipt["manual_unit_crosswalk_reviews"]}
    assert set(reviews) == {row["id"] for row in rows}
    assert all(row["unit_ledger_mutated"] is False for row in reviews.values())
    assert reviews["unified37-pilot50-036"]["duplicate_unit_ids_collapsed"] == 1
    assert reviews["unified37-pilot50-039"]["duplicate_unit_ids_collapsed"] == 1
    assert reviews["unified37-pilot50-040"]["duplicate_unit_ids_collapsed"] == 1
    assert reviews["unified37-pilot50-043"]["duplicate_unit_ids_collapsed"] == 1
