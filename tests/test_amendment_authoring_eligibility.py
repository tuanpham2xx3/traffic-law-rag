from tools.data.amendment_authoring_eligibility import audit_eligibility


def split(family, value="quarantine", admitted=False):
    return {"chunk_id": family + "::1", "canonical_family": family,
            "split": value, "train_admitted": admitted}


def edge(source, target, admitted=False):
    return {"edge_id": source + "->" + target, "source_doc": source, "target_doc": target,
            "disposition": "admitted" if admitted else "blocked_no_source_promotion", "admitted": admitted}


def test_relation_free_family_is_authoring_eligible_but_not_admitted():
    result = audit_eligibility([split("NEW::dieu_1")], [], [], {"NEW"})
    assert result["gate"] == "PASS_AUTHORING_ELIGIBILITY_AUDIT"
    assert result["eligible_family_count"] == 1
    assert result["eligible"][0]["train_admitted"] is False
    assert result["eligible"][0]["current_split"] == "quarantine"


def test_unclosed_relation_blocks_both_source_and_target_expansion_docs():
    result = audit_eligibility(
        [split("A::dieu_1"), split("B::dieu_2")], [], [edge("A", "B")], {"A", "B"}
    )
    assert result["eligible_family_count"] == 0
    assert {row["disposition"] for row in result["blocked"]} == {"blocked_unclosed_amendment_relation"}


def test_relation_component_propagates_gold_block_without_direct_family_match():
    result = audit_eligibility(
        [split("A::dieu_1")], [split("OLD::dieu_3", "gold_blocked")],
        [edge("A", "OLD", admitted=True)], {"A"}
    )
    assert result["blocked"][0]["disposition"] == "blocked_relation_to_protected_component"


def test_existing_train_admission_fails_audit():
    result = audit_eligibility([split("A::dieu_1", "train", True)], [], [], {"A"})
    assert result["gate"] == "STOP_NOT_MET_AUTHORING_ELIGIBILITY"
