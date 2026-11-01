import pytest

from tools.data.question_controller_v2_appendix_witness import derive_appendix_witness


def _inputs():
    appendix_rows = [{
        "chunk_id": "DOC-2024::phu_luc_iii::0184", "doc_id": "DOC-2024",
        "page_start": 32, "page_end": 32, "level": "appendix",
        "heading_chain": ["Chương IV", "Phụ lục III"],
    }]
    split_rows = [
        {"chunk_id": "DOC-2024::article::0001", "source_group_id": "source-doc-group::DOC-2024",
         "split": "train", "train_admitted": True},
        {"chunk_id": "DOC-2024::article::0002", "source_group_id": "source-doc-group::DOC-2024",
         "split": "train", "train_admitted": True},
    ]
    return appendix_rows, split_rows


def test_appendix_witness_uses_physical_appendix_identity_and_uniform_train_group():
    appendix, split = _inputs()
    witness, relation = derive_appendix_witness(
        chunk_id="DOC-2024::phu_luc_iii::0184", question_id="q1",
        fact_revision_sha256="a" * 64, appendix_rows=appendix,
        source_split_rows=split, parent_split_sha256="b" * 64,
        appendix_corpus_sha256="c" * 64, source_markdown_sha256="d" * 64,
        source_pdf_sha256="e" * 64, reviewer="Codex /root",
    )
    assert witness["canonical_family"] == "DOC-2024::phụ_lục_iii"
    assert witness["component_id"] == "new::DOC-2024::phụ_lục_iii"
    assert witness["physical_page"] == 32
    assert witness["split"] == "train" and witness["train_admitted"] is True
    assert witness["witness_sha256"]
    assert relation["split"] == "train"


def test_appendix_witness_fails_if_source_group_is_not_uniformly_train_admitted():
    appendix, split = _inputs()
    split[1]["train_admitted"] = False
    with pytest.raises(ValueError, match="appendix_source_group_split_not_uniform_train"):
        derive_appendix_witness(
            chunk_id="DOC-2024::phu_luc_iii::0184", question_id="q1",
            fact_revision_sha256="a" * 64, appendix_rows=appendix,
            source_split_rows=split, parent_split_sha256="b" * 64,
            appendix_corpus_sha256="c" * 64, source_markdown_sha256="d" * 64,
            source_pdf_sha256="e" * 64, reviewer="Codex /root",
        )
