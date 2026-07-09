from traffic_rag.legal_evidence.runtime_adapter import guard_answer, rf11_cache_fingerprint
from tests.test_rf11_1_legal_evidence_pack import _fixture


def test_rf11_disabled_preserves_answer_and_citations() -> None:
    result = guard_answer(
        enabled=False,
        query="anything",
        retrieved_chunk_ids=[],
        answer="raw answer",
        citations=["BAD"],
    )

    assert result["passed"] is True
    assert result["answer"] == "raw answer"
    assert result["citations"] == ["BAD"]
    assert result["evidence_pack"] is None


def test_rf11_enabled_audits_against_pack() -> None:
    indexes, corpus = _fixture()
    result = guard_answer(
        enabled=True,
        query="Điểm b khoản 1 Điều 32 quy định gì?",
        retrieved_chunk_ids=["ND-168-2024::dieu_32::khoan_1::diem_b::0004"],
        answer="Điểm b khoản 1 Điều 32 quy định nội dung trong nguồn.",
        citations=["ND-168-2024::dieu_32::khoan_1::diem_b::0004"],
        legal_indexes=indexes,
        corpus_by_id=corpus,
    )

    assert result["passed"] is True
    assert result["evidence_pack"]["allowed_chunk_ids"]


def test_rf11_allows_only_one_repair_attempt() -> None:
    indexes, corpus = _fixture()
    result = guard_answer(
        enabled=True,
        query="Điểm b khoản 1 Điều 32 quy định gì?",
        retrieved_chunk_ids=["ND-168-2024::dieu_32::khoan_1::diem_b::0004"],
        answer="bad",
        citations=["BAD"],
        attempts=1,
        legal_indexes=indexes,
        corpus_by_id=corpus,
    )

    assert result["passed"] is False
    assert result["repair_action"] == "fail_closed"
    assert result["answer"] == ""
    assert result["citations"] == []


def test_rf11_cache_fingerprint_changes_base_key() -> None:
    assert rf11_cache_fingerprint("base", "pack") == "base:rf11:pack"
