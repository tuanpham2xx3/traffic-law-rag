import pytest
from tools.data.amendment_train_package import assemble_train_package


TOKENIZER_HASH = "a" * 64


def positive(query_id="q", chunk_id="positive-chunk"):
    return {
        "id": query_id,
        "query": "Câu hỏi tự nhiên?",
        "required_facts": [{"fact": "sự kiện", "quote": "bằng chứng"}],
        "fact_revision_sha256": "f" * 64,
        "positive_chunk_id": chunk_id,
        "passage": "Nội dung bằng chứng",
        "token_audit": {
            "encoded_pair_tokens": 32,
            "all_evidence_visible": True,
            "quote_checks": [{"visible": True}],
        },
        "train_admitted": False,
    }


def negative(query_id, chunk_id, passage, *, repaired=False):
    row = {
        "id": f"{query_id}::{chunk_id}",
        "query_id": query_id,
        "query": "Câu hỏi tự nhiên?",
        "required_facts": ["sự kiện"],
        "fact_revision_sha256": "f" * 64,
        "candidate_chunk_id": chunk_id,
        "candidate_passage_visible": passage,
        "pair_tokens": 40,
        "verified_negative": True,
        "uncertain": False,
        "supported_fact_indices": [],
        "train_admitted": False,
    }
    if repaired:
        row.update(label="negative", candidate_split="train")
    else:
        row.update(label=0, verdict={"support": "none", "uncertain": False,
                                     "supported_fact_indices": []})
    return row


def split(*chunks):
    return {chunk: {"split": "train", "canonical_family": f"family::{chunk}"}
            for chunk in chunks}


def test_preserves_existing_and_augments_only_deficit():
    positives = [positive()]
    existing = [negative("q", "n1", "không liên quan một")]
    repaired = [negative("q", "n2", "không liên quan hai", repaired=True)]
    result = assemble_train_package(
        positives, existing, repaired, split("positive-chunk", "n1", "n2"),
        eligible_query_ids={"q"}, tokenizer_sha256=TOKENIZER_HASH,
        expected_tokenizer_sha256=TOKENIZER_HASH, expected_queries=1,
    )
    assert result["gate"] == "PASS_TRAIN_PACKAGE"
    assert [row["candidate_chunk_id"] for row in result["train_rows"][0]["verified_negatives"]] == ["n1", "n2"]
    assert result["audit"]["existing_negatives_retained"] == 1
    assert result["audit"]["repaired_negatives_added"] == 1
    assert result["train_admitted"] is False


def test_rejects_gold_or_quarantine_family_even_if_negative_claims_train():
    result = assemble_train_package(
        [positive()], [], [negative("q", "gold", "a", repaired=True),
                           negative("q", "train", "b", repaired=True)],
        {"positive-chunk": {"split": "train", "canonical_family": "p"},
         "gold": {"split": "gold_blocked", "canonical_family": "g"},
         "train": {"split": "train", "canonical_family": "t"}},
        eligible_query_ids={"q"}, tokenizer_sha256=TOKENIZER_HASH,
        expected_tokenizer_sha256=TOKENIZER_HASH, expected_queries=1,
    )
    assert result["gate"] == "STOP_NOT_MET_TRAIN_PACKAGE"
    assert "candidate_not_train:q:gold" in result["issues"]


@pytest.mark.parametrize("mutation,issue", [
    ({"label": "partial", "supported_fact_indices": [0]}, "non_negative_label:q:n1"),
    ({"label": "unlabeled", "uncertain": True}, "non_negative_label:q:n1"),
    ({"fact_revision_sha256": "e" * 64}, "negative_fact_revision_mismatch:q:n1"),
    ({"pair_tokens": 385}, "negative_pair_overflow:q:n1"),
])
def test_partial_unlabeled_stale_or_truncated_never_become_negative(mutation, issue):
    first = negative("q", "n1", "a", repaired=True)
    first.update(mutation)
    result = assemble_train_package(
        [positive()], [], [first, negative("q", "n2", "b", repaired=True)],
        split("positive-chunk", "n1", "n2"), eligible_query_ids={"q"},
        tokenizer_sha256=TOKENIZER_HASH, expected_tokenizer_sha256=TOKENIZER_HASH,
        expected_queries=1,
    )
    assert result["gate"] == "STOP_NOT_MET_TRAIN_PACKAGE"
    assert issue in result["issues"]


def test_requires_two_content_distinct_negatives_and_exact_eligible_set():
    result = assemble_train_package(
        [positive()], [], [negative("q", "n1", "same", repaired=True),
                           negative("q", "n2", " SAME  ", repaired=True)],
        split("positive-chunk", "n1", "n2"), eligible_query_ids={"q", "missing"},
        tokenizer_sha256=TOKENIZER_HASH, expected_tokenizer_sha256=TOKENIZER_HASH,
        expected_queries=2,
    )
    assert result["gate"] == "STOP_NOT_MET_TRAIN_PACKAGE"
    assert "eligible_positive_id_set_mismatch" in result["issues"]
    assert "fewer_than_two_distinct_negatives:q" in result["issues"]


def test_blocks_positive_evidence_outside_pair384_and_tokenizer_drift():
    row = positive()
    row["token_audit"]["all_evidence_visible"] = False
    result = assemble_train_package(
        [row], [], [], split("positive-chunk"), eligible_query_ids={"q"},
        tokenizer_sha256="b" * 64, expected_tokenizer_sha256=TOKENIZER_HASH,
        expected_queries=1,
    )
    assert "tokenizer_hash_mismatch" in result["issues"]
    assert "positive_evidence_not_visible:q" in result["issues"]
