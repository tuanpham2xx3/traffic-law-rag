from traffic_rag.runtime.retriever import (
    RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
    RuntimeRetrieverConfig,
    _reciprocal_rank_fuse_rows,
)


def test_rrf_fusion_rewards_chunks_found_by_both_rankings():
    rows = _reciprocal_rank_fuse_rows(
        [
            {"chunk_id": "primary-only", "score": 99.0},
            {"chunk_id": "shared", "score": 1.0},
        ],
        [
            {"chunk_id": "shared", "score": 0.1},
            {"chunk_id": "secondary-only", "score": 1000.0},
        ],
        top_k=3,
    )

    assert [row["chunk_id"] for row in rows] == [
        "shared",
        "primary-only",
        "secondary-only",
    ]
    assert rows[0]["source_variant"] == "structural+framework"


def test_rrf_candidate_is_a_runtime_retriever_variant():
    config = RuntimeRetrieverConfig(variant=RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE)
    assert config.variant == "structural_framework_rrf_candidate"
