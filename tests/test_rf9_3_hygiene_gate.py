from traffic_eval.gates import rf9_3_hygiene_gate as gate
from traffic_rag.runtime import release_cleanup as rf9_3


def test_rf9_3_hygiene_gate_passes_classified_inventory(tmp_path):
    path = tmp_path / "dirty.json"
    rf9_3.write_json(path, {"checks": {"all_dirty_files_classified": True, "all_untracked_files_classified": True, "no_unexplained_runtime_dirty": True, "no_blocker_files": True, "cleanup_actions_recorded": True}})
    assert gate.main(["--inventory", str(path), "--ci"]) == 0
