from traffic_eval.retrieval.phase4_retrieval import ChunkGraph, build_variants, dedupe_candidates, heuristic_rerank_score, rerank_candidates
from traffic_corpus.validity import apply_validity_metadata, load_validity_metadata


def test_dedupe_candidates_tracks_sources_and_best_rank():
    chunks = {
        "c1": {"chunk_id": "c1", "doc_id": "doc", "topics": []},
        "c2": {"chunk_id": "c2", "doc_id": "doc", "topics": []},
    }
    rows = dedupe_candidates(
        [
            ("bm25", [{"chunk_id": "c1", "score": 2}, {"chunk_id": "c2", "score": 1}]),
            ("dense", [{"chunk_id": "c2", "score": 3}]),
        ],
        chunks,
    )
    by_id = {row["chunk_id"]: row for row in rows}
    assert by_id["c2"]["source_ranks"]["bm25"] == 2
    assert by_id["c2"]["source_ranks"]["dense"] == 1
    assert set(by_id["c2"]["sources"]) == {"bm25", "dense"}


def test_reranker_boosts_definition_style_chunk():
    chunks = {
        "good": {
            "chunk_id": "good",
            "doc_id": "LAW-TTATGTDB-2024",
            "topics": ["rules_of_road"],
            "level": "clause",
            "enriched_text": "Dừng xe là trạng thái đứng yên tạm thời của xe.",
        },
        "bad": {
            "chunk_id": "bad",
            "doc_id": "LAW-TTATGTDB-2024",
            "topics": ["rules_of_road"],
            "level": "point",
            "enriched_text": "Không được dừng xe tại vị trí này.",
        },
    }
    rows = [{"chunk_id": "bad", "source_ranks": {"bm25": 1}, "sources": ["bm25"]}, {"chunk_id": "good", "source_ranks": {"bm25": 2}, "sources": ["bm25"]}]
    reranked = rerank_candidates("Dừng xe được định nghĩa như thế nào?", rows, chunks, top_k=2)
    assert reranked[0]["chunk_id"] == "good"


def test_graph_expands_validity_related_chunks():
    chunks = [
        {
            "chunk_id": "TT-79-2024-BCA::dieu_6::khoan_4::0043",
            "doc_id": "TT-79-2024-BCA",
            "article_path": {"article": "Điều 6"},
            "related_chunk_ids": ["LAW-TTATGTDB-2024::dieu_39::khoan_3::diem_d::0155"],
            "topics": [],
        },
        {
            "chunk_id": "LAW-TTATGTDB-2024::dieu_39::khoan_3::diem_d::0155",
            "doc_id": "LAW-TTATGTDB-2024",
            "article_path": {"article": "Điều 39"},
            "topics": [],
        },
    ]
    graph = ChunkGraph(chunks)
    expanded = graph.expand([{"chunk_id": "TT-79-2024-BCA::dieu_6::khoan_4::0043", "source_ranks": {"bm25": 1}, "sources": ["bm25"]}])
    assert {row["chunk_id"] for row in expanded} >= {
        "TT-79-2024-BCA::dieu_6::khoan_4::0043",
        "LAW-TTATGTDB-2024::dieu_39::khoan_3::diem_d::0155",
    }


def test_validity_metadata_improves_action_required_score():
    chunks = [
        {
            "chunk_id": "TT-79-2024-BCA::dieu_6::khoan_4::0043",
            "doc_id": "TT-79-2024-BCA",
            "content_hash": "sha256:x",
            "enriched_text": "Trong thời hạn 30 ngày chủ xe phải làm thủ tục thu hồi.",
        }
    ]
    [chunk] = apply_validity_metadata(chunks, load_validity_metadata())
    score = heuristic_rerank_score(
        "Chứng nhận đăng ký xe hết hạn thì chủ xe phải làm gì trong 30 ngày?",
        {"source_ranks": {"bm25": 1}, "sources": ["bm25"]},
        chunk,
    )
    assert score > 2.0


def test_phase4_always_includes_plain_and_safe_bm25_baselines():
    variants = build_variants(include_e5=False)
    assert variants[:2] == ["bm25_baseline", "bm25_safe_router"]
