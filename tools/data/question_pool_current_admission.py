"""Structural preflight helpers for current question-pool admission proposals.

These helpers never grant controller or TRAIN admission. Their positive result
only means that the local row/negative-count shape is suitable to continue to
the separately pinned source, split, independent-review and controller gates.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _sha256(value: Any) -> bool:
    return isinstance(value, str) and SHA256_RE.fullmatch(value) is not None


def _valid_pair_tokens(value: Any) -> bool:
    # bool is a subclass of int; reject it explicitly so True cannot mean one token.
    return isinstance(value, int) and not isinstance(value, bool) and 0 < value <= 384


def validate_independent_wave_audit(
    entries: Iterable[dict[str, Any]],
    audit: dict[str, Any],
    results_sha256: str,
    *,
    minimum: int = 1,
) -> bool:
    """Validate exact, current, human-readable audit receipts for a sample.

    This verifies receipt shape and bindings only. It does not judge whether a
    reviewer reason is semantically correct and it does not admit a dataset row.
    """
    rows = list(entries)
    if not isinstance(minimum, int) or isinstance(minimum, bool) or minimum < 1:
        raise ValueError("independent_audit_minimum_invalid")
    if not _sha256(results_sha256) or audit.get("results_sha256") != results_sha256:
        raise ValueError("independent_audit_results_hash_mismatch")
    if not _nonempty(audit.get("reviewer")):
        raise ValueError("independent_audit_reviewer_missing")
    by_id: dict[str, dict[str, Any]] = {}
    for row in rows:
        identifier = row.get("id")
        packet_hash = row.get("packet_sha256")
        if not _nonempty(identifier) or identifier in by_id:
            raise ValueError("independent_audit_input_id_missing_or_duplicate")
        if not _sha256(packet_hash):
            raise ValueError("independent_audit_input_packet_hash_invalid")
        by_id[identifier] = row

    reviews = audit.get("reviews")
    if not isinstance(reviews, list) or len(reviews) < minimum:
        raise ValueError("independent_audit_review_count_below_minimum")
    seen: set[str] = set()
    for review in reviews:
        if not isinstance(review, dict):
            raise ValueError("independent_audit_review_not_object")
        identifier = review.get("id")
        if not _nonempty(identifier) or identifier not in by_id or identifier in seen:
            raise ValueError("independent_audit_review_id_unknown_or_duplicate")
        seen.add(identifier)
        if review.get("packet_sha256") != by_id[identifier]["packet_sha256"]:
            raise ValueError("independent_audit_packet_hash_mismatch")
        if review.get("verified_negative") is not True:
            raise ValueError("independent_audit_negative_verdict_not_literal_true")
        if not _nonempty(review.get("reason")):
            raise ValueError("independent_audit_reason_missing")
    return True


def ready_row(
    positive: dict[str, Any],
    source: dict[str, Any],
    negatives: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return structural readiness for later gates, never TRAIN readiness.

    This function intentionally does not verify source bytes, candidate
    admission, semantic correctness, protected split membership or controller
    receipts. Production callers must run those pinned gates independently.
    """
    issues: list[str] = []
    fact_revision = positive.get("fact_revision_sha256")
    if not _nonempty(positive.get("id")):
        issues.append("positive_id_missing")
    if not _sha256(fact_revision):
        issues.append("positive_fact_revision_invalid")
    if positive.get("query_complete") is not True:
        issues.append("positive_query_not_complete")
    if not _valid_pair_tokens(positive.get("pair_tokens")):
        issues.append("positive_pair_tokens_invalid")
    if source.get("protected") is not False:
        issues.append("positive_source_protected_or_unknown")
    if not _nonempty(source.get("source_group")) or not _nonempty(source.get("canonical_family")):
        issues.append("positive_source_identity_missing")
    if not isinstance(negatives, list) or len(negatives) < 2:
        issues.append("fewer_than_two_negative_reviews")
        negatives = []

    visible_hashes: set[str] = set()
    negative_ids: set[str] = set()
    if not issues:
        for index, negative in enumerate(negatives):
            if not isinstance(negative, dict):
                issues.append(f"negative_{index}_not_object")
                continue
            if negative.get("fact_revision_sha256") != fact_revision:
                issues.append(f"negative_{index}_fact_revision_mismatch")
            if negative.get("verified_negative") is not True:
                issues.append(f"negative_{index}_not_literal_negative")
            if negative.get("uncertain", False) is not False:
                issues.append(f"negative_{index}_uncertain_or_malformed")
            if negative.get("needs_external_context", False) is not False:
                issues.append(f"negative_{index}_needs_external_context_or_malformed")
            if negative.get("support", "none") != "none":
                issues.append(f"negative_{index}_has_support")
            if not _valid_pair_tokens(negative.get("pair_tokens")):
                issues.append(f"negative_{index}_pair_tokens_invalid")
            visible = negative.get("visible_sha")
            if not _sha256(visible):
                issues.append(f"negative_{index}_visible_hash_invalid")
            elif visible in visible_hashes:
                issues.append("negative_passages_not_content_distinct")
            else:
                visible_hashes.add(visible)
            candidate_id = negative.get("candidate_id")
            if not _nonempty(candidate_id):
                issues.append(f"negative_{index}_candidate_id_missing")
            elif candidate_id in negative_ids:
                issues.append("negative_candidates_not_distinct")
            else:
                negative_ids.add(candidate_id)
            negative_source = negative.get("source")
            if not isinstance(negative_source, dict) or negative_source.get("protected") is not False:
                issues.append(f"negative_{index}_source_protected_or_unknown")
            elif not _nonempty(negative_source.get("source_group")) or not _nonempty(negative_source.get("canonical_family")):
                issues.append(f"negative_{index}_source_identity_missing")
            elif (
                negative_source["source_group"] == source["source_group"]
                or negative_source["canonical_family"] == source["canonical_family"]
            ):
                issues.append(f"negative_{index}_not_independent_source_family")

    return {
        "ready": not issues,
        "issues": issues,
        "readiness_scope": "structural_negative_coverage_only",
        "independent_source_gate_required": True,
        "independent_semantic_review_required": True,
        "controller_admission": False,
        "train_admitted": False,
    }
