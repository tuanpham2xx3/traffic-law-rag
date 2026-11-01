import json
from pathlib import Path

from tools.eval.verify_question_pilot50 import digest

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/unified37-question-reconciliation-166-v4"


def _jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_reconciliation_v2_artifacts_are_pinned_and_not_train_admitted():
    manifest = json.loads((REPORT / "manifest.json").read_text(encoding="utf-8"))
    for pin in manifest["artifacts"]:
        assert digest(REPORT / pin["path"]) == pin["sha256"]
    for pin in manifest["inputs"]:
        assert digest(ROOT / pin["path"]) == pin["sha256"]
    summary = json.loads((REPORT / "summary.json").read_text(encoding="utf-8"))
    assert summary["question_ids"] == 166
    assert summary["merged100_global_train_admitted"] is False
    assert summary["gold_test_question_text_opened"] is False
    assert manifest["provider_calls"] == 0


def test_manual_crosswalk_keeps_gap_proposals_and_scoped_units_distinct():
    rows = _jsonl(REPORT / "merged100-bounded-unit-crosswalk.jsonl")
    assert len(rows) == 100
    by_id = {r["question_id"]: r for r in rows}
    for qid in ("unified37-pilot50-038", "unified37-b02-b-006"):
        assert by_id[qid]["unit_crosswalk_disposition"] == "GAP_PROPOSAL_NOT_A_LEDGER_ADMISSION"
        assert by_id[qid]["manual_crosswalk_review"]["ledger_mutated"] is False
    partial = [r for r in rows if r["unit_crosswalk_disposition"] == "ROOT_REVIEWED_BOUNDED_UNIT_MAPPING_SCOPED_PARTIAL"]
    assert len(partial) == 8
    assert all(r["manual_crosswalk_review"]["train_admission"] is False for r in partial)


def test_nd156_appendix_notes_do_not_keep_article29_family_or_train_witness():
    rows = _jsonl(REPORT / "merged100-bounded-unit-crosswalk.jsonl")
    by_id = {r["question_id"]: r for r in rows}
    for qid in ("unified37-b02-a-030", "unified37-b02-a-031"):
        row = by_id[qid]
        assert row["canonical_family"] == "ND-156-2024::dieu_29"  # immutable parent label retained
        assert row["unit_crosswalk_disposition"] == "BLOCKED_STRUCTURAL_FAMILY_MISMATCH_APPENDIX_I_NOTE"
        assert row["manual_crosswalk_review"]["train_admission"] is False
        assert row["manual_crosswalk_review"]["evidence"]["source_context"].startswith("Phụ lục I")


def test_source_unit_proposals_are_quote_bound_and_do_not_mutate_ledgers():
    from tools.data.build_question_pool_unit_revisions import ROOT as PROJECT_ROOT

    PROPOSALS = PROJECT_ROOT / "reports/unified37-question-source-unit-proposals-v3"
    manifest = json.loads((PROPOSALS / "manifest.json").read_text(encoding="utf-8"))
    for pin in manifest["artifacts"]:
        assert digest(PROPOSALS / pin["path"]) == pin["sha256"]
    for pin in manifest["inputs"]:
        assert digest(ROOT / pin["path"]) == pin["sha256"]
    rows = _jsonl(PROPOSALS / "unit-proposals.jsonl")
    assert len(rows) == 6
    assert sum(r["proposal_kind"] == "NARROW_EXISTING_BOUNDED_UNIT_FACT_REVISION" for r in rows) == 2
    assert sum(r["proposal_kind"] == "NEW_BOUNDED_UNIT_GAP_PROPOSAL" for r in rows) == 4
    assert all(r["source_quote_verified_exact_after_page_marker_and_whitespace_normalization"] for r in rows)
    assert all(r["silver_ledger_appended"] is False and r["train_admitted"] is False for r in rows)
    by_id = {(r["question_id"], r["fact_index"]): r for r in rows}
    assert "phương tiện của Trung Quốc" in by_id[("amendment-wave-012", 0)]["source_quote"]
    assert "Doanh nghiệp bảo hiểm có trách nhiệm bồi thường" in by_id[("unified37-b02-b-006", 0)]["source_quote"]
    assert "Tổ chức hành nghề đấu giá tài sản có trách nhiệm thu, quản lý, sử dụng" in by_id[("authoring-v3-12", 1)]["source_quote"]
    assert "Việc thu, quản lý, sử dụng tiền bán hồ sơ đấu giá của tổ chức hành nghề đấu giá tài sản" in by_id[("authoring-v3-12", 1)]["proposed_bounded_unit_fact"]
    assert "Hành động cố ý gây thiệt hại của chủ xe cơ giới, người lái xe hoặc người bị thiệt hại" in by_id[("unified37-pilot50-038", 0)]["proposed_bounded_unit_fact"]
