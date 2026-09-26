from traffic_rag.runtime.legal_candidate_gate import (
    _required_phrases,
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


def test_candidate_answer_ignores_markdown_list_ordinals_as_legal_numbers() -> None:
    chunk = registration_chunk()
    chunk["text"] = "Ho so gom giay khai dang ky xe va chung nhan nguon goc xe."
    report = verify_legal_candidate_answer(
        answer="1. Giay khai dang ky xe.\n2. Chung nhan nguon goc xe.",
        citations=[REGISTRATION_ID],
        admitted_chunks=[chunk],
    )
    assert report["verdict"] == "passed"


def test_candidate_answer_normalizes_leading_zero_dimensions() -> None:
    chunk = registration_chunk()
    chunk["text"] = "Ho so can 02 anh mau co 04 cm x 06 cm."
    report = verify_legal_candidate_answer(
        query="Can chuan bi anh the kich co nao?",
        answer="Can 2 anh mau kich co 4 x 6 cm.",
        citations=[REGISTRATION_ID],
        admitted_chunks=[chunk],
    )
    assert report["verdict"] == "passed"


def test_candidate_answer_accepts_echoed_query_number_when_source_has_range() -> None:
    chunk = registration_chunk()
    chunk["text"] = "Vuot qua tai trong tren 10 phan tram den 20 phan tram thi bi xu phat."
    report = verify_legal_candidate_answer(
        query="Xe vuot tai 15 phan tram bi phat the nao?",
        answer="Muc 15 phan tram thuoc khoang tren 10 den 20 phan tram.",
        citations=[REGISTRATION_ID],
        admitted_chunks=[chunk],
    )
    assert report["verdict"] == "passed"


def test_candidate_answer_accepts_query_matched_exception_negation() -> None:
    chunk = registration_chunk()
    chunk["text"] = (
        "Phai dua xe den co quan dang ky xe de kiem tra, "
        "tru truong hop dang ky xe truc tuyen toan trinh."
    )
    report = verify_legal_candidate_answer(
        query="Dang ky xe truc tuyen toan trinh co can dua xe den kiem tra khong?",
        answer="Khong can dua xe den co quan dang ky xe de kiem tra.",
        citations=[REGISTRATION_ID],
        admitted_chunks=[chunk],
    )
    assert report["verdict"] == "passed"


def test_candidate_answer_accepts_equivalent_source_prohibition_wording() -> None:
    chunk = registration_chunk()
    chunk["text"] = "Khong su dung long duong, via he duong cao toc cho muc dich nay."
    report = verify_legal_candidate_answer(
        query="Co duoc dung long duong cao toc khong?",
        answer="Khong duoc dung long duong cao toc cho muc dich nay.",
        citations=[REGISTRATION_ID],
        admitted_chunks=[chunk],
    )
    assert report["verdict"] == "passed"


def test_issue_phrase_matching_uses_word_boundaries() -> None:
    phrases = _required_phrases(
        "Khi gặp sự cố kỹ thuật hoặc trường hợp bất khả kháng buộc phải dừng xe trong hầm đường bộ, người lái phải làm gì?"
    )

    assert "hang b" not in phrases


def test_candidate_pool_can_recover_precise_chunk_outside_prompt_context() -> None:
    expected_id = "LAW-TTATGTDB-2024::dieu_26::khoan_2::0015"
    distractors = [
        {
            "chunk_id": f"LAW-TTATGTDB-2024::dieu_{index}::khoan_1::000{index}",
            "doc_id": "LAW-TTATGTDB-2024",
            "content_hash": f"sha256:{index}",
            "article_path": {"article": f"Điều {index}", "clause": "1"},
            "text": "Quy tắc giao thông chung.",
        }
        for index in (10, 11, 12)
    ]
    expected = {
        "chunk_id": expected_id,
        "doc_id": "LAW-TTATGTDB-2024",
        "content_hash": "sha256:expected",
        "article_path": {"article": "Điều 26", "clause": "2"},
        "text": "Gặp sự cố kỹ thuật hoặc bất khả kháng buộc phải dừng xe trong hầm đường bộ.",
    }
    chunks = [*distractors, expected]
    retrieval = {
        "ranked_chunks": [{"rank": index, "chunk_id": chunk["chunk_id"], "score": 1.0} for index, chunk in enumerate(chunks, 1)],
        "candidate_pool": [{"rank": index, "chunk_id": chunk["chunk_id"], "score": 1.0} for index, chunk in enumerate(chunks, 1)],
        "candidate_pool_ids": [chunk["chunk_id"] for chunk in chunks],
        "error": None,
    }

    result = evaluate_legal_candidate_gate(
        "Gặp sự cố kỹ thuật hoặc bất khả kháng buộc phải dừng xe trong hầm đường bộ phải làm gì?",
        retrieval,
        distractors,
        candidate_pool_chunks=chunks,
    )

    assert result.passed is True
    assert expected_id in result.admitted_chunk_ids
def test_replacement_contrast_does_not_treat_not_repealed_as_unsupported_negation() -> None:
    from traffic_rag.runtime.legal_candidate_gate import verify_legal_candidate_answer

    chunk_id = "TT-51-2025-BCA::dieu_37::khoan_4::0010"
    result = verify_legal_candidate_answer(
        answer="Phá»¥ lá»¥c nÃ y khÃ´ng bá»‹ bÃ£i bá» mÃ  Ä‘Æ°á»£c thay tháº¿ báº±ng Phá»¥ lá»¥c sá»‘ 02 kÃ¨m theo ThÃ´ng tÆ° nÃ y.",
        citations=[chunk_id],
        admitted_chunks=[{"chunk_id": chunk_id, "text": "Thay tháº¿ Phá»¥ lá»¥c sá»‘ 02 báº±ng Phá»¥ lá»¥c sá»‘ 02 ban hÃ nh kÃ¨m theo ThÃ´ng tÆ° nÃ y."}],
        query="Phá»¥ lá»¥c bá»‹ bÃ£i bá» hay Ä‘Æ°á»£c thay tháº¿?",
    )
    assert result["verdict"] == "passed"
