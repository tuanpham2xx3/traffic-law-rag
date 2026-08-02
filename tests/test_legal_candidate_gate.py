from traffic_rag.runtime.legal_candidate_gate import (
    evaluate_legal_candidate_gate,
    verify_legal_candidate_answer,
)


REGISTRATION_ID = "TT-79-2024-BCA::dieu_14::khoan_1::diem_d::0096"


def registration_chunk() -> dict:
    return {
        "chunk_id": REGISTRATION_ID,
        "doc_id": "TT-79-2024-BCA",
        "content_hash": "sha256:test",
        "article_path": {"article": "Điều 14", "clause": "1", "point": "d"},
        "official_symbol": "79/2024/TT-BCA",
        "title": "Đăng ký xe lần đầu trực tuyến",
        "text": (
            "Thực hiện đăng ký xe lần đầu bằng dịch vụ công trực tuyến toàn trình. "
            "Trường hợp thông tin bản chà số máy, số khung không đúng với thông tin "
            "đã kê khai thì chủ xe phải mang xe đến cơ quan đăng ký xe để kiểm tra."
        ),
    }


def retrieval(chunk_id: str = REGISTRATION_ID) -> dict:
    return {
        "ranked_chunks": [{"rank": 1, "chunk_id": chunk_id, "score": 50.0}],
        "retrieved_chunk_ids": [chunk_id],
        "error": None,
    }


def test_precise_official_registration_evidence_is_admitted() -> None:
    result = evaluate_legal_candidate_gate(
        "Dang ky xe truc tuyen lan dau co phai mang xe den kiem tra khong?",
        retrieval(),
        [registration_chunk()],
    )
    assert result.passed is True
    assert result.admitted_chunk_ids == (REGISTRATION_ID,)


def test_generic_or_unlocated_chunk_is_rejected_before_provider() -> None:
    chunk = {
        "chunk_id": "chunk-1",
        "doc_id": "doc-1",
        "text": "Context chung về xe và giao thông.",
    }
    result = evaluate_legal_candidate_gate(
        "Dang ky xe truc tuyen lan dau co phai mang xe den kiem tra khong?",
        retrieval("chunk-1"),
        [chunk],
    )
    assert result.passed is False
    assert result.reason_code == "official_legal_location_missing"


def test_candidate_answer_rejects_number_or_negation_absent_from_source() -> None:
    report = verify_legal_candidate_answer(
        answer="Không cần mang xe đến kiểm tra và được xử lý trong 2 ngày.",
        citations=[REGISTRATION_ID],
        admitted_chunks=[registration_chunk()],
    )
    assert report["verdict"] == "rejected"
    codes = {item["code"] for item in report["issues"]}
    assert "legal_candidate_number_unsupported" in codes
    assert "legal_candidate_polarity_unsupported" in codes


def test_candidate_answer_accepts_source_grounded_condition() -> None:
    report = verify_legal_candidate_answer(
        answer=(
            "Nếu thông tin bản chà số máy, số khung không đúng với thông tin đã kê khai "
            "thì chủ xe phải mang xe đến cơ quan đăng ký xe để kiểm tra."
        ),
        citations=[REGISTRATION_ID],
        admitted_chunks=[registration_chunk()],
    )
    assert report["verdict"] == "passed"
