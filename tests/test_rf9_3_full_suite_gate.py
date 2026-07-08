from traffic_eval.gates import rf9_3_full_suite_gate as gate
from traffic_rag.runtime import release_cleanup as rf9_3


def test_rf9_3_full_suite_gate_requires_clean_suite(tmp_path):
    path = tmp_path / "full.json"
    rf9_3.write_json(path, rf9_3.verification_report(targeted_pass=True, regression_pass=True, full_suite_run=True, full_suite_clean=True, full_suite_failed=0))
    assert gate.main(["--status", str(path), "--ci"]) == 0
