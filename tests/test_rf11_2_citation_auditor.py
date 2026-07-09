from traffic_rag.legal_evidence import audit_citations, build_evidence_pack
from tests.test_rf11_1_legal_evidence_pack import _fixture


def _pack():
    indexes, corpus = _fixture()
    return build_evidence_pack(
        query="Các hành vi vi phạm tại khoản 1 Điều 32 gồm những gì?",
        retrieved_chunk_ids=["ND-168-2024::dieu_32::khoan_1::0002"],
        legal_indexes=indexes,
        corpus_by_id=corpus,
    )


def test_clean_enumeration_answer_passes_when_required_points_are_cited() -> None:
    pack = _pack()
    citations = [
        "ND-168-2024::dieu_32::khoan_1::diem_a::0003",
        "ND-168-2024::dieu_32::khoan_1::diem_b::0004",
    ]

    audit = audit_citations(answer="Các hành vi tại Điều 32 được nêu trong nguồn.", citations=citations, evidence_pack=pack.as_dict())

    assert audit.passed is True


def test_citation_outside_pack_fails() -> None:
    pack = _pack()

    audit = audit_citations(answer="Trả lời có nguồn.", citations=["BAD::dieu_1::0001"], evidence_pack=pack.as_dict())

    assert audit.passed is False
    assert audit.invented_citations == ["BAD::dieu_1::0001"]
    assert audit.repair_action == "regenerate_with_pack"


def test_legal_unit_id_citation_fails() -> None:
    pack = _pack()

    audit = audit_citations(
        answer="Trả lời có nguồn.",
        citations=["ND-168-2024::dieu_32::khoan_1::diem_b"],
        evidence_pack=pack.as_dict(),
    )

    assert audit.passed is False
    assert audit.legal_unit_id_citations == ["ND-168-2024::dieu_32::khoan_1::diem_b"]


def test_missing_required_enumeration_unit_fails() -> None:
    pack = _pack()

    audit = audit_citations(
        answer="Chỉ trả lời một điểm.",
        citations=["ND-168-2024::dieu_32::khoan_1::diem_a::0003"],
        evidence_pack=pack.as_dict(),
    )

    assert audit.passed is False
    assert "ND-168-2024::dieu_32::khoan_1::diem_b" in audit.missing_required_units
    assert audit.repair_action == "expand_pack"


def test_validity_claim_requires_validity_evidence() -> None:
    pack = _pack().as_dict()
    pack["pack_context"][0]["validity"] = None
    pack["pack_context"][0]["effective_date"] = None

    audit = audit_citations(
        answer="Quy định này còn hiệu lực.",
        citations=[pack["pack_context"][0]["chunk_id"]],
        evidence_pack=pack,
    )

    assert audit.passed is False
    assert audit.validity_issues
