from __future__ import annotations

import json
from pathlib import Path

import pytest

from traffic_rag.legal_evidence.rf15_adapter import CitationIdentityError, build_evaluation_equivalences, exact_provider_citation


ROOT = Path(__file__).resolve().parents[1]


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]


def test_legacy_nd168_location_maps_only_in_evaluation() -> None:
    legacy = _rows(ROOT / "data/laws/chunks/corpus_v1_chunks.jsonl")
    current = _rows(ROOT / "data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl")
    target = next(row for row in legacy if row["chunk_id"].endswith("diem_d::0935"))
    mapping = build_evaluation_equivalences(
        legacy_chunks=[target], canonical_chunks=current,
        legacy_corpus_fingerprint="legacy", canonical_corpus_fingerprint="v8",
        source_revision="corpus-v1-validity-candidate-20260704-v8",
        effective_date_interval="2025-01-01/2026-08-14", legal_review_ref="RF15-REVIEW-001",
    )
    assert mapping[target["chunk_id"]].canonical_chunk_id.endswith("diem_d::0933")
    with pytest.raises(CitationIdentityError):
        exact_provider_citation(target["chunk_id"], allowed_chunk_ids=[mapping[target["chunk_id"]].canonical_chunk_id])


def test_missing_or_ambiguous_mapping_fails_closed() -> None:
    base = {"doc_id": "DOC", "article_path": {"article": "Điều 1"}, "content_hash": "sha256:x"}
    result = build_evaluation_equivalences(
        legacy_chunks=[{**base, "chunk_id": "DOC::legacy"}],
        canonical_chunks=[{**base, "chunk_id": "DOC::a"}, {**base, "chunk_id": "DOC::b"}],
        legacy_corpus_fingerprint="legacy", canonical_corpus_fingerprint="v8",
        source_revision="rev", effective_date_interval="interval", legal_review_ref="review",
    )
    assert result == {}


def test_exact_provider_id_passes() -> None:
    assert exact_provider_citation("DOC::dieu_1::0001", allowed_chunk_ids=["DOC::dieu_1::0001"]) == "DOC::dieu_1::0001"
