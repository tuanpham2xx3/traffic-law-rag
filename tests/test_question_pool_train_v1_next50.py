from __future__ import annotations

import json
from pathlib import Path

from tools.data.question_pool_train_v1_next50 import (
    build_exact_split_witnesses,
    ensure_positive_source_disjoint,
    make_parent_row,
    match_source_fragments,
    revise_query_for_runtime,
    select_next50,
)


ROOT = Path(__file__).resolve().parents[1]


def test_next50_is_atomic_and_spread_over_source_articles():
    rows = [
        json.loads(line)
        for line in (ROOT / "reports/question-pool-train-v1-questions-v3/questions.jsonl")
        .read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    selected = select_next50(rows)

    assert len(selected) == 50
    assert all(len(row["required_facts"]) == 1 for row in selected)
    assert len({row["required_facts"][0]["source_unit_ids"][0] for row in selected}) == 50
    by_doc = {}
    for row in selected:
        candidate = next(item for item in row["candidates"] if item["label"] == "positive")
        by_doc[candidate["doc_id"]] = by_doc.get(candidate["doc_id"], 0) + 1
    assert by_doc == {
        "LAW-TTATGTDB-2024-P2": 12,
        "TT-11-2024-BGTVT": 4,
        "LAW-DUONGBO-2024": 2,
        "ND-166-2024": 32,
    }
    assert all("::diem_d::" not in next(c for c in row["candidates"] if c["label"] == "positive")["chunk_id"]
               and "::diem_dd::" not in next(c for c in row["candidates"] if c["label"] == "positive")["chunk_id"]
               for row in selected)


def test_next50_rejects_reusing_an_existing_positive_unit_or_passage():
    existing = [{"id": "old", "candidates": [{
        "label": "positive", "source_unit_id": "unit-old", "passage": "same legal text",
    }]}]
    new = [{"id": "new", "required_facts": [{"source_unit_ids": ["unit-new"]}],
            "candidates": [{"label": "positive", "passage": "same   legal text"}]}]

    try:
        ensure_positive_source_disjoint(existing, new)
    except ValueError as exc:
        assert "positive_source_reused" in str(exc)
    else:
        raise AssertionError("positive passage reuse must fail closed")


def test_parent_derivative_preserves_original_author_id_and_hashes_exact_bytes():
    author = {"id": "train_v1_0034", "query": "Câu gốc?", "topic": "topic"}
    parent = make_parent_row(author, "question-pool-train-v1-next50-0034", "a" * 64)

    assert parent["id"] == "question-pool-train-v1-next50-0034"
    assert parent["source_author_question_id"] == "train_v1_0034"
    assert parent["source_author_manifest_sha256"] == "a" * 64
    assert parent["query"] == "Câu gốc?"


def test_runtime_query_revision_removes_unproven_subject_from_question():
    author = {
        "id": "train_v1_0034",
        "query": "Ai chỉ định tổ chức đánh giá sự phù hợp của cơ sở đăng kiểm?",
    }

    revised = revise_query_for_runtime(author)

    assert revised["query"] != author["query"]
    assert "Ai chỉ định" not in revised["query"]
    assert revised["revision"]["original_query"] == author["query"]
    assert revised["revision"]["reason"]


def test_runtime_query_that_needs_no_change_has_no_editorial_revision():
    author = {
        "id": "train_v1_0076",
        "query": "Xe tham gia giao thông được cấp giấy chứng nhận kiểm định và tem kiểm định theo cách nào?",
    }

    revised = revise_query_for_runtime(author)

    assert revised["query"] == author["query"]
    assert revised["revision"] is None


def test_source_markdown_match_allows_heading_and_point_fragments_around_sibling_points():
    source = """Clause 3 responsibilities:
a) first;
b) second;
c) target."""
    unit = """Clause 3 responsibilities:

c) target."""

    evidence = match_source_fragments(source, unit)

    assert evidence is not None
    assert evidence["mode"] == "ordered_fragments"
    assert len(evidence["fragments"]) == 2


def test_source_markdown_fragment_match_fails_closed_when_a_clause_fragment_is_missing():
    source = """Clause 3 responsibilities:
a) first;"""
    unit = """Clause 3 responsibilities:

c) target."""

    assert match_source_fragments(source, unit) is None


def test_exact_split_witnesses_are_rows_bound_to_chunk_and_source_identity():
    source_units = [{
        "source_unit_id": "sourcebody:abc",
        "body_sha256": "a" * 64,
        "canonical_family": "DOC::dieu_1",
        "source_group_id": "group-1",
        "chunk_id": "DOC::dieu_1::khoan_1::0001",
        "source_content_hash": "sha256:" + "b" * 64,
        "source_review_state": "verified",
        "train_admitted": True,
    }]
    decisions = [{
        "source_unit_id": "sourcebody:abc",
        "body_sha256": "a" * 64,
        "canonical_family": "DOC::dieu_1",
        "chunk_ids": ["DOC::dieu_1::khoan_1::0001"],
        "new_source_group_id": "group-1",
        "source_review_state": "verified",
        "decision": "train_admitted",
        "proposed_split": "train",
        "train_admitted": True,
        "blockers": [],
    }]
    components = [{
        "source_group_id": "group-1",
        "source_unit_ids": ["sourcebody:abc"],
        "canonical_families": ["DOC::dieu_1"],
        "chunk_ids": ["DOC::dieu_1::khoan_1::0001"],
        "prior_split_history": ["train"],
        "protected_family_overlap_count": 0,
        "train_admitted": True,
    }]
    protected = {
        "admitted_component_gold_overlap_count": 0,
        "all_train_components_have_no_validation_or_test_conflict": True,
    }

    assignment, witnesses = build_exact_split_witnesses(
        source_units, decisions, components, protected,
        parent_hashes={"split_decisions": "c" * 64, "component_registry": "d" * 64},
    )

    assert assignment["source_groups"][0]["split"] == "train"
    assert len(witnesses) == 1
    witness = witnesses[0]
    assert witness["chunk_id"] == source_units[0]["chunk_id"]
    assert witness["source_unit_id"] == source_units[0]["source_unit_id"]
    assert witness["train_admitted"] is True
    assert witness["split"] == "train"
    assert len(witness["witness_sha256"]) == 64
