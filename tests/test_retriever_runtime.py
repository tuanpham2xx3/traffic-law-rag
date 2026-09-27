import json
from pathlib import Path

import pytest

from traffic_corpus.chunking.bm25 import build_bm25_index, location_candidate_indexes, parse_legal_location, query_hints, search
from traffic_rag.runtime.retriever import (
    DEFAULT_RETRIEVER_VARIANT,
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_TEXT_NORMALIZED,
    RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
    RETRIEVER_ROUTED_INTENT_RERANK,
    ROLLBACK_RETRIEVER_VARIANT,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
    config_from_env,
    infer_vehicle_type,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_config_defaults_to_safe_router_when_flag_absent():
    config = config_from_env({})
    assert config.variant == DEFAULT_RETRIEVER_VARIANT == RETRIEVER_BM25_SAFE_ROUTER


def test_config_accepts_structural_candidate_without_changing_default():
    config = config_from_env({"RETRIEVER_VARIANT": RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL})

    assert config.variant == RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL
    assert DEFAULT_RETRIEVER_VARIANT == RETRIEVER_BM25_SAFE_ROUTER


def test_structural_candidate_uses_text_only_index_and_reports_completion(tmp_path):
    chunks_path = tmp_path / "chunks.jsonl"
    chunks = [
        {"chunk_id": "D::dieu_3::khoan_4::diem_a::1", "doc_id": "D", "text": "a) Nộp trực tuyến.",
         "article_path": {"article": "Điều 3", "clause": "4", "point": "a"}},
        {"chunk_id": "D::dieu_3::khoan_4::diem_b::2", "doc_id": "D", "text": "b) Nộp trực tiếp.",
         "article_path": {"article": "Điều 3", "clause": "4", "point": "b"}},
        {"chunk_id": "D::dieu_3::khoan_4::diem_c::3", "doc_id": "D", "text": "c) Nộp qua bưu chính.",
         "article_path": {"article": "Điều 3", "clause": "4", "point": "c"}},
    ]
    chunks_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n", encoding="utf-8")
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(
        variant=RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
        chunks_path=chunks_path,
        top_k=2,
        bm25_text_mode="enriched_text_lite",
    ))

    result = retriever.retrieve("Hồ sơ gồm những hình thức nộp nào?", request_id="structural")

    assert result["bm25_text_mode"] == "text_only"
    assert result["filters"]["router"] == RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL
    assert result["filters"]["structural_completion"]["applied"] is True


def test_text_normalized_variant_forces_text_only_index_and_keeps_safe_rollback(tmp_path):
    chunks_path = tmp_path / "chunks.jsonl"
    chunks = [
        {
            "chunk_id": "fee-rule",
            "doc_id": "TT-55-2022-BTC",
            "text": "Muc phi kiem dinh xe co gioi duong bo.",
            "enriched_text_lite": "noise metadata unrelated",
        }
    ]
    chunks_path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n",
        encoding="utf-8",
    )
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_TEXT_NORMALIZED,
            chunks_path=chunks_path,
            top_k=1,
            bm25_text_mode="enriched_text_lite",
        )
    )

    result = retriever.retrieve("phi dang kiem xe", request_id="text-normalized")

    assert result["retrieved_chunk_ids"] == ["fee-rule"]
    assert result["bm25_text_mode"] == "text_only"
    assert result["filters"]["query_strategy"] == "normalized_rerank"
    assert ROLLBACK_RETRIEVER_VARIANT == RETRIEVER_BM25_SAFE_ROUTER


def test_infer_vehicle_type_accepts_short_specialized_vehicle_wording():
    assert infer_vehicle_type("nguoi dieu khien xe chuyen dung vuot den do") == "specialized"


def test_config_accepts_routed_intent_feature_flag():
    config = config_from_env({"RETRIEVER_VARIANT": RETRIEVER_ROUTED_INTENT_RERANK})
    assert config.variant == RETRIEVER_ROUTED_INTENT_RERANK


def test_config_accepts_validity_candidate_feature_flag():
    config = config_from_env(
        {
            "RETRIEVER_VARIANT": RETRIEVER_BM25_VALIDITY_CANDIDATE,
            "RETRIEVER_BM25_TEXT_MODE": "text_only",
            "RETRIEVER_QUERY_DATE": "2026-06-24",
        }
    )
    assert config.variant == RETRIEVER_BM25_VALIDITY_CANDIDATE
    assert config.bm25_text_mode == "text_only"
    assert config.query_date == "2026-06-24"


def test_config_accepts_location_locked_candidate_without_default_promotion():
    config = config_from_env({"RETRIEVER_VARIANT": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE})

    assert config.variant == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE


def test_query_hints_prefers_first_named_amending_instrument() -> None:
    hints = query_hints(
        "Theo ThÃ´ng tÆ° 51/2025/TT-BCA, khoáº£n 2 Äiá»u 4 cá»§a ThÃ´ng tÆ° 79/2024/TT-BCA Ä‘Æ°á»£c sá»­a Ä‘á»•i tháº¿ nÃ o?"
    )
    assert hints["doc_id"] == "TT-51-2025-BCA"


def test_referenced_location_does_not_hard_lock_answer_to_that_article() -> None:
    chunks = [
        {"chunk_id": "ND-165-2024::dieu_48::1", "doc_id": "ND-165-2024", "article": "48", "text": "KhÃ´ng thá»a thuáº­n Ä‘Æ°á»£c."},
        {"chunk_id": "ND-165-2024::dieu_49::2", "doc_id": "ND-165-2024", "article": "49", "text": "CÆ¡ quan cÃ³ tháº©m quyá»n tá»• chá»©c lá»±a chá»n nhÃ  Ä‘áº§u tÆ°."},
    ]
    index = build_bm25_index(chunks)
    from traffic_rag.runtime.retriever import _search_validity_location_locked
    rows, filters = _search_validity_location_locked(
        index,
        "Theo Nghi dinh 165, neu khong thoa thuan duoc theo quy dinh tai Dieu 48 thi phai xu ly the nao?",
        top_k=5,
        query_date=None,
    )
    assert filters["location_lock"]["applied"] is False
    assert filters["location_lock"]["fallback_reason"] == "referenced_or_amended_location_not_answer_location"
    assert {row["chunk_id"] for row in rows} >= {"ND-165-2024::dieu_48::1"}


def test_owner_liability_reference_does_not_lock_underlying_offence_clause() -> None:
    chunks = [
        {"chunk_id": "ND-168-2024::dieu_20::khoan_2::1", "doc_id": "ND-168-2024", "article": "20", "clause": "2", "text": "Hanh vi cho qua so nguoi."},
        {"chunk_id": "ND-168-2024::dieu_32::khoan_5::2", "doc_id": "ND-168-2024", "article": "32", "clause": "5", "text": "Chu phuong tien giao phuong tien cho nguoi lam cong bi phat tren moi nguoi vuot qua."},
    ]
    index = build_bm25_index(chunks)
    from traffic_rag.runtime.retriever import _search_validity_location_locked
    rows, filters = _search_validity_location_locked(
        index,
        "Chu phuong tien giao phuong tien cho nguoi lam cong vi pham khoan 2 Dieu 20 Nghi dinh 168 thi phat bao nhieu?",
        top_k=5,
        query_date=None,
    )
    assert filters["location_lock"]["applied"] is False
    assert "ND-168-2024::dieu_32::khoan_5::2" in {row["chunk_id"] for row in rows}


def test_named_document_conjunction_keeps_document_lock():
    from traffic_rag.runtime.retriever import _search_safe_router

    chunks = [
        {"chunk_id": "LAW-DUONGBO-2024::dieu_2::khoan_2::0001", "doc_id": "LAW-DUONGBO-2024", "text": "Đường bộ bao gồm đường, cầu đường bộ.", "topics": ["road_infrastructure"]},
        {"chunk_id": "OTHER::dieu_2::0002", "doc_id": "OTHER", "text": "Đường bộ và công trình đường bộ.", "topics": ["road_infrastructure"]},
    ]
    index = build_bm25_index(chunks)
    rows, filters = _search_safe_router(
        index,
        "Theo Luật Đường bộ, đường bộ và công trình đường bộ bao gồm gì?",
        top_k=10,
    )
    assert filters["doc_id"] == "LAW-DUONGBO-2024"
    assert rows
    assert all(row["doc_id"] == "LAW-DUONGBO-2024" for row in rows)


def test_two_passenger_wording_gets_motorcycle_statutory_expansion():
    from traffic_rag.runtime.retriever import expand_query

    expanded = expand_query("Xe chở theo 02 người phía sau bị phạt thế nào?")
    assert "xe mo to xe gan may" in expanded
    assert "tru truong hop" in expanded


def test_railway_accident_resolution_query_recovers_amending_provision_top10():
    chunks = PROJECT_ROOT / "data/laws/runtime/corpus/releases/corpus-v2-20260926-validity-v10/corpus_v1_chunks.jsonl"
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        chunks_path=chunks,
        top_k=10,
        candidate_k=50,
        reranker_enabled=False,
    ))

    result = retriever.retrieve(
        "Căn cứ hồ sơ hoạt động điều tra, xác minh, cán bộ Cảnh sát giao thông báo cáo lãnh đạo có thẩm quyền để giải quyết vụ tai nạn giao thông đường sắt theo thủ tục hành chính thông qua những bước nào? Xử lý ra sao nếu một bên liên quan vắng mặt?"
    )

    assert "TT-13-2025-BCA-P1::dieu_5::khoan_10::0040" in result["retrieved_chunk_ids"]


def test_langgraph_candidate_pool_keeps_strong_full_corpus_match_when_topic_is_wrong():
    chunks = PROJECT_ROOT / "data/laws/runtime/corpus/releases/corpus-v2-20260926-validity-v10/corpus_v1_chunks.jsonl"
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(
        variant=RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        chunks_path=chunks,
        top_k=10,
        candidate_k=50,
        reranker_enabled=False,
    ))

    result = retriever.retrieve(
        "Căn cứ hồ sơ hoạt động điều tra, xác minh, cán bộ Cảnh sát giao thông báo cáo lãnh đạo có thẩm quyền để giải quyết vụ tai nạn giao thông đường sắt theo thủ tục hành chính thông qua những bước nào? Xử lý ra sao nếu một bên liên quan vắng mặt?"
    )

    assert "TT-13-2025-BCA-P1::dieu_5::khoan_10::0040" in result["candidate_pool_ids"]


def test_definition_anchor_finds_quoted_terms_inside_named_document():
    from traffic_rag.runtime.retriever import _definition_anchor_rows

    chunks = [
        {"chunk_id": "LAW-DUONGBO-2024::dieu_2::khoan_2::1", "doc_id": "LAW-DUONGBO-2024", "text": "Đường bộ bao gồm đường và cầu."},
        {"chunk_id": "OTHER::dieu_2::1", "doc_id": "OTHER", "text": "Đường bộ bao gồm nội dung khác."},
    ]
    rows = _definition_anchor_rows("Theo Luật Đường bộ, 'đường bộ' bao gồm gì?", chunks)
    assert [row["chunk_id"] for row in rows] == [chunks[0]["chunk_id"]]


def test_definition_anchor_prioritizes_numbered_direct_definition():
    from traffic_rag.runtime.retriever import _definition_anchor_rows

    chunks = [
        {
            "chunk_id": "LAW-DUONGBO-2024::noise",
            "doc_id": "LAW-DUONGBO-2024",
            "text": "Công trình kết cấu hạ tầng đường bộ bao gồm nhiều hạng mục.",
        },
        {
            "chunk_id": "LAW-DUONGBO-2024::dieu_2::khoan_2",
            "doc_id": "LAW-DUONGBO-2024",
            "text": "2. Đường bộ bao gồm đường, cầu đường bộ và các công trình phụ trợ.",
        },
    ]
    rows = _definition_anchor_rows("Theo Luật Đường bộ, 'đường bộ' bao gồm gì?", chunks)
    assert rows[0]["chunk_id"] == "LAW-DUONGBO-2024::dieu_2::khoan_2"


def test_explicit_clause_range_keeps_requested_article_and_document_only():
    from traffic_rag.runtime.retriever import _explicit_clause_range_rows

    rows = [
        {"chunk_id": "LAW-TTATGTDB-2024-P1::dieu_9::khoan_24::1", "doc_id": "LAW-TTATGTDB-2024-P1"},
        {"chunk_id": "LAW-TTATGTDB-2024-P1::dieu_8::khoan_24::2", "doc_id": "LAW-TTATGTDB-2024-P1"},
        {"chunk_id": "ND-241-2026::dieu_9::khoan_25::3", "doc_id": "ND-241-2026"},
        {"chunk_id": "LAW-TTATGTDB-2024-P1::dieu_9::khoan_23::4", "doc_id": "LAW-TTATGTDB-2024-P1"},
    ]
    matched = _explicit_clause_range_rows(
        "Từ khoản 23 đến khoản 28 Điều 9 Luật Trật tự, an toàn giao thông đường bộ",
        rows,
        limit=10,
    )
    assert [row["chunk_id"] for row in matched] == [rows[3]["chunk_id"], rows[0]["chunk_id"]]


def test_infer_doc_id_normalizes_punctuation_inside_law_title():
    from traffic_rag.runtime.retriever import infer_doc_id

    assert infer_doc_id("Trong Luật Trật tự, an toàn giao thông đường bộ 2024") == "LAW-TTATGTDB-2024"
    assert DEFAULT_RETRIEVER_VARIANT == RETRIEVER_BM25_SAFE_ROUTER
    assert ROLLBACK_RETRIEVER_VARIANT == RETRIEVER_BM25_SAFE_ROUTER


def test_config_rejects_unknown_retriever_variant():
    with pytest.raises(ValueError, match="unsupported RETRIEVER_VARIANT"):
        config_from_env({"RETRIEVER_VARIANT": "unsafe_new_thing"})


def test_runtime_retriever_exports_bounded_candidate_pool_without_raw_query(tmp_path):
    chunks_path = tmp_path / "chunks.jsonl"
    chunks = [
        {
            "chunk_id": f"TT-79-2024-BCA::dieu_{index}::000{index}",
            "doc_id": "TT-79-2024-BCA",
            "article_path": {"article": f"Điều {index}"},
            "text": f"Đăng ký xe nội dung {index}.",
            "topics": ["vehicle_registration_plates"],
        }
        for index in range(1, 4)
    ]
    chunks_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n", encoding="utf-8")
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            chunks_path=chunks_path,
            top_k=1,
            candidate_k=99,
        )
    )

    query = "Đăng ký xe"
    result = retriever.retrieve(query, request_id="candidate-pool")

    metadata = result["candidate_pool_metadata"]
    assert metadata["bounded_k"] == 50
    assert metadata["returned_count"] == len(result["candidate_pool_ids"])
    assert set(result["retrieved_chunk_ids"]).issubset(set(result["candidate_pool_ids"]))
    assert query not in json.dumps(result, ensure_ascii=False)


def test_validity_candidate_uses_text_only_normalized_rerank_and_query_date(tmp_path):
    chunks_path = tmp_path / "chunks.jsonl"
    chunks = [
        {
            "chunk_id": "future",
            "doc_id": "TT-105-2026-BCA",
            "official_symbol": "105/2026/TT-BCA",
            "article_path": {"article": "Dieu 6"},
            "heading_chain": ["Dieu 6. Hieu luc thi hanh"],
            "text": "co hieu luc thi hanh dang ky xe",
            "effective_date": "2026-07-01",
            "effective_date_verified": True,
            "status_hint": "future_effective",
        },
        {
            "chunk_id": "current",
            "doc_id": "TT-79-2024-BCA",
            "official_symbol": "79/2024/TT-BCA",
            "article_path": {"article": "Dieu 38"},
            "heading_chain": ["Dieu 38. Hieu luc thi hanh"],
            "text": "co hieu luc thi hanh dang ky xe",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
            "status_hint": "in_force",
        },
    ]
    chunks_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n", encoding="utf-8")
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_VALIDITY_CANDIDATE,
            chunks_path=chunks_path,
            top_k=2,
            bm25_text_mode="text_only",
            query_date="2026-06-24",
        )
    )

    result = retriever.retrieve("dang ky xe co hieu luc khi nao", request_id="validity-candidate")

    assert result["retriever_variant"] == RETRIEVER_BM25_VALIDITY_CANDIDATE
    assert result["bm25_text_mode"] == "text_only"
    assert result["filters"]["query_strategy"] == "normalized_rerank"
    assert result["filters"]["query_date"] == "2026-06-24"
    assert result["retrieved_chunk_ids"][0] == "current"


def _location_lock_chunks() -> list[dict]:
    return [
        {
            "chunk_id": "ND-168-2024::dieu_32::khoan_1::diem_b::0583",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghi dinh 168",
            "article_path": {"article": "Dieu 32", "clause": "1", "point": "b"},
            "heading_chain": ["Dieu 32"],
            "text": "kiem dinh khi thai xe may",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
            "status_hint": "conditional_effective_date",
        },
        {
            "chunk_id": "ND-168-2024::dieu_99::0001",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghi dinh 168",
            "article_path": {"article": "Dieu 99"},
            "heading_chain": ["Dieu 99. Hieu luc thi hanh"],
            "text": "Nghi dinh 168 co hieu luc thi hanh effective_date validity kiem dinh khi thai xe may",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
            "status_hint": "in_force",
        },
    ]


def _write_location_lock_chunks(tmp_path):
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in _location_lock_chunks()) + "\n",
        encoding="utf-8",
    )
    return chunks_path


def test_location_candidate_index_matches_scan_filtering():
    chunks = [
        *_location_lock_chunks(),
        {
            "chunk_id": "ND-168-2024::dieu_32::khoan_1::diem_c::0584",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghi dinh 168",
            "article_path": {"article": "Dieu 32", "clause": "1", "point": "c"},
            "heading_chain": ["Dieu 32"],
            "text": "kiem dinh khi thai xe may diem c",
            "effective_date": "2025-01-01",
        },
    ]
    indexed = build_bm25_index(chunks, text_mode="text_only")
    scan_only = {
        key: value
        for key, value in indexed.items()
        if key not in {"location_index", "location_index_version", "postings", "postings_index_version"}
    }

    indexed_rows = search(
        indexed,
        "khoan 1 Dieu 32 Nghi dinh 168",
        top_k=10,
        doc_id="ND-168-2024",
        article="32",
        clause="1",
        include_zero_score=True,
    )
    scan_rows = search(
        scan_only,
        "khoan 1 Dieu 32 Nghi dinh 168",
        top_k=10,
        doc_id="ND-168-2024",
        article="32",
        clause="1",
        include_zero_score=True,
    )

    assert [row["chunk_id"] for row in indexed_rows] == [row["chunk_id"] for row in scan_rows]
    assert location_candidate_indexes(indexed, doc_id="ND-168-2024", article="32", clause="1") == [0, 2]


def test_location_lock_expands_split_law_doc_id_alias():
    chunks = [
        {
            "chunk_id": "LAW-TTATGTDB-2024-P1::dieu_11::khoan_4::diem_c::0001",
            "doc_id": "LAW-TTATGTDB-2024-P1",
            "official_symbol": "36/2024/QH15",
            "title": "Luat trat tu, an toan giao thong duong bo",
            "article_path": {"article": "Dieu 11", "clause": "4", "point": "c"},
            "heading_chain": ["Dieu 11"],
            "text": "Noi dung diem c khoan 4 Dieu 11.",
        }
    ]
    index = build_bm25_index(chunks, text_mode="text_only")

    rows = search(
        index,
        "diem c khoan 4 Dieu 11 Luat Trat tu, an toan giao thong duong bo",
        top_k=1,
        doc_id="LAW-TTATGTDB-2024",
        article="11",
        clause="4",
        point="c",
    )

    assert location_candidate_indexes(
        index, doc_id="LAW-TTATGTDB-2024", article="11", clause="4", point="c"
    ) == [0]
    assert [row["chunk_id"] for row in rows] == [chunks[0]["chunk_id"]]


def test_location_parser_does_not_treat_question_words_as_point_letters():
    parsed = parse_legal_location("diem nao khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi")

    assert parsed["parsed_location"] == {"doc_id": "ND-168-2024", "article": "32", "clause": "1", "point": None}
    assert parsed["level"] == 3
    assert parsed["ambiguous"] is False


def test_location_parser_does_not_treat_dieu_kien_or_device_replacement_as_legal_location():
    parsed = parse_legal_location(
        "Việc sửa chữa, thay thế thiết bị trong điều kiện nào không phải cấp giấy phép?"
    )

    assert parsed["detected"] is False
    assert parsed["validity_query"] is False


def test_query_hints_cache_returns_defensive_copy_without_query_date_leak():
    hints = query_hints("Nghi dinh 168 co hieu luc khi nao")
    hints["query_date"] = "2025-01-01"

    fresh = query_hints("Nghi dinh 168 co hieu luc khi nao")

    assert "query_date" not in fresh


def test_location_locked_candidate_exact_citation_wins_validity_rerank(tmp_path):
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            chunks_path=_write_location_lock_chunks(tmp_path),
            top_k=2,
            bm25_text_mode="text_only",
            query_date="2026-07-06",
        )
    )

    result = retriever.retrieve(
        "diem b khoan 1 Dieu 32 Nghi dinh 168 co hieu luc khi nao",
        request_id="location-lock-exact",
    )

    lock = result["filters"]["location_lock"]
    assert result["retriever_variant"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    assert result["retrieved_chunk_ids"][0] == "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
    assert lock["applied"] is True
    assert lock["level"] == 4
    assert lock["candidate_count"] == 1
    assert lock["short_circuit"] is True
    assert lock["score_source"] == "location_index_short_circuit"
    assert result["filters"]["query_strategy"] == "normalized_rerank"


def test_location_locked_candidate_does_not_short_circuit_partial_multi_candidate_lock(tmp_path):
    chunks_path = tmp_path / "chunks.jsonl"
    chunks = [
        *_location_lock_chunks(),
        {
            "chunk_id": "ND-168-2024::dieu_32::khoan_1::diem_c::0584",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghi dinh 168",
            "article_path": {"article": "Dieu 32", "clause": "1", "point": "c"},
            "heading_chain": ["Dieu 32"],
            "text": "kiem dinh khi thai xe may diem c",
            "effective_date": "2025-01-01",
        },
    ]
    chunks_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n", encoding="utf-8")
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            chunks_path=chunks_path,
            top_k=3,
            bm25_text_mode="text_only",
        )
    )

    result = retriever.retrieve("khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi", request_id="partial-multi")

    lock = result["filters"]["location_lock"]
    assert lock["applied"] is True
    assert lock["level"] == 3
    assert lock["candidate_count_total"] == 2
    assert lock["short_circuit"] is False


def test_location_locked_candidate_partial_citation_locks_doc_article_clause(tmp_path):
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            chunks_path=_write_location_lock_chunks(tmp_path),
            top_k=2,
            bm25_text_mode="text_only",
        )
    )

    result = retriever.retrieve("khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi", request_id="location-lock-partial")

    lock = result["filters"]["location_lock"]
    assert result["retrieved_chunk_ids"][0] == "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
    assert lock["applied"] is True
    assert lock["level"] == 3
    assert lock["parsed_location"] == {"doc_id": "ND-168-2024", "article": "32", "clause": "1", "point": None}


def test_location_locked_candidate_ambiguous_point_fails_closed(tmp_path):
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            chunks_path=_write_location_lock_chunks(tmp_path),
            top_k=2,
            bm25_text_mode="text_only",
        )
    )

    result = retriever.retrieve("diem dd khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi", request_id="location-lock-ambiguous")

    lock = result["filters"]["location_lock"]
    assert lock["applied"] is False
    assert lock["ambiguous"] is True
    assert lock["fallback_reason"] == "ambiguous_point_dd"
    assert result["filters"]["fallback"] == "bm25_safe_router_for_unresolved_location"


def test_runtime_retriever_returns_observability_without_raw_query():
    query = "Từ 22 giờ đến 05 giờ trong khu đông dân cư có được sử dụng còi không?"
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_ROUTED_INTENT_RERANK,
            top_k=5,
            candidate_k=20,
        )
    )

    result = retriever.retrieve(query, request_id="req-test")

    assert result["request_id"] == "req-test"
    assert result["retriever_variant"] == RETRIEVER_ROUTED_INTENT_RERANK
    assert result["config_version"]
    assert result["latency_ms"] >= 0
    assert len(result["retrieved_chunk_ids"]) <= 5
    assert result["query_sha256"]
    assert query not in str(result)
    assert result["error"] is None


def test_helmet_penalty_query_retrieves_nd168_helmet_penalty_chunk():
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            top_k=5,
        )
    )

    result = retriever.retrieve(
        "Xe m\u00e1y kh\u00f4ng \u0111\u1ed9i m\u0169 b\u1ea3o hi\u1ec3m b\u1ecb x\u1eed ph\u1ea1t th\u1ebf n\u00e0o?",
        request_id="helmet-penalty",
    )

    assert result["filters"]["query_expanded"] is True
    assert result["retrieved_chunk_ids"][0] == "ND-168-2024::dieu_7::khoan_2::diem_h::0142"


def test_red_light_motorcycle_query_retrieves_signal_penalty_chunk_top3():
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            top_k=5,
        )
    )

    result = retriever.retrieve(
        "Vượt đèn đỏ bị phạt bao nhiêu tiền? Xe máy",
        request_id="red-light-motorcycle",
    )

    assert result["filters"]["intent"] == "traffic_light_violation"
    assert "ND-168-2024::dieu_7::khoan_7::diem_c::0164" in result["retrieved_chunk_ids"][:3]


def test_red_light_car_query_retrieves_signal_penalty_chunk_top3():
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            top_k=5,
        )
    )

    result = retriever.retrieve(
        "Ô tô vượt đèn đỏ phạt bao nhiêu?",
        request_id="red-light-car",
    )

    assert result["filters"]["intent"] == "traffic_light_violation"
    assert "ND-168-2024::dieu_6::khoan_9::diem_b::0112" in result["retrieved_chunk_ids"][:3]


def test_no_diacritics_red_light_motorcycle_query_retrieves_signal_penalty_chunk_top3():
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            top_k=5,
        )
    )

    result = retriever.retrieve(
        "xe may vuot den do phat bao nhieu",
        request_id="red-light-no-diacritics",
    )

    assert result["filters"]["intent"] == "traffic_light_violation"
    assert "ND-168-2024::dieu_7::khoan_7::diem_c::0164" in result["retrieved_chunk_ids"][:3]


def test_overtaking_query_is_not_rerouted_to_traffic_signal():
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            top_k=5,
        )
    )

    result = retriever.retrieve(
        "Vượt xe nơi cấm vượt phạt bao nhiêu?",
        request_id="overtaking-not-signal",
    )

    assert result["filters"].get("intent") != "traffic_light_violation"
    assert "ND-168-2024::dieu_7::khoan_7::diem_c::0164" not in result["retrieved_chunk_ids"][:3]


def test_penalty_consequence_neighbor_recovers_adjacent_licence_points() -> None:
    from traffic_rag.runtime.retriever import _penalty_consequence_neighbor_rows

    offence = {
        "chunk_id": "ND-X::dieu_10::khoan_1::diem_b::0035",
        "doc_id": "ND-X",
        "text": "Phạt tiền đối với hành vi kéo xe không đúng đối tượng.",
    }
    consequence = {
        "chunk_id": "ND-X::dieu_10::khoan_2::0036",
        "doc_id": "ND-X",
        "text": "Ngoài phạt tiền, hành vi tại khoản 1 bị trừ điểm giấy phép lái xe 02 điểm.",
    }
    unrelated = {
        "chunk_id": "ND-X::dieu_11::khoan_1::0037",
        "doc_id": "ND-X",
        "text": "Nội dung khác.",
    }
    rows = _penalty_consequence_neighbor_rows(
        "Mức phạt tiền đối với hành vi kéo xe là bao nhiêu?",
        [{"chunk_id": offence["chunk_id"], "doc_id": "ND-X", "score": 9.0}],
        [offence, consequence, unrelated],
    )
    assert [row["chunk_id"] for row in rows] == [consequence["chunk_id"]]


def test_penalty_consequence_neighbor_scans_bounded_gap_for_remedy() -> None:
    from traffic_rag.runtime.retriever import _penalty_consequence_neighbor_rows

    chunks = [
        {"chunk_id": "ND-X::dieu_11::khoan_1::diem_b::0039", "doc_id": "ND-X", "text": "Phat tien hanh vi thieu thiet bi."},
        {"chunk_id": "ND-X::dieu_11::khoan_2::0040", "doc_id": "ND-X", "text": "Noi dung khac."},
        {"chunk_id": "ND-X::dieu_11::khoan_3::0041", "doc_id": "ND-X", "text": "Noi dung khac."},
        {"chunk_id": "ND-X::dieu_11::khoan_4::0042", "doc_id": "ND-X", "text": "Bien phap khac phuc hau qua: buoc lap dat thiet bi theo quy dinh."},
    ]
    rows = _penalty_consequence_neighbor_rows(
        "Muc phat va bien phap khac phuc hau qua la gi?",
        [{"chunk_id": chunks[0]["chunk_id"], "doc_id": "ND-X", "score": 9.0}],
        chunks,
    )
    assert [row["chunk_id"] for row in rows] == [chunks[3]["chunk_id"]]


def test_article_sibling_recovery_adds_missing_heading_for_enumeration() -> None:
    from traffic_rag.runtime.retriever import _article_sibling_recovery_rows

    candidates = [{"chunk_id": "ND-168-2024::dieu_9::khoan_1::diem_c::0274", "score": 5.0}]
    chunks = [
        {"chunk_id": "ND-168-2024::dieu_9::0271", "doc_id": "ND-168-2024"},
        {"chunk_id": "ND-168-2024::dieu_9::khoan_1::diem_c::0274", "doc_id": "ND-168-2024"},
        {"chunk_id": "ND-168-2024::dieu_10::0001", "doc_id": "ND-168-2024"},
    ]

    recovered = _article_sibling_recovery_rows(
        "Trừ các trường hợp ngoại lệ, liệt kê các trường hợp xử lý theo Điều 9",
        candidates,
        chunks,
    )

    assert [row["chunk_id"] for row in recovered] == ["ND-168-2024::dieu_9::0271"]


def test_article_heading_recovery_adds_parent_for_precise_child() -> None:
    from traffic_rag.runtime.retriever import _article_heading_recovery_rows

    child = {"chunk_id": "ND-168-2024::dieu_7::khoan_1::diem_i::0159", "doc_id": "ND-168-2024", "score": 8.0}
    heading = {"chunk_id": "ND-168-2024::dieu_7::0149", "doc_id": "ND-168-2024", "text": "Dieu 7. Xu phat xe mo to."}
    recovered = _article_heading_recovery_rows(
        "Theo Nghi dinh 168/2024, xe mo to bi phat the nao?",
        [child],
        [heading, child],
    )
    assert [row["chunk_id"] for row in recovered] == [heading["chunk_id"]]


def test_load_jsonl_repairs_null_document_role(tmp_path) -> None:
    import json
    from traffic_rag.runtime.retriever import load_jsonl

    fixture = tmp_path / "chunks.jsonl"
    fixture.write_text(
        json.dumps({"chunk_id": "ND-241-2026::dieu_24::0001", "doc_id": "ND-241-2026", "doc_role": None}) + "\n",
        encoding="utf-8",
    )

    rows = load_jsonl(fixture)

    assert rows[0]["doc_role"] == "amending_decree"


def test_load_jsonl_adds_reviewed_structural_aliases(tmp_path) -> None:
    import json
    from traffic_rag.runtime.retriever import load_jsonl

    fixture = tmp_path / "chunks.jsonl"
    original_id = "TT-79-2024-BCA::dieu_33::khoan_8::diem_a::0245"
    canonical_id = "TT-79-2024-BCA::dieu_33::khoan_9::diem_a::0258"
    fixture.write_text(
        json.dumps({"chunk_id": original_id, "doc_id": "TT-79-2024-BCA", "text": "reviewed"}) + "\n",
        encoding="utf-8",
    )

    rows = load_jsonl(fixture)

    assert [row["chunk_id"] for row in rows] == [original_id, canonical_id]
    assert rows[1]["structural_alias_of"] == original_id


def test_reviewed_core_enumeration_returns_current_intelligent_traffic_components() -> None:
    from traffic_rag.runtime.retriever import _reviewed_core_enumeration_rows

    chunks = [
        {"chunk_id": "ND-165-2024::dieu_64::khoan_2::diem_a::0001", "doc_id": "ND-165-2024"},
        {"chunk_id": "ND-241-2026::dieu_24::khoan_2::diem_a::0002", "doc_id": "ND-241-2026"},
        {"chunk_id": "ND-241-2026::dieu_24::khoan_2::diem_b::0003", "doc_id": "ND-241-2026"},
    ]

    rows = _reviewed_core_enumeration_rows(
        "Hệ thống quản lý giao thông thông minh bao gồm các cấu thành nào?",
        chunks,
    )

    assert [row["chunk_id"] for row in rows] == [chunks[1]["chunk_id"], chunks[2]["chunk_id"]]


def test_reviewed_core_enumeration_returns_online_tt65_application_bundle() -> None:
    from traffic_rag.runtime.retriever import _reviewed_core_enumeration_rows

    chunks = [
        {"chunk_id": "TT-65-2024-BCA::dieu_7::khoan_1::diem_a::0001", "doc_id": "TT-65-2024-BCA"},
        {"chunk_id": "TT-65-2024-BCA::dieu_7::khoan_1::diem_b::0002", "doc_id": "TT-65-2024-BCA"},
        {"chunk_id": "TT-65-2024-BCA::dieu_7::khoan_2::diem_b::0003", "doc_id": "TT-65-2024-BCA"},
        {"chunk_id": "TT-105-2026-BCA::dieu_2::khoan_2::diem_b::0004", "doc_id": "TT-105-2026-BCA"},
    ]

    rows = _reviewed_core_enumeration_rows(
        "Theo Thông tư 65, hồ sơ trực tuyến để kiểm tra kiến thức gồm những gì?",
        chunks,
    )

    assert {row["chunk_id"] for row in rows} == {
        chunks[0]["chunk_id"],
        chunks[1]["chunk_id"],
        chunks[2]["chunk_id"],
    }
