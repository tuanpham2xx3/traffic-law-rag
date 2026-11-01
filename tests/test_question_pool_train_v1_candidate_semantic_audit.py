import hashlib

import pytest
from tokenizers import Tokenizer, models, pre_tokenizers

from tools.data.verify_question_pool_train_v1_candidate_semantic_audit import (
    AuditGateError,
    reconcile_decisions,
    summary_output_hash,
)


def _fixture(*, passage="quoted rule", admitted=True, protected=False):
    text_hash = hashlib.sha256(passage.encode("utf-8")).hexdigest()
    chunk_id = "LAW::dieu_1::khoan_1::0001"
    group_id = "train-group-1"
    family = "LAW::dieu_1"
    question = {
        "id": "train_v1_0001",
        "query": "What does the rule require?",
        "required_facts": [{"fact": "required fact", "quote": "quoted rule"}],
    }
    pool = {
        "question_id": question["id"],
        "candidate_pool_ids": [chunk_id],
        "candidate_pool": [
            {
                "rank": 1,
                "chunk_id": chunk_id,
                "text_sha256": text_hash,
                "doc_id": "LAW",
                "canonical_family": family,
                "source_content_hash": "sha256:source-hash",
            }
        ],
    }
    chunk = {
        "chunk_id": chunk_id,
        "text": passage,
        "content_hash": "sha256:source-hash",
        "doc_id": "LAW",
        "canonical_family": family,
    }
    source_unit = {
        "chunk_id": chunk_id,
        "source_unit_id": "sourcebody:one",
        "source_group_id": group_id,
        "canonical_family": family,
        "doc_id": "LAW",
        "source_content_hash": chunk["content_hash"],
        "text": passage,
        "train_admitted": admitted,
        "source_review_state": "verified",
    }
    component = {
        "source_group_id": group_id,
        "train_admitted": True,
        "protected_family_overlap_count": 0,
        "prior_split_history": ["train"],
    }
    decision = {
        "question_id": question["id"],
        "chunk_id": chunk_id,
        "rank": 1,
        "label": "positive",
        "supported_fact_indices": [0],
        "exact_quote": passage,
        "reason": "The passage directly states the required rule.",
        "source_split_checked": False,
        "reviewer": "Codex test fixture",
        "provider_calls": 0,
    }
    return question, pool, chunk, source_unit, component, decision, family, protected


def _run(fixture):
    question, pool, chunk, source_unit, component, decision, family, protected = fixture
    reconciled, _ = reconcile_decisions(
        questions=[question],
        candidate_pools=[pool],
        corpus_chunks=[chunk],
        admitted_units=[source_unit],
        components=[component],
        protected_families={family} if protected else set(),
        decisions=[decision],
        tokenizer=Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]")),
    )
    return reconciled[0]


def test_exact_admitted_candidate_is_pair_eligible():
    result = _run(_fixture())
    assert result["strict_quote_label"] == "positive"
    assert result["source_admission"] == "train_admitted_verified"
    assert result["current_binary_pair_eligible"] is True


def test_semantic_positive_without_exact_required_quote_is_not_pair_eligible():
    fixture = _fixture(passage="similar wording, not the pinned quote")
    result = _run(fixture)
    assert result["label"] == "positive"
    assert result["strict_quote_label"] == "unlabeled"
    assert result["current_binary_pair_eligible"] is False


def test_candidate_rank_must_match_pinned_top50_pool():
    fixture = list(_fixture())
    fixture[5] = {**fixture[5], "rank": 2}
    with pytest.raises(AuditGateError, match="candidate_rank_mismatch"):
        _run(tuple(fixture))


def test_candidate_must_match_current_admitted_source_bytes():
    fixture = list(_fixture())
    fixture[3] = {**fixture[3], "source_content_hash": "sha256:wrong"}
    result = _run(tuple(fixture))
    assert result["source_admission"] == "not_admitted_exact_source_match"
    assert result["current_binary_pair_eligible"] is False


def test_protected_family_cannot_be_added_to_train_pairs():
    result = _run(_fixture(protected=True))
    assert result["source_admission"] == "protected_family"
    assert result["current_binary_pair_eligible"] is False


def test_unlabeled_candidate_never_becomes_negative():
    fixture = list(_fixture())
    fixture[5] = {**fixture[5], "label": "unlabeled", "supported_fact_indices": []}
    result = _run(tuple(fixture))
    assert result["label"] == "unlabeled"
    assert result["strict_quote_label"] == "positive"
    assert result["current_binary_pair_eligible"] is False


def test_pair_over_384_tokens_is_not_binary_train_eligible():
    fixture = list(_fixture(passage="quoted rule " + "word " * 390))
    tokenizer = Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    question, pool, chunk, source_unit, component, decision, family, protected = fixture
    text_hash = hashlib.sha256(chunk["text"].encode("utf-8")).hexdigest()
    pool = {
        **pool,
        "candidate_pool": [{**pool["candidate_pool"][0], "text_sha256": text_hash}],
    }
    reconciled, _ = reconcile_decisions(
        questions=[question], candidate_pools=[pool], corpus_chunks=[chunk],
        admitted_units=[source_unit], components=[component],
        protected_families=set(), decisions=[decision], tokenizer=tokenizer,
    )
    assert reconciled[0]["pair_tokens"] > 384
    assert reconciled[0]["current_binary_pair_eligible"] is False


@pytest.mark.parametrize(
    "summary,tranche,expected",
    [
        ({"output_sha256": "a" * 64}, "a", "a" * 64),
        ({"decisions_sha256": "b" * 64}, "b", "b" * 64),
        ({"output_sha256": {"tranche_c_decisions_jsonl": "c" * 64}}, "c", "c" * 64),
    ],
)
def test_tranche_output_hash_supports_existing_receipt_shapes(summary, tranche, expected):
    assert summary_output_hash(summary, tranche) == expected
