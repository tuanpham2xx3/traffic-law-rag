from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer


CHUNK_ID = "TT-79-2024-BCA::dieu_14::khoan_1::0001"


def _chunk() -> dict:
    return {
        "chunk_id": CHUNK_ID,
        "doc_id": "TT-79-2024-BCA",
        "content_hash": "sha256:test",
        "article_path": {"article": "Điều 14", "clause": "1"},
        "text": "Đăng ký xe trực tuyến được thực hiện trên dịch vụ công; chủ xe phải mang xe đến kiểm tra khi thông tin không đúng.",
    }


def test_claim_verifier_requires_all_claims_to_have_cited_support() -> None:
    report = verify_claim_aware_answer(
        query="Đăng ký xe trực tuyến và phải mang xe đến kiểm tra",
        answer="Đăng ký trực tuyến; nếu thông tin sai thì phải mang xe đến kiểm tra.",
        citations=[CHUNK_ID],
        admitted_chunks=[_chunk()],
    )

    assert report["verdict"] == "passed"
    assert report["metrics"]["required_claim_count"] == 2
    assert report["metrics"]["uncovered_claim_count"] == 0


def test_claim_verifier_rejects_provider_mapping_outside_citations() -> None:
    report = verify_claim_aware_answer(
        query="Đăng ký xe trực tuyến",
        answer="Đăng ký xe trực tuyến.",
        citations=[CHUNK_ID],
        admitted_chunks=[_chunk()],
        claim_support={"claim_1": ["not-cited"]},
    )

    assert report["verdict"] == "rejected"
    codes = {item["code"] for item in report["issues"]}
    assert "legal_candidate_claim_support_outside_citations" in codes


def test_claim_verifier_rejects_citation_outside_admission() -> None:
    report = verify_claim_aware_answer(
        query="Đăng ký xe trực tuyến",
        answer="Đăng ký xe trực tuyến.",
        citations=["outside"],
        admitted_chunks=[_chunk()],
    )

    assert report["verdict"] == "rejected"
    codes = {item["code"] for item in report["issues"]}
    assert "legal_candidate_citation_outside_admission" in codes
