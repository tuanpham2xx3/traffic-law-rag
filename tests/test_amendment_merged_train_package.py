from tools.data.amendment_merged_train_package import merge_train_candidate_rows
from tools.data.amendment_train_labels import fact_revision


def prior(q="old", family="old-family"):
    return {"id": q, "query": "old q", "required_facts": [{"fact": "f", "quote": "p"}],
            "fact_revision_sha256": "a" * 64,
            "positive": {"positive_chunk_id": "old-pos"},
            "verified_negatives": [{"candidate_passage_visible": "n1", "verified_negative": True,
                                    "label": "negative", "candidate_split": "train", "pair_tokens": 20,
                                    "fact_revision_sha256": "a" * 64},
                                   {"candidate_passage_visible": "n2", "verified_negative": True,
                                    "label": "negative", "candidate_split": "train", "pair_tokens": 20,
                                    "fact_revision_sha256": "a" * 64}],
            "tokenizer_sha256": "t" * 64, "split": "train", "train_admitted": False,
            "_family": family}


def expansion(q="new", family="new-family"):
    def c(label, passage):
        return {"chunk_id": label + passage, "canonical_family": family if label == "positive" else "neg-" + passage,
                "label": label, "passage": passage, "supported_fact_indexes": [0] if label == "positive" else [],
                "verified": True, "uncertain": False, "authoring_eligible": True,
                "source_revision_sha256": "b" * 64, "pair_tokens": 20}
    return {"id": q, "query": "new q", "required_facts": [{"fact": "f", "quote": "p"}],
            "fact_revision_sha256": fact_revision([{"fact": "f", "quote": "p"}]), "canonical_family": family,
            "candidates": [c("positive", "p"), c("negative", "n1"), c("negative", "n2")],
            "train_admitted": False}


def test_merge_preserves_current_split_and_never_prematurely_admits():
    result = merge_train_candidate_rows([prior()], [expansion()],
        prior_family_by_query={"old": "old-family"}, expected_prior=1, expected_expansion=1,
        tokenizer_sha256="t" * 64)
    assert result["gate"] == "PASS_MERGED_TRAIN_PACKAGE_BUILD"
    assert len(result["rows"]) == 2
    new = next(row for row in result["rows"] if row["id"] == "new")
    assert new["current_split"] == "quarantine"
    assert new["target_split"] == "train"
    assert new["promotion_status"] == "pending_independent_acceptance_and_split"
    assert result["train_admitted"] is False


def test_duplicate_query_or_cross_set_family_overlap_blocks():
    result = merge_train_candidate_rows([prior()], [expansion("old", "old-family")],
        prior_family_by_query={"old": "old-family"}, expected_prior=1, expected_expansion=1,
        tokenizer_sha256="t" * 64)
    assert "duplicate_query_id_across_sets" in result["issues"]
    assert "cross_set_family_overlap" in result["issues"]


def test_stale_fact_or_fewer_than_two_negatives_blocks():
    row = expansion()
    row["candidates"][1]["supported_fact_indexes"] = [0]
    row["candidates"].pop()
    result = merge_train_candidate_rows([prior()], [row], prior_family_by_query={"old": "old-family"},
        expected_prior=1, expected_expansion=1, tokenizer_sha256="t" * 64)
    assert "expansion_negative_contract_failed:new" in result["issues"]
