from __future__ import annotations

from tools.data import build_question_pool_unit_rejudge_v1 as rejudge


def test_builds_source_bound_rejudgment_without_promoting_data() -> None:
    manifest = rejudge.build()
    receipt = rejudge.verify()

    assert manifest["gate"] == "PASS_SOURCE_AND_CANDIDATE_REJUDGE_PENDING_LEDGER_SPLIT_ADMISSION"
    assert manifest["counts"]["source_unit_revision_proposals"] == 5
    assert manifest["counts"]["question_fact_mapping_rows"] == 6
    assert manifest["counts"]["candidate_labels_rejudged"] == 27
    assert manifest["counts"]["questions_rejudged"] == 7
    assert manifest["counts"]["source_family_rebindings"] == 2
    assert manifest["silver_ledger_mutated"] is False
    assert manifest["train_admissions"] == 0
    assert receipt["provider_calls"] == 0


def test_rejudgment_keeps_all_source_positive_facts_visible_and_hash_pinned() -> None:
    rejudge.build()
    mappings = rejudge.read_jsonl(rejudge.OUT / "question-fact-mapping-rejudgments.jsonl")
    reviews = rejudge.read_jsonl(rejudge.OUT / "candidate-label-rejudgments.jsonl")
    summary = rejudge.json.loads((rejudge.OUT / "summary.json").read_text(encoding="utf-8"))

    assert len(mappings) == 6
    assert all(row["source_quote_visible_and_fact_supported"] is True for row in mappings)
    assert all(row["exact_split_witness_rechecked"] is False for row in mappings)
    assert all(row["train_admitted"] is False for row in mappings)
    assert len(reviews) == 27
    assert all(row["prior_label_reused_as_evidence"] is False for row in reviews)
    assert summary["candidate_label_counts"] == {"full": 7, "partial": 0, "none": 20, "uncertain": 0}
    assert summary["candidate_labels_changed"] == 0


def test_authoring_v3_12_facts_share_one_bounded_unit_proposal() -> None:
    rejudge.build()
    units = rejudge.read_jsonl(rejudge.OUT / "bounded-unit-revision-proposals.jsonl")
    mappings = rejudge.read_jsonl(rejudge.OUT / "question-fact-mapping-rejudgments.jsonl")
    pair = [row for row in mappings if row["question_id"] == "authoring-v3-12"]

    assert len(pair) == 2
    assert pair[0]["unit_revision_proposal_id"] == pair[1]["unit_revision_proposal_id"]
    unit = next(row for row in units if row["unit_revision_proposal_id"] == pair[0]["unit_revision_proposal_id"])
    assert len(unit["question_fact_bindings"]) == 2
    assert unit["silver_ledger_appended"] is False


def test_nd156_appendix_family_rebinding_is_image_pinned_but_not_admitted() -> None:
    manifest = rejudge.build()
    rows = rejudge.read_jsonl(rejudge.OUT / "source-family-rebindings.jsonl")

    assert manifest["counts"]["source_family_rebindings"] == 2
    assert {row["question_id"] for row in rows} == {"unified37-b02-a-030", "unified37-b02-a-031"}
    assert {row["new_canonical_family"] for row in rows} == {"ND-156-2024::phu_luc_i"}
    assert all(row["pdf_physical_page"] == 17 and row["pdf_printed_page"] == 4 for row in rows)
    assert all(row["source_image_visually_verified"] is True for row in rows)
    assert all(row["runtime_chunk_rebuilt"] is False for row in rows)
    assert all(row["exact_split_witness_rechecked"] is False for row in rows)
    assert all(row["train_admitted"] is False for row in rows)
