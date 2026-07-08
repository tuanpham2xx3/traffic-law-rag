from traffic_eval.gates import rf9_1_graphiti_rollout_readiness_gate as gate
from traffic_rag.runtime import graphiti_sidecar_bundle as bundle
from tests.rf9_1_test_support import seed_rf9


def test_rf9_1_rollout_readiness_gate_materializes_pass(tmp_path, monkeypatch):
    seed_rf9(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--materialize-bundle", "--ci", "--require-pass"]) == 0
    report = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/rollout/decision/report.json")

    assert report["decision"] == bundle.STAGE_C_PASS
    assert report["metrics"]["candidate_observations"] == 50
    assert report["metrics"]["control_observations"] == 50
    assert report["checks"]["validity_case_accuracy_no_regression"] is True
