import json

from traffic_rag.runtime.retriever import (
    DEFAULT_RETRIEVER_VARIANT,
    RETRIEVER_BM25_SAFE_ROUTER,
    ROLLBACK_RETRIEVER_VARIANT,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
    _chunk_supports_scenario_issue,
    _intent_for_action,
    _resolve_target_chunk_ids,
    _conversational_query_additions,
    config_from_env,
)
from traffic_rag.query_understanding.legal_evidence_profiles import infer_profile_intent


def _write_chunks(tmp_path, chunks):
    path = tmp_path / "chunks.jsonl"
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n", encoding="utf-8")
    return path


def _scenario_chunks():
    return [
        {
            "chunk_id": "ND-168-2024::dieu_7::khoan_7::diem_c::0164",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghị định 168",
            "topics": ["penalty_points"],
            "article_path": {"article": "Dieu 7", "clause": "7", "point": "c"},
            "heading_chain": ["Điều 7"],
            "text": "xe mo to xe gan may khong chap hanh hieu lenh cua den tin hieu giao thong den do phat tien tru diem",
        },
        {
            "chunk_id": "ND-168-2024::dieu_7::khoan_3::diem_a::0149",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghị định 168",
            "topics": ["penalty_points"],
            "article_path": {"article": "Dieu 7", "clause": "3", "point": "a"},
            "heading_chain": ["Điều 7"],
            "text": "xe mo to xe gan may chuyen huong khong co tin hieu bao re bao hieu huong re phat tien",
        },
    ]


def _location_lock_chunks():
    return [
        {
            "chunk_id": "ND-168-2024::dieu_32::khoan_1::diem_b::0583",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghị định 168",
            "article_path": {"article": "Dieu 32", "clause": "1", "point": "b"},
            "heading_chain": ["Điều 32"],
            "text": "kiem dinh khi thai xe may",
            "effective_date": "2025-01-01",
        },
        {
            "chunk_id": "ND-168-2024::dieu_99::0001",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghị định 168",
            "article_path": {"article": "Dieu 99"},
            "heading_chain": ["Dieu 99. Hieu luc thi hanh"],
            "text": "Nghi dinh 168 co hieu luc thi hanh effective_date validity kiem dinh khi thai xe may",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
            "status_hint": "in_force",
        },
    ]


def test_config_accepts_framework_scenario_candidate_without_default_promotion():
    config = config_from_env({"RETRIEVER_VARIANT": "framework_scenario_candidate"})

    assert config.variant == "framework_scenario_candidate"
    assert DEFAULT_RETRIEVER_VARIANT == RETRIEVER_BM25_SAFE_ROUTER
    assert ROLLBACK_RETRIEVER_VARIANT == RETRIEVER_BM25_SAFE_ROUTER


def test_generic_driver_license_condition_is_not_no_license_intent():
    assert infer_profile_intent("Giấy phép lái xe phải đáp ứng điều kiện gì?") is None
    assert infer_profile_intent("Người lái xe không có giấy phép lái xe") == "no_driver_license"


def test_conversational_expansions_are_generic_and_source_id_free():
    additions = _conversational_query_additions(
        "Xe ưu tiên gồm đầy đủ những loại nào và cơ quan nào kiểm tra phục hồi điểm GPLX?"
    )

    rendered = " ".join(additions)
    assert "cuu thuong" in rendered
    assert "canh sat giao thong" in rendered
    assert "::" not in rendered
    assert "ND-" not in rendered
    assert "TT-" not in rendered


def test_license_points_auto_restore_is_not_misrouted_to_exam_profile():
    from traffic_rag.query_understanding.scenario_router import build_scenario_route

    plan = build_scenario_route(
        "Nếu GPLX chưa bị trừ hết điểm và 12 tháng không bị trừ thêm thì điểm được xử lý thế nào?"
    )

    assert all("kiểm tra kiến thức" not in issue.action for issue in (plan.parse.issues if plan.parse else ()))


def test_framework_scenario_candidate_decomposes_and_merges_issue_results(tmp_path):
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant="framework_scenario_candidate",
            chunks_path=_write_chunks(tmp_path, _scenario_chunks()),
            top_k=5,
            bm25_text_mode="text_only",
        )
    )

    query = "Tôi đi xe máy rẽ phải khi đèn đỏ, có biển cho phép rẽ phải nhưng không bật xi nhan thì bị phạt không?"
    result = retriever.retrieve(query, request_id="scenario")

    assert result["retriever_variant"] == "framework_scenario_candidate"
    assert result["filters"]["router"] == "framework_scenario_candidate"
    assert result["filters"]["scenario_route"]["decision"] == "scenario_decomposed"
    assert result["filters"]["scenario_route"]["issue_count"] == 2
    assert "ND-168-2024::dieu_7::khoan_7::diem_c::0164" in result["retrieved_chunk_ids"]
    assert "ND-168-2024::dieu_7::khoan_3::diem_a::0149" in result["retrieved_chunk_ids"]
    assert query not in str(result)


def test_framework_scenario_candidate_keeps_per_issue_metadata_sanitized(tmp_path):
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant="framework_scenario_candidate",
            chunks_path=_write_chunks(tmp_path, _scenario_chunks()),
            top_k=5,
            bm25_text_mode="text_only",
        )
    )

    query = "Tôi đi xe máy rẽ phải khi đèn đỏ, có biển cho phép rẽ phải nhưng không bật xi nhan thì bị phạt không?"
    result = retriever.retrieve(query, request_id="scenario-issues")
    chunks_by_id = {row["chunk_id"]: row for row in result["ranked_chunks"]}

    red_light = chunks_by_id["ND-168-2024::dieu_7::khoan_7::diem_c::0164"]
    signal = chunks_by_id["ND-168-2024::dieu_7::khoan_3::diem_a::0149"]
    assert red_light["scenario_issue_ids"] == ["issue_1", "issue_2"]
    assert signal["scenario_issue_ids"] == ["issue_1", "issue_2"]
    assert red_light["scenario_supported_issue_ids"] == ["issue_1"]
    assert signal["scenario_supported_issue_ids"] == ["issue_2"]
    assert red_light["primary_issue_id"] == "issue_1"
    # The fused score preserves the branch that actually supplied the best
    # signal candidate; coverage metadata remains explicit for both branches.
    assert signal["primary_issue_id"] == "issue_2"
    assert result["filters"]["scenario_issue_filters"] == [
        {
            "issue_id": "issue_1",
            "ranked_count": 2,
            "delegated_router": "singlehop_filter",
            "intent": "traffic_light_violation",
            "vehicle_type": "motorcycle",
            "fallback": None,
        },
        {
            "issue_id": "issue_2",
            "ranked_count": 2,
            "delegated_router": "singlehop_filter",
            "intent": "missing_turn_signal_penalty",
            "vehicle_type": "motorcycle",
            "fallback": None,
        },
    ]
    assert query not in json.dumps(result, ensure_ascii=False)


def test_framework_scenario_candidate_separates_license_points_issue_support():
    eligibility_issue = {
        "action": "doi tuong kiem tra kien thuc phap luat phuc hoi diem GPLX",
    }
    car_recovery_issue = {
        "action": "phuc hoi diem GPLX o to sau kiem tra",
    }
    eligibility_chunk = {
        "text": "Nguoi duoc tham gia kiem tra kien thuc phap luat la nguoi co giay phep lai xe bi tru het diem."
    }
    car_recovery_chunk = {
        "text": "Doi voi o to bi tru het diem, ket qua kiem tra dat yeu cau duoc phuc hoi diem khi dat ca 02 noi dung kiem tra ly thuyet va mo phong."
    }

    assert _chunk_supports_scenario_issue(eligibility_chunk, eligibility_issue) is True
    assert _chunk_supports_scenario_issue(eligibility_chunk, car_recovery_issue) is False
    assert _chunk_supports_scenario_issue(car_recovery_chunk, car_recovery_issue) is True
    assert _chunk_supports_scenario_issue(car_recovery_chunk, eligibility_issue) is False


def test_framework_scenario_candidate_separates_registration_plate_intents():
    revocation_issue = {"action": "thu hoi dang ky bien so khi chuyen quyen so huu xe"}
    plate_id_issue = {"action": "quan ly bien so dinh danh khi chuyen quyen so huu xe"}
    revocation_chunk = {
        "text": "Trong thoi han 30 ngay, chu xe phai lam thu tuc thu hoi chung nhan dang ky va giao chung nhan dang ky xe."
    }
    plate_id_chunk = {
        "text": "Bien so xe duoc quan ly theo ma dinh danh; chu xe duoc giu lai so bien so xe trong thoi han 05 nam de dang ky cho xe khac."
    }

    assert _intent_for_action(plate_id_issue["action"]) == "identification_plate_management"
    assert _intent_for_action(revocation_issue["action"]) == "ownership_transfer_revocation"
    assert _chunk_supports_scenario_issue(revocation_chunk, revocation_issue) is True
    assert _chunk_supports_scenario_issue(revocation_chunk, plate_id_issue) is False
    assert _chunk_supports_scenario_issue(plate_id_chunk, plate_id_issue) is True
    assert _chunk_supports_scenario_issue(plate_id_chunk, revocation_issue) is False


def test_reviewed_target_resolves_clean_corpus_chunk_id_by_legal_location():
    index = {
        "documents": [
            {
                "chunk_id": "LAW-TTATGTDB-2024-P1::dieu_11::khoan_4::diem_c::0113",
                "doc_id": "LAW-TTATGTDB-2024-P1",
            },
            {
                "chunk_id": "ND-168-2024::dieu_7::khoan_7::diem_c::0196",
                "doc_id": "ND-168-2024",
            },
        ]
    }

    resolved = _resolve_target_chunk_ids(
        index,
        [
            "LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_c::0113",
            "ND-168-2024::dieu_7::khoan_7::diem_c::0164",
        ],
    )

    assert resolved == [
        "LAW-TTATGTDB-2024-P1::dieu_11::khoan_4::diem_c::0113",
        "ND-168-2024::dieu_7::khoan_7::diem_c::0196",
    ]


def test_framework_scenario_candidate_exact_citation_delegates_to_location_lock(tmp_path):
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant="framework_scenario_candidate",
            chunks_path=_write_chunks(tmp_path, _location_lock_chunks()),
            top_k=2,
            bm25_text_mode="text_only",
        )
    )

    result = retriever.retrieve("diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi", request_id="scenario-exact")

    assert result["retrieved_chunk_ids"][0] == "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
    assert result["filters"]["scenario_route"]["decision"] == "bypass_legal_location"
    assert result["filters"]["delegated_filters"]["location_lock"]["applied"] is True
    assert "scenario_supported_issue_ids" not in result["ranked_chunks"][0]


def test_framework_scenario_candidate_ambiguous_citation_keeps_location_lock_fail_closed(tmp_path):
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant="framework_scenario_candidate",
            chunks_path=_write_chunks(tmp_path, _location_lock_chunks()),
            top_k=2,
            bm25_text_mode="text_only",
        )
    )

    result = retriever.retrieve("diem dd khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi", request_id="scenario-ambiguous")

    delegated = result["filters"]["delegated_filters"]
    assert result["filters"]["scenario_route"]["decision"] == "bypass_legal_location"
    assert delegated["location_lock"]["applied"] is False
    assert delegated["location_lock"]["ambiguous"] is True
    assert delegated["fallback"] == "bm25_safe_router_for_unresolved_location"


def test_framework_scenario_candidate_low_confidence_falls_back_without_raw_query(tmp_path):
    query = "Phạt sao?"
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant="framework_scenario_candidate",
            chunks_path=_write_chunks(tmp_path, _scenario_chunks()),
            top_k=2,
            bm25_text_mode="text_only",
        )
    )

    result = retriever.retrieve(query, request_id="scenario-low")

    assert result["filters"]["scenario_route"]["decision"] == "fallback_safe_router"
    assert result["filters"]["scenario_route"]["confidence"] == "low"
    assert all("scenario_supported_issue_ids" not in row for row in result["ranked_chunks"])
    assert query not in str(result)
