from tools.data.question_pool_train_v1_split import build_split_audit, verify_split_audit


def _fixture():
    family = "LAW::dieu_1"
    chunk_id = "LAW::dieu_1::khoan_1::0001"
    controller = [{
        "source_unit_id": "sourcebody:1",
        "body_sha256": "a" * 64,
        "canonical_family": family,
        "source_chunk_ids": [chunk_id],
        "source_groups": [family],
    }]
    rebind = [{
        "source_unit_id": "sourcebody:1", "body_sha256": "a" * 64,
        "chunk_id": chunk_id, "disposition": "exact_current", "train_admitted": False,
    }]
    split = [{
        "chunk_id": chunk_id, "canonical_family": family,
        "split": "train", "train_admitted": False, "component_id": family,
        "source_group_id": None,
    }]
    decisions = [{"id": "q1", "decision": "quarantined_source"}]
    registry = [{"id": "q1", "source_family_claim": family, "source_chunk_id": "GOLD::dieu_2::0001"}]
    blocks = [{"id": "block1", "canonical_family": family,
               "disposition": "excluded_from_all_dataset_splits_pending_relation_closure",
               "train_admitted": False}]
    return controller, rebind, split, decisions, registry, blocks


def test_quarantine_is_not_reported_as_gold_leakage_or_train_admission():
    args = list(_fixture())
    rows, components, protected, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=1,
    )

    assert summary["gate"] == "STOP_NOT_MET_PROTECTED_SCOPE"
    assert summary["train_admitted"] == 0
    assert protected["direct_gold_family_overlap_count"] == 0
    assert protected["protected_scope_status"] == "not_certified"
    assert rows[0]["train_admitted"] is False
    assert rows[0]["proposed_split"] == "quarantine"
    assert "quarantined_source_scope" not in rows[0]["blockers"]
    assert protected["historical_question_quarantine_source_family_count"] == 1
    assert verify_split_audit(rows, components, protected, summary) == []


def test_split_train_without_positive_admission_remains_blocked():
    args = list(_fixture())
    args[3] = []
    args[4] = []
    args[5] = []
    rows, _, protected, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=0,
    )

    assert summary["gate"] == "STOP_NOT_MET_PROTECTED_SCOPE"
    assert rows[0]["current_split"] == "train"
    assert rows[0]["current_train_admitted"] is False
    assert rows[0]["train_admitted"] is False
    assert "current_train_not_admitted" in rows[0]["blockers"]


def test_clean_admitted_component_can_pass_without_protected_overlap():
    args = list(_fixture())
    args[3] = []
    args[4] = []
    args[5] = []
    args[2][0]["train_admitted"] = True
    args[2][0]["source_group_id"] = "group:law:1"
    rows, components, protected, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=0,
    )

    assert summary["gate"] == "PASS_SPLIT_ADMISSION"
    assert summary["train_admitted"] == 1
    assert rows[0]["train_admitted"] is True
    assert protected["protected_scope_status"] == "clear"
    assert verify_split_audit(rows, components, protected, summary) == []


def test_conservative_family_map_does_not_certify_complete_relation_closure():
    args = list(_fixture())
    args[3] = []
    args[4] = []
    args[5] = []
    args[2][0]["train_admitted"] = True
    args[2][0]["source_group_id"] = "group:law:1"
    rows, components, protected, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=0,
        relation_map_summary={
            "mapping_gate": "PASS_FAMILY_MAP_ONLY",
            "candidate_gold_component_overlap_count": 0,
            "relation_closure_complete": False,
        },
    )

    assert summary["gate"] == "STOP_NOT_MET_PROTECTED_SCOPE"
    assert summary["train_admitted"] == 0
    assert protected["relation_closure_status"] == "incomplete_conservative_graph"
    assert verify_split_audit(rows, components, protected, summary) == []


def test_historical_question_quarantine_does_not_quarantine_source_unit():
    args = list(_fixture())
    args[5] = []
    args[2][0]["train_admitted"] = True
    args[2][0]["source_group_id"] = "group:law:1"
    rows, components, protected, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=0,
    )

    assert summary["gate"] == "PASS_SPLIT_ADMISSION"
    assert rows[0]["train_admitted"] is True
    assert "quarantined_source_scope" not in rows[0]["blockers"]
    assert protected["historical_question_quarantine_source_family_count"] == 1
    assert verify_split_audit(rows, components, protected, summary) == []


def test_stop_receipt_names_actual_blockers_and_next_action():
    args = list(_fixture())
    args[3] = []
    args[4] = []
    args[5] = [{"id": "block1", "canonical_family": "LAW::dieu_1"}]
    rows, _, _, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=0,
        relation_map_summary={
            "mapping_gate": "PASS_FAMILY_MAP_ONLY",
            "candidate_gold_component_overlap_count": 0,
            "relation_closure_complete": False,
        },
    )

    assert summary["reviewer"] == "Codex"
    assert "source-block ledger" in summary["next_locked_action"]
    assert "relation closure" in summary["next_locked_action"]
    assert "78 Gold" not in summary["next_locked_action"]
    assert summary["train_admitted"] == 0
    assert "source_block_ledger_exclusion" in rows[0]["blockers"]


def test_direct_gold_family_overlap_blocks_admission():
    args = list(_fixture())
    args[3] = [{"id": "g1", "decision": "gold_reserved"}]
    args[4] = [{"id": "g1", "source_family_claim": "LAW::dieu_1",
                "source_chunk_id": "OTHER::gold::0001"}]
    args[5] = []
    args[2][0]["train_admitted"] = True
    args[2][0]["source_group_id"] = "group:law:1"
    rows, _, protected, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=0,
    )

    assert protected["direct_gold_family_overlap"] == ["LAW::dieu_1"]
    assert summary["train_admitted"] == 0
    assert "direct_gold_family_overlap" in rows[0]["blockers"]


def test_gold_related_component_blocks_other_candidate_family():
    args = list(_fixture())
    args[0][0]["canonical_family"] = "LAW::dieu_1_amended"
    args[2][0]["canonical_family"] = "LAW::dieu_1_amended"
    args[2][0]["component_id"] = "LAW::dieu_1_amended"
    args[3] = [{"id": "g1", "decision": "gold_reserved"}]
    args[4] = [{"id": "g1", "source_family_claim": "LAW::dieu_2",
                "source_chunk_id": "GOLD::dieu_2::0001"}]
    args[5] = []
    args[2].append({"chunk_id": "GOLD::dieu_2::0001", "canonical_family": "LAW::dieu_2",
                    "split": "test", "train_admitted": False, "component_id": "LAW::dieu_1_amended",
                    "source_group_id": "group:law:1"})
    args[2][0]["train_admitted"] = True
    args[2][0]["source_group_id"] = "group:law:1"
    rows, _, protected, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=0,
    )

    assert protected["direct_gold_family_overlap_count"] == 0
    assert protected["candidate_gold_component_overlap_count"] == 1
    assert summary["train_admitted"] == 0
    assert "gold_component_overlap" in rows[0]["blockers"]


def test_missing_gold_witness_blocks_protected_scope():
    args = list(_fixture())
    args[3] = []
    args[4] = []
    args[5] = []
    rows, _, protected, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=1,
    )

    assert protected["protected_scope_status"] == "not_certified"
    assert summary["train_admitted"] == 0
    assert "protected_registry_incomplete" in rows[0]["blockers"]


def test_stale_split_family_mismatch_blocks_admission():
    args = list(_fixture())
    args[3] = []
    args[4] = []
    args[5] = []
    args[2][0]["canonical_family"] = "LAW::stale_family"
    args[2][0]["train_admitted"] = True
    args[2][0]["source_group_id"] = "group:law:1"
    rows, _, _, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=0,
    )

    assert summary["train_admitted"] == 0
    assert "current_split_family_mismatch" in rows[0]["blockers"]


def test_missing_current_split_row_blocks_admission():
    args = list(_fixture())
    args[2] = []
    args[3] = []
    args[4] = []
    args[5] = []
    rows, _, _, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=0,
    )

    assert summary["train_admitted"] == 0
    assert "current_split_row_missing" in rows[0]["blockers"]


def test_verifier_rejects_non_boolean_admission_flag():
    args = list(_fixture())
    args[3] = []
    args[4] = []
    args[5] = []
    rows, components, protected, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "verified"},
        unmapped_gold_chunk_count=1,
    )
    rows[0]["train_admitted"] = 0

    assert "admission_flag_not_boolean:0" in verify_split_audit(rows, components, protected, summary)


def test_semantically_blocked_body_is_never_admitted():
    args = list(_fixture())
    args[3] = []
    args[4] = []
    args[5] = []
    args[2][0]["train_admitted"] = True
    args[2][0]["source_group_id"] = "group:law:1"
    rows, _, _, summary = build_split_audit(
        *args, review_states={"sourcebody:1": "blocked"},
        unmapped_gold_chunk_count=0,
    )

    assert summary["train_admitted"] == 0
    assert rows[0]["train_admitted"] is False
    assert "semantic_source_review_blocked" in rows[0]["blockers"]
