import copy

import pytest

from traffic_rag.runtime.channel_diversity_allocation import balanced_rrf, reserve_dense_only


def rows(prefix, count):
    return [{"chunk_id": prefix + str(i), "text": "source " + prefix + str(i),
             "effective_date": "2025-01-01", "validity": {"source": "unchanged"}} for i in range(count)]


def ids(records):
    return [row["chunk_id"] for row in records]


def test_balanced_rrf_admits_dense_only_and_ties_original_first():
    lexical, dense = rows("l", 50), rows("d", 50)
    result = balanced_rrf(lexical, dense)
    assert ids(result[:4]) == ["l0", "d0", "l1", "d1"]
    assert len(result) == 50
    assert sum(row["allocation_provenance"]["dense_only"] for row in result) == 25


def test_balanced_duplicate_gain_once_at_raw_position():
    a, b = rows("s", 2)
    result = balanced_rrf([a, a, b], [b])
    assert ids(result) == [b["chunk_id"], a["chunk_id"]]
    proof = result[0]["allocation_provenance"]
    assert proof["rrf_score"] == pytest.approx(1 / 63 + 1 / 61)
    assert proof["channels"][0]["raw_rank"] == 3


def test_H_excludes_full_lexical_tail_from_dense_novelty():
    lexical = rows("l", 50)
    dense = [lexical[49], *rows("d", 15)]
    result = reserve_dense_only(lexical, dense)
    assert ids(result[:40]) == ids(lexical[:40])
    assert ids(result[40:]) == ids(rows("d", 10))
    assert "l49" not in ids(result)
    assert result[40]["allocation_provenance"]["channels"][0]["raw_rank"] == 2


@pytest.mark.parametrize("novel_count", [0, 1, 5, 10, 15])
def test_H_unused_slots_fill_original_only(novel_count):
    lexical = rows("l", 50)
    dense = rows("d", novel_count)
    result = reserve_dense_only(lexical, dense)
    reserved = min(novel_count, 10)
    assert ids(result) == [*ids(lexical[:40]), *ids(dense[:reserved]), *ids(lexical[40:50 - reserved])]
    assert len(result) == 50


@pytest.mark.parametrize("lexical_count,dense_count,want", [(0, 0, 0), (0, 30, 10), (5, 30, 15), (20, 3, 23)])
def test_short_channels_not_backfilled_with_extra_dense(lexical_count, dense_count, want):
    assert len(reserve_dense_only(rows("l", lexical_count), rows("d", dense_count))) == want


@pytest.mark.parametrize("policy", [balanced_rrf, reserve_dense_only])
def test_no_body_date_metadata_modification_no_semantic_claim(policy):
    lexical, dense = rows("l", 2), rows("d", 3)
    before = copy.deepcopy([lexical, dense])
    original = {r["chunk_id"]: r for r in lexical + dense}
    result = policy(lexical, dense)
    assert [lexical, dense] == before
    for row in result:
        assert {k: v for k, v in row.items() if k != "allocation_provenance"} == original[row["chunk_id"]]
        assert not row["allocation_provenance"]["semantic_relevance_established"]
        assert row["allocation_provenance"]["no_structural_expansion"]


@pytest.mark.parametrize("policy", [balanced_rrf, reserve_dense_only])
@pytest.mark.parametrize("mutation", ["body", "date", "Gold", "overbudget", "bad_record"])
def test_invalid_or_conflicting_sources_rejected(policy, mutation):
    lexical = rows("l", 1)
    dense = copy.deepcopy(lexical)
    if mutation == "body":
        dense[0]["text"] = "changed"
    elif mutation == "date":
        dense[0]["effective_date"] = "2030-01-01"
    elif mutation == "Gold":
        dense[0]["expected_answer"] = "leak"
    elif mutation == "overbudget":
        dense = rows("d", 51)
    else:
        dense = [{"chunk_id": "no-body"}]
    with pytest.raises(ValueError):
        policy(lexical, dense)


def test_H_duplicate_ids_do_not_spend_extra_quota():
    lexical, dense = rows("l", 2), rows("d", 2)
    result = reserve_dense_only([lexical[0], *lexical], [dense[0], *dense])
    assert ids(result) == ["l0", "l1", "d0", "d1"]
