from tools.data.question_pool_train_v1_split_v4 import build_decisions


def _candidate(family, unit="u1", *, state="verified", split="quarantine", admitted=False):
    return {
        "source_unit_id": unit,
        "body_sha256": "a" * 64,
        "canonical_family": family,
        "source_chunk_ids": [family + "::khoan_1::0001"],
        "state": state,
        "rebind_ok": True,
        "current_split": split,
        "current_train_admitted": admitted,
    }


def test_pending_historical_source_block_does_not_block_clear_new_component():
    rows, summary = build_decisions(
        [_candidate("D::dieu_1")],
        relation_components={"D::dieu_1": ["D::dieu_1", "D::dieu_2"]},
        relation_split_history={"D::dieu_1": ["train"], "D::dieu_2": []},
        protected_families=set(),
        amendment_exclusions={},
        source_block_families={"D::dieu_1"},
    )
    assert rows[0]["train_admitted"] is True
    assert rows[0]["historical_source_block_reused"] is False
    assert summary["train_admitted"] == 1
    assert summary["unresolved_count"] == 0


def test_gold_member_in_explicit_relation_component_blocks_candidate():
    rows, summary = build_decisions(
        [_candidate("D::dieu_1")],
        relation_components={"D::dieu_1": ["D::dieu_1", "D::dieu_9"]},
        relation_split_history={"D::dieu_1": ["train"]},
        protected_families={"D::dieu_9"},
        amendment_exclusions={},
        source_block_families=set(),
    )
    assert rows[0]["train_admitted"] is False
    assert "protected_family_overlap" in rows[0]["blockers"]
    assert summary["unresolved_count"] == 1


def test_old_validation_or_test_component_cannot_be_reassigned_to_train():
    rows, _ = build_decisions(
        [_candidate("D::dieu_1")],
        relation_components={"D::dieu_1": ["D::dieu_1"]},
        relation_split_history={"D::dieu_1": ["validation"]},
        protected_families=set(),
        amendment_exclusions={},
        source_block_families=set(),
    )
    assert rows[0]["train_admitted"] is False
    assert "historical_nontrain_split_conflict" in rows[0]["blockers"]


def test_source_review_blocked_body_is_explicitly_excluded_not_admitted():
    rows, summary = build_decisions(
        [_candidate("D::dieu_1", state="blocked")],
        relation_components={"D::dieu_1": ["D::dieu_1"]},
        relation_split_history={"D::dieu_1": ["train"]},
        protected_families=set(),
        amendment_exclusions={},
        source_block_families=set(),
    )
    assert rows[0]["decision"] == "excluded_source_review_blocked"
    assert rows[0]["train_admitted"] is False
    assert summary["unresolved_count"] == 0


def test_article_repealed_by_pinned_amendment_is_excluded_from_current_train():
    family = "LAW-DUONGBO-2024::dieu_83"
    rows, summary = build_decisions(
        [_candidate(family)],
        relation_components={family: [family]},
        relation_split_history={family: ["train"]},
        protected_families=set(),
        amendment_exclusions={family: {"law": "118/2025/QH15", "effect": "repealed"}},
        source_block_families=set(),
    )
    assert rows[0]["decision"] == "excluded_amended_source_scope"
    assert rows[0]["train_admitted"] is False
    assert summary["train_admitted"] == 0
    assert summary["unresolved_count"] == 0


def test_missing_rebind_is_unresolved_and_cannot_be_admitted():
    candidate = _candidate("D::dieu_1")
    candidate["rebind_ok"] = False
    rows, summary = build_decisions(
        [candidate],
        relation_components={"D::dieu_1": ["D::dieu_1"]},
        relation_split_history={"D::dieu_1": ["train"]},
        protected_families=set(),
        amendment_exclusions={},
        source_block_families=set(),
    )
    assert rows[0]["train_admitted"] is False
    assert "source_rebind_not_verified" in rows[0]["blockers"]
    assert summary["unresolved_count"] == 1
