"""Immutable bounded-unit derivatives and candidate-label integrity checks."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
PAGE_MARKER_RE = re.compile(r"<!--\s*tc_page:[\s\S]*?-->", re.IGNORECASE)


class UnitDerivativeError(ValueError):
    """A source-bound unit or candidate label fails its local contract."""


def _normalize_source(text: str) -> str:
    without_page_markers = PAGE_MARKER_RE.sub(" ", text)
    return " ".join(without_page_markers.split())


def _normalized_passage(text: str) -> str:
    return " ".join(text.casefold().split())


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _stable_unit_id(proposal: dict[str, Any]) -> str:
    identity = {
        "proposal_id": proposal["proposal_id"],
        "canonical_family": proposal["canonical_family_as_reviewed"],
        "fact": proposal["proposed_bounded_unit_fact"],
        "source_quote_sha256": proposal["source_quote_sha256"],
        "source_markdown_sha256": proposal["source_markdown_sha256"],
    }
    raw = json.dumps(identity, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "scv2-" + hashlib.sha256(raw).hexdigest()[:24]


def build_ledger_derivative(
    parent_units: list[dict[str, Any]],
    proposals: list[dict[str, Any]],
    *,
    parent_ledger_sha256: str,
    source_bytes_by_path: dict[str, bytes],
    reviewer: str,
) -> dict[str, Any]:
    """Add reviewed propositions as a new derivative without mutating parents."""
    if not SHA256_RE.fullmatch(str(parent_ledger_sha256)):
        raise UnitDerivativeError("parent_ledger_hash_invalid")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise UnitDerivativeError("reviewer_missing")

    parent_ids = {row.get("stable_unit_id") for row in parent_units if isinstance(row, dict)}
    parent_facts = {
        (row.get("canonical_family"), _normalized_passage(str(row.get("fact", ""))))
        for row in parent_units if isinstance(row, dict)
    }
    seen_proposals: set[str] = set()
    seen_facts: set[tuple[str, str]] = set()
    new_units: list[dict[str, Any]] = []

    for proposal in proposals:
        if not isinstance(proposal, dict):
            raise UnitDerivativeError("proposal_invalid")
        proposal_id = proposal.get("proposal_id")
        if not isinstance(proposal_id, str) or not proposal_id.strip() or proposal_id in seen_proposals:
            raise UnitDerivativeError("proposal_id_missing_or_duplicate")
        seen_proposals.add(proposal_id)
        family = proposal.get("canonical_family_as_reviewed")
        fact = proposal.get("proposed_bounded_unit_fact")
        quote = proposal.get("source_quote")
        source_path = proposal.get("source_markdown_path")
        source_hash = proposal.get("source_markdown_sha256")
        quote_hash = proposal.get("source_quote_sha256")
        if not all(isinstance(x, str) and x.strip() for x in (family, fact, quote, source_path)):
            raise UnitDerivativeError(f"proposal_fields_missing:{proposal_id}")
        if proposal.get("source_quote_verified_exact_after_page_marker_and_whitespace_normalization") is not True:
            raise UnitDerivativeError(f"source_quote_not_verified:{proposal_id}")
        source_bytes = source_bytes_by_path.get(source_path)
        if not isinstance(source_bytes, bytes):
            raise UnitDerivativeError(f"source_bytes_missing:{proposal_id}")
        actual_source_hash = _sha256(source_bytes)
        if not SHA256_RE.fullmatch(str(source_hash)) or actual_source_hash != source_hash:
            raise UnitDerivativeError(f"source_hash_mismatch:{proposal_id}")
        actual_quote_hash = hashlib.sha256(quote.encode("utf-8")).hexdigest()
        if quote_hash != actual_quote_hash:
            raise UnitDerivativeError(f"source_quote_hash_mismatch:{proposal_id}")
        previous_id = proposal.get("previous_bounded_unit_id")
        if previous_id is not None:
            parent = next((row for row in parent_units if row.get("stable_unit_id") == previous_id), None)
            if parent is None:
                raise UnitDerivativeError(f"superseded_unit_missing:{proposal_id}")
            if parent.get("canonical_family") != family:
                raise UnitDerivativeError(f"superseded_family_mismatch:{proposal_id}")

        fact_key = (family, _normalized_passage(fact))
        if fact_key in seen_facts:
            raise UnitDerivativeError("duplicate_fact_in_derivative")
        seen_facts.add(fact_key)
        if fact_key in parent_facts and previous_id is None:
            raise UnitDerivativeError(f"duplicate_fact_without_revision:{proposal_id}")

        source_text = source_bytes.decode("utf-8-sig")
        normalized_source = _normalize_source(source_text)
        normalized_quote = _normalize_source(quote)
        quote_in_text = normalized_quote in normalized_source
        image_review = proposal.get("source_image_verification")
        image_verified = (
            isinstance(image_review, dict)
            and image_review.get("verified") is True
            and image_review.get("method") == "PDF_PAGE_IMAGE_REVIEW"
            and type(image_review.get("physical_page")) is int
            and image_review["physical_page"] > 0
            and SHA256_RE.fullmatch(str(image_review.get("pdf_sha256", "")))
            and isinstance(image_review.get("reviewer"), str)
            and bool(image_review["reviewer"].strip())
        )
        if family.casefold().find("phu_luc") >= 0 and not image_verified:
            raise UnitDerivativeError(f"appendix_image_evidence_missing:{proposal_id}")

        ocr_quote = proposal.get("ocr_quote_original")
        corrections = proposal.get("ocr_corrections")
        if not quote_in_text:
            if not image_verified or not isinstance(ocr_quote, str) or not isinstance(corrections, list):
                raise UnitDerivativeError(f"source_quote_not_in_source:{proposal_id}")
            corrected = ocr_quote
            for correction in corrections:
                if (not isinstance(correction, dict)
                        or not isinstance(correction.get("ocr_text"), str)
                        or not correction["ocr_text"]
                        or not isinstance(correction.get("verified_text"), str)
                        or not correction["verified_text"]
                        or correction["ocr_text"] not in corrected):
                    raise UnitDerivativeError(f"ocr_correction_invalid:{proposal_id}")
                corrected = corrected.replace(correction["ocr_text"], correction["verified_text"])
            if (_normalize_source(ocr_quote) not in normalized_source
                    or _normalize_source(corrected) != normalized_quote):
                raise UnitDerivativeError(f"ocr_correction_not_source_bound:{proposal_id}")

        new_units.append({
            "schema": "question-controller-bounded-unit-v2",
            "stable_unit_id": _stable_unit_id(proposal),
            "revision_of": previous_id,
            "question_id": proposal.get("question_id"),
            "canonical_family": family,
            "fact": fact,
            "source_markdown_path": source_path,
            "source_markdown_sha256": source_hash,
            "source_quote": quote,
            "source_quote_sha256": quote_hash,
            "ocr_quote_original": ocr_quote,
            "ocr_corrections": corrections or [],
            "source_image_verification": image_review,
            "reviewer": reviewer,
            "disposition": "SOURCE_BOUND_UNIT_REVIEWED",
            "train_admitted": False,
        })

    ids = [row["stable_unit_id"] for row in new_units]
    if len(ids) != len(set(ids)) or any(unit_id in parent_ids for unit_id in ids):
        raise UnitDerivativeError("derived_unit_id_collision")
    return {
        "schema": "question-controller-bounded-ledger-derivative-v1",
        "parent_ledger_sha256": parent_ledger_sha256,
        "parent_unit_count": len(parent_units),
        "new_units": new_units,
        "provider_calls": 0,
    }


def validate_candidate_labels(candidates: list[dict[str, Any]], *, fact_count: int) -> dict[str, int]:
    """Reject partial-as-negative and count negatives by normalized passage."""
    if type(fact_count) is not int or fact_count < 1:
        raise UnitDerivativeError("fact_count_invalid")
    supported_by_positive: set[int] = set()
    negative_passages: set[str] = set()
    counts = {"positive": 0, "partial": 0, "negative": 0, "unlabeled": 0}
    for candidate in candidates:
        label = candidate.get("label")
        if label not in counts:
            raise UnitDerivativeError("candidate_label_invalid")
        counts[label] += 1
        indices = candidate.get("supported_fact_indices")
        if (not isinstance(indices, list)
                or any(type(i) is not int or i < 0 or i >= fact_count for i in indices)
                or len(indices) != len(set(indices))):
            raise UnitDerivativeError("supported_fact_indices_invalid")
        if label == "positive":
            if not indices:
                raise UnitDerivativeError("positive_support_missing")
            supported_by_positive.update(indices)
        elif label == "partial":
            if not indices or len(indices) >= fact_count:
                raise UnitDerivativeError("partial_semantics_invalid")
        elif label == "negative":
            if indices:
                raise UnitDerivativeError("negative_supports_required_fact")
            if not isinstance(candidate.get("reason"), str) or not candidate["reason"].strip():
                raise UnitDerivativeError("negative_reason_missing")
            passage = candidate.get("passage")
            if not isinstance(passage, str) or not passage.strip():
                raise UnitDerivativeError("negative_passage_missing")
            key = _normalized_passage(passage)
            if key in negative_passages:
                raise UnitDerivativeError("negative_passage_duplicate_or_insufficient")
            negative_passages.add(key)
        elif candidate.get("verified") is not False or candidate.get("uncertain") is not True:
            raise UnitDerivativeError("unlabeled_semantics_invalid")
    if supported_by_positive != set(range(fact_count)):
        raise UnitDerivativeError("required_fact_without_positive")
    if len(negative_passages) < 2:
        raise UnitDerivativeError("negative_passage_duplicate_or_insufficient")
    return counts
