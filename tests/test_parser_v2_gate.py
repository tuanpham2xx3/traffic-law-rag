from __future__ import annotations

import json
from pathlib import Path

from traffic_eval.gates import parser_v2_gate as gate
from traffic_rag.query_understanding.parser_v2.schema import (
    Assertion,
    Intent,
    IssueV2,
    ParseResultV2,
    QueryType,
    SourceSpan,
)


def _issue(*, intent: str = "speeding", actor: str = "driver", quantity: dict | None = None) -> dict:
    issue = {
        "intent": intent,
        "assertion": "occurred",
        "actors": [actor],
        "vehicles": ["car"],
        "conditions": [],
        "exceptions": [],
        "time_context": [],
        "source_span": {"start": 0, "end": 5, "text": "speed"},
    }
    if quantity is not None:
        issue["quantities"] = [quantity]
    else:
        issue["quantities"] = []
    return issue


def _case(case_id: str, *, query: str = "speed law", expected: dict | None = None, status: str = "reviewed") -> dict:
    contract = {
        "query_type": "natural",
        "issues": [_issue()],
        "route": "direct",
        "clarification_slots": [],
        "missing_slots": [],
        "legal_location": None,
    }
    if expected is not None:
        contract.update(expected)
    return {
        "id": case_id,
        "query": query,
        "status": status,
        "expected": contract,
    }


def _parser_from_expected(case: dict):
    expected = case["expected"]

    def parse(_: str) -> dict:
        return {
            "version": "test",
            "query_type": expected["query_type"],
            "issues": expected["issues"],
            "route": expected["route"],
            "clarification_slots": expected.get("clarification_slots", []),
        }

    return parse


def test_fixture_schema_requires_complete_issue_contract() -> None:
    """Break caught: accepting an incomplete fixture as promotion-ready data."""
    incomplete = _case("missing-contract")
    del incomplete["expected"]["issues"][0]["vehicles"]

    report = gate.evaluate(
        {"dev": [incomplete], "validation": [], "adversarial": [], "metamorphic": []},
        _parser_from_expected(incomplete),
        repeat_runs=20,
        min_counts={"dev": 1, "validation": 0, "adversarial": 0, "metamorphic": 0},
        promotion_evidence=_promotion_evidence(),
    )

    assert report["decision"] == "BLOCKED_DATA"
    assert "dev:missing-contract:missing_issue_vehicles" in report["data_problems"]


def test_exact_citation_that_opens_normally_is_a_hard_regression() -> None:
    """Break caught: exact-citation traffic bypassing the dedicated citation route."""
    case = _case("citation", expected={
        "query_type": "exact_citation",
        "issues": [],
        "route": "bypass",
        "clarification_slots": [],
    })

    report = gate.evaluate(
        {"dev": [case], "validation": [], "adversarial": [], "metamorphic": []},
        lambda _: {"query_type": "exact_citation", "issues": [], "route": "direct", "clarification_slots": []},
        repeat_runs=20,
        min_counts={"dev": 1, "validation": 0, "adversarial": 0, "metamorphic": 0},
        promotion_evidence=_promotion_evidence(),
    )

    assert report["hard_gates"]["exact_citation_regression_zero"] is False
    assert report["decision"] == "FAIL"


def test_quantity_operator_is_part_of_slot_binding() -> None:
    """Break caught: treating semantically different numeric comparators as the same slot."""
    expected_quantity = {
        "kind": "speed_excess", "lower": 20, "upper": 35,
        "lower_inclusive": False, "upper_inclusive": True, "unit": "km/h",
        "source_span": {"start": 0, "end": 19, "text": "speed 20 to 35 km/h"},
    }
    actual_quantity = {**expected_quantity, "lower_inclusive": True}
    case = _case("operator", query="speed 20 to 35 km/h", expected={
        "query_type": "natural", "issues": [_issue(quantity=expected_quantity)],
        "route": "direct", "clarification_slots": [],
    })

    report = gate.evaluate(
        {"dev": [case], "validation": [], "adversarial": [], "metamorphic": []},
        lambda _: {"query_type": "natural", "issues": [_issue(quantity=actual_quantity)], "route": "direct", "clarification_slots": []},
        repeat_runs=20,
        min_counts={"dev": 1, "validation": 0, "adversarial": 0, "metamorphic": 0},
        promotion_evidence=_promotion_evidence(),
    )

    assert report["scorecard"]["overall"]["slot_binding_f1"] < 1.0


def test_numeric_scoring_treats_integer_and_float_encodings_as_equal() -> None:
    expected_quantity = {
        "kind": "speed_excess", "value": 20, "unit": "km/h",
        "source_span": {"start": 6, "end": 13, "text": "20 km/h"},
    }
    actual_quantity = {**expected_quantity, "value": 20.0}
    case = _case("numeric-encoding", query="speed 20 km/h", expected={"issues": [_issue(quantity=expected_quantity)]})

    report = gate.evaluate(
        {"dev": [case], "validation": [], "adversarial": [], "metamorphic": []},
        lambda _: {"query_type": "natural", "issues": [_issue(quantity=actual_quantity)], "route": "direct"},
        repeat_runs=20,
        min_counts={"dev": 1, "validation": 0, "adversarial": 0, "metamorphic": 0},
        promotion_evidence=_promotion_evidence(),
    )

    assert report["scorecard"]["overall"]["numeric_exact_accuracy"] == 1.0


def test_intent_score_uses_macro_f1_not_high_frequency_micro_f1() -> None:
    """Break caught: a common intent masking complete failure on a supported family."""
    cases = [
        _case("speed-1", query="speed-1"),
        _case("speed-2", query="speed-2"),
        _case("alcohol", query="alcohol", expected={
            "query_type": "natural", "issues": [{**_issue(intent="alcohol"), "source_span": {"start": 0, "end": 5, "text": "alcoh"}}],
            "route": "direct", "clarification_slots": [],
        }),
    ]

    report = gate.evaluate(
        {"dev": cases, "validation": [], "adversarial": [], "metamorphic": []},
        lambda query: {
            "query_type": "natural",
            "issues": [_issue()] if query.startswith("speed") else [],
            "route": "direct", "clarification_slots": [],
        },
        repeat_runs=20,
        min_counts={"dev": 3, "validation": 0, "adversarial": 0, "metamorphic": 0},
        promotion_evidence=_promotion_evidence(),
    )

    assert report["scorecard"]["overall"]["intent_macro_f1"] == 0.5


def test_source_span_requires_half_iou_with_the_expected_clause() -> None:
    """Break caught: accepting a valid but wrong source clause as evidence."""
    expected = _issue()
    expected["source_span"] = {"start": 0, "end": 8, "text": "abcdefgh"}
    actual = _issue()
    actual["source_span"] = {"start": 4, "end": 10, "text": "efghij"}
    case = _case("span", query="abcdefghij", expected={
        "query_type": "natural", "issues": [expected], "route": "direct", "clarification_slots": [],
    })

    report = gate.evaluate(
        {"dev": [case], "validation": [], "adversarial": [], "metamorphic": []},
        lambda _: {"query_type": "natural", "issues": [actual], "route": "direct", "clarification_slots": []},
        repeat_runs=20,
        min_counts={"dev": 1, "validation": 0, "adversarial": 0, "metamorphic": 0},
        promotion_evidence=_promotion_evidence(),
    )

    assert report["scorecard"]["overall"]["counts"]["span_correct"] == 0


def test_dataclass_and_enum_parser_output_is_machine_serializable() -> None:
    """Break caught: parser dataclasses or enums leaking non-JSON values into artifacts."""
    case = _case("dataclass", query="speed law")
    parsed = ParseResultV2(
        version="test",
        query_type=QueryType.NATURAL,
        legal_location=None,
        issues=(IssueV2(
            issue_id="issue_1", intent=Intent.SPEEDING, assertion=Assertion.OCCURRED,
            source_span=SourceSpan(0, 5, "speed"), actors=("driver",), vehicles=("car",),
        ),),
    )

    report = gate.evaluate(
        {"dev": [case], "validation": [], "adversarial": [], "metamorphic": []},
        lambda _: parsed,
        repeat_runs=20,
        min_counts={"dev": 1, "validation": 0, "adversarial": 0, "metamorphic": 0},
        promotion_evidence=_promotion_evidence(),
    )

    actual = report["rows"][0]["actual"]
    assert actual["query_type"] == "natural"
    assert actual["issues"][0]["intent"] == "speeding"
    json.dumps(report, ensure_ascii=False)


def test_optimal_issue_matching_does_not_fall_back_to_greedy_above_sixteen_predictions() -> None:
    """Break caught: a greedy pairing mis-scores a multi-issue parser result."""
    expected = [
        {"intent": "speeding", "assertion": "occurred", "actors": ["driver"], "vehicles": [], "quantities": []},
        {"intent": "speeding", "assertion": "occurred", "actors": ["driver", "owner"], "vehicles": [], "quantities": []},
    ]
    actual = [
        {"intent": "speeding", "assertion": "occurred", "actors": ["driver", "owner"], "vehicles": [], "quantities": []},
        {"intent": "speeding", "assertion": "occurred", "actors": [], "vehicles": [], "quantities": []},
    ] + [{"intent": "other", "assertion": "unknown", "actors": [], "vehicles": [], "quantities": []} for _ in range(15)]

    assert gate._optimal_pairs(expected, actual) == [(0, 1), (1, 0)]


def test_seed_fixture_run_is_blocked_and_artifacts_redact_raw_queries(tmp_path: Path) -> None:
    """Break caught: a seed-only run passing, or telemetry retaining raw queries."""
    paths = {
        "dev": Path("evals/parser_v2/dev.yaml"),
        "validation": Path("evals/parser_v2/validation.yaml"),
        "adversarial": Path("evals/parser_v2/adversarial-negative.yaml"),
        "metamorphic": Path("evals/parser_v2/metamorphic.yaml"),
    }
    datasets = {name: gate.load_fixture(path, name) for name, path in paths.items()}
    report = gate.evaluate(
        datasets,
        lambda query: {
            "query_type": "natural", "issues": [], "route": "direct",
            "global_context": {"normalized_text": query},
        },
        repeat_runs=1,
    )
    assert report["decision"] == "BLOCKED_DATA"

    out_dir = tmp_path / "artifacts"
    gate.write_artifacts(report, out_dir, paths)
    required = {
        "manifest.json", "scorecard.json", "summary.md", "rows.jsonl", "failures.jsonl",
        "confusion-matrix.json", "per-intent-metrics.json", "slot-metrics.json",
        "metamorphic-results.jsonl", "differential-v1-v2.jsonl", "latency.json", "decision.json",
    }
    assert {path.name for path in out_dir.iterdir()} == required
    rows = (out_dir / "rows.jsonl").read_text(encoding="utf-8")
    assert "speed law" not in rows
    assert "Điều 6 Nghị định 100/2019/NĐ-CP quy định gì?" not in rows
    assert "query_sha256" in rows
    assert json.loads((out_dir / "decision.json").read_text(encoding="utf-8"))["decision"] == "BLOCKED_DATA"


def test_cli_ci_is_nonzero_when_seed_data_is_blocked(tmp_path: Path) -> None:
    """Break caught: CI accepting a non-PASS parser evaluation decision."""
    assert gate.main(["--ci", "--repeat-runs", "1", "--out-root", str(tmp_path), "--run-id", "seed"]) == 1


def _promotion_evidence(*, sealed_score: float = 90.0, differential: object = {"all": -0.01}) -> dict:
    return {"legacy": {"passed": 55, "total": 55}, "sealed_score": sealed_score, "v1_differential": differential}


def test_promotion_pass_requires_legacy_sealed_and_v1_differential_evidence() -> None:
    """Break caught: a promotion PASS without all separately required evidence."""
    case = _case("promotion-dev")
    validation_case = _case("promotion-validation")
    datasets = {"dev": [case], "validation": [validation_case], "adversarial": [], "metamorphic": []}
    parser = _parser_from_expected(case)
    kwargs = {"repeat_runs": 20, "min_counts": {"dev": 1, "validation": 1, "adversarial": 0, "metamorphic": 0}}

    assert gate.evaluate(datasets, parser, **kwargs)["decision"] == "BLOCKED_DATA"
    assert gate.evaluate(datasets, parser, promotion_evidence=_promotion_evidence(sealed_score=89.9), **kwargs)["decision"] == "FAIL"
    assert gate.evaluate(datasets, parser, promotion_evidence=_promotion_evidence(differential="not_run"), **kwargs)["decision"] == "BLOCKED_DATA"
    assert gate.evaluate(datasets, parser, promotion_evidence=_promotion_evidence(), **kwargs)["decision"] == "PASS"


def test_required_issue_and_numeric_spans_are_gated_from_expected_denominators() -> None:
    """Break caught: omitted parser spans escaping score and hard-gate failure."""
    quantity = {"kind": "speed_excess", "value": 20, "unit": "km/h", "operator": "exact", "source_span": {"start": 6, "end": 13, "text": "20 km/h"}}
    expected = _case("spans", query="speed 20 km/h", expected={"query_type": "natural", "issues": [_issue(quantity=quantity)], "route": "direct", "clarification_slots": [], "missing_slots": [], "legal_location": None})
    actual = _issue(quantity={k: v for k, v in quantity.items() if k != "source_span"})
    actual.pop("source_span")
    report = gate.evaluate({"dev": [expected], "validation": [], "adversarial": [], "metamorphic": []}, lambda _: {"query_type": "natural", "issues": [actual], "route": "direct"}, repeat_runs=20, min_counts={"dev": 1, "validation": 0, "adversarial": 0, "metamorphic": 0}, promotion_evidence=_promotion_evidence())
    assert report["slot_metrics"]["span_expected"] == 1
    assert report["slot_metrics"]["numeric_span_expected"] == 1
    assert report["hard_gates"]["issue_source_spans"] is False
    assert report["hard_gates"]["numeric_source_spans"] is False


def test_binding_scoring_keeps_slots_attached_to_their_matched_source_issue() -> None:
    """Break caught: a global slot bag accepting actor swaps across source clauses."""
    first, second = _issue(actor="driver"), _issue(actor="owner")
    first["source_span"], second["source_span"] = {"start": 0, "end": 5, "text": "alpha"}, {"start": 6, "end": 10, "text": "beta"}
    actual_first, actual_second = _issue(actor="owner"), _issue(actor="driver")
    actual_first["source_span"], actual_second["source_span"] = first["source_span"], second["source_span"]
    case = _case("bound", query="alpha beta", expected={"query_type": "natural", "issues": [first, second], "route": "direct", "clarification_slots": [], "missing_slots": [], "legal_location": None})
    report = gate.evaluate({"dev": [case], "validation": [], "adversarial": [], "metamorphic": []}, lambda _: {"query_type": "natural", "issues": [actual_first, actual_second], "route": "direct"}, repeat_runs=20, min_counts={"dev": 1, "validation": 0, "adversarial": 0, "metamorphic": 0}, promotion_evidence=_promotion_evidence())
    assert report["scorecard"]["overall"]["slot_binding_f1"] < 1.0


def test_malformed_data_safety_and_recursive_artifact_redaction(tmp_path: Path) -> None:
    """Break caught: malformed data crashes, safety defects vanish, or raw spans leak."""
    malformed = {"id": "bad", "query": "raw secret query"}
    blocked = gate.evaluate({"dev": [malformed], "validation": [], "adversarial": [], "metamorphic": []}, lambda _: {}, repeat_runs=20, min_counts={"dev": 1, "validation": 0, "adversarial": 0, "metamorphic": 0})
    assert blocked["decision"] == "BLOCKED_DATA" and blocked["rows"] == []

    validity = _case("validity", query="raw secret query", expected={"query_type": "validity", "issues": [], "route": "direct", "clarification_slots": [], "missing_slots": [], "legal_location": None})
    report = gate.evaluate({"dev": [validity], "validation": [], "adversarial": [], "metamorphic": []}, lambda query: {"query_type": "natural", "issues": [], "route": "direct", "nested": {"query": query, "source_span": {"text": query}}}, repeat_runs=20, min_counts={"dev": 1, "validation": 0, "adversarial": 0, "metamorphic": 0}, promotion_evidence=_promotion_evidence())
    assert "validity_regression" in report["rows"][0]["failures"]
    assert report["rows"][0]["safety_critical"] is True
    gate.write_artifacts(report, tmp_path / "artifacts", {})
    serialized = "".join(path.read_text(encoding="utf-8") for path in (tmp_path / "artifacts").glob("*.json*"))
    assert "raw secret query" not in serialized and '"text"' not in serialized


def test_contract_defaults_duplicate_seed_and_determinism_requirements(tmp_path: Path) -> None:
    """Break caught: changing promotion constants, duplicates, seed status, or 20-run proof."""
    assert gate.WEIGHTS == {"intent_issue": 25.0, "slot_binding": 25.0, "route": 20.0, "clarification": 10.0, "polarity_exception": 10.0, "metamorphic": 5.0, "determinism_latency": 5.0}
    assert gate.DEFAULT_MIN_COUNTS == {"dev": 300, "validation": 150, "adversarial": 100, "metamorphic": 1}
    case = _case("same")
    duplicate = gate.evaluate({"dev": [case, case], "validation": [], "adversarial": [], "metamorphic": []}, _parser_from_expected(case), repeat_runs=20, min_counts={"dev": 2, "validation": 0, "adversarial": 0, "metamorphic": 0})
    assert duplicate["decision"] == "BLOCKED_DATA" and "duplicate_id:same" in duplicate["data_problems"]
    insufficient = gate.evaluate({"dev": [case], "validation": [], "adversarial": [], "metamorphic": []}, _parser_from_expected(case), repeat_runs=1, min_counts={"dev": 1, "validation": 0, "adversarial": 0, "metamorphic": 0}, promotion_evidence=_promotion_evidence())
    assert insufficient["decision"] == "BLOCKED_DATA"
    fixture = tmp_path / "seed.yaml"
    fixture.write_text("fixture_status: seed_only\ncases:\n  - id: inherited\n    status: reviewed\n    query: speed law\n    expected:\n      query_type: natural\n      route: direct\n      clarification_slots: []\n      missing_slots: []\n      legal_location: null\n      issues: []\n", encoding="utf-8")
    assert gate.load_fixture(fixture, "dev")[0]["status"] == "seed_only"
