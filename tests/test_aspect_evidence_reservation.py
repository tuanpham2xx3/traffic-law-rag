import copy

import pytest

from traffic_rag.runtime.aspect_evidence_reservation import reserve_evidence


def pool(count=50):
    return [{"chunk_id": f"D::dieu_1::khoan_1::diem_a::{i}", "text": f"original body {i}",
             "source_md": "source.md", "effective_date": "2025-01-01", "validity": {"status": "original"}}
            for i in range(count)]


def ids(rows):
    return [row["chunk_id"] for row in rows]


def original_only(rows):
    return {"original": ids(rows)}


def test_dominant_aspect_crowding_and_protected_prefix():
    rows = pool()
    rank = ids(rows)
    channels = {"original": rank, "aspect_1": rank[:30], "aspect_2": rank[30:40], "aspect_3": rank[40:]}
    result = reserve_evidence(rows, rank, channels)
    assert ids(result[:6]) == rank[:6]
    assert ids(result[6:12]) == [*rank[6:8], *rank[30:32], *rank[40:42]]
    assert ids(result[12:]) == rank[8:16]
    assert len(result) == 20
    for row in result:
        proof = row["evidence_reservation_provenance"]
        assert not proof["claim_support_established"] and not proof["semantic_relevance_established"]
        if proof["selection"] == "aspect_reserved":
            assert row["chunk_id"] in channels[proof["reserved_channel"]]


def test_disabled_global_fallback_first_six_and_bodies_unchanged():
    rows = pool()
    before = copy.deepcopy(rows)
    rank = list(reversed(ids(rows)))
    result = reserve_evidence(rows, rank, {"original": rank, "aspect_1": rank[30:]}, enabled=False)
    assert ids(result) == rank[:20]
    assert rows == before
    source = {row["chunk_id"]: row for row in rows}
    for row in result:
        assert {k: v for k, v in row.items() if k != "evidence_reservation_provenance"} == source[row["chunk_id"]]


@pytest.mark.parametrize("count", [0, 1, 5, 6, 9, 20])
def test_tiny_pools_and_no_aspect_unchanged(count):
    rows = pool(count)
    rank = ids(rows)
    assert ids(reserve_evidence(rows, rank, original_only(rows))) == rank


def test_duplicate_channels_overlap_still_unique_and_at_most_two_new_per_aspect():
    rows = pool()
    rank = ids(rows)
    channels = {"original": rank, "aspect_1": rank[25:30] * 3,
                "aspect_2": rank[25:30] * 2, "aspect_3": rank[25:30], "aspect_4": rank[25:30]}
    result = reserve_evidence(rows, rank, channels)
    assert len(set(ids(result))) == len(result) == 20
    counts = {}
    for row in result:
        proof = row["evidence_reservation_provenance"]
        if proof["selection"] == "aspect_reserved":
            channel = proof["reserved_channel"]
            counts[channel] = counts.get(channel, 0) + 1
    assert max(counts.values()) <= 2
    assert ids(result[:6]) == rank[:6]


def test_mapping_order_does_not_change_selection():
    rows = pool()
    rank = ids(rows)
    channels = {"aspect_4": rank[40:], "original": rank, "aspect_1": rank[30:]}
    assert reserve_evidence(rows, rank, channels) == reserve_evidence(rows, rank, dict(reversed(list(channels.items()))))


def test_unknown_unadmitted_source_rejected_even_when_disabled():
    rows = pool(3)
    channels = {"original": ids(rows), "aspect_1": ["wrong-document::unknown"]}
    with pytest.raises(ValueError, match="Unknown"):
        reserve_evidence(rows, ids(rows), channels, enabled=False)


@pytest.mark.parametrize("ranking", [["unknown"], [], ["duplicate", "duplicate"]])
def test_all_pool_scored_and_exact_rank_permutation_required(ranking):
    rows = pool(2)
    with pytest.raises(ValueError, match="permutation"):
        reserve_evidence(rows, ranking, original_only(rows))


def test_duplicate_pool_and_gold_inputs_rejected():
    rows = pool(2)
    with pytest.raises(ValueError, match="Duplicate"):
        reserve_evidence([rows[0], rows[0]], ids(rows), original_only(rows))
    rows[0]["expected_answer"] = "Gold leak"
    with pytest.raises(ValueError, match="Gold"):
        reserve_evidence(rows, ids(rows), original_only(rows))


@pytest.mark.parametrize("channels", [{}, {"original": [], "aspect_5": []}, {"original": [], "expected_citations": []}])
def test_invalid_channels(channels):
    with pytest.raises(ValueError):
        reserve_evidence([], [], channels)


@pytest.mark.parametrize("top_k", [0, 21, True])
def test_top_k_budget(top_k):
    with pytest.raises(ValueError):
        reserve_evidence([], [], {"original": []}, top_k=top_k)


def test_pool_budget_and_custom_prefix_budget():
    rows = pool(51)
    with pytest.raises(ValueError, match="50"):
        reserve_evidence(rows, ids(rows), original_only(rows))
    rows = pool(10)
    assert ids(reserve_evidence(rows, ids(rows), {"original": ids(rows), "aspect_1": ids(rows)[7:]}, top_k=4)) == ids(rows)[:4]
