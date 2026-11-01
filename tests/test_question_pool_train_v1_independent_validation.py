from __future__ import annotations

import hashlib
import importlib
from typing import Any

import pytest


try:
    validation_module = importlib.import_module(
        "tools.data.question_pool_train_v1_independent_validation"
    )
except ModuleNotFoundError:
    validation_module = None


def _validator() -> Any:
    assert validation_module is not None, "independent validation admission gate is missing"
    return validation_module


def _fixture(case_count: int = 40, doc_count: int = 8):
    cases = []
    chunks = {}
    components = {}
    for index in range(case_count):
        doc = f"LAW-{index % doc_count}"
        family = f"{doc}::dieu_{index}"
        chunk_id = f"{family}::khoan_1::{index:04d}"
        quote = f"Quy định nguồn số {index} áp dụng cho phương tiện giao thông đường bộ."
        text_hash = hashlib.sha256(quote.encode("utf-8")).hexdigest()
        chunks[chunk_id] = {
            "chunk_id": chunk_id,
            "doc_id": doc,
            "content_hash": f"sha256:{index:064x}",
            "page_start": index + 1,
            "page_end": index + 1,
            "text": quote,
        }
        components[family] = [family]
        cases.append(
            {
                "schema": "question-pool-train-v1-validation-case-v1",
                "case_id": f"independent_{index:03d}",
                "query": f"Trong trường hợp {index}, quy định áp dụng như thế nào?",
                "intent": "lookup_rule",
                "topic": f"topic_{index}",
                "style": "natural_language",
                "domain": "road_traffic_law",
                "reasoning_type": "single_hop",
                "difficulty": "easy",
                "required_facts": [
                    {
                        "text": f"Quy định nguồn số {index} áp dụng cho phương tiện giao thông đường bộ.",
                        "source_quote": quote,
                        "supported_by": [chunk_id],
                    }
                ],
                "relevant_chunk_ids": [chunk_id],
                "expected_doc_ids": [doc],
                "expected_citations": [chunk_id],
                "source_bindings": [
                    {
                        "chunk_id": chunk_id,
                        "doc_id": doc,
                        "canonical_family": family,
                        "relation_component_id": family,
                        "source_content_hash": chunks[chunk_id]["content_hash"],
                        "text_sha256": text_hash,
                        "page_start": index + 1,
                        "page_end": index + 1,
                    }
                ],
                "domain_reviewed": True,
                "source_reviewed": True,
                "source_eval_scope": "source-relative retrieval; legal validity not certified",
                "reviewer": "Codex",
                "provider_calls": 0,
            }
        )
    return cases, chunks, components


def test_admission_requires_40_distinct_components_and_8_documents():
    gate = _validator()
    cases, chunks, components = _fixture(case_count=40, doc_count=8)

    result = gate.validate_independent_validation_cases(
        cases,
        chunks_by_id=chunks,
        component_by_family=components,
        forbidden_families=set(),
        forbidden_queries=set(),
    )

    assert result["gate"] == "PASS_INDEPENDENT_VALIDATION_CASESET"
    assert result["case_count"] == 40
    assert result["relation_component_count"] == 40
    assert result["document_count"] == 8


def test_short_validation_pool_returns_named_stop_gate():
    gate = _validator()
    cases, chunks, components = _fixture(case_count=39, doc_count=8)

    result = gate.validate_independent_validation_cases(
        cases,
        chunks_by_id=chunks,
        component_by_family=components,
        forbidden_families=set(),
        forbidden_queries=set(),
    )

    assert result["gate"] == "STOP_NOT_MET_INDEPENDENT_VALIDATION_SIZE"
    assert result["case_count"] == 39


def test_40_cases_from_too_few_documents_do_not_pass():
    gate = _validator()
    cases, chunks, components = _fixture(case_count=40, doc_count=7)

    result = gate.validate_independent_validation_cases(
        cases,
        chunks_by_id=chunks,
        component_by_family=components,
        forbidden_families=set(),
        forbidden_queries=set(),
    )

    assert result["gate"] == "STOP_NOT_MET_INDEPENDENT_VALIDATION_SIZE"
    assert result["document_count"] == 7


def test_rejects_source_quote_not_visible_in_positive_passage():
    gate = _validator()
    cases, chunks, components = _fixture()
    cases[0]["required_facts"][0]["source_quote"] = "Một câu không có trong nguồn."

    with pytest.raises(gate.IndependentValidationGateError, match="required_fact_quote_not_visible"):
        gate.validate_independent_validation_cases(
            cases,
            chunks_by_id=chunks,
            component_by_family=components,
            forbidden_families=set(),
            forbidden_queries=set(),
        )


def test_rejects_component_exposed_to_old_train_or_protected_gold():
    gate = _validator()
    cases, chunks, components = _fixture()
    forbidden = {"LAW-0::dieu_0"}

    with pytest.raises(gate.IndependentValidationGateError, match="forbidden_relation_component"):
        gate.validate_independent_validation_cases(
            cases,
            chunks_by_id=chunks,
            component_by_family=components,
            forbidden_families=forbidden,
            forbidden_queries=set(),
        )


def test_rejects_reusing_a_relation_component_for_two_queries():
    gate = _validator()
    cases, chunks, components = _fixture()
    second_family = cases[1]["source_bindings"][0]["canonical_family"]
    components["LAW-0::dieu_0"] = ["LAW-0::dieu_0", second_family]
    components[second_family] = ["LAW-0::dieu_0", second_family]
    cases[1]["source_bindings"][0]["relation_component_id"] = "LAW-0::dieu_0"

    with pytest.raises(gate.IndependentValidationGateError, match="relation_component_reused"):
        gate.validate_independent_validation_cases(
            cases,
            chunks_by_id=chunks,
            component_by_family=components,
            forbidden_families=set(),
            forbidden_queries=set(),
        )


def test_rejects_hash_or_page_binding_mismatch():
    gate = _validator()
    cases, chunks, components = _fixture()
    cases[0]["source_bindings"][0]["text_sha256"] = "0" * 64

    with pytest.raises(gate.IndependentValidationGateError, match="source_text_hash_mismatch"):
        gate.validate_independent_validation_cases(
            cases,
            chunks_by_id=chunks,
            component_by_family=components,
            forbidden_families=set(),
            forbidden_queries=set(),
        )


def test_rejects_exact_query_overlap_with_protected_pool():
    gate = _validator()
    cases, chunks, components = _fixture()
    forbidden_queries = {cases[0]["query"].casefold()}

    with pytest.raises(gate.IndependentValidationGateError, match="query_overlap"):
        gate.validate_independent_validation_cases(
            cases,
            chunks_by_id=chunks,
            component_by_family=components,
            forbidden_families=set(),
            forbidden_queries=forbidden_queries,
        )


@pytest.mark.parametrize("mutation,error", [
    ("citation", "expected_citations_mismatch"),
    ("document", "expected_documents_mismatch"),
    ("component", "relation_component_missing"),
    ("scope", "source_eval_scope_missing"),
])
def test_rejects_incomplete_or_contradictory_evaluation_bindings(mutation, error):
    gate = _validator()
    cases, chunks, components = _fixture()
    if mutation == "citation":
        cases[0]["expected_citations"] = ["wrong_chunk"]
    elif mutation == "document":
        cases[0]["expected_doc_ids"] = ["wrong_doc"]
    elif mutation == "component":
        components.pop("LAW-0::dieu_0")
    else:
        cases[0].pop("source_eval_scope")
    with pytest.raises(gate.IndependentValidationGateError, match=error):
        gate.validate_independent_validation_cases(
            cases, chunks_by_id=chunks, component_by_family=components,
            forbidden_families=set(), forbidden_queries=set(),
        )


def test_provider_call_count_must_not_accept_boolean_false():
    gate = _validator()
    cases, chunks, components = _fixture()
    cases[0]["provider_calls"] = False
    with pytest.raises(gate.IndependentValidationGateError, match="reviewer_or_provider_provenance_invalid"):
        gate.validate_independent_validation_cases(
            cases, chunks_by_id=chunks, component_by_family=components,
            forbidden_families=set(), forbidden_queries=set(),
        )
