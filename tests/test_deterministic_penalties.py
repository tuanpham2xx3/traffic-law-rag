from traffic_rag.runtime.deterministic_penalties import (
    HELMET_MOTORCYCLE_TARGET,
    INSPECTION_PRICE_POLICY_CHUNKS,
    TRAFFIC_LIGHT_TARGET_BY_VEHICLE,
    inspection_fee_answer,
    reviewed_multi_penalty_answer,
)


def _inspection_price_chunks() -> list[dict[str, str]]:
    return [
        {
            "chunk_id": INSPECTION_PRICE_POLICY_CHUNKS[0],
            "text": (
                "Cơ sở đăng kiểm tự định giá dịch vụ kiểm định xe cơ giới nhưng "
                "không cao hơn giá tối đa do Ủy ban nhân dân cấp tỉnh quyết định."
            ),
        },
        {
            "chunk_id": INSPECTION_PRICE_POLICY_CHUNKS[1],
            "text": (
                "Mức giá chưa bao gồm thuế giá trị gia tăng, lệ phí cấp giấy chứng nhận "
                "kiểm định và các chi phí phát sinh khác."
            ),
        },
    ]


def test_inspection_fee_answer_explains_local_price_policy_with_citations() -> None:
    chunks = _inspection_price_chunks()

    result = inspection_fee_answer(
        query="Phí đăng kiểm xe ô tô hiện nay bao nhiêu?",
        context_chunks=chunks,
        allowed_citations=INSPECTION_PRICE_POLICY_CHUNKS,
    )

    assert result is not None
    assert result.citations == INSPECTION_PRICE_POLICY_CHUNKS
    assert "không có một mức giá đăng kiểm chung" in result.answer
    assert "UBND cấp tỉnh" in result.answer
    assert result.meta["path"] == "inspection_price_policy_v1"


def test_inspection_fee_answer_fails_closed_when_policy_evidence_is_incomplete() -> None:
    chunks = _inspection_price_chunks()[:1]

    result = inspection_fee_answer(
        query="Phí đăng kiểm xe ô tô hiện nay bao nhiêu?",
        context_chunks=chunks,
        allowed_citations=(INSPECTION_PRICE_POLICY_CHUNKS[0],),
    )

    assert result is None


def test_reviewed_multi_penalty_answer_combines_both_verified_offences() -> None:
    citations = (
        TRAFFIC_LIGHT_TARGET_BY_VEHICLE["motorcycle"],
        HELMET_MOTORCYCLE_TARGET,
    )
    chunks = [
        {
            "chunk_id": citations[0],
            "text": "Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với hành vi không chấp hành đèn tín hiệu.",
        },
        {
            "chunk_id": citations[1],
            "text": "Phạt tiền từ 400.000 đồng đến 600.000 đồng đối với hành vi không đội mũ bảo hiểm.",
        },
    ]

    result = reviewed_multi_penalty_answer(
        query="Tôi đi xe máy vừa vượt đèn đỏ vừa không đội mũ bảo hiểm thì bị xử lý thế nào?",
        context_chunks=chunks,
        allowed_citations=citations,
    )

    assert result is not None
    assert result.citations == citations
    assert "Vượt đèn đỏ" in result.answer
    assert "Không đội mũ bảo hiểm" in result.answer
    assert result.meta["path"] == "reviewed_multi_penalty_v1"


def test_reviewed_multi_penalty_answer_requires_both_evidence_chunks() -> None:
    red_light = TRAFFIC_LIGHT_TARGET_BY_VEHICLE["motorcycle"]
    result = reviewed_multi_penalty_answer(
        query="Xe máy vượt đèn đỏ và không đội mũ bảo hiểm",
        context_chunks=[{"chunk_id": red_light, "text": "Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng."}],
        allowed_citations=(red_light,),
    )

    assert result is None
