from traffic_eval.gates import rf9_2_release_freeze_gate as gate
from traffic_rag.runtime import graphiti_sidecar_bundle as rf9_1
from traffic_rag.runtime import release_freeze as rf9_2
from tests.rf9_1_test_support import seed_rf9


def seed_rf9_1_docs(root):
    for rel in (
        "docs/06-campaigns/traffic-rag-rf9-1-implementation-run-2026-07-08.md",
        "docs/06-campaigns/traffic-rag-rf9-1-graphiti-sidecar-bundle-plan.md",
    ):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("RF9.1 fixture\n", encoding="utf-8")


def test_rf9_2_release_freeze_materializes_complete_when_full_suite_clean(tmp_path, monkeypatch):
    seed_rf9(tmp_path)
    seed_rf9_1_docs(tmp_path)
    monkeypatch.chdir(tmp_path)
    rf9_1.materialize_bundle()

    assert gate.main(["--materialize-release-freeze", "--regression-passed", "--full-suite-run", "--full-suite-clean", "--ci", "--require-complete"]) == 0
    report = rf9_2.load_json(tmp_path / "data/laws/eval/rf9_2/decision/report.json")

    assert report["decision"] == rf9_2.RELEASE_FREEZE_COMPLETE
    assert report["checks"]["route_invariants_pass"] is True
    assert report["checks"]["no_false_full_suite_clean_claim"] is True
    assert report["scope"]["natural_scenario_route"] == "langgraph_scenario_candidate"
    assert report["scope"]["exact_validity_route"] == "bm25_validity_location_locked_candidate"
    assert report["scope"]["safe_rollback_route"] == "bm25_safe_router"


def test_rf9_2_release_freeze_allows_honest_full_suite_waiver(tmp_path, monkeypatch):
    seed_rf9(tmp_path)
    seed_rf9_1_docs(tmp_path)
    monkeypatch.chdir(tmp_path)
    rf9_1.materialize_bundle()

    assert gate.main(["--materialize-release-freeze", "--regression-passed", "--ci", "--allow-waiver"]) == 0
    report = rf9_2.load_json(tmp_path / "data/laws/eval/rf9_2/decision/report.json")
    full_suite = rf9_2.load_json(tmp_path / "data/laws/eval/rf9_2/regression/full_suite_status.json")

    assert report["decision"] == rf9_2.RELEASE_FREEZE_WITH_WAIVER
    assert full_suite["full_suite_run"] is False
    assert full_suite["claim_clean_full_suite"] is False
    assert full_suite["waiver_used"] is True


def test_rf9_2_release_freeze_blocks_false_full_suite_clean_claim(tmp_path, monkeypatch):
    seed_rf9(tmp_path)
    seed_rf9_1_docs(tmp_path)
    monkeypatch.chdir(tmp_path)
    rf9_1.materialize_bundle()
    rf9_2.materialize_release_freeze(regression_passed=True, full_suite_run=False, full_suite_clean=False)
    status = rf9_2.load_json(tmp_path / "data/laws/eval/rf9_2/regression/full_suite_status.json")
    status["claim_clean_full_suite"] = True
    rf9_2.write_json(tmp_path / "data/laws/eval/rf9_2/regression/full_suite_status.json", status)

    assert gate.main(["--ci"]) == 1
    report = rf9_2.load_json(tmp_path / "data/laws/eval/rf9_2/decision/report.json")

    assert report["decision"] == rf9_2.RELEASE_FREEZE_BLOCKED
    assert report["checks"]["full_suite_status_honest"] is False
    assert report["checks"]["no_false_full_suite_clean_claim"] is False
