import json

from traffic_eval.gates import rf8_3_langgraph_campaign_gate as gate
from traffic_rag.runtime import langgraph_rollout_bundle as bundle


def test_rf8_3_campaign_bundle_complete_from_stage_reports():
    report = bundle.evaluate_campaign(
        {"decision": bundle.STAGE_A_READY},
        {"decision": bundle.STAGE_B_PROMOTED},
        {"decision": bundle.STAGE_C_STABLE, "metrics": {"safety_counter_total": 0}},
        {"decision": bundle.STAGE_D_COMPLETE},
    )

    assert report["decision"] == bundle.BUNDLE_COMPLETE
    assert report["scope"]["eligible_natural_scenario_default"] == bundle.LANGGRAPH_SCENARIO_CANDIDATE
    assert report["scope"]["safe_rollback_route"] == "bm25_safe_router"


def test_rf8_3_campaign_gate_materializes_bundle(tmp_path, monkeypatch):
    required = [
        "data/laws/eval/rf8_2/decision/report.json",
        "data/laws/eval/rf8_2/decision/summary.md",
        "data/laws/eval/rf8_2/decision/decision.md",
        "data/laws/eval/rf8_2/observation/observation_report.json",
        "data/laws/eval/rf8_2/rollback/rollback_rehearsal_report.json",
        "docs/06-campaigns/traffic-rag-rf8-2-implementation-run-2026-07-08.md",
    ]
    for rel in required:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".json":
            path.write_text(json.dumps({"campaign": "RF8.2", "decision": "langgraph_controlled_canary_observed_pass"}), encoding="utf-8")
        else:
            path.write_text("RF8.2 fixture\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert gate.main(["--materialize-bundle", "--ci", "--require-complete"]) == 0
    report = json.loads((tmp_path / "data/laws/eval/rf8_3/decision/report.json").read_text(encoding="utf-8"))
    assert report["decision"] == bundle.BUNDLE_COMPLETE
