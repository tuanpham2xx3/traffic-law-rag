import pytest

from research.validity_metadata import apply_validity_metadata, load_validity_metadata, validate_validity_metadata


def test_load_default_validity_metadata_contains_priority_chunks():
    metadata = load_validity_metadata()
    assert "TT-79-2024-BCA" in metadata["documents"]
    assert "TT-79-2024-BCA::dieu_39::khoan_7::0324" in metadata["chunks"]
    assert metadata["chunks"]["TT-79-2024-BCA::dieu_39::khoan_7::0324"]["transition_until"] == "2026-12-31"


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

