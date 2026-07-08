from traffic_eval.gates import rf9_3_release_checkpoint_gate as gate
from traffic_rag.runtime import release_cleanup as rf9_3


def test_rf9_3_checkpoint_gate_requires_commit_and_tag(tmp_path):
    path = tmp_path / "checkpoint.json"
    rf9_3.write_json(path, rf9_3.checkpoint_report(commit="abc1234", tag="rf9.3-release-freeze-clean", scoped_files_committed=True))
    assert gate.main(["--checkpoint", str(path), "--ci"]) == 0
