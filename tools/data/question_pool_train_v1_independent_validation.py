from __future__ import annotations

import hashlib
import re
from typing import Any


MIN_CASES = 40
MIN_DOCUMENTS = 8


class IndependentValidationGateError(ValueError):
    """Raised when an independent validation case violates a pinned-source contract."""


def _normalize_query(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def _doc_alias(doc_id: str) -> str:
    return re.sub(r"-(?:P1|P2)$", "", doc_id)


def _family_from_chunk_id(chunk_id: str) -> str:
    parts = chunk_id.split("::")
    if len(parts) < 2 or not re.fullmatch(r"dieu_\d+", parts[1]):
        raise IndependentValidationGateError("chunk_not_canonical_article_family")
    return f"{_doc_alias(parts[0])}::{parts[1]}"


def _text_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def validate_independent_validation_cases(
    cases: list[dict[str, Any]],
    *,
    chunks_by_id: dict[str, dict[str, Any]],
    component_by_family: dict[str, list[str]],
    forbidden_families: set[str],
    forbidden_queries: set[str],
    min_cases: int = MIN_CASES,
    min_documents: int = MIN_DOCUMENTS,
) -> dict[str, Any]:
    """Check source-relative validation cases without opening Gold/test content.

    `forbidden_families` must be the union of old-model TRAIN/validation relation
    exposure, protected Gold/heldout families, and active current TRAIN families.
    A passing result certifies only this case-set contract; candidate pools must
    still be captured and pinned separately before model selection.
    """
    if min_cases < 1 or min_documents < 1:
        raise IndependentValidationGateError("minimum_size_contract_invalid")

    normalized_forbidden_queries = {_normalize_query(query) for query in forbidden_queries}
    seen_case_ids: set[str] = set()
    seen_queries: set[str] = set()
    seen_components: set[str] = set()
    documents: set[str] = set()
    relation_components: set[str] = set()

    for case in cases:
        case_id = case.get("case_id")
        if not isinstance(case_id, str) or not case_id.strip() or case_id in seen_case_ids:
            raise IndependentValidationGateError("case_id_missing_or_duplicate")
        seen_case_ids.add(case_id)

        query = case.get("query")
        if not isinstance(query, str) or not query.strip():
            raise IndependentValidationGateError("query_missing")
        normalized_query = _normalize_query(query)
        if normalized_query in normalized_forbidden_queries or normalized_query in seen_queries:
            raise IndependentValidationGateError("query_overlap")
        seen_queries.add(normalized_query)

        for field in ("intent", "topic", "style", "domain", "reasoning_type", "difficulty"):
            if not isinstance(case.get(field), str) or not case[field].strip():
                raise IndependentValidationGateError(f"case_metadata_missing:{field}")
        if case.get("domain_reviewed") is not True or case.get("source_reviewed") is not True:
            raise IndependentValidationGateError("manual_domain_or_source_review_missing")
        if case.get("reviewer") != "Codex" or type(case.get("provider_calls")) is not int or case["provider_calls"] != 0:
            raise IndependentValidationGateError("reviewer_or_provider_provenance_invalid")
        scope = case.get("source_eval_scope")
        if not isinstance(scope, str) or "source-relative" not in scope or "legal validity not certified" not in scope:
            raise IndependentValidationGateError("source_eval_scope_missing")

        relevant = case.get("relevant_chunk_ids")
        bindings = case.get("source_bindings")
        if not isinstance(relevant, list) or not relevant or len(set(relevant)) != len(relevant):
            raise IndependentValidationGateError("relevant_chunks_missing_or_duplicate")
        if not isinstance(bindings, list) or len(bindings) != len(relevant):
            raise IndependentValidationGateError("source_binding_count_mismatch")
        binding_by_id = {binding.get("chunk_id"): binding for binding in bindings if isinstance(binding, dict)}
        if set(binding_by_id) != set(relevant):
            raise IndependentValidationGateError("source_binding_ids_mismatch")
        if case.get("expected_citations") != relevant:
            raise IndependentValidationGateError("expected_citations_mismatch")
        expected_docs = sorted({chunks_by_id[cid].get("doc_id") for cid in relevant if cid in chunks_by_id})
        if sorted(case.get("expected_doc_ids", [])) != expected_docs:
            raise IndependentValidationGateError("expected_documents_mismatch")

        case_components: set[str] = set()
        for chunk_id in relevant:
            source = chunks_by_id.get(chunk_id)
            binding = binding_by_id[chunk_id]
            if source is None:
                raise IndependentValidationGateError("positive_chunk_missing_from_corpus")
            text = source.get("text") or source.get("content") or ""
            if not isinstance(text, str) or not text.strip():
                raise IndependentValidationGateError("positive_chunk_text_missing")
            family = _family_from_chunk_id(chunk_id)
            if binding.get("canonical_family") != family:
                raise IndependentValidationGateError("source_family_binding_mismatch")
            if binding.get("doc_id") != source.get("doc_id"):
                raise IndependentValidationGateError("source_document_binding_mismatch")
            if binding.get("source_content_hash") != source.get("content_hash"):
                raise IndependentValidationGateError("source_content_hash_mismatch")
            if binding.get("text_sha256") != _text_hash(text):
                raise IndependentValidationGateError("source_text_hash_mismatch")
            if binding.get("page_start") != source.get("page_start") or binding.get("page_end") != source.get("page_end"):
                raise IndependentValidationGateError("source_page_binding_mismatch")

            component = sorted(set(component_by_family.get(family, [])))
            if not component or family not in component:
                raise IndependentValidationGateError("relation_component_missing")
            component_id = component[0]
            if binding.get("relation_component_id") != component_id:
                raise IndependentValidationGateError("relation_component_binding_mismatch")
            if set(component) & forbidden_families:
                raise IndependentValidationGateError("forbidden_relation_component")
            case_components.add(component_id)
            documents.add(_doc_alias(str(source.get("doc_id") or "")))

        if len(case_components) != 1:
            raise IndependentValidationGateError("case_spans_multiple_relation_components")
        component_id = next(iter(case_components))
        if component_id in seen_components:
            raise IndependentValidationGateError("relation_component_reused")
        seen_components.add(component_id)
        relation_components.add(component_id)

        facts = case.get("required_facts")
        if not isinstance(facts, list) or not facts:
            raise IndependentValidationGateError("required_facts_missing")
        for fact in facts:
            if not isinstance(fact, dict):
                raise IndependentValidationGateError("required_fact_schema_invalid")
            fact_text = fact.get("text")
            quote = fact.get("source_quote")
            supported_by = fact.get("supported_by")
            if not isinstance(fact_text, str) or not fact_text.strip():
                raise IndependentValidationGateError("required_fact_text_missing")
            if not isinstance(quote, str) or not quote.strip():
                raise IndependentValidationGateError("required_fact_source_quote_missing")
            if not isinstance(supported_by, list) or not supported_by or not set(supported_by) <= set(relevant):
                raise IndependentValidationGateError("required_fact_support_binding_invalid")
            if not any(quote in str(chunks_by_id[cid].get("text") or chunks_by_id[cid].get("content") or "") for cid in supported_by):
                raise IndependentValidationGateError("required_fact_quote_not_visible")

    case_count = len(cases)
    result = {
        "gate": "PASS_INDEPENDENT_VALIDATION_CASESET",
        "case_count": case_count,
        "relation_component_count": len(relation_components),
        "document_count": len(documents),
        "minimum_case_count": min_cases,
        "minimum_document_count": min_documents,
        "candidate_pools_frozen": False,
        "gold_test_contents_opened": False,
        "provider_calls": 0,
    }
    if case_count < min_cases or len(documents) < min_documents:
        result["gate"] = "STOP_NOT_MET_INDEPENDENT_VALIDATION_SIZE"
    return result
