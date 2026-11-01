from tools.data.question_controller_v2_pilot5 import (
    PILOT_PINS,
    build_pilot_rows,
    build_unit_derivative,
)
from tools.data.question_controller_v2_pilot5_admission import build_admission_derivative


def test_pilot5_pins_exactly_five_current_parent_rows():
    assert len(PILOT_PINS) == 5
    assert len({question_id for question_id, _ in PILOT_PINS}) == 5


def test_real_pilot_rows_rebind_and_rejudge_without_mutating_parent(tmp_path):
    from pathlib import Path
    root = Path.cwd()
    parent_path = root / "reports/unified37-merged100-v3/questions.jsonl"
    original = parent_path.read_bytes()
    units = build_unit_derivative(root)
    rows, report = build_pilot_rows(
        root, units,
        tokenizer_path=Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json"),
    )
    assert parent_path.read_bytes() == original
    assert [row["id"] for row in rows] == [question_id for question_id, _ in PILOT_PINS]
    assert report["provider_calls"] == 0
    assert report["gold_test_text_opened"] is False
    assert all(row["source_valid"] is True for row in rows)
    assert all(row["gate_results"]["labels"] is True for row in rows)
    assert all(row["gate_results"]["pair384"] is True for row in rows)
    assert all(row["train_admitted"] is False for row in rows)
    assert rows[-1]["candidates"][0]["chunk_id"] == "ND-156-2024::phu_luc_i::0135"
    assert rows[-1]["candidates"][0]["canonical_family"] == "ND-156-2024::phụ_lục_i"
    assert "dieu_29" not in rows[-1]["candidates"][0]["canonical_family"]
    assert "kể từ" in rows[2]["candidates"][0]["passage"]
    assert "kế từ" not in rows[2]["candidates"][0]["passage"]
    assert all(row["pair384_audit"]["passed"] for row in rows)
    final_rows, evidence = build_admission_derivative(root, rows)
    assert all(row["gate_results"]["split_witness"] is True for row in final_rows)
    assert all(row["gate_results"]["protected_scope"] is True for row in final_rows)
    assert all(row["gate_valid"] is True for row in final_rows)
    assert all(row["train_admitted"] is False for row in final_rows)
    assert all(row["blockers"] == ["awaiting_controller_publication"] for row in final_rows)
    assert len(evidence["report"]["derived_appendix_witnesses"]) == 2


def test_parent_question_hash_is_rechecked_before_migration(tmp_path):
    from pathlib import Path
    import json
    import pytest
    from tools.data.question_controller_v2_pilot5 import PilotMigrationError

    root = Path.cwd()
    source = root / "reports/unified37-merged100-v3/questions.jsonl"
    rows = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()]
    target = next(row for row in rows if row["id"] == PILOT_PINS[0][0])
    target["query"] += " changed"
    with pytest.raises(PilotMigrationError, match="parent_hash_mismatch"):
        build_pilot_rows_from_rows = None
        from tools.data.question_controller_v2_pilot5 import verify_parent_pins
        verify_parent_pins(rows)
