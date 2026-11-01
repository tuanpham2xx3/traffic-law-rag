from pathlib import Path

from tools.data.question_controller_v2_next10 import build_next10_rows
from tools.data.question_controller_v2_pilot5_admission import build_admission_derivative


def test_next_ten_rows_rejudge_partial_candidates_and_rebind_appendix_family():
    root = Path.cwd()
    before = (root / "reports/unified37-merged100-v3/questions.jsonl").read_bytes()
    rows, receipt = build_next10_rows(root, tokenizer_path=Path(
        "C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json"))
    admitted, admission = build_admission_derivative(root, rows)
    after = (root / "reports/unified37-merged100-v3/questions.jsonl").read_bytes()

    assert before == after
    assert len(rows) == 10
    by_id = {row["id"]: row for row in rows}
    q2 = by_id["unified37-pilot-b01-002"]
    q4 = by_id["unified37-pilot-b01-004"]
    q11 = by_id["unified37-pilot-b01-011"]
    assert len(q2["required_facts"]) == 3
    assert not any(c["label"] == "negative" and "dieu_29" in c["chunk_id"]
                   for c in by_id["unified37-pilot-b01-004"]["candidates"])
    rebased = next(c for c in q4["candidates"] if "phu_luc_iii" in c["chunk_id"])
    assert rebased["canonical_family"] == "ND-156-2024::phụ_lục_iii"
    assert rebased["label"] == "negative"
    assert len(q11["required_facts"]) == 4
    assert sum(c["label"] == "partial" for c in q11["candidates"]) == 2
    assert all(row["source_valid"] and all(row["gate_results"][name] for name in
               ("source", "unit", "labels", "pair384")) for row in rows)
    assert all(row["train_admitted"] is False for row in rows)
    assert receipt["provider_calls"] == 0 and receipt["gold_test_text_opened"] is False
    assert admission["report"]["schema"] == "question-controller-source-admission-v1"
    assert "10-row" in admission["report"]["limitations"][0]
    assert all(row["gate_valid"] is True for row in admitted)
