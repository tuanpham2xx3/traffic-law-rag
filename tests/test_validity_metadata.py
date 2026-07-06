import pytest

from traffic_corpus.validity import (
    apply_validity_metadata,
    load_validity_metadata,
    validate_validity_metadata,
    validate_validity_references,
)


def test_load_default_validity_metadata_contains_priority_chunks():
    metadata = load_validity_metadata()
    assert "TT-79-2024-BCA" in metadata["documents"]
    assert "TT-79-2024-BCA::dieu_39::khoan_7::0324" in metadata["chunks"]
    assert metadata["chunks"]["TT-79-2024-BCA::dieu_39::khoan_7::0324"]["transition_until"] == "2026-12-31"
    assert metadata["documents"]["ND-168-2024"]["effective_date"] == "2025-01-01"
    assert metadata["chunks"]["ND-168-2024::dieu_26::khoan_4::diem_e::0523"]["effective_date"] == "2026-01-01"
    assert metadata["chunks"]["ND-168-2024::dieu_27::khoan_1::diem_b::0552"]["effective_date"] == "2026-01-01"


def test_nd168_general_chunk_inherits_verified_effective_date():
    chunks = [
        {
            "chunk_id": "ND-168-2024::dieu_6::khoan_11::diem_a::0115",
            "doc_id": "ND-168-2024",
            "content_hash": "sha256:def",
            "enriched_text": "alcohol penalty",
        }
    ]
    [row] = apply_validity_metadata(chunks, load_validity_metadata())
    assert row["validity"]["effective_date"] == "2025-01-01"
    assert row["effective_date"] == "2025-01-01"
    assert row["effective_date_verified"] is True
    assert "01/01/2026" in row["validity"]["validity_note"]


def test_nd168_known_2026_exception_overrides_document_date():
    chunks = [
        {
            "chunk_id": "ND-168-2024::dieu_26::khoan_4::diem_e::0523",
            "doc_id": "ND-168-2024",
            "content_hash": "sha256:ghi",
            "enriched_text": "exception",
        }
    ]
    [row] = apply_validity_metadata(chunks, load_validity_metadata())
    assert row["validity"]["effective_date"] == "2026-01-01"


@pytest.mark.parametrize(
    ("chunk_id", "effective_date", "source_chunk_id"),
    [
        ("TT-105-2026-BCA::dieu_1::khoan_1::0003", "2027-07-01", "TT-105-2026-BCA::dieu_6::khoan_6::0030"),
        ("TT-105-2026-BCA::dieu_1::khoan_3::diem_b::0006", "2027-07-01", "TT-105-2026-BCA::dieu_6::khoan_6::0030"),
        ("ND-238-2026::dieu_7::khoan_1::diem_c::0015", "2028-01-01", "ND-238-2026::dieu_21::0108"),
        ("ND-238-2026::dieu_11::khoan_1::diem_b::0040", "2028-01-01", "ND-238-2026::dieu_21::0108"),
        ("ND-238-2026::dieu_7::khoan_1::diem_d::0017", "2029-01-01", "ND-238-2026::dieu_21::khoan_4::0109"),
        ("ND-238-2026::dieu_9::khoan_1::0032", "2029-01-01", "ND-238-2026::dieu_21::khoan_4::0109"),
    ],
)
def test_delayed_amendment_provisions_override_document_date(chunk_id, effective_date, source_chunk_id):
    [row] = apply_validity_metadata(
        [{"chunk_id": chunk_id, "doc_id": chunk_id.split("::", 1)[0]}],
        load_validity_metadata(),
    )
    assert row["effective_date"] == effective_date
    assert row["effective_date_verified"] is True
    assert source_chunk_id in row["validity"]["source_chunk_ids"]


def test_apply_validity_metadata_merges_doc_and_chunk_metadata():
    chunks = [
        {
            "chunk_id": "TT-79-2024-BCA::dieu_39::khoan_7::0324",
            "doc_id": "TT-79-2024-BCA",
            "content_hash": "sha256:abc",
            "enriched_text": "chunk text",
        }
    ]
    [row] = apply_validity_metadata(chunks, load_validity_metadata())
    assert row["validity"]["effective_date"] == "2025-01-01"
    assert row["validity"]["transition_until"] == "2026-12-31"
    assert "Validity metadata:" in row["enriched_text"]
    assert row["content_hash"].startswith("sha256:abc|validity:")
    assert row["related_chunk_ids"]


def test_validate_validity_metadata_rejects_bad_date():
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        validate_validity_metadata({"documents": {"DOC": {"effective_date": "01/01/2025"}}, "chunks": {}})


def test_validate_verified_date_requires_internal_and_official_evidence():
    with pytest.raises(ValueError, match="source_chunk_ids"):
        validate_validity_metadata(
            {
                "documents": {
                    "DOC": {
                        "effective_date": "2025-01-01",
                        "effective_date_verified": True,
                        "official_source_refs": ["https://example.invalid"],
                    }
                },
                "chunks": {},
            }
        )


def test_unknown_date_is_materialized_as_explicit_null():
    metadata = {
        "documents": {
            "DOC": {
                "effective_date": None,
                "effective_date_verified": False,
                "status_hint": "conditional_effective_date",
            }
        },
        "chunks": {},
    }
    [row] = apply_validity_metadata([{"chunk_id": "DOC::dieu_1::0001", "doc_id": "DOC"}], metadata)
    assert row["effective_date"] is None
    assert row["effective_date_verified"] is False
    assert row["validity"]["effective_date"] is None


def test_verified_conditional_effective_date_requires_structured_schedule():
    metadata = {
        "documents": {"DOC": {"effective_date": "2025-01-01", "effective_date_verified": True, "source_chunk_ids": ["DOC::source"], "official_source_refs": ["https://example.invalid/doc"]}},
        "chunks": {
            "DOC::dieu_1::0001": {
                "effective_date": None,
                "effective_date_verified": True,
                "status_hint": "conditional_effective_date",
                "source_chunk_ids": ["DOC::source"],
                "official_source_refs": ["https://example.invalid/doc", "https://example.invalid/schedule"],
                "validity_note": "Special conditional schedule.",
                "conditional_validity": {
                    "special_case": True,
                    "condition": "Applies by locality schedule.",
                    "schedule": [
                        {"applies_to": "City A", "effective_date": "2027-07-01"},
                    ],
                },
            }
        },
    }

    rows = [
        {"chunk_id": "DOC::source", "doc_id": "DOC", "content_hash": "sha256:source"},
        {"chunk_id": "DOC::dieu_1::0001", "doc_id": "DOC", "content_hash": "sha256:abc"},
    ]
    enriched = apply_validity_metadata(rows, metadata, validate_references=True)
    target = [row for row in enriched if row["chunk_id"] == "DOC::dieu_1::0001"][0]
    assert target["effective_date"] is None
    assert target["effective_date_verified"] is True
    assert target["conditional_validity"]["schedule"][0]["effective_date"] == "2027-07-01"
    assert "City A effective_date 2027-07-01" in target["enriched_text"]


def test_most_specific_provision_override_wins():
    metadata = {
        "documents": {"DOC": {"effective_date": "2025-01-01", "effective_date_verified": False}},
        "provisions": {
            "DOC::dieu_1": {
                "effective_date": "2026-01-01",
                "validity_note": "Delayed provision.",
            }
        },
        "chunks": {},
    }
    [row] = apply_validity_metadata([{"chunk_id": "DOC::dieu_1::khoan_2::0001", "doc_id": "DOC"}], metadata)
    assert row["effective_date"] == "2026-01-01"


def test_reference_validation_rejects_dangling_override():
    metadata = {"documents": {}, "chunks": {"DOC::missing": {"effective_date_verified": False}}}
    with pytest.raises(ValueError, match="missing chunk"):
        validate_validity_references(metadata, [{"chunk_id": "DOC::present", "doc_id": "DOC"}])


def test_validate_rejects_impossible_iso_date():
    with pytest.raises(ValueError, match="real ISO date"):
        validate_validity_metadata({"documents": {"DOC": {"effective_date": "2025-02-30"}}, "chunks": {}})


def test_provision_prefix_does_not_match_another_article():
    metadata = {
        "documents": {"DOC": {"effective_date": "2025-01-01", "effective_date_verified": False}},
        "provisions": {
            "DOC::dieu_1": {
                "effective_date": "2026-01-01",
                "effective_date_verified": False,
                "validity_note": "Only article 1.",
            }
        },
        "chunks": {},
    }
    [row] = apply_validity_metadata([{"chunk_id": "DOC::dieu_10::0001", "doc_id": "DOC"}], metadata)
    assert row["effective_date"] == "2025-01-01"


def test_validity_hash_is_idempotent():
    metadata = {
        "documents": {"DOC": {"effective_date": "2025-01-01", "effective_date_verified": False}},
        "chunks": {},
    }
    [once] = apply_validity_metadata(
        [{"chunk_id": "DOC::dieu_1::0001", "doc_id": "DOC", "content_hash": "sha256:abc"}],
        metadata,
    )
    [twice] = apply_validity_metadata([once], metadata)
    assert twice["content_hash"] == once["content_hash"]
