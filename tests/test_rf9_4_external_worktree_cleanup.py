from traffic_rag.runtime import external_worktree_cleanup as rf9_4


def test_rf9_4_classifies_source_dirty_as_owner_review():
    classification, action, _ = rf9_4.classify_path("traffic_rag/runtime/gemini.py", "M")

    assert classification == "needs_owner_review"
    assert action == "preserve_unstaged"


def test_rf9_4_classifies_raw_corpus_as_archive_candidate():
    classification, action, _ = rf9_4.classify_path("data/laws/raw/ND-241-2026/source.pdf", "??")

    assert classification == "archive_candidate"
    assert action == "archive_after_review"


def test_rf9_4_final_freeze_blocks_when_status_is_dirty():
    inv = {
        "checks": {"all_visible_paths_classified": True, "no_unreviewed_delete_applied": True, "no_external_feature_staged_by_gate": True},
        "metrics": {"visible_file_count": 1},
    }
    actions = {
        "checks": {
            "all_paths_have_action": True,
            "no_delete_without_manifest": True,
            "no_archive_without_manifest": True,
            "external_feature_work_preserved": True,
        }
    }
    route_report = {"route_invariants_pass": True}
    verification = {
        "checks": {
            "targeted_pass": True,
            "regression_subset_pass": True,
            "no_false_full_suite_clean_claim": True,
        }
    }

    result = rf9_4.evaluate_final_freeze(
        inv=inv,
        actions=actions,
        route_report=route_report,
        verification=verification,
        final_status=" M traffic_rag/runtime/gemini.py\n",
        commit="abc1234",
        tag="rf9.4-final-repo-clean-freeze",
    )

    assert result["decision"] == rf9_4.DECISION_BLOCKED
    assert result["checks"]["final_git_status_clean"] is False


def test_rf9_4_final_freeze_allows_clean_archive_completion():
    inv = {
        "checks": {"all_visible_paths_classified": True, "no_unreviewed_delete_applied": True, "no_external_feature_staged_by_gate": True},
        "metrics": {"visible_file_count": 0},
    }
    actions = {
        "checks": {
            "all_paths_have_action": True,
            "no_delete_without_manifest": True,
            "no_archive_without_manifest": True,
            "external_feature_work_preserved": True,
        }
    }
    route_report = {"route_invariants_pass": True}
    verification = {
        "checks": {
            "targeted_pass": True,
            "regression_subset_pass": True,
            "no_false_full_suite_clean_claim": True,
        }
    }

    result = rf9_4.evaluate_final_freeze(
        inv=inv,
        actions=actions,
        route_report=route_report,
        verification=verification,
        final_status="",
        commit="abc1234",
        tag="rf9.4-final-repo-clean-freeze",
        archive_manifest="C:/PROJECT/GP_external_archive/rf9_4/manifest.json",
    )

    assert result["decision"] == rf9_4.DECISION_COMPLETE_WITH_ARCHIVE
