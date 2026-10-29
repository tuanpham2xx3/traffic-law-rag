import hashlib

from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

from tools.data.amendment_authoring_pilot_v3 import validate_reviewed_rows


def tokenizer():
    value = Tokenizer(WordLevel(vocab={"[UNK]": 0, "hoi": 1, "fact": 2, "positive": 3,
                                             "negative": 4, "other": 5}, unk_token="[UNK]"))
    value.pre_tokenizer = Whitespace()
    return value


def row():
    facts = [{"fact": "fact", "quote": "positive"}]
    revision = hashlib.sha256(
        b'[{"fact":"fact","quote":"positive"}]'
    ).hexdigest()
    def candidate(chunk, family, label, passage, supported):
        return {"chunk_id": chunk, "canonical_family": family, "label": label,
                "passage": passage, "supported_fact_indexes": supported,
                "quotes": ["positive"] if label == "positive" else [],
                "verified": True, "uncertain": False,
                "reason": "Codex verified zero required facts" if label == "negative" else "exact quote",
                "source_revision_sha256": "a" * 64, "authoring_eligible": True,
                "reviewer": "Codex", "review_provenance": "exact visible pair review"}
    return {"id": "q", "query": "hoi", "intent": "rule", "topic": "topic", "style": "direct",
            "required_facts": facts, "fact_revision_sha256": revision,
            "candidates": [candidate("p", "fp", "positive", "positive", [0]),
                           candidate("n1", "fn1", "negative", "negative", []),
                           candidate("n2", "fn2", "negative", "other", [])],
            "author": "Codex", "reviewer": "Codex", "train_admitted": False}


def test_complete_reviewed_row_passes_exact_quote_labels_and_pair384():
    result = validate_reviewed_rows([row()], tokenizer(), tokenizer_sha256="b" * 64,
                                    expected_tokenizer_sha256="b" * 64, expected_rows=1)
    assert result["gate"] == "PASS_AUTHORING_REVIEW_PILOT"
    assert result["rows_pass"] == 1
    assert result["remaining_family_authoring_authorized"] is True
    assert result["train_admitted"] is False


def test_missing_quote_or_stale_fact_revision_blocks():
    value = row()
    value["required_facts"][0]["quote"] = "missing"
    result = validate_reviewed_rows([value], tokenizer(), tokenizer_sha256="b" * 64,
                                    expected_tokenizer_sha256="b" * 64, expected_rows=1)
    issues = result["row_issues"][0]["issues"]
    assert "fact_revision_mismatch" in issues
    assert "positive_quote_not_visible" in issues


def test_requires_two_distinct_train_safe_zero_fact_negatives():
    value = row()
    value["candidates"][1]["supported_fact_indexes"] = [0]
    value["candidates"][2]["passage"] = "negative"
    result = validate_reviewed_rows([value], tokenizer(), tokenizer_sha256="b" * 64,
                                    expected_tokenizer_sha256="b" * 64, expected_rows=1)
    assert "fewer_than_two_distinct_verified_negatives" in result["row_issues"][0]["issues"]


def test_partial_or_unlabeled_is_preserved_and_does_not_count_as_negative():
    value = row()
    value["candidates"][1].update(label="partial", supported_fact_indexes=[0])
    result = validate_reviewed_rows([value], tokenizer(), tokenizer_sha256="b" * 64,
                                    expected_tokenizer_sha256="b" * 64, expected_rows=1)
    assert "fewer_than_two_distinct_verified_negatives" in result["row_issues"][0]["issues"]
    assert result["label_counts"]["partial"] == 1


def test_any_failed_row_keeps_remaining_26_closed():
    value = row()
    value["train_admitted"] = True
    result = validate_reviewed_rows([value], tokenizer(), tokenizer_sha256="b" * 64,
                                    expected_tokenizer_sha256="b" * 64, expected_rows=1)
    assert result["remaining_family_authoring_authorized"] is False
    assert result["gate"] == "STOP_NOT_MET_AUTHORING_REVIEW_PILOT"
