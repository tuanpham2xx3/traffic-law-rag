from traffic_eval.gates import rf9_4_cleanup_action_gate, rf9_4_final_repo_freeze_gate, rf9_4_worktree_inventory_gate
from traffic_rag.runtime import external_worktree_cleanup as rf9_4


def test_rf9_4_inventory_gate_passes_classified_inventory(tmp_path):
    path = tmp_path / "inventory.json"
    rf9_4.write_json(path, {"checks": {"all_visible_paths_classified": True}})

    assert rf9_4_worktree_inventory_gate.main(["--inventory", str(path), "--ci"]) == 0


def test_rf9_4_cleanup_action_gate_passes_safe_plan(tmp_path):
    path = tmp_path / "cleanup.json"
    rf9_4.write_json(
        path,
        {
            "checks": {
                "all_paths_have_action": True,
                "no_delete_without_manifest": True,
                "no_archive_without_manifest": True,
                "external_feature_work_preserved": True,
            }
        },
    )

    assert rf9_4_cleanup_action_gate.main(["--plan", str(path), "--ci"]) == 0


def test_rf9_4_final_gate_can_record_blocked_decision(tmp_path):
    base_dir = tmp_path / "rf9_4"
    rf9_4.write_json(base_dir / "decision" / "report.json", {"decision": rf9_4.DECISION_BLOCKED})

    assert rf9_4_final_repo_freeze_gate.main(["--base-dir", str(base_dir), "--allow-blocked", "--ci"]) == 0
