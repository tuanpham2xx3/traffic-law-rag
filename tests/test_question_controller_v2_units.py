import copy
import hashlib

import pytest

from tools.data.question_controller_v2_units import (
    UnitDerivativeError,
    build_ledger_derivative,
    validate_candidate_labels,
)


def proposal(qid, family, fact, quote, source_path, source_sha, previous=None):
    return {
        "proposal_id": f"{qid}::fact-0",
        "question_id": qid,
        "canonical_family_as_reviewed": family,
        "proposed_bounded_unit_fact": fact,
        "source_markdown_path": source_path,
        "source_markdown_sha256": source_sha,
        "source_quote": quote,
        "source_quote_sha256": hashlib.sha256(quote.encode("utf-8")).hexdigest(),
        "source_quote_verified_exact_after_page_marker_and_whitespace_normalization": True,
        "previous_bounded_unit_id": previous,
    }


def test_parent_ledger_is_immutable_and_nd67_gaps_get_separate_units():
    source = (
        "Điều 7. Phạm vi\n\nDoanh nghiệp bảo hiểm có trách nhiệm bồi thường.\n"
        "Hành động cố ý gây thiệt hại của chủ xe cơ giới, người lái xe hoặc người bị thiệt hại."
    ).encode("utf-8")
    source_hash = hashlib.sha256(source).hexdigest()
    parents = [{"stable_unit_id": "old-1", "canonical_family": "ND-67-2023::dieu_7", "fact": "old"}]
    before = copy.deepcopy(parents)
    props = [
        proposal("q-insured-scope", "ND-67-2023::dieu_7", "Insurer covers noncontractual third-party harm.",
                 "Doanh nghiệp bảo hiểm có trách nhiệm bồi thường.", "ND-67.md", source_hash),
        proposal("q-intentional-damage", "ND-67-2023::dieu_7", "Intentional damage by listed actors is excluded.",
                 "Hành động cố ý gây thiệt hại của chủ xe cơ giới, người lái xe hoặc người bị thiệt hại.",
                 "ND-67.md", source_hash),
    ]

    result = build_ledger_derivative(
        parents, props, parent_ledger_sha256="b" * 64,
        source_bytes_by_path={"ND-67.md": source}, reviewer="Codex /root",
    )

    assert parents == before
    assert result["parent_ledger_sha256"] == "b" * 64
    assert result["parent_unit_count"] == 1
    assert len(result["new_units"]) == 2
    assert {row["canonical_family"] for row in result["new_units"]} == {"ND-67-2023::dieu_7"}
    assert {row["question_id"] for row in result["new_units"]} == {"q-insured-scope", "q-intentional-damage"}
    assert all(row["train_admitted"] is False and row["reviewer"] == "Codex /root" for row in result["new_units"])


def test_derivative_rejects_unverified_or_duplicate_unit():
    source = "một quote chuẩn".encode("utf-8")
    source_hash = hashlib.sha256(source).hexdigest()
    item = proposal("q1", "DOC::dieu_1", "fact", "một quote chuẩn", "doc.md", source_hash)
    bad = dict(item, source_quote_verified_exact_after_page_marker_and_whitespace_normalization=False)
    with pytest.raises(UnitDerivativeError, match="source_quote_not_verified"):
        build_ledger_derivative([], [bad], parent_ledger_sha256="c" * 64,
                                source_bytes_by_path={"doc.md": source}, reviewer="Codex /root")
    with pytest.raises(UnitDerivativeError, match="duplicate_fact_in_derivative"):
        build_ledger_derivative([], [item, dict(item, proposal_id="q1::fact-0-copy")],
                                parent_ledger_sha256="c" * 64,
                                source_bytes_by_path={"doc.md": source}, reviewer="Codex /root")


def test_page_image_verified_ocr_correction_is_a_new_source_quote_revision():
    ocr_quote = "Tiền được gửi vào tài khoản riêng tại ngân hàng kế từ ngày niêm yết."
    corrected_quote = "Tiền được gửi vào tài khoản riêng tại ngân hàng kể từ ngày niêm yết."
    source = f"Khoản 1. {ocr_quote}".encode("utf-8")
    source_hash = hashlib.sha256(source).hexdigest()
    item = proposal("q-corrected", "ND-156-2024::dieu_7", "Tiền được gửi kể từ ngày niêm yết.",
                    corrected_quote, "ND-156.md", source_hash)
    item.update({
        "ocr_quote_original": ocr_quote,
        "ocr_corrections": [{"ocr_text": "kế từ", "verified_text": "kể từ"}],
        "source_image_verification": {
            "verified": True, "method": "PDF_PAGE_IMAGE_REVIEW", "physical_page": 3,
            "pdf_sha256": "d" * 64, "reviewer": "Codex /root",
        },
    })
    result = build_ledger_derivative([], [item], parent_ledger_sha256="c" * 64,
                                     source_bytes_by_path={"ND-156.md": source}, reviewer="Codex /root")
    assert result["new_units"][0]["source_quote"] == corrected_quote
    assert result["new_units"][0]["source_image_verification"]["physical_page"] == 3


def test_partial_candidate_cannot_be_labeled_negative():
    candidates = [
        {"label": "positive", "supported_fact_indices": [0], "passage": "evidence"},
        {"label": "negative", "supported_fact_indices": [0], "passage": "partial answer", "reason": "wrong label"},
        {"label": "negative", "supported_fact_indices": [], "passage": "unrelated 1", "reason": "supports zero facts"},
        {"label": "negative", "supported_fact_indices": [], "passage": "unrelated 2", "reason": "supports zero facts"},
    ]
    with pytest.raises(UnitDerivativeError, match="negative_supports_required_fact"):
        validate_candidate_labels(candidates, fact_count=1)


def test_duplicate_negative_passage_is_not_counted_as_two():
    candidates = [
        {"label": "positive", "supported_fact_indices": [0], "passage": "evidence"},
        {"label": "negative", "supported_fact_indices": [], "passage": "same passage", "reason": "zero facts"},
        {"label": "negative", "supported_fact_indices": [], "passage": "same   passage", "reason": "zero facts"},
    ]
    with pytest.raises(UnitDerivativeError, match="negative_passage_duplicate_or_insufficient"):
        validate_candidate_labels(candidates, fact_count=1)
