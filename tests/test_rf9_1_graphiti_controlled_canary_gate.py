from traffic_eval.gates import rf9_1_graphiti_controlled_canary_gate as gate
from traffic_rag.runtime import graphiti_sidecar_bundle as bundle
from tests.rf9_1_test_support import seed_rf9


def test_rf9_1_controlled_canary_gate_materializes_observed_pass(tmp_path, monkeypatch):
    seed_rf9(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--materialize-bundle", "--ci", "--require-pass"]) == 0
    report = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/controlled_canary/decision/report.json")

    assert report["decision"] == bundle.STAGE_B_PASS
    assert report["metrics"]["candidate_observations"] == 10
    assert report["metrics"]["control_observations"] == 10
    assert report["metrics"]["accepted_false_expansion_count"] == 0
    assert report["metrics"]["redaction_violation_count"] == 0
