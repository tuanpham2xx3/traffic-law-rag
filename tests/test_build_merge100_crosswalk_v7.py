import json
from pathlib import Path

from tools.data.build_merge100_crosswalk_v7 import OUT, verify


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_v7_crosswalk_review_is_complete_but_not_train_admitted():
    result = verify()
    rows = read_jsonl(OUT / "manual-crosswalk-review-100.jsonl")
    crosswalk = read_jsonl(OUT / "merged100-bounded-unit-crosswalk.jsonl")
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))

    assert result["manual_crosswalk_rows"] == 100
    assert result["new_rows"] == 78
    assert len({row["question_id"] for row in rows}) == 100
    assert sum(row.get("reviewer") == "Codex /root" for row in rows) == 78
    assert all(row.get("train_admitted") is False for row in rows)
    assert all(row.get("global_train_admitted") is False for row in crosswalk)
    assert summary["silver_ledger_appended"] is False
    assert summary["gold_test_question_text_opened"] is False
    assert summary["provider_calls"] == 0


def test_v7_records_scoped_and_union_mapping_without_inflating_global_admission():
    rows = {row["question_id"]: row for row in read_jsonl(OUT / "manual-crosswalk-review-100.jsonl")}
    assert rows["unified37-b02-a-041"]["mapping_relation"] == "scoped_subset"
    assert rows["unified37-pilot50-040"]["mapping_relation"] == "union"
    assert rows["unified37-pilot-b01-023"]["mapped_unit_ids"] == ["d06b128a6fe3ea3700c59b87247de3e08e5a1e0b"]
    assert rows["unified37-b02-a-039"]["mapped_unit_ids"] == ["7ff69676425f370583dcb991da6c198532486eb3"]
    assert rows["unified37-b02-a-040"]["mapped_unit_ids"] == ["8c2b8b8616e3f3ccc44c154a51d8cb3f0c88d3a1"]
