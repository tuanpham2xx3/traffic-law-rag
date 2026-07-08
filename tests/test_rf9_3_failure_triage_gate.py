from traffic_eval.gates import rf9_3_failure_triage_gate as gate
from traffic_rag.runtime import release_cleanup as rf9_3


def test_rf9_3_failure_triage_gate_passes_classified_failures(tmp_path):
    path = tmp_path / "failures.json"
    rf9_3.write_json(path, rf9_3.failure_inventory())
    assert gate.main(["--inventory", str(path), "--ci"]) == 0
