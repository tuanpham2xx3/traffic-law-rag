from traffic_eval.gates.rf12_2_all_flow_eval_set_gate import DECISION_PASS, build_report
from traffic_rag.eval_ablation.production_e2e_schema import RF12_2_GROUPS


def test_rf12_2_eval_set_gate_creates_240_case_all_flow_set(tmp_path):
    eval_set = tmp_path / "eval_set" / "rf12_2_eval_cases.json"

    report = build_report(eval_set=eval_set, out_dir=tmp_path / "eval_set")

    assert report["decision"] == DECISION_PASS
    assert report["case_count"] == 240
    assert set(report["group_counts"]) == set(RF12_2_GROUPS)
    assert all(count > 0 for count in report["group_counts"].values())
    assert report["fail_closed_count"] == 8
    assert not report["failures"]
    assert (tmp_path / "setup" / "rf12_2_setup_inventory.json").is_file()
