import pytest

from traffic_eval.retrieval.ablation import expand_query, infer_doc_id, infer_topic, looks_multihop, rrf_merge, summarize_results


def test_infer_doc_id_from_vietnamese_legal_aliases():
    assert infer_doc_id("Thông tư 79/2024/TT-BCA có hiệu lực từ ngày nào?") == "TT-79-2024-BCA"
    assert infer_doc_id("ND 168 phạt nồng độ cồn bao nhiêu?") == "ND-168-2024"
    assert infer_doc_id("Luật Trật tự an toàn giao thông đường bộ quy định gì?") == "LAW-TTATGTDB-2024"


def test_infer_topic_from_query():
    assert infer_topic("GPLX bị trừ hết điểm phục hồi thế nào?") == "license_points_recovery"
    assert infer_topic("GPLX chưa bị trừ hết điểm và 12 tháng không bị trừ thêm") == "penalty_points"
    assert infer_topic("Đăng ký xe mới online toàn trình") == "vehicle_registration_plates"
    assert infer_topic("Xe mô tô kiểm định khí thải") == "inspection_procedures"


def test_looks_multihop_flags_cross_document_queries():
    assert looks_multihop("Căn cứ luật và thông tư yêu cầu phục hồi điểm như thế nào?")
    assert looks_multihop("Xe mô tô kiểm định khí thải dựa trên luật nào và thông tư yêu cầu gì?")
    assert not looks_multihop("Thông tư 79 có hiệu lực từ ngày nào?")


def test_expand_query_adds_legal_synonyms():
    expanded = expand_query("GPLX bị trừ hết điểm")
    assert "giay phep lai xe" in expanded
    assert "khong duoc dieu khien phuong tien" in expanded


def test_rrf_merge_prefers_items_seen_in_multiple_rankings():
    merged = rrf_merge(
        [
            [{"chunk_id": "a", "doc_id": "doc"}, {"chunk_id": "b", "doc_id": "doc"}],
            [{"chunk_id": "b", "doc_id": "doc"}, {"chunk_id": "c", "doc_id": "doc"}],
        ],
        top_k=3,
    )
    assert [row["chunk_id"] for row in merged] == ["b", "a", "c"]


def test_rrf_merge_uses_fusion_score_not_source_score():
    merged = rrf_merge(
        [
            [{"chunk_id": "a", "score": 1000.0}, {"chunk_id": "b", "score": 1.0}],
            [{"chunk_id": "b", "score": 0.2}],
        ],
        top_k=2,
    )
    assert [row["chunk_id"] for row in merged] == ["b", "a"]
    assert all(0 < row["score"] < 1 for row in merged)


def test_rrf_merge_supports_explicit_positive_weights():
    ranked = rrf_merge(
        [[{"chunk_id": "bm25"}], [{"chunk_id": "dense"}]],
        top_k=2, weights=[2.0, 1.0],
    )
    assert [row["chunk_id"] for row in ranked] == ["bm25", "dense"]
    with pytest.raises(ValueError, match="RRF weights"):
        rrf_merge([[{"chunk_id": "x"}]], top_k=1, weights=[0])


def test_summarize_results_computes_multihop_chunk_recall():
    summary = summarize_results(
        [
            {
                "any_relevant_at_10": True,
                "all_relevant_at_10": False,
                "relevant_chunk_recall_at_10": 0.5,
                "supporting_doc_recall_at_10": 1.0,
                "rank": 2,
                "empty_result": False,
                "latency_ms": 2.0,
            },
            {
                "any_relevant_at_10": True,
                "all_relevant_at_10": True,
                "relevant_chunk_recall_at_10": 1.0,
                "supporting_doc_recall_at_10": 1.0,
                "rank": 1,
                "empty_result": False,
                "latency_ms": 4.0,
            },
        ]
    )
    assert summary["any_recall_at_10"] == 1.0
    assert summary["all_recall_at_10"] == 0.5
    assert summary["mean_relevant_chunk_recall_at_10"] == 0.75
    assert summary["mrr_at_10"] == 0.75


def test_summarize_results_handles_no_hits():
    summary = summarize_results(
        [
            {
                "any_relevant_at_10": False,
                "all_relevant_at_10": False,
                "relevant_chunk_recall_at_10": 0.0,
                "supporting_doc_recall_at_10": 0.0,
                "rank": None,
                "empty_result": False,
                "latency_ms": 1.0,
            }
        ]
    )
    assert summary["any_recall_at_10"] == 0.0
    assert summary["mrr_at_10"] == 0.0
