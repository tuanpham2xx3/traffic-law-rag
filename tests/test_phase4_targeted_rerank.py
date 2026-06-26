import json
from pathlib import Path

import yaml

from research.phase4_targeted_rerank import (
    lexical_score,
    location_score,
    phrase_score,
    run_benchmark,
    run_variant,
)
from chunking.bm25 import build_bm25_index


def _chunk(chunk_id: str, text: str, *, doc_id: str = "DOC", article: str = "Điều 1") -> dict:
    return {
        "chunk_id": chunk_id,
        "doc_id": doc_id,
        "official_symbol": "1/2026/TT",
        "title": "Doc",
        "topics": [],
        "article_path": {"article": article},
        "text": text,
        "enriched_text": text,
    }


def test_lexical_and_phrase_scores_prefer_matching_chunk():
    good = _chunk("good", "Dừng xe là trạng thái đứng yên tạm thời của xe.")
    bad = _chunk("bad", "Xe ưu tiên gồm xe chữa cháy và xe quân sự.")
    query = "Dừng xe được định nghĩa như thế nào?"
    assert lexical_score(query, good) > lexical_score(query, bad)
    assert phrase_score("dừng xe là trạng thái", good) > phrase_score("dừng xe là trạng thái", bad)


def test_location_score_uses_doc_and_article_hints():
    chunk = _chunk("target", "Nội dung Điều 18.", doc_id="LAW-TTATGTDB-2024", article="Điều 18")
    query = "Theo Điều 18 Luật Trật tự, an toàn giao thông đường bộ thì sao?"
    assert location_score(query, chunk) >= 2.0


def test_rerank_variant_can_promote_lower_bm25_candidate():
    chunks = [
        _chunk("bad", "đường bộ đăng ký xe"),
        _chunk("good", "Dừng xe là trạng thái đứng yên tạm thời của xe."),
    ]
    index = build_bm25_index(chunks)
    rows, _filters = run_variant(
        variant="hybrid_lexical_location_rerank",
        query="Dừng xe được định nghĩa như thế nào?",
        index=index,
        chunks_by_id={chunk["chunk_id"]: chunk for chunk in chunks},
        top_k=1,
        candidate_k=2,
    )
    assert rows[0]["chunk_id"] == "good"


def test_phase4_benchmark_smoke(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        "\n".join(
            json.dumps(row, ensure_ascii=False)
            for row in [
                _chunk("DOC::dieu_1::0001", "seed alpha"),
                _chunk("DOC::dieu_2::0002", "target beta"),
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
                        "question": "target beta",
                        "expected_doc_ids": ["DOC"],
                        "relevant_chunk_ids": ["DOC::dieu_2::0002"],
                        "category": "traffic_rules",
                        "difficulty": "easy",
                    }
                ]
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    report = run_benchmark(chunks_path=chunks, gold_paths=[gold], triage_path=None, top_k=1, candidate_k=2)
    assert report["case_count"] == 1
    assert "hybrid_lexical_location_rerank" in report["summary"]
