import hashlib

import pytest
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

from tools.data.amendment_train_negative_repair import build_review_packets, freeze_reviews, mine_candidates


def tokenizer():
    vocab = {"[UNK]": 0, "query": 1, "fact": 2, "alpha": 3, "beta": 4, "other": 5}
    value = Tokenizer(WordLevel(vocab=vocab, unk_token="[UNK]"))
    value.pre_tokenizer = Whitespace()
    return value


def test_miner_uses_only_train_family_and_two_distinct_candidates():
    queries = [{"id": "q", "query": "query", "required_facts": [{"fact": "fact"}], "topic": "traffic_rules"}]
    pool = [{"id": "a", "positive_chunk_id": "ca", "passage": "alpha other"},
            {"id": "b", "positive_chunk_id": "cb", "passage": "beta other"}]
    split = {"ca": {"split": "train", "canonical_family": "fa"},
             "cb": {"split": "train", "canonical_family": "fb"}}
    rows = mine_candidates(queries, pool, split, {"traffic_rules": ["a", "b"]})
    assert len(rows) == 2
    assert {row["candidate_family"] for row in rows} == {"fa", "fb"}


def test_miner_rejects_nontrain_candidate():
    with pytest.raises(ValueError, match="candidate_not_train_family"):
        mine_candidates([{"id": "q", "topic": "x"}],
            [{"id": "a", "positive_chunk_id": "ca", "passage": "a"},
             {"id": "b", "positive_chunk_id": "cb", "passage": "b"}],
            {"ca": {"split": "gold_blocked"}, "cb": {"split": "train"}}, {"x": ["a", "b"]})


def test_miner_prefers_per_query_anchor_plan_over_topic_default():
    queries = [{"id": "q", "topic": "x"}]
    pool = [{"id": x, "positive_chunk_id": x, "passage": x} for x in ("a", "b", "c")]
    split = {x: {"split": "train", "canonical_family": x} for x in ("a", "b", "c")}
    rows = mine_candidates(queries, pool, split, {"x": ["a", "b"], "q": ["b", "c"]})
    assert [row["candidate_source_query_id"] for row in rows] == ["b", "c"]


def test_freeze_requires_codex_review_and_two_zero_fact_negatives():
    queries = [{"id": "q", "query": "query", "required_facts": [{"fact": "fact"}],
                "fact_revision_sha256": "f" * 64}]
    mined = [{"id": "q::a", "query_id": "q", "candidate_chunk_id": "ca", "candidate_family": "fa", "candidate_passage": "alpha other"},
             {"id": "q::b", "query_id": "q", "candidate_chunk_id": "cb", "candidate_family": "fb", "candidate_passage": "beta other"}]
    packets = build_review_packets(queries, mined, tokenizer(), max_length=384)
    decisions = [{"id": packet["id"], "label": "negative", "supported_fact_indices": [],
                  "uncertain": False, "reason": "supports zero facts", "reviewer": "Codex",
                  "reviewed_visible_sha256": packet["visible_sha256"]} for packet in packets]
    result = freeze_reviews(queries, packets, decisions, tokenizer_sha256="a" * 64,
                            expected_tokenizer_sha256="a" * 64)
    assert result["gate"] == "PASS_NEGATIVE_REPAIR"
    assert result["queries_complete"] == 1
    assert len(result["negatives"]) == 2


def test_partial_is_preserved_and_does_not_count_as_negative():
    queries = [{"id": "q", "query": "query", "required_facts": [{"fact": "fact"}],
                "fact_revision_sha256": "f" * 64}]
    mined = [{"id": f"q::{x}", "query_id": "q", "candidate_chunk_id": x,
              "candidate_family": x, "candidate_passage": f"{x} other"} for x in ("a", "b", "c")]
    packets = build_review_packets(queries, mined, tokenizer())
    decisions = []
    for index, packet in enumerate(packets):
        label = "partial" if index == 0 else "negative"
        decisions.append({"id": packet["id"], "label": label,
            "supported_fact_indices": [0] if label == "partial" else [], "uncertain": False,
            "reason": "partial fact" if label == "partial" else "zero facts", "reviewer": "Codex",
            "reviewed_visible_sha256": packet["visible_sha256"]})
    result = freeze_reviews(queries, packets, decisions, tokenizer_sha256="a" * 64,
                            expected_tokenizer_sha256="a" * 64)
    assert result["gate"] == "PASS_NEGATIVE_REPAIR"
    assert len(result["partials"]) == 1
    assert len(result["negatives"]) == 2


def test_pending_or_stale_visible_review_blocks_exact_query():
    queries = [{"id": "q", "query": "query", "required_facts": [{"fact": "fact"}],
                "fact_revision_sha256": "f" * 64}]
    mined = [{"id": "q::a", "query_id": "q", "candidate_chunk_id": "a", "candidate_family": "a", "candidate_passage": "alpha"}]
    packets = build_review_packets(queries, mined, tokenizer())
    decisions = [{"id": "q::a", "label": "unlabeled", "supported_fact_indices": [],
                  "uncertain": True, "reason": "insufficient context", "reviewer": "Codex",
                  "reviewed_visible_sha256": "0" * 64}]
    result = freeze_reviews(queries, packets, decisions, tokenizer_sha256="a" * 64,
                            expected_tokenizer_sha256="a" * 64)
    assert result["gate"] == "STOP_NOT_MET_NEGATIVE_REPAIR"
    assert result["pending_query_ids"] == ["q"]
    assert "reviewed_visible_hash_mismatch:q::a" in result["issues"]
