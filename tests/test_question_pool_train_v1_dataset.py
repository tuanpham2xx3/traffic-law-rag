from __future__ import annotations

import pytest
import hashlib

from tools.data.question_pool_train_v1_dataset import (
    DatasetGateError,
    build_train_rows,
    classify_candidate_support,
    negative_anchor_families,
    validate_candidate_label,
    verify_hash_manifest,
)


def question():
    return {
        "id": "q1",
        "query": "What requirements apply?",
        "required_facts": [{"fact": "Requirement A applies.", "quote": "Requirement A applies."}],
        "source_group_ids": ["train-group-a"],
    }


def candidate(chunk_id="chunk-1", passage="Requirement A applies.", *, admitted=True, group="train-group-a"):
    return {
        "chunk_id": chunk_id,
        "source_unit_id": "unit-1",
        "source_group_id": group,
        "canonical_family": "law::article_1",
        "passage": passage,
        "train_admitted": admitted,
        "source_review_state": "verified",
        "source_content_hash": "sha256:source",
    }


def negative_review(reason="This passage governs a different procedure."):
    return {
        "support": "none",
        "supported_fact_indices": [],
        "uncertain": False,
        "needs_external_context": False,
        "reason": reason,
        "reviewer": "Codex",
        "verdict": "verified",
    }


def test_answer_bearing_passage_cannot_be_negative():
    with pytest.raises(DatasetGateError, match="negative_supports_required_fact"):
        validate_candidate_label(
            question(), candidate(), label="negative", review=negative_review(),
            pair_tokens=20, protected_chunk_ids=set(), protected_families=set(),
        )


def test_candidate_support_classification_keeps_partial_distinct():
    q = {
        **question(),
        "required_facts": [
            {"fact": "Requirement A applies.", "quote": "Requirement A applies."},
            {"fact": "Requirement B applies.", "quote": "Requirement B applies."},
        ],
    }
    label, indices = classify_candidate_support(q, candidate(passage="Requirement A applies."))
    assert (label, indices) == ("partial", [0])


@pytest.mark.parametrize(
    ("family", "expected"),
    [
        ("ND-166-2024::dieu_13", ["LAW-TTATGTDB-2024::dieu_81", "LAW-DUONGBO-2024::dieu_4"]),
        ("LAW-TTATGTDB-2024::dieu_79", ["ND-166-2024::dieu_13", "TT-11-2024-BGTVT::dieu_4"]),
        ("LAW-DUONGBO-2024::dieu_4", ["ND-166-2024::dieu_13", "TT-11-2024-BGTVT::dieu_4"]),
        ("TT-11-2024-BGTVT::dieu_4", ["LAW-TTATGTDB-2024::dieu_81", "LAW-DUONGBO-2024::dieu_4"]),
    ],
)
def test_negative_anchor_families_are_cross_scope(family, expected):
    assert negative_anchor_families(family) == expected


def test_hash_manifest_detects_mutated_input_and_output(tmp_path):
    source = tmp_path / "source.jsonl"
    output = tmp_path / "train.jsonl"
    source.write_text("source\n", encoding="utf-8")
    output.write_text("train\n", encoding="utf-8")
    pin = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    source_hash, output_hash = pin(source), pin(output)
    assert verify_hash_manifest({str(source): source_hash}, {output.name: output_hash}, tmp_path) == "PASS_HASH_MANIFEST"
    output.write_text("tampered\n", encoding="utf-8")
    with pytest.raises(DatasetGateError, match="dataset_output_hash_mismatch"):
        verify_hash_manifest({str(source): source_hash}, {output.name: output_hash}, tmp_path)


def test_partial_candidate_cannot_be_promoted_to_negative():
    review = negative_review()
    review.update(support="partial", supported_fact_indices=[0])
    with pytest.raises(DatasetGateError, match="negative_verdict_not_none"):
        validate_candidate_label(
            question(), candidate(passage="Related but incomplete."), label="negative", review=review,
            pair_tokens=20, protected_chunk_ids=set(), protected_families=set(),
        )


def test_unadmitted_candidate_is_rejected():
    with pytest.raises(DatasetGateError, match="candidate_not_train_admitted"):
        validate_candidate_label(
            question(), candidate(admitted=False), label="negative", review=negative_review(),
            pair_tokens=20, protected_chunk_ids=set(), protected_families=set(),
        )


def test_negative_with_unresolved_support_is_not_admitted():
    review = negative_review()
    review.update(support="uncertain", uncertain=True, needs_external_context=True)
    with pytest.raises(DatasetGateError, match="negative_verdict_not_none"):
        validate_candidate_label(
            question(), candidate(passage="Rules for vehicles."), label="negative", review=review,
            pair_tokens=20, protected_chunk_ids=set(), protected_families=set(),
        )


def test_group_gold_and_pair384_gates_are_enforced():
    with pytest.raises(DatasetGateError, match="candidate_group_not_train"):
        validate_candidate_label(
            question(), candidate(passage="Another rule.", group="test-group"), label="negative",
            review=negative_review(), pair_tokens=20, protected_chunk_ids=set(), protected_families=set(),
            train_group_ids={"train-group-a"},
        )
    with pytest.raises(DatasetGateError, match="protected_chunk_overlap"):
        validate_candidate_label(
            question(), candidate(passage="Another rule."), label="negative", review=negative_review(),
            pair_tokens=20, protected_chunk_ids={"chunk-1"}, protected_families=set(),
        )
    with pytest.raises(DatasetGateError, match="pair_tokens_exceed_384"):
        validate_candidate_label(
            question(), candidate(passage="Another rule."), label="negative", review=negative_review(),
            pair_tokens=385, protected_chunk_ids=set(), protected_families=set(),
        )


def test_partial_support_is_kept_out_of_binary_train_rows():
    q = {
        **question(),
        "required_facts": [
            {"fact": "Requirement A applies.", "quote": "Requirement A applies."},
            {"fact": "Requirement B applies.", "quote": "Requirement B applies."},
        ],
    }
    rows = [
        {"candidate": candidate("p-full", "Requirement A applies. Requirement B applies."),
         "label": "positive", "pair_tokens": 20},
        {"candidate": candidate("p-part", "Requirement A applies."),
         "label": "partial", "pair_tokens": 20,
         "review": {"support": "partial", "supported_fact_indices": [0]}},
        {"candidate": candidate("n1", "A separate unrelated procedure."), "label": "negative",
         "pair_tokens": 20, "review": negative_review()},
        {"candidate": candidate("n2", "A different administrative procedure."), "label": "negative",
         "pair_tokens": 20, "review": negative_review()},
    ]
    output = build_train_rows([q], {"q1": rows}, protected_chunk_ids=set(),
                              protected_families=set(), min_negatives=2)
    assert {row["chunk_id"] for row in output} == {"p-full", "n1", "n2"}


def test_partial_only_question_is_not_binary_train_ready():
    q = {
        **question(),
        "required_facts": [
            {"fact": "Requirement A applies.", "quote": "Requirement A applies."},
            {"fact": "Requirement B applies.", "quote": "Requirement B applies."},
        ],
    }
    rows = [
        {"candidate": candidate("p-part", "Requirement A applies."), "label": "partial",
         "pair_tokens": 20, "review": {"support": "partial", "supported_fact_indices": [0]}},
        {"candidate": candidate("n1", "A separate unrelated procedure."), "label": "negative",
         "pair_tokens": 20, "review": negative_review()},
        {"candidate": candidate("n2", "A different administrative procedure."), "label": "negative",
         "pair_tokens": 20, "review": negative_review()},
    ]
    with pytest.raises(DatasetGateError, match="question_positive_missing"):
        build_train_rows([q], {"q1": rows}, protected_chunk_ids=set(),
                         protected_families=set(), min_negatives=2)


def test_duplicate_pair_is_rejected():
    rows = [
        {"candidate": candidate(), "label": "positive", "pair_tokens": 20},
        {"candidate": candidate("n1", "A separate unrelated procedure."), "label": "negative",
         "pair_tokens": 20, "review": negative_review()},
        {"candidate": candidate("n1", "A separate unrelated procedure."), "label": "negative",
         "pair_tokens": 20, "review": negative_review()},
    ]
    with pytest.raises(DatasetGateError, match="duplicate_pair"):
        build_train_rows([question()], {"q1": rows}, protected_chunk_ids=set(),
                         protected_families=set(), min_negatives=2)


def test_question_fails_closed_without_two_verified_negatives():
    rows = [
        {"candidate": candidate(), "label": "positive", "pair_tokens": 20},
        {"candidate": candidate("n1", "A separate unrelated procedure."), "label": "negative",
         "pair_tokens": 20, "review": negative_review()},
    ]
    with pytest.raises(DatasetGateError, match="insufficient_verified_negatives"):
        build_train_rows([question()], {"q1": rows}, protected_chunk_ids=set(),
                         protected_families=set(), min_negatives=2)


def test_negative_review_must_record_no_supported_facts():
    review = negative_review()
    review["supported_fact_indices"] = [0]
    with pytest.raises(DatasetGateError, match="negative_has_supported_facts"):
        validate_candidate_label(
            question(), candidate(passage="A different administrative procedure."),
            label="negative", review=review, pair_tokens=20,
            protected_chunk_ids=set(), protected_families=set(),
        )
