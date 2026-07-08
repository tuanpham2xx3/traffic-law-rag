from traffic_eval.gates import rf9_regression_gate as gate
from traffic_rag.runtime import graphiti_sidecar_experiment as rf9
from tests.rf9_test_support import seed_rf8_4_and_corpus


def test_rf9_regression_gate_keeps_baseline_unchanged(tmp_path, monkeypatch):
    seed_rf8_4_and_corpus(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--out-dir", "data/laws/eval/rf9/regression", "--ci"]) == 0
    report = rf9.load_json(tmp_path / "data/laws/eval/rf9/regression/regression_report.json")
    assert report["checks"]["baseline_default_unchanged"] is True
    assert report["checks"]["graphiti_not_promoted"] is True
    assert report["full_suite_clean_claimed"] is False
