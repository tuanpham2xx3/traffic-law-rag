from traffic_rag.legal_evidence import build_evidence_pack
from traffic_rag.legal_index import build_legal_indexes


def _row(chunk_id: str, *, level: str, clause: str | None, point: str | None) -> dict:
    return {
        "chunk_id": chunk_id,
        "doc_id": "ND-168-2024",
        "level": level,
        "article_path": {"article": "Điều 32", "clause": clause, "point": point},
        "heading_chain": ["Điều 32. Xử phạt"],
        "text": f"text for {chunk_id}",
        "validity": {"effective_date": "2025-01-01", "status_hint": "in_force", "effective_date_verified": True},
    }


def _fixture():
    rows = [
        _row("ND-168-2024::dieu_32::0001", level="article", clause=None, point=None),
        _row("ND-168-2024::dieu_32::khoan_1::0002", level="clause", clause="1", point=None),
        _row("ND-168-2024::dieu_32::khoan_1::diem_a::0003", level="point", clause="1", point="a"),
        _row("ND-168-2024::dieu_32::khoan_1::diem_b::0004", level="point", clause="1", point="b"),
    ]
    result = build_legal_indexes(rows)
    indexes = {
        "unit_index": result.unit_index,
        "location_index": result.location_index,
        "parent_child_index": result.parent_child_index,
        "sibling_index": result.sibling_index,
        "manifest": result.manifest,
    }
    corpus = {row["chunk_id"]: row for row in rows}
    return indexes, corpus


def test_enumerate_clause_expands_required_child_points() -> None:
    indexes, corpus = _fixture()
    pack = build_evidence_pack(
        query="Các hành vi vi phạm tại khoản 1 Điều 32 gồm những gì?",
        retrieved_chunk_ids=["ND-168-2024::dieu_32::khoan_1::0002"],
        legal_indexes=indexes,
        corpus_by_id=corpus,
    )

    assert pack.intent == "enumerate_violations"
    assert "ND-168-2024::dieu_32::khoan_1::diem_a" in pack.required_legal_units
    assert "ND-168-2024::dieu_32::khoan_1::diem_b" in pack.required_legal_units
    assert "ND-168-2024::dieu_32::khoan_1::diem_a::0003" in pack.allowed_chunk_ids
    assert "ND-168-2024::dieu_32::khoan_1::diem_b::0004" in pack.allowed_chunk_ids


def test_point_lookup_includes_parent_context() -> None:
    indexes, corpus = _fixture()
    pack = build_evidence_pack(
        query="Điểm b khoản 1 Điều 32 quy định gì?",
        retrieved_chunk_ids=["ND-168-2024::dieu_32::khoan_1::diem_b::0004"],
        legal_indexes=indexes,
        corpus_by_id=corpus,
    )

    assert pack.intent == "point_lookup"
    assert "ND-168-2024::dieu_32::khoan_1" in pack.expanded_legal_units
    assert "ND-168-2024::dieu_32::khoan_1::0002" in pack.allowed_chunk_ids
    assert "ND-168-2024::dieu_32::khoan_1::diem_b::0004" in pack.allowed_chunk_ids


def test_retrieved_seed_without_explicit_location_still_builds_pack() -> None:
    indexes, corpus = _fixture()
    pack = build_evidence_pack(
        query="Hành vi này xử lý thế nào?",
        retrieved_chunk_ids=["ND-168-2024::dieu_32::khoan_1::diem_a::0003"],
        legal_indexes=indexes,
        corpus_by_id=corpus,
    )

    assert pack.intent == "scenario_answer"
    assert pack.primary_legal_units == ["ND-168-2024::dieu_32::khoan_1::diem_a"]
    assert "ND-168-2024::dieu_32::khoan_1::diem_a::0003" in pack.allowed_chunk_ids
