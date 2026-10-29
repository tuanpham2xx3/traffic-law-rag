import pytest

from tools.data.amendment_authoring_packets import build_authoring_packets


def taxonomy(frozen=True):
    return {
        "schema": "amendment-semantic-taxonomy-v1", "frozen": frozen,
        "topics": ["fees_finance", "sanctions", "other_normative"],
        "complexity_dimensions": ["numeric_threshold", "condition_or_exception", "enumeration"],
        "excluded": ["appendix_or_form", "non_article_context"],
    }


def fixtures(count=12):
    eligible, units, chunks = [], [], []
    topics = ["fees_finance", "sanctions", "other_normative"]
    flags = [["numeric_threshold"], ["condition_or_exception"], ["enumeration"]]
    for index in range(count):
        doc = "ND-156-2024" if index % 2 == 0 else "ND-176-2024"
        family = f"{doc}::dieu_{index + 1}"
        text = f"Điều {index + 1}. Nội dung nguồn chính xác {index}."
        eligible.append({"canonical_family": family, "doc_id": doc,
                         "disposition": "eligible_for_authoring_review",
                         "current_split": "quarantine", "train_admitted": False})
        units.append({"unit_id": family, "instrument": doc, "article_family": family,
                      "text": text, "topic": topics[index % 3], "complexity_score": 2,
                      "complexity_flags": flags[index % 3],
                      "disposition": "normative_answer_unit"})
        chunks.append({"chunk_id": f"{family}::{index:04d}", "doc_id": doc, "text": text,
                       "page_start": index + 1, "page_end": index + 1,
                       "source_md": f"source/{doc}.md", "source_edition": "edition-v1",
                       "source_revision_sha256": "a" * 64, "content_hash": "sha256:" + "b" * 64,
                       "article_path": {"article": f"Điều {index + 1}", "clause": None, "point": None},
                       "train_admitted": False})
    return eligible, units, chunks


def test_materializes_twelve_unique_exact_source_family_packets_without_labels():
    eligible, units, chunks = fixtures()
    result = build_authoring_packets(taxonomy(), eligible, units, chunks)
    assert result["gate"] == "PASS_AUTHORING_PACKETS"
    assert len(result["packets"]) == 12
    assert len({row["canonical_family"] for row in result["packets"]}) == 12
    assert {row["doc_id"] for row in result["packets"]} == {"ND-156-2024", "ND-176-2024"}
    assert len({row["topic"] for row in result["packets"]}) == 3
    assert len({row["assigned_style"] for row in result["packets"]}) == 4
    for row in result["packets"]:
        chunk = next(item for item in chunks if item["chunk_id"] == row["source"]["chunk_id"])
        assert row["source"]["passage"] == chunk["text"]
        assert row["review_status"] == "pending_author_and_label_review"
        assert not ({"query", "required_facts", "candidates", "label"} & set(row))
        assert row["train_admitted"] is False


def test_nonfrozen_or_wrong_schema_taxonomy_blocks():
    eligible, units, chunks = fixtures()
    value = taxonomy(False)
    result = build_authoring_packets(value, eligible, units, chunks)
    assert result["gate"] == "STOP_NOT_MET_AUTHORING_PACKETS"
    assert "taxonomy_not_frozen" in result["issues"]


def test_ineligible_family_or_nonexact_source_never_enters_packet():
    eligible, units, chunks = fixtures()
    eligible[0]["disposition"] = "blocked"
    chunks[1]["text"] = "different source"
    result = build_authoring_packets(taxonomy(), eligible, units, chunks)
    assert result["gate"] == "STOP_NOT_MET_AUTHORING_PACKETS"
    assert result["metrics"]["packets"] == 10
    assert "fewer_than_12_eligible_exact_families" in result["issues"]


def test_duplicate_family_and_missing_source_revision_are_rejected():
    eligible, units, chunks = fixtures()
    units.append(dict(units[0]))
    chunks[0]["source_revision_sha256"] = "bad"
    result = build_authoring_packets(taxonomy(), eligible, units, chunks)
    assert "source_revision_invalid" in result["issues"]
    assert len({row["canonical_family"] for row in result["packets"]}) == len(result["packets"])
