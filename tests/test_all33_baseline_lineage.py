import pytest

from tools.data.all33_baseline_lineage import canonical_family, consumed_chunks


def test_multipart_family_is_canonicalized_without_ordinal():
    assert canonical_family("LAW-TTATGTDB-2024-P1::dieu_57::khoan_1::0123") == "LAW-TTATGTDB-2024::dieu_57"
    assert canonical_family("ND-151-2024-PART2::dieu_18::0002") == "ND-151-2024::dieu_18"


def test_consumed_negatives_and_extra_positives_are_counted():
    rows = [{"id": "q1", "positive": {"chunk_id": "D::dieu_1::001"},
             "additional_positives": [{"chunk_id": "D::dieu_2::002"}],
             "hard_negatives": [{"chunk_id": "D::dieu_3::003"}],
             "candidates": [{"chunk_id": "D::dieu_4::004"}]}]
    result = consumed_chunks(rows, "train")
    assert {row["family"] for row in result} == {"D::dieu_1", "D::dieu_2", "D::dieu_3"}
    assert len(result) == 3


def test_unknown_legal_family_fails_closed():
    with pytest.raises(ValueError, match="legal_family_unresolved"):
        canonical_family("D::unlocated::001")


def test_explicit_unlocated_fallback_requires_whole_instrument_protection():
    rows = [{"id": "q1", "positive": {"chunk_id": "D::section_or_paragraph::001"}}]
    record = consumed_chunks(rows, "train", fallback_unlocated=True)[0]
    assert record["family"] == "D::unlocated_baseline_chunk"
    assert record["location_status"] == "unlocated_chunk_requires_instrument_level_eval_protection"


def test_legacy_table_prefix_keeps_real_instrument_identity():
    rows = [{"id": "q1", "positive": {"chunk_id": "table::TT-55-2022-TT-BTC::p3::row-001"}}]
    record = consumed_chunks(rows, "train", fallback_unlocated=True)[0]
    assert record["family"] == "TT-55-2022-TT-BTC::unlocated_baseline_chunk"
