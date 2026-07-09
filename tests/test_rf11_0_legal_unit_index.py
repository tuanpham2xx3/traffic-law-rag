import json
from pathlib import Path

from traffic_eval.gates.rf11_0_legal_unit_index_gate import (
    DECISION_BLOCKED,
    DECISION_PASS_WITH_WARNINGS,
    build_gate_report,
)
from traffic_rag.legal_index import build_legal_indexes, load_corpus_rows


def _row(chunk_id: str, *, level: str = "point", article: str = "32", clause: str | None = "1", point: str | None = "b") -> dict:
    return {
        "chunk_id": chunk_id,
        "doc_id": "ND-168-2024",
        "level": level,
        "article_path": {
            "chapter": "Chương II",
            "article": f"Điều {article}",
            "clause": clause,
            "point": point,
        },
        "heading_chain": ["Chương II", f"Điều {article}. Xử phạt"],
        "text": "sample",
        "validity": {"effective_date": "2025-01-01", "status_hint": "in_force"},
    }


def test_builds_normalized_locations_and_parent_child_indexes() -> None:
    rows = [
        _row("ND-168-2024::dieu_32::0001", level="article", clause=None, point=None),
        _row("ND-168-2024::dieu_32::khoan_1::0002", level="clause", point=None),
        _row("ND-168-2024::dieu_32::khoan_1::diem_a::0003", point="a"),
        _row("ND-168-2024::dieu_32::khoan_1::diem_b::0004", point="b"),
    ]

    result = build_legal_indexes(rows)

    unit = result.unit_index["units"]["ND-168-2024::dieu_32::khoan_1::diem_b::0004"]
    assert unit["legal_unit_id"] == "ND-168-2024::dieu_32::khoan_1::diem_b"
    assert unit["parent_id"] == "ND-168-2024::dieu_32::khoan_1"
    assert result.location_index["locations"]["ND-168-2024::dieu_32::khoan_1::diem_b"] == [
        "ND-168-2024::dieu_32::khoan_1::diem_b::0004"
    ]
    assert result.parent_child_index["parent_by_child"]["ND-168-2024::dieu_32::khoan_1::diem_b"] == (
        "ND-168-2024::dieu_32::khoan_1"
    )
    assert "ND-168-2024::dieu_32::khoan_1::diem_a" in result.sibling_index["siblings_by_unit"][
        "ND-168-2024::dieu_32::khoan_1::diem_b"
    ]


def test_records_duplicate_locations_and_missing_parent_warnings() -> None:
    rows = [
        _row("ND-168-2024::dieu_32::khoan_1::diem_b::0004", point="b"),
        _row("ND-168-2024::dieu_32::khoan_1::diem_b::0999", point="b"),
    ]

    result = build_legal_indexes(rows)

    codes = [warning.code for warning in result.warnings]
    assert "duplicate_location" in codes
    assert "missing_parent" in codes
    assert result.validation_report["counts"]["duplicate_locations"] == 1


def test_keeps_d_and_dd_points_distinct() -> None:
    rows = [
        _row("ND-168-2024::dieu_32::khoan_1::diem_d::0004", point="d"),
        _row("ND-168-2024::dieu_32::khoan_1::diem_dd::0005", point="đ"),
    ]

    result = build_legal_indexes(rows)

    assert "ND-168-2024::dieu_32::khoan_1::diem_d" in result.location_index["locations"]
    assert "ND-168-2024::dieu_32::khoan_1::diem_dd" in result.location_index["locations"]
    assert result.validation_report["counts"]["duplicate_locations"] == 0


def test_gate_writes_artifacts_and_allows_warnings(tmp_path: Path) -> None:
    corpus = tmp_path / "chunks.jsonl"
    rows = [
        _row("ND-168-2024::dieu_32::0001", level="article", clause=None, point=None),
        _row("ND-168-2024::dieu_32::khoan_1::0002", level="clause", point=None),
        _row("ND-168-2024::dieu_32::khoan_1::diem_a::0003", point="a"),
        _row("ND-168-2024::dieu_32::khoan_1::diem_a::0999", point="a"),
    ]
    corpus.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")
    out_dir = tmp_path / "out"

    report = build_gate_report(corpus=corpus, out_dir=out_dir)

    assert report["decision"] == DECISION_PASS_WITH_WARNINGS
    assert (out_dir / "legal_unit_index.json").is_file()
    assert (out_dir / "legal_parent_child_index.json").is_file()
    assert (out_dir / "legal_index_warnings.jsonl").is_file()


def test_gate_blocks_missing_corpus(tmp_path: Path) -> None:
    report = build_gate_report(corpus=tmp_path / "missing.jsonl", out_dir=tmp_path / "out")

    assert report["decision"] == DECISION_BLOCKED


def test_runtime_corpus_has_expected_legal_unit_levels() -> None:
    corpus = Path("data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl")
    if not corpus.is_file():
        return
    result = build_legal_indexes(load_corpus_rows(corpus), corpus_path=corpus)
    counts = result.validation_report["counts"]["level_counts"]
    assert counts["article"] > 0
    assert counts["clause"] > 0
    assert counts["point"] > 0
