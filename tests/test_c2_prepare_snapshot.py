from traffic_eval.campaigns.c2_prepare_snapshot import is_c2_actionable


def test_actionable_requires_full_support_in_rank_11_to_50() -> None:
    case = {
        "relevant_chunk_ids": ["target"],
        "reasoning_type": "single_hop",
        "domain": "traffic_rules",
    }
    assert is_c2_actionable(case, {"other"}, {"other", "target"})
    assert not is_c2_actionable(case, {"target"}, {"target"})
    assert not is_c2_actionable(case, {"other"}, {"other"})


def test_actionable_excludes_validity_and_multihop() -> None:
    validity = {
        "relevant_chunk_ids": ["target"],
        "reasoning_type": "single_hop",
        "domain": "validity_license",
    }
    multihop = {
        "relevant_chunk_ids": ["target"],
        "reasoning_type": "multi_hop",
        "domain": "traffic_rules",
    }
    assert not is_c2_actionable(validity, set(), {"target"})
    assert not is_c2_actionable(multihop, set(), {"target"})
