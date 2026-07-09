from traffic_eval.gates.rf12_1_e2e_eval_set_gate import DECISION_PASS, build_report
from traffic_rag.eval_ablation.production_e2e_schema import GROUPS


def test_rf12_1_eval_set_gate_creates_complete_default_set(tmp_path):
    eval_set = tmp_path / "eval_set" / "rf12_1_eval_cases.json"
    report = build_report(eval_set=eval_set, out_dir=tmp_path / "reports")

    assert report["decision"] == DECISION_PASS
    assert report["case_count"] == 120
    assert set(report["group_counts"]) == set(GROUPS)
    assert all(count > 0 for count in report["group_counts"].values())
    assert not report["failures"]
    assert eval_set.is_file()
