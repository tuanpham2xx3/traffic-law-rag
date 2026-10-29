import hashlib

from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

from tools.data.amendment_expansion_authoring import (
    recommend_pilot_slots,
    validate_authoring_samples,
)


TOKENIZER_HASH = "a" * 64


def tokenizer():
    vocab = {"[UNK]": 0, "hoi": 1, "muc": 2, "phat": 3, "la": 4, "10": 5,
             "trieu": 6, "dong": 7, "khac": 8}
    value = Tokenizer(WordLevel(vocab=vocab, unk_token="[UNK]"))
    value.pre_tokenizer = Whitespace()
    return value


def taxonomy(status="frozen"):
    cells = []
    for topic in ("sanctions", "registration", "inspection"):
        for style in ("direct", "natural_language", "noisy", "multi_intent"):
            cells.append({"topic": topic, "intent": "lookup_rule", "style": style,
                          "split": "train", "eligible_source_groups": [f"group-{topic}"]})
    return {"status": status, "version": "taxonomy-v1", "cells": cells,
            "source_sha256": "b" * 64}


def sample():
    passage = "muc phat la 10 trieu dong"
    return {
        "id": "pilot-1", "query": "hoi muc phat", "intent": "lookup_rule",
        "topic": "sanctions", "style": "direct", "split": "train",
        "required_facts": [{"fact": "muc phat la 10 trieu dong",
                            "quote": "muc phat la 10 trieu dong"}],
        "fact_revision_sha256": hashlib.sha256(
            b'[{"fact":"muc phat la 10 trieu dong","quote":"muc phat la 10 trieu dong"}]'
        ).hexdigest(),
        "candidates": [
            candidate("p", "positive", passage, [0], ["muc phat la 10 trieu dong"]),
            candidate("n1", "negative", "khac", [], []),
            candidate("n2", "negative", "khac khac", [], []),
            candidate("u", "unlabeled", "khac hoi", [], [], verified=False, uncertain=True),
        ],
        "authoring_provenance": {"author": "Codex", "method": "source_relative_pilot",
                                  "taxonomy_version": "taxonomy-v1"},
        "train_admitted": False,
    }


def candidate(chunk, label, passage, indexes, quotes, *, verified=True, uncertain=False):
    return {
        "chunk_id": chunk, "label": label, "passage": passage,
        "supported_fact_indexes": indexes, "quotes": quotes,
        "verified": verified, "uncertain": uncertain,
        "reason": "zero facts" if label == "negative" else "explicit review state",
        "canonical_locator": {"doc_id": "ND-X", "article": "1", "clause": "1",
                              "point": None, "page": 1, "source_url": "https://example.test/x.pdf"},
        "source": {"source_sha256": "c" * 64, "source_group": "group-sanctions",
                   "split": "train", "edition": "clean-v1"},
        "review_provenance": {"reviewer": "Codex", "method": "exact_visible_pair_review"},
    }


def test_safe_pilot_is_12_after_taxonomy_freeze_and_balances_cells():
    result = recommend_pilot_slots(taxonomy())
    assert result["gate"] == "PASS_PILOT_PLAN"
    assert result["safe_pilot_size"] == 12
    assert len(result["selected_cells"]) == 12


def test_provisional_taxonomy_blocks_all_authoring():
    result = recommend_pilot_slots(taxonomy("provisional_not_frozen"))
    assert result["gate"] == "STOP_NOT_MET_TAXONOMY_FREEZE"
    assert result["safe_pilot_size"] == 0


def test_complete_sample_passes_schema_labels_provenance_and_pair384():
    result = validate_authoring_samples(
        [sample()], taxonomy(), tokenizer(), tokenizer_sha256=TOKENIZER_HASH,
        expected_tokenizer_sha256=TOKENIZER_HASH,
    )
    assert result["gate"] == "PASS_AUTHORING_PILOT"
    assert result["rows_valid"] == 1
    assert result["train_admitted"] is False


def test_fact_quote_must_be_exact_visible_positive_text():
    row = sample()
    row["required_facts"][0]["quote"] = "khong co trong positive"
    result = validate_authoring_samples([row], taxonomy(), tokenizer(),
        tokenizer_sha256=TOKENIZER_HASH, expected_tokenizer_sha256=TOKENIZER_HASH)
    assert "fact_revision_mismatch" in result["row_issues"][0]["issues"]
    assert "required_fact_quote_not_visible_in_positive" in result["row_issues"][0]["issues"]


def test_partial_negative_and_unlabeled_semantics_are_not_interchangeable():
    row = sample()
    row["candidates"][1].update(label="partial", supported_fact_indexes=[])
    row["candidates"][3].update(label="negative", verified=False, uncertain=True)
    result = validate_authoring_samples([row], taxonomy(), tokenizer(),
        tokenizer_sha256=TOKENIZER_HASH, expected_tokenizer_sha256=TOKENIZER_HASH)
    issues = result["row_issues"][0]["issues"]
    assert "partial_semantics_invalid" in issues
    assert "negative_semantics_invalid" in issues


def test_missing_locator_source_or_provenance_blocks():
    row = sample()
    del row["candidates"][0]["canonical_locator"]
    del row["candidates"][1]["source"]["source_sha256"]
    del row["authoring_provenance"]
    result = validate_authoring_samples([row], taxonomy(), tokenizer(),
        tokenizer_sha256=TOKENIZER_HASH, expected_tokenizer_sha256=TOKENIZER_HASH)
    issues = result["row_issues"][0]["issues"]
    assert "canonical_locator_incomplete" in issues
    assert "source_provenance_incomplete" in issues
    assert "authoring_provenance_incomplete" in issues
