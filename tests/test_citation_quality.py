import copy
import json
from pathlib import Path

import pytest

from traffic_corpus.citation_quality import (
    apply_citation_quality,
    load_document_registry,
    load_ocr_corrections,
)


TARGET = "ND-168-2024::dieu_6::khoan_5::diem_a::0091"


def _current_rows():
    path = Path("data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_registry_matches_current_12_document_baseline():
    rows = _current_rows()
    registry = load_document_registry()

    assert len(rows) == 4825
    assert len(registry) == 12
    assert {row["doc_id"] for row in rows} == set(registry)
    assert registry["ND-168-2024"]["title"] == "Nghị định 168/2024/NĐ-CP"
    assert registry["ND-168-2024"]["official_symbol"] == "168/2024/NĐ-CP"


def test_quality_transform_is_deterministic_and_preserves_ids():
    rows = _current_rows()
    registry = load_document_registry()
    corrections = load_ocr_corrections()

    once = apply_citation_quality(rows, registry, corrections)
    twice = apply_citation_quality(rows, registry, corrections)

    assert once == twice
    assert [row["chunk_id"] for row in once] == [row["chunk_id"] for row in rows]


def test_mandatory_sample_gets_only_reviewed_exact_corrections():
    rows = _current_rows()
    transformed = apply_citation_quality(rows, load_document_registry(), load_ocr_corrections())
    before = next(row for row in rows if row["chunk_id"] == TARGET)
    after = next(row for row in transformed if row["chunk_id"] == TARGET)

    assert after["title"] == "Nghị định 168/2024/NĐ-CP"
    assert after["official_symbol"] == "168/2024/NĐ-CP"
    assert "điều khiển xe ô tô, xe chở người" in after["heading_chain"][-1]
    assert "MỨC TRỪ ĐIỂM" in after["article_path"]["chapter"]
    assert "hành vi vi phạm" in after["text"]
    assert "vượt xe; vượt bên phải" in after["text"]
    assert "4.000.000 đồng đến 6.000.000 đồng" in after["text"]
    assert after["content_hash"] != before["content_hash"].split("|validity:", 1)[0]


def test_registry_mismatch_and_non_exact_correction_fail_closed():
    rows = _current_rows()
    registry = load_document_registry()
    registry.pop("ND-168-2024")
    with pytest.raises(ValueError, match="registry mismatch"):
        apply_citation_quality(rows, registry, load_ocr_corrections())

    corrections = copy.deepcopy(load_ocr_corrections())
    corrections[0]["original"] = "not present"
    with pytest.raises(ValueError, match="exactly once"):
        apply_citation_quality(rows, load_document_registry(), corrections)
