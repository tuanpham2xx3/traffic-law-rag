import argparse
import json
from pathlib import Path

from traffic_eval.gates.bm25_validity_location_locked_ablation import run_ablation
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")


def _exact_case_chunk(point: str, ordinal: str) -> dict:
    return {
        "chunk_id": f"ND-168-2024::dieu_32::khoan_1::diem_{point}::{ordinal}",
        "doc_id": "ND-168-2024",
        "title": "Nghi dinh 168",
        "text": f"kiem dinh khi thai xe may point {point}",
        "article_path": {"article": "Dieu 32", "clause": "1", "point": point},
        "effective_date": "2025-01-01",
        "effective_date_verified": True,
        "status_hint": "conditional_effective_date",
    }


def _validity_distractor(article: int) -> dict:
    return {
        "chunk_id": f"ND-168-2024::dieu_{article}::0001",
        "doc_id": "ND-168-2024",
        "title": "Nghi dinh 168",
        "text": "Nghi dinh 168 co hieu luc thi hanh effective_date validity kiem dinh khi thai xe may",
        "heading_chain": [f"Dieu {article}. Hieu luc thi hanh"],
        "article_path": {"article": f"Dieu {article}"},
        "effective_date": "2025-01-01",
        "effective_date_verified": True,
        "status_hint": "in_force",
    }


def _release(tmp_path: Path) -> Path:
    release = tmp_path / "release"
    release.mkdir()
    chunks = [
        _exact_case_chunk("b", "0583"),
        _exact_case_chunk("c", "0584"),
        *[_validity_distractor(article) for article in range(80, 95)],
    ]
    _write_jsonl(release / "corpus_v1_chunks.jsonl", chunks)
    return release


def _gold(tmp_path: Path) -> Path:
    gold = tmp_path / "gold.yaml"
    gold.write_text(
        """
description: exact citation recall at 10 audit fixture
default_query_date: "2026-07-06"
cases:
  - id: hidden_exact_nd168_001
    type: exact_citation_lookup
    query: "diem b khoan 1 Dieu 32 Nghi dinh 168 co hieu luc khi nao"
    expected_chunk_id: "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
    expected_location: {doc_id: "ND-168-2024", article: "32", clause: "1", point: "b"}
  - id: hidden_exact_nd168_002
    type: exact_citation_lookup
    query: "diem c khoan 1 Dieu 32 Nghi dinh 168 co hieu luc khi nao"
    expected_chunk_id: "ND-168-2024::dieu_32::khoan_1::diem_c::0584"
    expected_location: {doc_id: "ND-168-2024", article: "32", clause: "1", point: "c"}
""".strip()
        + "\n",
        encoding="utf-8",
    )
    return gold


def test_location_locked_candidate_exact_citation_recall_at_10_is_one(tmp_path):
    report = run_ablation(
        argparse.Namespace(
            release_dir=_release(tmp_path),
            gold=_gold(tmp_path),
            top_k=10,
            limit=0,
        )
    )

    new_exact = report["metrics"][RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE]["by_type"]["exact_citation_lookup"]

    assert new_exact["cases"] == 2
    assert new_exact["recall_at_10"] == 1.0
    assert new_exact["recall_at_1"] == 1.0
    assert report["metrics"][RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE]["wrong_top1_exact_citation_count"] == 0
    assert "warm_latency_ms" in report["metrics"][RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE]
    assert "warm_latency_p99_control_ratio" in report["metrics"][RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE]
