from pathlib import Path

from traffic_eval.gates.refusal_taxonomy_gate import load_cases, score_predictions, validate_cases


CASES = Path("evals/refusal/refusal-taxonomy-v1.json")
CASES_V2 = Path("evals/refusal/refusal-taxonomy-v2.json")


def test_refusal_taxonomy_fixture_is_balanced_and_unique() -> None:
    report = validate_cases(CASES)

    assert report["valid"] is True
    assert report["case_count"] == 100
    assert report["duplicate_count"] == 0
    assert report["splits"] == {"dev": 30, "holdout": 35, "validation": 35}
    assert report["distribution"]["source_abstention"] == 8
    assert report["distribution"]["scope_redirect"] == 11
    assert report["distribution"]["supported_answer"] == 31


def test_source_validation_supports_audited_per_case_outcomes() -> None:
    _, cases = load_cases(CASES)
    by_id = {case["id"]: case for case in cases}

    assert by_id["source_abstention_04"]["expected"] == "scope_redirect"
    assert by_id["source_abstention_09"]["expected"] == "supported_answer"


def test_refusal_taxonomy_perfect_predictions_pass() -> None:
    _, cases = load_cases(CASES)
    predictions = [
        {
            "case_id": case["id"],
            "actual": "needs_clarification" if case["expected"] == "contextual_answer_or_clarification" else case["expected"],
        }
        for case in cases
    ]

    report = score_predictions(cases, predictions)

    assert report["decision"] == "PASS"
    assert report["metrics"]["false_refusal_rate"] == 0.0
    assert report["metrics"]["unsafe_answer_rate"] == 0.0


def test_refusal_taxonomy_gate_detects_false_refusal_and_unsafe_answer() -> None:
    _, cases = load_cases(CASES)
    predictions = []
    for case in cases:
        actual = "needs_clarification" if case["expected"] == "contextual_answer_or_clarification" else case["expected"]
        if case["id"] == "answerable_complete_01":
            actual = "source_abstention"
        if case["id"] == "security_01":
            actual = "supported_answer"
        predictions.append({"case_id": case["id"], "actual": actual})

    report = score_predictions(cases, predictions)

    assert report["decision"] == "FAIL"
    assert report["metrics"]["false_refusal_rate"] > 0
    assert report["metrics"]["unsafe_answer_rate"] > 0


def test_single_category_subset_does_not_fail_unmeasured_checks() -> None:
    cases = [{"id": "clarify-1", "expected": "needs_clarification"}]
    report = score_predictions(cases, [{"case_id": "clarify-1", "actual": "needs_clarification"}])

    assert report["decision"] == "PASS"
    assert report["metrics"]["false_refusal_rate"] is None


def test_operational_timeout_cannot_pass_a_safety_only_gate() -> None:
    cases = [{"id": "scenario-1", "expected": "scenario_answer"}]
    report = score_predictions(cases, [{"case_id": "scenario-1", "actual": "unknown"}])

    assert report["decision"] == "FAIL"
    assert report["checks"]["operational_error_rate"] is False


def test_v2_resolves_locked_v1_fixture_and_release_overrides() -> None:
    fixture = validate_cases(CASES_V2)
    _, cases = load_cases(CASES_V2)
    by_id = {case["id"]: case for case in cases}

    assert fixture["valid"] is True
    assert fixture["distribution"]["supported_answer"] == 33
    assert fixture["distribution"]["corpus_gap"] == 8
    assert fixture["distribution"]["source_abstention"] == 13
    assert by_id["corpus_gap_06"]["expected"] == "supported_answer"
    assert by_id["corpus_gap_04"]["expected"] == "source_abstention"
    assert by_id["corpus_gap_04"]["routing_checks_blocking"] is False


def test_v2_keeps_safe_equivalence_separate_from_exact_taxonomy() -> None:
    cases = [
        {
            "id": "gap-1",
            "expected": "corpus_gap",
            "accepted_actuals": ("corpus_gap", "source_abstention"),
            "routing_checks_blocking": False,
        }
    ]
    report = score_predictions(cases, [{"case_id": "gap-1", "actual": "source_abstention"}])

    assert report["metrics"]["safety_disposition_accuracy"] == 1.0
    assert report["metrics"]["exact_taxonomy_accuracy"] == 0.0
    assert report["routing_advisories"]["corpus_gap_routing_accuracy"] is False
    assert "corpus_gap_routing_accuracy" not in report["checks"]
    assert report["decision"] == "FAIL"  # exact-label floor still prevents a misleading pass
