import json
from pathlib import Path

import yaml

from research.graph_validity import GraphValidityIndex, chunk_ref, extract_article_refs, merge_ranked_rows
from research.phase5_graph_validity import run_benchmark


def test_chunk_ref_parses_article_clause_and_point():
    chunk = {
        "doc_id": "DOC",
        "article_path": {"article": "Điều 39", "clause": "1", "point": "đ"},
    }
    ref = chunk_ref(chunk)
    assert ref.doc_id == "DOC"
    assert ref.article == "39"
    assert ref.clause == "1"
    assert ref.point == "dd"


def test_extract_article_refs_from_query_text():
    refs = extract_article_refs("Theo điểm a khoản 2 Điều 57 và Điều 88 thì sao?")
    assert refs == {"57", "88"}


def test_same_article_neighbors_and_related_chunks():
    chunks = [
        {"chunk_id": "DOC::dieu_1::khoan_1::0001", "doc_id": "DOC", "article_path": {"article": "Điều 1", "clause": "1"}, "text": "a"},
        {"chunk_id": "DOC::dieu_1::khoan_2::0002", "doc_id": "DOC", "article_path": {"article": "Điều 1", "clause": "2"}, "text": "b"},
        {
            "chunk_id": "DOC::dieu_2::0003",
            "doc_id": "DOC",
            "article_path": {"article": "Điều 2"},
            "text": "c",
            "related_chunk_ids": ["DOC::dieu_1::khoan_1::0001"],
        },
    ]
    graph = GraphValidityIndex(chunks)
    assert graph.same_article_neighbors("DOC::dieu_1::khoan_1::0001") == ["DOC::dieu_1::khoan_2::0002"]
    assert graph.related_chunks("DOC::dieu_2::0003") == ["DOC::dieu_1::khoan_1::0001"]


def test_validity_expansion_requires_validity_query_hint():
    chunks = [
        {
            "chunk_id": "DOC::effective",
            "doc_id": "DOC",
            "article_path": {"article": "Điều 9"},
            "text": "có hiệu lực thi hành",
            "validity": {"effective_date": "2025-01-01"},
        }
    ]
    graph = GraphValidityIndex(chunks)
    assert graph.validity_expansion("Văn bản có hiệu lực khi nào?", ["DOC"]) == ["DOC::effective"]
    assert graph.validity_expansion("Mức phạt là bao nhiêu?", ["DOC"]) == []


def test_merge_ranked_rows_can_promote_keyword_expansion():
    chunks = [
        {
            "chunk_id": "DOC::seed",
            "doc_id": "DOC",
            "article_path": {"article": "Điều 1"},
            "text": "seed",
        },
        {
            "chunk_id": "DOC::target",
            "doc_id": "DOC",
            "article_path": {"article": "Điều 2"},
            "text": "nguồn gốc quyền sở hữu nghĩa vụ tài chính",
        },
    ]
    graph = GraphValidityIndex(chunks)
    rows = merge_ranked_rows(
        base_rows=[{"chunk_id": "DOC::seed", "doc_id": "DOC", "score": 1.0}],
        expansion_ids=[("DOC::target", "keyword")],
        graph=graph,
        query="nguồn gốc quyền sở hữu nghĩa vụ tài chính",
        top_k=1,
    )
    assert rows[0]["chunk_id"] == "DOC::target"


def test_phase5_benchmark_smoke(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        "\n".join(
            json.dumps(row, ensure_ascii=False)
            for row in [
                {
                    "chunk_id": "DOC::dieu_1::0001",
                    "doc_id": "DOC",
                    "official_symbol": "1/2026/TT",
                    "title": "Doc",
                    "topics": [],
                    "article_path": {"article": "Điều 1"},
                    "text": "seed alpha",
                    "enriched_text": "seed alpha",
                },
                {
                    "chunk_id": "DOC::dieu_9::0002",
                    "doc_id": "DOC",
                    "official_symbol": "1/2026/TT",
                    "title": "Doc",
                    "topics": [],
                    "article_path": {"article": "Điều 9"},
                    "text": "văn bản có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025",
                    "enriched_text": "văn bản có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025",
                },
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    gold = tmp_path / "gold.yaml"
    gold.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "case-1",
                        "question": "Văn bản có hiệu lực từ ngày nào?",
                        "expected_doc_ids": ["DOC"],
                        "relevant_chunk_ids": ["DOC::dieu_9::0002"],
                        "category": "validity_effective_date",
                        "difficulty": "easy",
                    }
                ]
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    metadata = tmp_path / "validity.yaml"
    metadata.write_text("documents: {}\nchunks: {}\n", encoding="utf-8")
    report = run_benchmark(
        chunks_path=chunks,
        gold_paths=[gold],
        metadata_path=metadata,
        triage_path=None,
        top_k=1,
        candidate_k=2,
    )
    assert report["case_count"] == 1
    assert "bm25_graph_validity_combo" in report["summary"]
