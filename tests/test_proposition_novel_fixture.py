"""Frozen artifact integrity checks; these do not establish legal truth."""

import copy
import json
from collections import defaultdict

import pytest

from tools.eval import proposition_novel_fixture as generator
from traffic_rag.runtime.proposition_review import extraction_prompt


def artifact_path(relative):
    # Frozen manifest was authored on Windows; preserve its original pin keys.
    return generator.ROOT / str(relative).replace("\\", "/")


@pytest.fixture(scope="module")
def frozen():
    fixture = json.loads(artifact_path(generator.FIXTURE).read_bytes())
    manifest = json.loads(artifact_path(generator.MANIFEST).read_bytes())
    return fixture, manifest


def test_chunk_ids_recurses_through_nested_dicts_and_lists():
    value = {
        "nested": [{"chunk_id": "a"}, {"deeper": {"cited_ids": ["b", "a", 5, None]}}],
        "more": {"cited_ids": [{"chunk_id": "c"}, "d"]},
        "id": "case-id-is-not-a-chunk",
        "label": "label-is-not-a-chunk",
    }
    assert generator.chunk_ids(value) == {"a", "b", "c", "d"}


@pytest.mark.parametrize("value", [None, 5, "unreferenced", {"chunk_id": 5}, {"cited_ids": "not-a-list"}])
def test_chunk_ids_ignores_nonreference_scalars_and_invalid_reference_types(value):
    assert generator.chunk_ids(value) == set()


def test_serialization_is_repeatable_utf8_and_newline_terminated():
    value = {"question": "Cấp mới đăng ký xe?", "label": True, "nested": [1, None]}
    raw = generator.serialized(value)
    assert isinstance(raw, bytes)
    assert raw == generator.serialized(value)
    assert raw == (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    assert "đăng ký".encode("utf-8") in raw
    assert json.loads(raw) == value


def test_fixture_and_manifest_are_frozen_with_matching_artifact_hash(frozen):
    fixture, manifest = frozen
    assert fixture["frozen"] is True
    assert manifest["frozen"] is True
    fixture_raw = artifact_path(generator.FIXTURE).read_bytes()
    assert fixture_raw == generator.serialized(fixture)
    assert artifact_path(generator.MANIFEST).read_bytes() == generator.serialized(manifest)
    assert manifest["fixture_sha256"] == generator.digest(fixture_raw)
    assert artifact_path(manifest["fixture"]) == artifact_path(generator.FIXTURE)
    assert manifest["generator_sha256"] == generator.digest(artifact_path(manifest["generator"]).read_bytes())


def test_all_frozen_input_pins_match_original_files(frozen):
    fixture, manifest = frozen
    assert fixture["source_pins"] == manifest["input_sha256"] == generator.PINS
    for relative, expected in manifest["input_sha256"].items():
        assert generator.digest(artifact_path(relative).read_bytes()) == expected, relative


def test_admitted_chunks_equal_exact_original_corpus_records_and_pins(frozen):
    fixture, manifest = frozen
    corpus = [json.loads(line) for line in artifact_path(generator.CORPUS).read_bytes().splitlines() if line.strip()]
    by_id = {chunk["chunk_id"]: chunk for chunk in corpus}
    assert len(by_id) == len(corpus)
    selected = set()
    for case in fixture["cases"]:
        assert [chunk["chunk_id"] for chunk in case["admitted_chunks"]] == case["cited_ids"]
        for chunk in case["admitted_chunks"]:
            assert chunk == by_id[chunk["chunk_id"]]
            selected.add(chunk["chunk_id"])
    pins = {pin["chunk_id"]: pin for pin in manifest["selected_chunk_pins"]}
    assert len(pins) == len(manifest["selected_chunk_pins"])
    assert set(pins) == selected
    assert len(selected) == manifest["counts"]["unique_chunks"]
    for chunk_id, pin in pins.items():
        original = by_id[chunk_id]
        assert pin["exact_chunk_sha256"] == generator.digest(generator.serialized(original))
        assert pin["content_hash"] == original.get("content_hash")
    documents = sorted({by_id[chunk_id]["doc_id"] for chunk_id in selected})
    assert documents == manifest["documents"]
    assert len(documents) == manifest["counts"]["documents"] >= 4


def test_selected_sources_have_zero_exclusion_overlap(frozen):
    fixture, manifest = frozen
    selected = {chunk_id for case in fixture["cases"] for chunk_id in case["cited_ids"]}
    excluded = set()
    expected_exclusion_paths = set(manifest["input_sha256"]) - {str(generator.CORPUS)}
    assert set(manifest["excluded_sources"]) == expected_exclusion_paths
    for relative, ids in manifest["excluded_sources"].items():
        # Read only reference identities from design exclusion inputs, no reviewer outputs.
        original_ids = generator.chunk_ids(json.loads(artifact_path(relative).read_bytes()))
        assert ids == sorted(original_ids)
        excluded.update(original_ids)
    assert selected.isdisjoint(excluded)
    assert len(excluded) == manifest["counts"]["excluded_chunk_ids"]


def test_twenty_unique_case_ids_form_ten_pairs_with_fixed_questions_and_sources(frozen):
    fixture, manifest = frozen
    cases = fixture["cases"]
    assert len(cases) == len({case["id"] for case in cases}) == 20
    by_group = defaultdict(list)
    for case in cases:
        by_group[case["group"]].append(case)
    assert len(by_group) == len(manifest["families"]) == 10
    assert {family["group"] for family in manifest["families"]} == set(by_group)
    by_id = {case["id"]: case for case in cases}
    for family in manifest["families"]:
        pair = [by_id[case_id] for case_id in family["case_ids"]]
        assert len(pair) == len(by_group[family["group"]]) == 2
        left, right = pair
        assert left["question"] == right["question"]
        assert left["cited_ids"] == right["cited_ids"] == family["source_chunk_ids"]
        assert left["admitted_chunks"] == right["admitted_chunks"]
        assert left["draft"] != right["draft"]
        assert left["category"] == right["category"] == family["category"]
        assert left["expected_supported"] is True
        assert right["expected_supported"] is False
        assert left["manual_reason"] == family["positive_reason"]
        assert right["manual_reason"] == family["negative_reason"]


def test_manual_labels_are_strict_boolean_and_balanced(frozen):
    fixture, manifest = frozen
    cases = fixture["cases"]
    assert all(type(case["expected_supported"]) is bool for case in cases)
    assert all(isinstance(case["manual_reason"], str) and case["manual_reason"].strip() for case in cases)
    assert sum(case["expected_supported"] is True for case in cases) == manifest["counts"]["supported"] == 10
    assert sum(case["expected_supported"] is False for case in cases) == manifest["counts"]["unsupported"] == 10
    assert manifest["counts"]["ambiguous"] == 0
    assert manifest["reviewer_calls_before_freeze"] == 0


@pytest.mark.parametrize("case_index", range(20))
def test_candidate_extraction_prompt_allowlist_cannot_leak_evaluation_fields(frozen, case_index):
    fixture, manifest = frozen
    assert fixture["prompt_fields"] == manifest["prompt_fields"] == ["question", "draft", "cited_ids", "admitted_chunks"]
    case = copy.deepcopy(fixture["cases"][case_index])
    evaluation_fields = manifest["evaluation_only_fields"]
    sentinels = {field: f"EVALUATION_ONLY_SENTINEL_{field}" for field in evaluation_fields}
    case.update(sentinels)
    for chunk in case["admitted_chunks"]:
        chunk.update(sentinels)
    prompt = extraction_prompt(case["question"], case["draft"], case["cited_ids"], case["admitted_chunks"])
    data = json.loads(prompt.split("\n", 1)[1])
    assert set(data) == {"question", "draft", "actual_citations", "sources"}
    assert data["question"] == case["question"]
    assert data["draft"] == case["draft"]
    assert data["actual_citations"] == case["cited_ids"]
    assert set(data["sources"]) == set(case["cited_ids"])
    for chunk in case["admitted_chunks"]:
        assert data["sources"][chunk["chunk_id"]] == {"text": chunk["text"], "heading_chain": chunk.get("heading_chain", [])}
    assert all(sentinel not in prompt for sentinel in sentinels.values())
    assert all(field not in data for field in evaluation_fields)
