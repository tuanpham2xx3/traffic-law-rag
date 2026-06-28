import numpy as np

from traffic_eval.retrieval.embedding_vector_ablation import (
    E5BuildConfig,
    build_variants,
    e5_cache_key,
    format_e5_passage_text,
    format_e5_query_text,
    run_vector_variant,
    searchable_vector_text,
    vector_search_safe,
)


class TinyRetriever:
    method = "tiny"

    def __init__(self):
        self.calls = []

    def search(self, query, *, top_k=10, doc_id=None, topic=None):
        self.calls.append({"query": query, "top_k": top_k, "doc_id": doc_id, "topic": topic})
        return [{"chunk_id": "c1", "doc_id": doc_id or "doc", "score": 1.0}]


def test_searchable_vector_text_includes_folded_vietnamese():
    text = searchable_vector_text({"text": "Giấy phép lái xe", "topics": ["penalty_points"]})
    assert "Giấy phép lái xe" in text
    assert "giay phep lai xe" in text
    assert "penalty_points" in text


def test_build_variants_adds_dense_and_hybrid_methods():
    variants = build_variants(["lsa_char"])
    names = [name for name, _method in variants]
    assert "bm25_safe_router" in names
    assert "dense_lsa_char" in names
    assert "dense_lsa_char_safe_router" in names
    assert "hybrid_bm25_lsa_char_rrf" in names
    assert "hybrid_bm25_lsa_char_safe_router" in names


def test_build_variants_adds_e5_methods():
    variants = build_variants(["e5_base"])
    names = [name for name, _method in variants]
    assert "dense_e5_base" in names
    assert "dense_e5_base_doc_topic_filter" in names
    assert "dense_e5_base_safe_router" in names
    assert "hybrid_bm25_e5_base_rrf" in names
    assert "hybrid_bm25_e5_base_safe_router" in names


def test_e5_text_helpers_apply_required_prefixes():
    config = E5BuildConfig(query_prefix="query: ", passage_prefix="passage: ", show_progress_bar=False)
    assert format_e5_query_text("dang ky xe", config) == "query: dang ky xe"
    passage = format_e5_passage_text({"text": "dang ky xe"}, config)
    assert passage.startswith("passage: ")
    assert "dang ky xe" in passage


def test_e5_cache_key_tracks_prefix_config():
    chunks = [{"chunk_id": "c1", "content_hash": "h1"}]
    default_key = e5_cache_key(chunks, E5BuildConfig(show_progress_bar=False))
    changed_key = e5_cache_key(chunks, E5BuildConfig(query_prefix="q: ", show_progress_bar=False))
    assert default_key != changed_key


def test_vector_search_safe_avoids_filter_for_multihop():
    retriever = TinyRetriever()
    results, filters = vector_search_safe(
        retriever,
        "Căn cứ luật và thông tư yêu cầu phục hồi điểm như thế nào?",
        top_k=5,
    )
    assert results
    assert filters["router"] == "multihop_no_filter_expanded"
    assert retriever.calls[-1]["doc_id"] is None
    assert retriever.calls[-1]["topic"] is None


def test_vector_search_safe_filters_singlehop_query():
    retriever = TinyRetriever()
    results, filters = vector_search_safe(retriever, "Thông tư 79 đăng ký xe online", top_k=5)
    assert results
    assert filters["router"] == "singlehop_filter"
    assert retriever.calls[-1]["doc_id"] == "TT-79-2024-BCA"
    assert retriever.calls[-1]["topic"] == "vehicle_registration_plates"


def test_hybrid_safe_router_uses_hybrid_path():
    retriever = TinyRetriever()
    results, filters = run_vector_variant(
        variant_name="hybrid_bm25_tiny_safe_router",
        case={"query": "Thông tư 79 đăng ký xe online"},
        bm25_index={"documents": [], "tf": [], "idf": {}, "avgdl": 1.0},
        retriever=retriever,
        top_k=5,
    )
    assert results
    assert set(filters) == {"bm25", "dense"}
