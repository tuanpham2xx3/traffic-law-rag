import json
from pathlib import Path

import pytest

from traffic_eval.gates import rf2_decision_gate as gate


def _wp0_report():
    return {"decision": gate.WP0_PASS_DECISION, "checks": {"rf1_scopes_still_experimental": True}, "metrics": {}}


def _gold_report(**metric_overrides):
    metrics = {"gold_cases": 50, "critical_or_high_issue_count": 0}
    metrics.update(metric_overrides)
    return {"decision": gate.GOLD_PASS_DECISION, "checks": {}, "metrics": metrics}


def _owner_report(**metric_overrides):
    metrics = {"frozen_cases": 50, "review_issue_count": 0}
    metrics.update(metric_overrides)
    return {"decision": gate.OWNER_PASS_DECISION, "checks": {}, "metrics": metrics}


def _issue_report(**metric_overrides):
    metrics = {
        "cross_issue_citation_count": 0,
        "unsupported_issue_answer_count": 0,
        "strict_filter_false_negative_count": 0,
    }
    metrics.update(metric_overrides)
    return {"decision": gate.ISSUE_PASS_DECISION, "checks": {}, "metrics": metrics}


def _scenario_report(**metric_overrides):
    metrics = {
        "gold_cases": 50,
        "evaluated_cases": 50,
        "candidate_required_fact_recall": 1.0,
        "control_required_fact_recall": 0.77,
        "candidate_citation_recall": 1.0,
        "control_citation_recall": 0.77,
        "candidate_latency_p95_ms": 93.0,
        "latency_limit_p95_ms": 500.0,
        "high_control_margin_violation_count": 0,
        "exact_citation_regression_count": 0,
        "validity_regression_count": 0,
        "unsupported_issue_answer_count": 0,
        "cross_issue_citation_count": 0,
        "redaction_violation_count": 0,
        "answer_hygiene_leak_count": 0,
    }
    metrics.update(metric_overrides)
    return {
        "decision": gate.SCENARIO_PASS_DECISION,
        "checks": {"taxonomy_group_margin_passed": True},
        "metrics": metrics,
    }


def _regression_report(**metric_overrides):
    metrics = {
        "evaluated_cases": 50,
        "answer_eval_cases": 50,
        "exact_citation_regression_count": 0,
        "exact_citation_set_mismatch_count": 0,
        "validity_regression_count": 0,
        "validity_case_failure_count": 0,
        "unsupported_issue_answer_count": 0,
        "cross_issue_citation_count": 0,
        "issue_cross_issue_citation_count": 0,
        "issue_unsupported_issue_answer_count": 0,
        "issue_strict_filter_false_negative_count": 0,
        "redaction_violation_count": 0,
        "redaction_scan_violation_count": 0,
        "answer_hygiene_leak_count": 0,
        "answer_eval_failure_bucket_count": 0,
    }
    metrics.update(metric_overrides)
    return {"decision": gate.REGRESSION_PASS_DECISION, "checks": {}, "metrics": metrics}


def _group_rows(*, fail_margin=False):
    rows = []
    for idx in range(6):
        rows.append(
            {
                "dimension": "taxonomy_group",
                "group": f"group_{idx}",
                "cases": "5",
                "control_required_fact_recall": "0.7",
                "candidate_required_fact_recall": "0.72" if fail_margin else "1.0",
                "control_citation_recall": "0.7",
                "candidate_citation_recall": "0.72" if fail_margin else "1.0",
                "fact_margin_passed": "False" if fail_margin else "True",
                "citation_margin_passed": "False" if fail_margin else "True",
                "gated": "True",
            }
        )
    return rows


def _rollback_plan():
    return "\n".join(
        [
            "rollback rehearsal",
            "Set RETRIEVER_VARIANT=bm25_safe_router before any exposure.",
            "Rollback target is bm25_safe_router.",
            "Use kill switch and owner approval before retry.",
        ]
    )


def _runtime_defaults(**overrides):
    defaults = {
        "runtime_default_retriever": "bm25_safe_router",
        "runtime_rollback_retriever": "bm25_safe_router",
        "production_default_retriever": "bm25_safe_router",
        "production_retriever_variant": "bm25_safe_router",
        "production_candidate_retriever": "routed_intent_rerank",
        "production_rollback_retriever": "bm25_safe_router",
        "production_rollback_retriever_variant": "bm25_safe_router",
        "live_canary_enabled": False,
        "live_canary_capture_enabled": False,
        "live_canary_candidate_disabled": False,
    }
    defaults.update(overrides)
    return defaults


def _evaluate(**overrides):
    kwargs = {
        "wp0_report": _wp0_report(),
        "gold_report": _gold_report(),
        "owner_report": _owner_report(),
        "issue_report": _issue_report(),
        "scenario_report": _scenario_report(),
        "regression_report": _regression_report(),
        "group_rows": _group_rows(),
        "rollback_plan_text": _rollback_plan(),
        "runtime_defaults": _runtime_defaults(),
    }
    kwargs.update(overrides)
    return gate.evaluate_decision(**kwargs)


def test_rf2_wp6_prepares_canary_package_for_clean_artifacts():
    report = _evaluate()

    assert report["decision"] == gate.PREPARE_CANARY_PACKAGE
    assert all(report["checks"].values())
    assert report["scope"]["canary_enabled"] is False
    assert report["scope"]["production_default_changed"] is False
    assert report["scope"]["next_campaign_required_for_canary"] is True


@pytest.mark.parametrize(
    ("override", "failed_check"),
    [
        ({"owner_report": {**_owner_report(frozen_cases=49), "decision": gate.OWNER_PASS_DECISION}}, "frozen_owner_approved_cases_min"),
        ({"issue_report": {**_issue_report(), "decision": "rf2_issue_evidence_shadow_blocked"}}, "strict_issue_evidence_passed"),
        ({"rollback_plan_text": ""}, "rollback_rehearsal_plan_complete"),
        ({"group_rows": _group_rows(fail_margin=True)}, "critical_group_margin_passed"),
        ({"runtime_defaults": _runtime_defaults(live_canary_enabled=True)}, "live_canary_disabled_by_default"),
    ],
)
def test_rf2_wp6_defaults_keep_experimental_for_non_reject_blockers(override, failed_check):
    report = _evaluate(**override)

    assert report["decision"] == gate.KEEP_EXPERIMENTAL
    assert report["checks"][failed_check] is False


@pytest.mark.parametrize(
    "metric",
    [
        "exact_citation_regression_count",
        "validity_case_failure_count",
        "unsupported_issue_answer_count",
        "issue_cross_issue_citation_count",
        "issue_strict_filter_false_negative_count",
        "redaction_scan_violation_count",
    ],
)
def test_rf2_wp6_rejects_hard_legal_safety_violations(metric):
    report = _evaluate(regression_report=_regression_report(**{metric: 1}))

    assert report["decision"] == gate.REJECT_FRAMEWORK_CANDIDATE
    assert report["checks"]["critical_violations_zero"] is False


def test_rf2_wp6_invalidates_missing_core_artifacts():
    report = gate.evaluate_decision(
        wp0_report={},
        gold_report={},
        owner_report={},
        issue_report={},
        scenario_report={},
        regression_report={},
        group_rows=[],
        rollback_plan_text="",
        runtime_defaults=_runtime_defaults(),
        wp0_report_path=Path("missing-wp0.json"),
        gold_report_path=Path("missing-gold.json"),
        owner_report_path=Path("missing-owner.json"),
        issue_report_path=Path("missing-issue.json"),
        scenario_report_path=Path("missing-scenario.json"),
        regression_report_path=Path("missing-regression.json"),
        group_metrics_path=Path("missing-groups.csv"),
    )

    assert report["decision"] == gate.INVALID_RUN
    assert report["checks"]["wp0_report_exists"] is False
    assert report["checks"]["per_group_metrics_exists"] is False


def test_rf2_wp6_writes_decision_artifacts(tmp_path):
    report = _evaluate()
    out_dir = tmp_path / "decision"

    gate.write_artifacts(out_dir, report)

    written = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    manifest = json.loads((out_dir / "canary_package_manifest.json").read_text(encoding="utf-8"))
    assert written["decision"] == gate.PREPARE_CANARY_PACKAGE
    assert manifest["eligible_to_prepare_canary_package"] is True
    assert json.loads((out_dir / "input_artifacts.json").read_text(encoding="utf-8"))["wp0_report"]["path"]
    assert (out_dir / "failures.jsonl").read_text(encoding="utf-8") == ""
    assert "does not enable production traffic" in (out_dir / "decision.md").read_text(encoding="utf-8")
