"""Fail-closed structural validation for sealed holdout v2 candidates."""

from __future__ import annotations

import math
import random
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .registry import ContaminationRegistry, case_overlap_reasons


HOLDOUT_V2_QUOTAS = {
    "direct": 16,
    "penalty_vehicle_specific": 14,
    "exhaustive_list": 10,
    "cross_reference": 8,
    "amendment_effective": 6,
    "insufficient_context": 6,
}


@dataclass(frozen=True)
class ValidationReport:
    """Structured outcome of a candidate validation pass."""

    pass_: bool
    errors: tuple[str, ...]
    counts: Mapping[str, int]
    review_required_ids: tuple[str, ...]
    required_human_sample_ids: tuple[str, ...]


def required_human_sample_ids(
    case_ids: Sequence[str], *, seed: int = 20260918
) -> tuple[str, ...]:
    """Return the stable minimum 20 percent sample for human review."""
    ordered_ids = sorted(str(case_id) for case_id in case_ids)
    count = math.ceil(len(ordered_ids) * 0.20)
    if not count:
        return ()
    return tuple(sorted(random.Random(seed).sample(ordered_ids, count)))


def _string_ids(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        values: Iterable[Any] = (value,)
    elif isinstance(value, Iterable):
        values = value
    else:
        values = (value,)
    return tuple(str(item) for item in values if item is not None and str(item))


def _case_citation_ids(case: Mapping[str, Any]) -> tuple[str, ...]:
    citation_ids = list(_string_ids(case.get("expected_citations")))
    citation_ids.extend(_string_ids(case.get("relevant_chunk_ids")))
    for field in ("required_facts", "answer_units"):
        facts = case.get(field) or ()
        if isinstance(facts, Mapping):
            facts = (facts,)
        if isinstance(facts, (str, bytes)):
            facts = ()
        for fact in facts:
            if isinstance(fact, Mapping):
                citation_ids.extend(_string_ids(fact.get("supported_by")))
    return tuple(dict.fromkeys(citation_ids))


def _verdict(audits: Mapping[str, Any], case_id: str) -> str | None:
    row = audits.get(case_id)
    if isinstance(row, Mapping):
        row = row.get("verdict")
    if row is None:
        return None
    return str(row).strip().lower() or None


def _reviewed_case_ids(reviewed_ids: Iterable[Any] | Mapping[str, Any]) -> set[str]:
    if isinstance(reviewed_ids, Mapping):
        return {str(case_id) for case_id in reviewed_ids}
    reviewed: set[str] = set()
    for item in reviewed_ids:
        if isinstance(item, Mapping):
            case_id = item.get("case_id")
        else:
            case_id = item
        if case_id is not None and str(case_id):
            reviewed.add(str(case_id))
    return reviewed


def _has_valid_insufficient_context_schema(case: Mapping[str, Any]) -> bool:
    clarification_fields = _string_ids(case.get("clarification_fields"))
    scenarios = _string_ids(case.get("covered_scenarios"))
    return (
        case.get("answerable") is False
        and bool(clarification_fields)
        and len(set(scenarios)) >= 2
    )


def validate_candidate(
    *,
    cases: Sequence[Mapping[str, Any]],
    chunks_by_id: Mapping[str, Mapping[str, Any]],
    pdf_doc_ids: set[str],
    registry: ContaminationRegistry | None,
    audit_pass_1: Mapping[str, Any],
    audit_pass_2: Mapping[str, Any],
    reviewed_ids: Iterable[Any] | Mapping[str, Any],
    enforce_quota: bool = True,
) -> ValidationReport:
    """Validate a candidate without raising for quality failures.

    ``registry=None`` is a deliberately narrow unit-test escape hatch.  A
    quota-enforced invocation is production-like and therefore fails closed.
    """
    errors: set[str] = set()
    cases = tuple(cases)
    chunks = {str(chunk_id): chunk for chunk_id, chunk in chunks_by_id.items()}
    allowed_pdf_doc_ids = {str(doc_id) for doc_id in pdf_doc_ids}
    reviewed = _reviewed_case_ids(reviewed_ids)

    case_ids = [str(case.get("id") or "") for case in cases]
    duplicate_ids = {
        case_id for case_id, count in Counter(case_ids).items() if case_id and count > 1
    }
    for case_id in duplicate_ids:
        errors.add(f"{case_id}:duplicate_id")

    question_type_counts = Counter(
        str(case.get("question_type") or "") for case in cases
    )
    if enforce_quota:
        if registry is None:
            errors.add("registry_required")
        for question_type, expected_count in HOLDOUT_V2_QUOTAS.items():
            actual_count = question_type_counts.get(question_type, 0)
            if actual_count != expected_count:
                errors.add(f"quota_mismatch:{question_type}")
        for question_type in question_type_counts.keys() - HOLDOUT_V2_QUOTAS.keys():
            errors.add(f"unexpected_question_type:{question_type or 'missing'}")

    review_required: set[str] = set()
    pass_audit_case_ids: list[str] = []
    for case in cases:
        case_id = str(case.get("id") or "")
        error_id = case_id or "<missing-id>"
        expected_citations = _string_ids(case.get("expected_citations"))
        facts = case.get("required_facts")

        if not case_id:
            errors.add("missing_case_id")
        if not expected_citations:
            errors.add(f"{error_id}:missing_expected_citations")
        if not isinstance(facts, Sequence) or isinstance(facts, (str, bytes)) or not facts:
            errors.add(f"{error_id}:missing_required_facts")
        else:
            for fact in facts:
                if not isinstance(fact, Mapping) or not str(fact.get("text") or "").strip():
                    errors.add(f"{error_id}:invalid_required_fact")
                    continue
                if not _string_ids(fact.get("supported_by")):
                    errors.add(f"{error_id}:required_fact_missing_citation")

        if case.get("question_type") == "insufficient_context" and not _has_valid_insufficient_context_schema(case):
            errors.add(f"{error_id}:insufficient_context_schema")

        citation_ids = _case_citation_ids(case)
        for citation_id in citation_ids:
            chunk = chunks.get(citation_id)
            if not isinstance(chunk, Mapping):
                errors.add(f"{error_id}:citation_missing_from_corpus")
                continue
            if chunk.get("page_start") is None:
                errors.add(f"{error_id}:citation_missing_page_start:{citation_id}")
            doc_id = str(chunk.get("doc_id") or "")
            if not doc_id or doc_id not in allowed_pdf_doc_ids:
                errors.add(f"{error_id}:citation_source_pdf_missing:{doc_id or '<missing-doc-id>'}")

        if registry is not None:
            for reason in case_overlap_reasons(case, registry, chunks):
                errors.add(f"{error_id}:{reason}")

        pass_1 = _verdict(audit_pass_1, case_id)
        pass_2 = _verdict(audit_pass_2, case_id)
        for label, verdict in (("audit_pass_1", pass_1), ("audit_pass_2", pass_2)):
            if verdict != "pass":
                errors.add(f"{error_id}:{label}_{verdict or 'missing'}")
                review_required.add(case_id)
        if pass_1 != pass_2:
            review_required.add(case_id)
            if case_id not in reviewed:
                errors.add(f"{error_id}:audit_disagreement_unreviewed")
        if pass_1 == pass_2 == "pass" and case_id:
            pass_audit_case_ids.append(case_id)

    required_sample = required_human_sample_ids(pass_audit_case_ids)
    if set(required_sample) - reviewed:
        errors.add("human_sample_incomplete")
    if review_required - reviewed:
        errors.add("human_review_incomplete")

    counts: dict[str, int] = {
        "cases": len(cases),
        "errors": len(errors),
        "review_required": len(review_required),
        "reviewed": len(reviewed),
        "required_human_sample": len(required_sample),
    }
    counts.update(
        {f"question_type:{question_type or 'missing'}": count for question_type, count in question_type_counts.items()}
    )
    return ValidationReport(
        pass_=not errors,
        errors=tuple(sorted(errors)),
        counts=counts,
        review_required_ids=tuple(sorted(review_required)),
        required_human_sample_ids=required_sample,
    )
