import json

import pytest

from traffic_eval.gates.h1_source_pack import (
    assert_blind_corpus_path,
    build_packs,
    build_source_pack,
    explicit_terms,
    load_chunks,
)


def chunk(chunk_id, doc_id, text, article):
    return {
        "chunk_id": chunk_id,
        "doc_id": doc_id,
        "official_symbol": "01/2026/XX",
        "title": "Văn bản thử nghiệm",
        "article_path": {"article": article},
        "heading_chain": [article],
        "level": "article",
        "text": text,
        "enriched_text": text,
        "source_md": f"{doc_id}.md",
        "content_hash": f"sha256:{chunk_id}",
    }


CHUNKS = [
    chunk("doc-a::1", "doc-a", "Điều 1. Phạm vi chung.", "Điều 1"),
    chunk("doc-a::2", "doc-a", "Điều 2. Thủ tục đăng ký xe.", "Điều 2"),
    chunk("doc-a::3", "doc-a", "Điều 3. Ngoại lệ đăng ký xe.", "Điều 3"),
    chunk("doc-b::1", "doc-b", "Điều 1. Kiểm định phương tiện.", "Điều 1"),
]


def test_requires_explicit_terms_and_never_uses_question_as_query():
    with pytest.raises(ValueError, match="legal_terms"):
        explicit_terms({"brief_id": "b1", "question": "Thủ tục đăng ký xe?"})


def test_literal_pack_includes_adjacent_same_document_context():
    pack = build_source_pack(
        {"brief_id": "b1", "legal_terms": ["thủ tục đăng ký xe"]},
        CHUNKS,
        neighbor_window=1,
    )
    assert pack["blind_to_retrieval"] is True
    assert pack["method"] == "literal_explicit_legal_term_scan"
    assert pack["match_count"] == 1
    match = pack["documents"][0]["matches"][0]
    assert match["matched_chunk"]["chunk_id"] == "doc-a::2"
    assert [item["chunk_id"] for item in match["context_chunks"]] == [
        "doc-a::1",
        "doc-a::2",
        "doc-a::3",
    ]


def test_term_match_all_and_document_filter_are_deterministic():
    brief = {
        "brief_id": "b1",
        "legal_terms": ["điều 2", "đăng ký xe"],
        "term_match": "all",
        "source_doc_ids": ["doc-a"],
    }
    first = build_source_pack(brief, CHUNKS)
    second = build_source_pack(brief, CHUNKS)
    assert first == second
    assert first["match_count"] == 1


def test_source_pack_does_not_cross_document_boundary_for_neighbors():
    pack = build_source_pack(
        {"brief_id": "b1", "legal_terms": ["kiểm định"]},
        CHUNKS,
        neighbor_window=3,
    )
    context = pack["documents"][0]["matches"][0]["context_chunks"]
    assert [item["doc_id"] for item in context] == ["doc-b"]


def test_duplicate_brief_ids_fail_closed():
    briefs = [
        {"brief_id": "same", "legal_terms": ["đăng ký"]},
        {"brief_id": "same", "legal_terms": ["kiểm định"]},
    ]
    with pytest.raises(ValueError, match="unique"):
        build_packs(briefs, CHUNKS)


@pytest.mark.parametrize(
    "path",
    [
        "data/laws/eval/corpus_v1_retrieval_report.json",
        "data/laws/chunks/corpus_v1_bm25.json",
        "data/laws/eval/research/c1/output.jsonl",
        "data/laws/eval/research/c2/output.jsonl",
    ],
)
def test_retrieval_derived_paths_are_rejected(path):
    with pytest.raises(ValueError, match="refusing"):
        assert_blind_corpus_path(__import__("pathlib").Path(path))


def test_load_chunks_accepts_only_valid_raw_chunk_jsonl(tmp_path):
    path = tmp_path / "corpus_chunks.jsonl"
    path.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in CHUNKS),
        encoding="utf-8",
    )
    assert load_chunks(path) == CHUNKS
    invalid = tmp_path / "retrieval_report_chunks.jsonl"
    invalid.write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="refusing"):
        load_chunks(invalid)
