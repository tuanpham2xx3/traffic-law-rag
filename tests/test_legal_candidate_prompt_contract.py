from traffic_rag.runtime import _prompt


def test_candidate_prompt_requires_exact_claim_to_citation_mapping() -> None:
    prompt = _prompt(
        query="Câu hỏi pháp lý",
        allowed_citations=("chunk-a", "chunk-b"),
        evidence_chunks=[],
        context=[],
        legal_candidate=True,
        legal_candidate_claim_contract={
            "required_claims": [{"claim_id": "claim_1"}, {"claim_id": "claim_2"}],
            "claim_to_chunk_ids": {
                "claim_1": ["chunk-a"],
                "claim_2": ["chunk-b"],
            },
            "admitted_chunk_ids": ["chunk-a", "chunk-b"],
        },
    )

    assert '"claim_1": ["chunk-a"]' in prompt
    assert '"claim_2": ["chunk-b"]' in prompt
    assert "must be copied exactly" in prompt
    assert "union of those mapped citation ids" in prompt
