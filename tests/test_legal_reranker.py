from traffic_rag.runtime.legal_reranker import rerank_top_k


def test_reranker_preserves_membership_and_promotes_exact_vehicle_phrase():
    rows = [
        {"chunk_id": "generic", "text": "quy định xử phạt phương tiện"},
        {"chunk_id": "exact", "text": "xe mô tô vượt đèn đỏ bị xử phạt"},
    ]
    ranked = rerank_top_k("xe máy vượt đèn đỏ", rows, preset="balanced")
    assert [row["chunk_id"] for row in ranked] == ["exact", "generic"]
    assert {row["chunk_id"] for row in ranked} == {"generic", "exact"}


def test_reranker_uses_numeric_constraint():
    rows = [
        {"chunk_id": "wrong", "text": "chạy quá tốc độ 10 km/h"},
        {"chunk_id": "right", "text": "chạy quá tốc độ trên 20 km/h đến 35 km/h"},
    ]
    ranked = rerank_top_k("ô tô quá tốc độ trên 20 đến 35 km/h", rows, preset="balanced")
    assert ranked[0]["chunk_id"] == "right"
