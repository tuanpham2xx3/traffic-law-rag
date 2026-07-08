from traffic_rag.runtime import graphiti_sidecar_bundle as rf9_1
from traffic_rag.runtime import release_cleanup as rf9_3
from traffic_rag.runtime import release_freeze as rf9_2
from tests.rf9_1_test_support import seed_rf9


def _seed_rf9_1_docs(root):
    for rel in (
        "docs/06-campaigns/traffic-rag-rf9-1-implementation-run-2026-07-08.md",
        "docs/06-campaigns/traffic-rag-rf9-1-graphiti-sidecar-bundle-plan.md",
    ):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("RF9.1 fixture\n", encoding="utf-8")


def _seed_prior_campaigns(tmp_path, monkeypatch):
    seed_rf9(tmp_path)
    _seed_rf9_1_docs(tmp_path)
    monkeypatch.chdir(tmp_path)
    rf9_1.materialize_bundle()
    rf9_2.materialize_release_freeze(regression_passed=True, full_suite_run=True, full_suite_clean=False)


def test_rf9_3_materializes_complete_with_clean_suite_and_checkpoint(tmp_path, monkeypatch):
    _seed_prior_campaigns(tmp_path, monkeypatch)
    result = rf9_3.materialize_campaign(
        targeted_pass=True,
        regression_pass=True,
        full_suite_run=True,
        full_suite_clean=True,
        full_suite_failed=0,
        commit="abc1234",
        tag="rf9.3-release-freeze-clean",
        scoped_files_committed=True,
    )

    assert result["release"]["decision"] == rf9_3.DECISION_COMPLETE
    assert result["release"]["checks"]["full_suite_clean"] is True
    assert result["release"]["checks"]["route_invariants_pass"] is True


def test_rf9_3_blocks_false_full_suite_claim(tmp_path, monkeypatch):
    _seed_prior_campaigns(tmp_path, monkeypatch)
    result = rf9_3.materialize_campaign(
        targeted_pass=True,
        regression_pass=True,
        full_suite_run=True,
        full_suite_clean=True,
        full_suite_failed=1,
        commit="abc1234",
        tag="rf9.3-release-freeze-clean",
        scoped_files_committed=True,
    )

    assert result["release"]["decision"] == rf9_3.DECISION_BLOCKED
    assert result["release"]["checks"]["no_false_full_suite_clean_claim"] is False
