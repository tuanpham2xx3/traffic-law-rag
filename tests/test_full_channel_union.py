import copy
import hashlib

import pytest

from traffic_rag.runtime.full_channel_union import build_full_channel_union, source_record_hash


def record(cid, **metadata):
    return {"chunk_id": cid, "text": "Original source", "doc_id": cid.split("::")[0],
            "validity": {"effective_date": "2025-01-01", "effective_date_verified": True}, **metadata}


def test_full100_keeps_all_lexical_then_dense_only_and_exact_source_pins():
    lexical = [record("L" + str(i)) for i in range(50)]
    dense = [record("D" + str(i)) for i in range(50)]
    found = build_full_channel_union(lexical, dense)
    assert len(found) == 100
    assert [r["chunk_id"] for r in found] == [r["chunk_id"] for r in lexical + dense]
    for position, (row, original) in enumerate(zip(found, lexical + dense), 1):
        proof = row.pop("union_provenance")
        assert row == original
        assert proof["inventory_position"] == position
        assert not proof["inventory_position_is_relevance_rank"]
        assert proof["source_record_sha256"] == source_record_hash(original)
        assert proof["source_body_sha256"] == hashlib.sha256(original["text"].encode()).hexdigest()
        assert not proof["semantic_relevance_established"]
        assert not proof["current_legal_validity_established"]


def test_overlap_and_repeated_ids_preserve_raw_ranks_without_aliases():
    a, b, c = record("A"), record("B"), record("C")
    result = build_full_channel_union([a, a, b], [b, c, a, c])
    assert [r["chunk_id"] for r in result] == ["A", "B", "C"]
    assert result[0]["union_provenance"]["channels"] == [
        {"channel": "original", "raw_rank": 1, "raw_occurrence_ranks": [1, 2]},
        {"channel": "dense", "raw_rank": 3, "raw_occurrence_ranks": [3]}]
    assert result[2]["union_provenance"]["dense_only"]
    assert result[2]["union_provenance"]["channels"][0]["raw_occurrence_ranks"] == [2, 4]


def test_exact_legal_units_partitions_points_and_prefixes_not_collapsed():
    ids = ["D-P1::dieu_1::diem_d::0001", "D-P2::dieu_1::diem_d::0001",
           "D-P1::dieu_1::diem_dd::0001", "D-P1::dieu_10::diem_d::0001",
           "D-P1::dieu_1::diem_d::0002"]
    assert [r["chunk_id"] for r in build_full_channel_union([record(cid) for cid in ids], [])] == ids


@pytest.mark.parametrize("where", ["same_channel", "cross_channel"])
@pytest.mark.parametrize("field", ["text", "doc_id", "validity", "heading_chain", "source_pdf"])
def test_any_body_or_metadata_conflict_rejected(where, field):
    a = record("A")
    b = copy.deepcopy(a)
    b[field] = "changed"
    with pytest.raises(ValueError, match="conflicting"):
        build_full_channel_union([a, b], []) if where == "same_channel" else build_full_channel_union([a], [b])


def test_boolean_numeric_source_metadata_not_equalized():
    with pytest.raises(ValueError, match="conflicting"):
        build_full_channel_union([record("A", custom=True)], [record("A", custom=1)])


@pytest.mark.parametrize("bad", [None, {}, "id", {"chunk_id": "A"}, {"chunk_id": "A", "text": 2}])
def test_invalid_record_rejected(bad):
    with pytest.raises(ValueError): build_full_channel_union([bad], [])


@pytest.mark.parametrize("bad", [None, {}, "sequence", [record("A")] * 51])
def test_invalid_or_overbudget_channel_rejected(bad):
    with pytest.raises(ValueError): build_full_channel_union(bad, [])
    with pytest.raises(ValueError): build_full_channel_union([], bad)


@pytest.mark.parametrize("nested", [False, True])
def test_gold_fields_are_never_inventory_inputs(nested):
    row = record("A")
    if nested: row["metadata"] = {"array": [{"relevant_chunk_ids": ["gold"]}]}
    else: row["expected_answer"] = "gold"
    with pytest.raises(ValueError, match="Gold"): build_full_channel_union([row], [])


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), object()])
def test_nonfinite_or_non_json_metadata_rejected(bad):
    with pytest.raises(ValueError, match="finite_JSON"):
        build_full_channel_union([record("A", metadata=bad)], [])


def test_inputs_and_nested_metadata_not_mutated_or_shared():
    lexical, dense = [record("A")], [record("B")]
    before = copy.deepcopy((lexical, dense))
    result = build_full_channel_union(lexical, dense)
    result[0]["validity"]["effective_date"] = "changed"
    result[1]["text"] = "changed"
    assert (lexical, dense) == before


def test_reserved_provenance_collision_rejected():
    with pytest.raises(ValueError, match="collision"):
        build_full_channel_union([record("A", union_provenance={})], [])


def test_empty_and_short_channels_are_not_filled_with_invented_sources():
    assert build_full_channel_union([], []) == []
    assert len(build_full_channel_union([], [record("A")])) == 1


def test_record_hash_independent_of_dictionary_key_order():
    a = record("A")
    assert source_record_hash(a) == source_record_hash(dict(reversed(list(a.items()))))
