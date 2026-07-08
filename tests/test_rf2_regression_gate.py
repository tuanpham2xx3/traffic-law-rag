import json
from pathlib import Path

import pytest

from traffic_eval.gates import rf2_regression_gate as gate


def _scenario_report(**metric_overrides):
    metrics = {
        "gold_cases": 50,
        "evaluated_cases": 50,
        "candidate_required_fact_recall": 1.0,
        "candidate_citation_recall": 1.0,
        "candidate_citation_precision": 1.0,
        "candidate_refusal_accuracy": 1.0,
        "candidate_forbidden_claim_rate": 0.0,
        "candidate_internal_term_leak_rate": 0.0,
        "candidate_latency_p95_ms": 70.0,
        "latency_limit_p95_ms": 500.0,
    }
    for name in gate.ZERO_METRICS:
        metrics[name] = 0
    metrics.update(metric_overrides)
    return {
        "decision": gate.WP4_PASS_DECISION,
        "checks": {
            "candidate_payload_redacted": True,
            "artifact_redaction_passed": True,
            "latency_regression_passed": True,
            "route_mismatch_zero": True,
            "exact_citation_regression_zero": True,
            "validity_regression_zero": True,
            "unsupported_issue_answer_zero": True,
            "answer_hygiene_leak_zero": True,
        },
        "metrics": metrics,
    }


def _issue_report(**metric_overrides):
    metrics = {name: 0 for name in gate.ISSUE_ZERO_METRICS}
    metrics.update(metric_overrides)
    return {"decision": gate.ISSUE_PASS_DECISION, "metrics": metrics}


def _answer_row(**overrides):
    row = {
        "case_id": "case_a",
        "domain": "validity_effective_date",
        "reasoning_type": "temporal",
        "answerable": True,
        "refused": False,
        "expected_refusal": False,
        "expected_citations": ["LAW::chunk"],
        "actual_citations": ["LAW::chunk"],
        "required_fact_recall": 1.0,
        "citation_recall": 1.0,
        "citation_precision": 1.0,
        "refusal_correct": True,
        "forbidden_claim_rate": 0.0,
        "internal_term_leak": False,
        "failure_buckets": [],
        "meta": {},
    }
    row.update(overrides)
    return row


def _answer_report(rows=None):
    rows = rows or [
        _answer_row(),
        _answer_row(
            case_id="case_refusal",
            domain="traffic_rules",
            reasoning_type="refusal",
            answerable=False,
            refused=True,
            expected_refusal=True,
            expected_citations=[],
            actual_citations=[],
        ),
    ]
    return {"gold_cases": 50, "evaluated_cases": len(rows), "results": rows}


def _redaction_scan(**overrides):
    payload = {"passed": True, "raw_query_violation_count": 0, "forbidden_key_violation_count": 0}
    payload.update(overrides)
    return payload


def _evaluate(scenario=None, issue=None, answer=None, redaction=None, **kwargs):
    return gate.evaluate_regression(
        scenario_report=scenario or _scenario_report(),
        issue_report=issue or _issue_report(),
        answer_report=answer or _answer_report(),
        redaction_scan=redaction or _redaction_scan(),
        min_cases=1,
        **kwargs,
    )


def test_rf2_wp5_regression_gate_passes_clean_wp4_artifacts():
    report = _evaluate()

    assert report["decision"] == gate.PASS_DECISION
    assert all(report["checks"].values())
    assert report["scope"]["promotion_approved"] is False


def test_rf2_wp5_regression_gate_blocks_exact_validity_and_case_regressions():
    report = _evaluate(
        _scenario_report(
            exact_citation_regression_count=1,
            validity_regression_count=1,
            case_level_regression_count=1,
        )
    )

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["checks"]["exact_citation_regression_count_zero"] is False
    assert report["checks"]["validity_regression_count_zero"] is False
    assert report["checks"]["case_level_regression_count_zero"] is False


@pytest.mark.parametrize("metric", gate.ZERO_METRICS)
def test_rf2_wp5_regression_gate_blocks_each_wp4_zero_metric(metric):
    report = _evaluate(_scenario_report(**{metric: 1}))

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["checks"][f"{metric}_zero"] is False


@pytest.mark.parametrize("metric", gate.ISSUE_ZERO_METRICS)
def test_rf2_wp5_regression_gate_blocks_each_issue_zero_metric(metric):
    issue = _issue_report(**{metric: 1})
    issue["decision"] = "rf2_issue_evidence_shadow_blocked"

    report = _evaluate(issue=issue)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["checks"][f"issue_{metric}_zero"] is False


def test_rf2_wp5_regression_gate_blocks_nonpassing_wp4_even_with_clean_metrics():
    scenario = _scenario_report()
    scenario["decision"] = "rf2_answer_gold_needs_parser_work"

    report = _evaluate(scenario)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["checks"]["wp4_answer_gold_passed"] is False


@pytest.mark.parametrize(
    ("metric", "check"),
    [
        ("candidate_required_fact_recall", "candidate_fact_recall_min"),
        ("candidate_citation_recall", "candidate_citation_recall_min"),
        ("candidate_citation_precision", "candidate_citation_precision_min"),
        ("candidate_refusal_accuracy", "candidate_refusal_accuracy_min"),
    ],
)
def test_rf2_wp5_regression_gate_blocks_threshold_drops(metric, check):
    report = _evaluate(_scenario_report(**{metric: 0.99}))

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["checks"][check] is False


def test_rf2_wp5_regression_gate_blocks_hygiene_redaction_and_refusal_regressions():
    scenario = _scenario_report(
        candidate_refusal_accuracy=0.98,
        candidate_forbidden_claim_rate=0.01,
        candidate_internal_term_leak_rate=0.02,
        answer_hygiene_leak_count=1,
        redaction_violation_count=1,
    )
    scenario["checks"]["candidate_payload_redacted"] = False
    report = _evaluate(scenario)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["checks"]["candidate_refusal_accuracy_min"] is False
    assert report["checks"]["forbidden_claim_rate_zero"] is False
    assert report["checks"]["internal_term_leak_rate_zero"] is False
    assert report["checks"]["answer_hygiene_leak_count_zero"] is False
    assert report["checks"]["redaction_violation_count_zero"] is False
    assert report["checks"]["candidate_payload_redacted"] is False


def test_rf2_wp5_regression_gate_blocks_absolute_answer_report_failures():
    answer = _answer_report(
        [
            _answer_row(actual_citations=["WRONG::chunk"]),
            _answer_row(
                case_id="case_validity",
                domain="validity_effective_date",
                reasoning_type="temporal",
                required_fact_recall=0.5,
            ),
            _answer_row(
                case_id="case_refusal",
                domain="traffic_rules",
                reasoning_type="refusal",
                answerable=False,
                refused=False,
                expected_refusal=True,
                actual_citations=["LEAK::chunk"],
                refusal_correct=False,
                failure_buckets=["refusal_miss"],
            ),
        ]
    )

    report = _evaluate(answer=answer)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["checks"]["exact_citation_set_mismatch_zero"] is False
    assert report["checks"]["validity_cases_all_correct"] is False
    assert report["checks"]["refusal_cases_all_clean"] is False
    assert report["checks"]["answer_eval_failure_bucket_zero"] is False


def test_rf2_wp5_regression_gate_blocks_redaction_scan_failures():
    report = _evaluate(redaction=_redaction_scan(passed=False, raw_query_violation_count=1))

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["checks"]["redaction_scan_passed"] is False
    assert report["checks"]["redaction_scan_violation_zero"] is False


def test_rf2_wp5_regression_gate_blocks_latency_and_issue_evidence_regressions():
    scenario = _scenario_report(candidate_latency_p95_ms=600.0, latency_limit_p95_ms=500.0)
    issue = _issue_report(cross_issue_citation_count=1, strict_filter_false_negative_count=1)
    issue["decision"] = "rf2_issue_evidence_shadow_blocked"

    report = _evaluate(scenario, issue)

    assert report["decision"] == gate.BLOCK_DECISION
    assert report["checks"]["latency_within_wp4_limit"] is False
    assert report["checks"]["latency_within_absolute_limit"] is False
    assert report["checks"]["strict_issue_evidence_passed"] is False
    assert report["checks"]["issue_cross_issue_citation_count_zero"] is False
    assert report["checks"]["issue_strict_filter_false_negative_count_zero"] is False


def test_rf2_wp5_regression_gate_invalidates_missing_or_small_artifacts():
    report = gate.evaluate_regression(
        scenario_report={},
        issue_report={},
        answer_report={},
        redaction_scan={},
        scenario_report_path=Path("missing-scenario-report.json"),
        issue_report_path=Path("missing-issue-report.json"),
        answer_report_path=Path("missing-answer-report.json"),
        redaction_scan_path=Path("missing-redaction-scan.json"),
        min_cases=50,
    )

    assert report["decision"] == gate.INVALID_DECISION
    assert report["checks"]["scenario_report_exists"] is False
    assert report["checks"]["issue_report_exists"] is False
    assert report["checks"]["answer_report_exists"] is False
    assert report["checks"]["redaction_scan_exists"] is False
    assert report["checks"]["gold_case_count_min"] is False


def test_rf2_wp5_regression_gate_writes_artifacts(tmp_path):
    report = _evaluate()
    out_dir = tmp_path / "rf2_regression"

    gate.write_artifacts(out_dir, report)

    written = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert written["decision"] == gate.PASS_DECISION
    assert json.loads((out_dir / "metrics.json").read_text(encoding="utf-8"))["gold_cases"] == 50
    assert (out_dir / "failures.jsonl").read_text(encoding="utf-8") == ""
    assert "rf2_regression_gate_pass" in (out_dir / "decision.md").read_text(encoding="utf-8")
