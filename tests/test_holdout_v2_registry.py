import json

from traffic_eval.holdout_v2.registry import (
    build_registry,
    case_overlap_reasons,
    load_registry_exclusions,
    source_group,
    token_jaccard,
    write_registry,
)


def _chunk(chunk_id: str, *, doc_id: str = "DOC", article: str = "Điều 1", clause: str = "Khoản 1") -> dict:
    return {
        "chunk_id": chunk_id,
        "doc_id": doc_id,
        "article_path": {"article": article, "clause": clause},
    }


def _case(case_id: str, question: str, **fields) -> dict:
    return {"id": case_id, "question": question, **fields}


def test_exact_question_and_shared_source_group_return_only_expected_reasons():
    old = _case("old-1", "Mức phạt khi vượt đèn đỏ?", expected_citations=["old-chunk"])
    new = _case("new-1", old["question"], expected_citations=["new-chunk"])
    chunks = {
        "old-chunk": _chunk("old-chunk"),
        "new-chunk": _chunk("new-chunk"),
    }

    registry = build_registry(datasets=[{"cases": [old]}], chunks_by_id=chunks, profile_targets=set())

    assert case_overlap_reasons(new, registry, chunks) == ["exact_question", "source_group_overlap"]


def test_profile_target_overlap_is_reported():
    case = _case("candidate", "Một câu hỏi", expected_citations=["profile-chunk"])
    chunks = {"profile-chunk": _chunk("profile-chunk")}
    registry = build_registry(
        datasets=[], chunks_by_id=chunks, profile_targets={"profile-chunk"}
    )

    assert case_overlap_reasons(case, registry, chunks) == ["evidence_profile_target_overlap"]


def test_vietnamese_near_duplicate_question_uses_token_jaccard_threshold():
    old_question = "người lái xe mô tô vượt đèn đỏ bị phạt bao nhiêu"
    new_question = f"{old_question} tiền"
    registry = build_registry(
        datasets=[{"cases": [_case("old", old_question)]}],
        chunks_by_id={},
        profile_targets=set(),
    )

    assert token_jaccard(old_question, new_question) >= 0.82
    assert case_overlap_reasons(_case("new", new_question), registry, {}) == [
        "near_duplicate_question"
    ]


def test_all_supported_evidence_fields_are_collected():
    case = _case(
        "case-1",
        "Câu hỏi",
        expected_citations=["expected"],
        relevant_chunk_ids=["relevant"],
        required_facts=[{"supported_by": ["fact"]}],
        answer_units=[{"supported_by": ["unit"]}],
    )
    chunks = {
        chunk_id: _chunk(chunk_id, article=f"Điều {idx}")
        for idx, chunk_id in enumerate(("expected", "relevant", "fact", "unit"), 1)
    }

    registry = build_registry(datasets=[case], chunks_by_id=chunks, profile_targets={"target"})

    assert registry.observed_case_ids == frozenset({"case-1"})
    assert registry.normalized_questions == frozenset({"cau hoi"})
    assert registry.citation_ids == frozenset({"expected", "relevant", "fact", "unit"})
    assert registry.source_groups == frozenset(
        source_group(chunks[chunk_id]) for chunk_id in registry.citation_ids
    )
    assert registry.profile_targets == frozenset({"target"})


def test_source_provenance_primary_chunk_is_contamination_evidence():
    primary = _chunk("primary", article="Điều 9", clause="Khoản 2")
    observed = _case(
        "generated",
        "Câu hỏi đã sinh",
        source_provenance={"primary_chunk_id": "primary"},
    )
    candidate = _case("candidate", "Khác", expected_citations=["primary"])
    registry = build_registry(
        datasets=[{"cases": [observed]}], chunks_by_id={"primary": primary}, profile_targets=set()
    )

    assert case_overlap_reasons(candidate, registry, {"primary": primary}) == [
        "citation_chunk_overlap",
        "source_group_overlap",
    ]


def test_rejected_or_retry_artifact_primary_chunk_is_contamination_evidence():
    primary = _chunk("rejected-primary", article="Điều 10", clause="Khoản 3")
    artifact = {"primary_chunk_id": "rejected-primary", "reason": "retry"}
    candidate = _case("candidate", "Khác", expected_citations=["rejected-primary"])
    registry = build_registry(
        datasets=[artifact],
        chunks_by_id={"rejected-primary": primary},
        profile_targets=set(),
    )

    assert case_overlap_reasons(candidate, registry, {"rejected-primary": primary}) == [
        "citation_chunk_overlap",
        "source_group_overlap",
    ]


def test_missing_citation_is_reported():
    case = _case("candidate", "Câu hỏi", expected_citations=["missing"])
    registry = build_registry(datasets=[], chunks_by_id={}, profile_targets=set())

    assert case_overlap_reasons(case, registry, {}) == ["citation_missing_from_corpus"]


def test_token_jaccard_returns_zero_when_either_side_is_empty():
    assert token_jaccard("", "") == 0.0
    assert token_jaccard("some words", "") == 0.0
    assert token_jaccard("", "some words") == 0.0


def test_registry_json_is_deterministic_for_reordered_inputs(tmp_path):
    chunks = {
        "a": _chunk("a", article="Điều 1"),
        "b": _chunk("b", article="Điều 2"),
    }
    cases = [
        _case("b", "Câu B", expected_citations=["b"]),
        _case("a", "Câu A", expected_citations=["a"]),
    ]
    first = build_registry(
        datasets=[{"cases": cases}], chunks_by_id=chunks, profile_targets={"z", "y"}
    )
    second = build_registry(
        datasets=[{"cases": list(reversed(cases))}],
        chunks_by_id=dict(reversed(list(chunks.items()))),
        profile_targets={"y", "z"},
    )

    first_path = tmp_path / "first.json"
    second_path = tmp_path / "second.json"
    write_registry(first_path, first)
    write_registry(second_path, second)

    assert first_path.read_bytes() == second_path.read_bytes()
    payload = json.loads(first_path.read_text(encoding="utf-8"))
    assert list(payload) == [
        "citation_ids",
        "normalized_questions",
        "observed_case_ids",
        "profile_targets",
        "schema_version",
        "source_groups",
    ]
    assert payload["schema_version"] == "holdout-v2-contamination-registry-v1"
    assert first_path.read_text(encoding="utf-8").endswith("\n")


def test_written_registry_loads_as_generator_exclusions(tmp_path):
    registry = build_registry(
        datasets=[{"cases": [_case("old", "Old question", expected_citations=["citation"])]}],
        chunks_by_id={"citation": _chunk("citation")},
        profile_targets={"profile"},
    )
    path = tmp_path / "registry.json"
    write_registry(path, registry)
    ids, groups = load_registry_exclusions(path)
    assert ids == {"citation", "profile"}
    assert groups == {source_group(_chunk("citation"))}
