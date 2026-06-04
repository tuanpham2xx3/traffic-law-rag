import json
from pathlib import Path

import yaml


def _chunk_ids() -> set[str]:
    ids = set()
    with Path("data/laws/chunks/corpus_v1_chunks.jsonl").open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                ids.add(json.loads(line)["chunk_id"])
    return ids


def _load_cases(path: str) -> list[dict]:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    cases = raw["cases"]
    assert cases
    assert len({case["id"] for case in cases}) == len(cases)
    return cases


def test_validity_gold_set_schema_and_chunk_ids():
    cases = _load_cases("tests/fixtures/validity-gold-set.yaml")
    known_ids = _chunk_ids()

    assert len(cases) >= 8
    assert any("expected_relationships" in case for case in cases)
    assert any("expected_valid_until" in case for case in cases)

    for case in cases:
        for field in [
            "id",
            "query",
            "query_time",
            "expected_status_at_query_time",
            "expected_doc_ids",
            "relevant_chunk_ids",
            "required_facts",
            "category",
            "difficulty",
        ]:
            assert field in case
        assert case["difficulty"] in {"easy", "medium", "hard"}
        assert set(case["relevant_chunk_ids"]) <= known_ids
        assert case["required_facts"]


def test_multihop_gold_set_schema_and_chunk_ids():
    cases = _load_cases("tests/fixtures/multihop-gold-set.yaml")
    known_ids = _chunk_ids()

    assert len(cases) >= 8
    assert any(len(case["expected_doc_ids"]) >= 2 for case in cases)
    assert any(len(case["relevant_chunk_ids"]) >= 3 for case in cases)

    for case in cases:
        for field in [
            "id",
            "question",
            "answerable",
            "expected_doc_ids",
            "relevant_chunk_ids",
            "expected_hops",
            "required_facts",
            "category",
            "difficulty",
        ]:
            assert field in case
        assert case["answerable"] is True
        assert case["difficulty"] in {"easy", "medium", "hard"}
        assert set(case["relevant_chunk_ids"]) <= known_ids
        assert len(case["expected_hops"]) >= 2
        assert case["required_facts"]
