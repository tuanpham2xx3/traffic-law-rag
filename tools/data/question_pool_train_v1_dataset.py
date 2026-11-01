from __future__ import annotations

from collections.abc import Iterable, Mapping
import hashlib
from pathlib import Path
from typing import Any


class DatasetGateError(ValueError):
    """A dataset row failed a source, label, split, or visibility gate."""


def _fail(code: str) -> None:
    raise DatasetGateError(code)


def verify_hash_manifest(
    inputs: Mapping[str, str], outputs: Mapping[str, str], output_root: Path
) -> str:
    for raw_path, expected in inputs.items():
        path = Path(raw_path)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            _fail(f"dataset_input_hash_mismatch:{raw_path}")
    for relative_path, expected in outputs.items():
        path = output_root / relative_path
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            _fail(f"dataset_output_hash_mismatch:{relative_path}")
    return "PASS_HASH_MANIFEST"


def _facts(question: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    facts = question.get("required_facts")
    if not isinstance(facts, list) or not facts:
        _fail("required_facts_missing")
    if any(not isinstance(item, Mapping) or not isinstance(item.get("quote"), str) or not item["quote"].strip() for item in facts):
        _fail("required_fact_quote_missing")
    return facts


def _supported_indexes(question: Mapping[str, Any], candidate: Mapping[str, Any]) -> list[int]:
    passage = candidate.get("passage")
    if not isinstance(passage, str) or not passage.strip():
        _fail("candidate_passage_missing")
    return [i for i, fact in enumerate(_facts(question)) if fact["quote"] in passage]


def classify_candidate_support(
    question: Mapping[str, Any], candidate: Mapping[str, Any]
) -> tuple[str, list[int]]:
    """Classify only quote-visible support; never infer a negative here."""
    support = _supported_indexes(question, candidate)
    if len(support) == len(_facts(question)):
        return "positive", support
    if support:
        return "partial", support
    return "unlabeled", support


def negative_anchor_families(source_family: str) -> list[str]:
    """Pick only cross-scope source families for the current 5-group train pool."""
    if source_family.startswith("ND-166-2024::"):
        return ["LAW-TTATGTDB-2024::dieu_81", "LAW-DUONGBO-2024::dieu_4"]
    if source_family.startswith("TT-11-2024-BGTVT::"):
        return ["LAW-TTATGTDB-2024::dieu_81", "LAW-DUONGBO-2024::dieu_4"]
    if source_family.startswith("LAW-TTATGTDB-2024::") or source_family.startswith("LAW-DUONGBO-2024::"):
        return ["ND-166-2024::dieu_13", "TT-11-2024-BGTVT::dieu_4"]
    _fail("no_cross_scope_negative_anchors")


def _verify_candidate(
    question: Mapping[str, Any],
    candidate: Mapping[str, Any],
    *,
    protected_chunk_ids: set[str],
    protected_families: set[str],
    train_group_ids: set[str] | None,
) -> None:
    if candidate.get("train_admitted") is not True or candidate.get("source_review_state") != "verified":
        _fail("candidate_not_train_admitted")
    required = ("chunk_id", "source_unit_id", "source_group_id", "canonical_family", "source_content_hash", "passage")
    if any(not isinstance(candidate.get(key), str) or not candidate[key].strip() for key in required):
        _fail("candidate_source_identity_missing")
    if candidate["chunk_id"] in protected_chunk_ids:
        _fail("protected_chunk_overlap")
    if candidate["canonical_family"] in protected_families:
        _fail("protected_family_overlap")
    if train_group_ids is not None and candidate["source_group_id"] not in train_group_ids:
        _fail("candidate_group_not_train")


def _verify_review(review: Mapping[str, Any] | None) -> None:
    if not isinstance(review, Mapping):
        _fail("negative_review_missing")
    if review.get("support") != "none":
        _fail("negative_verdict_not_none")
    if review.get("supported_fact_indices") != []:
        _fail("negative_has_supported_facts")
    if review.get("uncertain") is not False or review.get("needs_external_context") is not False:
        _fail("negative_context_uncertain")
    reason = review.get("reason")
    if not isinstance(reason, str) or len(reason.strip()) < 16:
        _fail("negative_reason_not_specific")
    if review.get("verdict") != "verified" or not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip():
        _fail("negative_review_provenance_missing")


def validate_candidate_label(
    question: Mapping[str, Any],
    candidate: Mapping[str, Any],
    *,
    label: str,
    review: Mapping[str, Any] | None,
    pair_tokens: int,
    protected_chunk_ids: set[str],
    protected_families: set[str],
    train_group_ids: set[str] | None = None,
) -> dict[str, Any]:
    _verify_candidate(
        question,
        candidate,
        protected_chunk_ids=protected_chunk_ids,
        protected_families=protected_families,
        train_group_ids=train_group_ids,
    )
    if not isinstance(pair_tokens, int) or isinstance(pair_tokens, bool) or pair_tokens < 1:
        _fail("pair_tokens_invalid")
    if pair_tokens > 384:
        _fail("pair_tokens_exceed_384")

    support = _supported_indexes(question, candidate)
    fact_count = len(_facts(question))
    if label == "positive":
        if len(support) != fact_count:
            _fail("positive_missing_required_fact_quote")
        if review is not None and review.get("support") not in {None, "full"}:
            _fail("positive_review_conflict")
    elif label == "partial":
        if not support or len(support) == fact_count:
            _fail("partial_support_not_partial")
        if review is not None and (review.get("support") != "partial" or review.get("supported_fact_indices") != support):
            _fail("partial_review_conflict")
    elif label == "negative":
        _verify_review(review)
        if support:
            _fail("negative_supports_required_fact")
    elif label == "unlabeled":
        return {"label": label, "supported_fact_indices": support}
    else:
        _fail("unknown_label")

    return {"label": label, "supported_fact_indices": support}


def build_train_rows(
    questions: Iterable[Mapping[str, Any]],
    labels_by_question: Mapping[str, list[Mapping[str, Any]]],
    *,
    protected_chunk_ids: set[str],
    protected_families: set[str],
    min_negatives: int = 2,
    train_group_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    if min_negatives < 2:
        _fail("minimum_negative_gate_cannot_be_lowered")
    output: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for question in questions:
        qid = question.get("id")
        if not isinstance(qid, str) or not qid:
            _fail("question_id_missing")
        pairs = labels_by_question.get(qid, [])
        pos = 0
        neg = 0
        negative_passages: set[str] = set()
        for record in pairs:
            candidate = record.get("candidate")
            if not isinstance(candidate, Mapping):
                _fail("candidate_missing")
            label = record.get("label")
            checked = validate_candidate_label(
                question,
                candidate,
                label=label,
                review=record.get("review"),
                pair_tokens=record.get("pair_tokens"),
                protected_chunk_ids=protected_chunk_ids,
                protected_families=protected_families,
                train_group_ids=train_group_ids,
            )
            pair_key = (qid, candidate["chunk_id"])
            if pair_key in seen_pairs:
                _fail("duplicate_pair")
            seen_pairs.add(pair_key)
            if label == "positive":
                pos += 1
            elif label == "negative":
                neg += 1
                negative_passages.add(candidate["passage"].strip())
            else:
                # Partial and unlabeled records stay in the review ledger, not in
                # this binary BCE export.
                continue
            output.append({
                "question_id": qid,
                "query": question["query"],
                "chunk_id": candidate["chunk_id"],
                "source_unit_id": candidate["source_unit_id"],
                "source_group_id": candidate["source_group_id"],
                "canonical_family": candidate["canonical_family"],
                "source_content_hash": candidate["source_content_hash"],
                "passage": candidate["passage"],
                "label": label,
                "supported_fact_indices": checked["supported_fact_indices"],
                "pair_tokens": record["pair_tokens"],
                "review": record.get("review"),
            })
        if pos < 1:
            _fail("question_positive_missing")
        if neg < min_negatives or len(negative_passages) < min_negatives:
            _fail("insufficient_verified_negatives")
    return output
