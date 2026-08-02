from traffic_rag.runtime.legal_candidate_selector import select_claim_aware_evidence


FIRST_ID = "TT-79-2024-BCA::dieu_14::khoan_1::0001"
SECOND_ID = "TT-79-2024-BCA::dieu_15::khoan_2::0002"


def _chunk(chunk_id: str, text: str, *, article: str = "Điều 14", clause: str = "1", rank: int = 1) -> dict:
    return {
        "chunk_id": chunk_id,
        "doc_id": "TT-79-2024-BCA",
        "content_hash": f"sha256:{chunk_id[-4:]}",
        "article_path": {"article": article, "clause": clause},
        "text": text,
        "rank": rank,
    }


def _retrieval(chunks: list[dict]) -> dict:
    return {
        "candidate_pool": [
            {"chunk_id": chunk["chunk_id"], "rank": chunk.get("rank", index), "score": 100.0 - index}
            for index, chunk in enumerate(chunks, start=1)
        ],
        "error": None,
    }


def test_selector_covers_independent_claims_with_different_chunks() -> None:
    chunks = [
        _chunk(FIRST_ID, "Quy định đăng ký xe trực tuyến lần đầu được thực hiện trên dịch vụ công."),
        _chunk(SECOND_ID, "Trường hợp thông tin không đúng thì chủ xe phải mang xe đến cơ quan đăng ký để kiểm tra.", article="Điều 15", clause="2"),
        _chunk("TT-79-2024-BCA::dieu_99::khoan_1::0999", "Quy tắc chung về xe và giao thông."),
    ]

    result = select_claim_aware_evidence(
        "Đăng ký xe trực tuyến và phải mang xe đến kiểm tra",
        _retrieval(chunks),
        chunks[:1],
        candidate_pool_chunks=chunks,
    )

    assert result.passed is True
    assert set(result.admitted_chunk_ids) == {FIRST_ID, SECOND_ID}
    assert result.uncovered_claim_ids == ()
    assert set(result.claim_support) == {"claim_1", "claim_2"}
    assert all(result.claim_support[claim_id] for claim_id in ("claim_1", "claim_2"))


def test_selector_recovers_rank_41_when_it_is_the_only_claim_support() -> None:
    distractors = [
        _chunk(
            f"TT-79-2024-BCA::dieu_{index}::khoan_1::{index:04d}",
            "Quy tắc chung về xe và giao thông.",
            article=f"Điều {index}",
            rank=index,
        )
        for index in range(1, 41)
    ]
    expected = _chunk(
        "TT-79-2024-BCA::dieu_26::khoan_2::0041",
        "Gặp sự cố kỹ thuật hoặc bất khả kháng buộc phải dừng xe trong hầm đường bộ.",
        article="Điều 26",
        clause="2",
        rank=41,
    )
    chunks = [*distractors, expected]
    result = select_claim_aware_evidence(
        "Gặp sự cố kỹ thuật hoặc bất khả kháng phải dừng xe trong hầm đường bộ",
        _retrieval(chunks),
        chunks[:10],
        candidate_pool_chunks=chunks,
    )

    assert result.passed is True
    assert result.admitted_chunk_ids == (expected["chunk_id"],)


def test_metadata_only_match_is_not_claim_support() -> None:
    chunk = _chunk(
        FIRST_ID,
        "Quy tắc chung về xe.",
    )
    chunk["title"] = "Đăng ký xe trực tuyến"
    result = select_claim_aware_evidence(
        "Đăng ký xe trực tuyến",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is False
    assert result.reason_code == "claim_coverage_missing"
    assessment = result.assessments[0]
    assert assessment.body_support is False
    assert "metadata_only_support" in assessment.reason_codes


def test_enriched_metadata_does_not_count_as_body_support() -> None:
    chunk = _chunk(FIRST_ID, "Quy tắc chung về xe.")
    chunk["enriched_text"] = "Đăng ký xe trực tuyến"
    result = select_claim_aware_evidence(
        "Đăng ký xe trực tuyến",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is False
    assert result.reason_code == "claim_coverage_missing"


def test_article_number_is_location_not_numeric_constraint() -> None:
    chunk = _chunk(
        FIRST_ID,
        "Thời hạn giấy phép là 3 năm theo quy định.",
        article="Điều 14",
    )
    result = select_claim_aware_evidence(
        "Điều 14 thời hạn 03 năm",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is True
    assert result.admitted_chunk_ids == (FIRST_ID,)


def test_exact_location_does_not_match_adjacent_article() -> None:
    chunk = _chunk(
        FIRST_ID,
        "Đăng ký xe trực tuyến được thực hiện trên dịch vụ công.",
        article="Điều 14",
    )
    result = select_claim_aware_evidence(
        "Điều 1 đăng ký xe trực tuyến",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is False
    assert "legal_location_mismatch" in result.assessments[0].reason_codes


def test_polarity_conflict_is_not_support() -> None:
    chunk = _chunk(
        FIRST_ID,
        "Người điều khiển đội mũ bảo hiểm đúng quy định.",
    )
    result = select_claim_aware_evidence(
        "Xe máy không đội mũ bảo hiểm bị xử phạt",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is False
    assert "polarity_mismatch" in result.assessments[0].reason_codes


def test_ineligible_chunk_is_never_returned_as_admitted() -> None:
    chunk = _chunk(FIRST_ID, "Đăng ký xe trực tuyến được thực hiện.")
    chunk["doc_id"] = "unofficial-document"
    result = select_claim_aware_evidence(
        "Đăng ký xe trực tuyến",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is False
    assert result.admitted_chunk_ids == ()
    assert result.reason_code == "official_legal_location_missing"


def test_candidate_pool_limit_fails_closed() -> None:
    chunks = [
        _chunk(
            f"TT-79-2024-BCA::dieu_{index}::khoan_1::{index:04d}",
            "Đăng ký xe trực tuyến được thực hiện trên dịch vụ công.",
            article=f"Điều {index}",
            rank=index,
        )
        for index in range(1, 52)
    ]
    result = select_claim_aware_evidence(
        "Đăng ký xe trực tuyến",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )

    assert result.passed is False
    assert result.reason_code == "candidate_pool_contract_violation"


def test_selector_is_deterministic_when_candidate_pool_order_changes() -> None:
    chunks = [
        _chunk(FIRST_ID, "Quy định đăng ký xe trực tuyến lần đầu được thực hiện trên dịch vụ công.", rank=2),
        _chunk(SECOND_ID, "Quy định đăng ký xe trực tuyến lần đầu được thực hiện trên dịch vụ công.", article="Điều 15", clause="2", rank=2),
    ]
    query = "Đăng ký xe trực tuyến"
    first = select_claim_aware_evidence(query, _retrieval(chunks), chunks, candidate_pool_chunks=chunks)
    second = select_claim_aware_evidence(query, _retrieval(chunks), chunks, candidate_pool_chunks=list(reversed(chunks)))

    assert first.as_dict() == second.as_dict()
