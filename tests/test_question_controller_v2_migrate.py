from pathlib import Path
import json

import pytest

from tools.data.question_controller_v2_pilot5 import (
    PILOT_PINS,
    PilotMigrationError,
    build_pilot_rows,
    build_unit_derivative,
    verify_parent_pins,
)


def test_exact_five_parent_hashes_are_pinned():
    assert len(PILOT_PINS) == 5
    assert len({qid for qid, _ in PILOT_PINS}) == 5


def test_pilot_migration_rejudges_five_rows_without_mutating_parent():
    root = Path.cwd()
    path = root / "reports/unified37-merged100-v3/questions.jsonl"
    original = path.read_bytes()
    units = build_unit_derivative(root)
    rows, report = build_pilot_rows(
        root, units,
        tokenizer_path=Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json"),
    )
    assert path.read_bytes() == original
    assert [row["id"] for row in rows] == [qid for qid, _ in PILOT_PINS]
    assert report["provider_calls"] == 0 and report["gold_test_text_opened"] is False
    assert all(row["source_valid"] is True for row in rows)
    assert all(row["gate_results"]["labels"] is True for row in rows)
    assert all(row["gate_results"]["pair384"] is True for row in rows)
    assert all(row["train_admitted"] is False for row in rows)
    assert rows[-1]["candidates"][0]["chunk_id"] == "ND-156-2024::phu_luc_i::0135"
    assert rows[-1]["candidates"][0]["canonical_family"] == "ND-156-2024::phụ_lục_i"
    assert rows[2]["candidates"][0]["ocr_correction"]["physical_page"] == 3
    assert all(row["pair384_audit"]["passed"] for row in rows)


def test_parent_hash_drift_fails_closed():
    root = Path.cwd()
    rows = [json.loads(line) for line in
            (root / "reports/unified37-merged100-v3/questions.jsonl").read_text(encoding="utf-8").splitlines()]
    rows[0]["query"] += " changed"
    with pytest.raises(PilotMigrationError, match="parent_hash_mismatch"):
        verify_parent_pins(rows)
