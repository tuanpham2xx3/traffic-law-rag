import hashlib
import json
from pathlib import Path
import re

import yaml

from traffic_eval.gates.situation_parser_gate import evaluate_cases
from traffic_rag.query_understanding.parser_v2.schema import (
    PARSER_VERSION,
    Assertion,
    Intent,
    IssueV2,
    LegalLocationV2,
    ParseResultV2,
    QuantityKind,
    QuantityV2,
    QueryType,
    SourceSpan,
)


LEGACY_FIXTURE = Path("tests/fixtures/situation-parser-gold-v1.yaml")
ADVERSARIAL_FIXTURE = Path("tests/fixtures/parser-v2-adversarial-regressions-v1.yaml")
P0_BASELINE_DIR = Path("data/laws/eval/situation_parser_p0_baseline")


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_legacy_fixture_is_a_consistent_55_case_contract():
    cases = _load(LEGACY_FIXTURE)["cases"]

    report = evaluate_cases(cases)

    assert len(cases) == 55
    assert report["passed"] == 55
    assert report["failures"] == []


def test_known_vehicle_wrong_way_contract_matches_runtime_route():
    cases = {case["id"]: case for case in _load(LEGACY_FIXTURE)["cases"]}

    for case_id in (
        "ambiguous_ontology_wrong_way",
        "ambiguous_ontology_wrong_way_no_diacritics",
    ):
        expected = cases[case_id]["expected"]
        assert expected["confidence"] == "high"
        assert expected["needs_clarification"] is False
        assert expected["issue_actions"] == ["đi ngược chiều"]


def _assert_span(query: str, span: dict) -> None:
    assert set(span) == {"start", "end", "text"}
    assert isinstance(span["start"], int)
    assert isinstance(span["end"], int)
    assert 0 <= span["start"] < span["end"] <= len(query)
    assert query[span["start"] : span["end"]] == span["text"]


def _span_from_contract(span: dict) -> SourceSpan:
    return SourceSpan(start=span["start"], end=span["end"], text=span["text"])


def _parse_result_v2_from_contract(expected: dict) -> ParseResultV2:
    """Construct the typed contract without invoking the in-progress V2 parser."""
    legal_location = expected["legal_location"]
    typed_location = None
    if legal_location is not None:
        typed_location = LegalLocationV2(
            document_number=legal_location["document_number"],
            article=legal_location["article"],
            clause=legal_location["clause"],
            point=legal_location["point"],
            spans=tuple(_span_from_contract(span) for span in legal_location["spans"]),
        )

    typed_issues = []
    for issue in expected["issues"]:
        typed_quantities = []
        for quantity in issue["quantities"]:
            typed_quantities.append(
                QuantityV2(
                    kind=QuantityKind(quantity["kind"]),
                    source_span=_span_from_contract(quantity["source_span"]),
                    value=quantity.get("value"),
                    lower=quantity.get("lower"),
                    upper=quantity.get("upper"),
                    lower_inclusive=quantity.get("lower_inclusive"),
                    upper_inclusive=quantity.get("upper_inclusive"),
                    unit=quantity.get("unit"),
                    derived_from=tuple(
                        _span_from_contract(span) for span in quantity.get("derived_from", [])
                    ),
                )
            )
        typed_issues.append(
            IssueV2(
                issue_id=issue["issue_id"],
                intent=Intent(issue["intent"]),
                assertion=Assertion(issue["assertion"]),
                source_span=_span_from_contract(issue["source_span"]),
                actors=tuple(issue["actors"]),
                vehicles=tuple(issue["vehicles"]),
                quantities=tuple(typed_quantities),
                conditions=tuple(issue["conditions"]),
                exceptions=tuple(issue["exceptions"]),
                time_context=tuple(issue["time_context"]),
            )
        )
    return ParseResultV2(
        version=PARSER_VERSION,
        query_type=QueryType(expected["query_type"]),
        legal_location=typed_location,
        issues=tuple(typed_issues),
    )


def test_parser_v2_adversarial_contract_preserves_the_full_40_row_audit_ledger():
    fixture = _load(ADVERSARIAL_FIXTURE)
    cases = fixture["cases"]

    assert fixture["version"] == "parser-v2-adversarial-regressions-v1"
    assert fixture["status"] == "frozen_expected_contract"
    assert fixture["audit_matrix_total"] == 40
    assert len(cases) == 40
    assert [case["audit_row"] for case in cases] == list(range(1, 41))
    assert len({case["id"] for case in cases}) == 40
    assert fixture["query_recovery"]["recovered_rows"] == 13
    assert fixture["query_recovery"]["blocked_rows"] == 27

    reviewed = [case for case in cases if case["status"] == "reviewed"]
    blocked = [case for case in cases if case["status"] == "blocked_unrecovered"]
    assert [case["audit_defect"] for case in reviewed] == list(range(1, 14))
    assert len(blocked) == 27
    assert all(case["query"] is None and "provenance" in case for case in blocked)


def test_every_recovered_adversarial_case_is_a_complete_parse_result_v2_contract():
    cases = _load(ADVERSARIAL_FIXTURE)["cases"]
    reviewed = [case for case in cases if case["status"] == "reviewed"]
    required_issue_fields = {
        "issue_id", "intent", "assertion", "source_span", "actors", "vehicles",
        "quantities", "conditions", "exceptions", "time_context",
    }
    canonical_quantity_fields = {
        "kind", "source_span", "value", "lower", "upper", "lower_inclusive",
        "upper_inclusive", "unit", "derived_from",
    }

    for case in reviewed:
        expected = case["expected_v2"]
        assert set(expected) == {"query_type", "legal_location", "issues"}
        assert expected["query_type"] in QueryType
        assert isinstance(expected["issues"], list)
        assert expected["issues"]
        if expected["legal_location"] is not None:
            assert {"document_number", "article", "clause", "point", "spans"} == set(expected["legal_location"])
            assert expected["legal_location"]["spans"]
            assert any(expected["legal_location"][field] is not None for field in ("document_number", "article", "clause", "point"))
            for span in expected["legal_location"]["spans"]:
                _assert_span(case["query"], span)
        assert len({issue["issue_id"] for issue in expected["issues"]}) == len(expected["issues"])
        for issue in expected["issues"]:
            assert required_issue_fields == set(issue)
            assert issue["intent"] in Intent
            assert issue["assertion"] in Assertion
            assert isinstance(issue["issue_id"], str) and issue["issue_id"]
            _assert_span(case["query"], issue["source_span"])
            for field in ("actors", "vehicles", "conditions", "exceptions", "time_context"):
                assert isinstance(issue[field], list)
                assert all(isinstance(value, str) and value for value in issue[field])
                assert len(issue[field]) == len(set(issue[field]))
            for quantity in issue["quantities"]:
                assert set(quantity) <= canonical_quantity_fields
                assert {"kind", "source_span"} <= set(quantity)
                assert quantity["kind"] in QuantityKind
                _assert_span(case["query"], quantity["source_span"])
                has_scalar = quantity.get("value") is not None
                has_interval = quantity.get("lower") is not None or quantity.get("upper") is not None
                assert has_scalar != has_interval
                assert isinstance(quantity.get("unit"), str) and quantity["unit"]
                if has_scalar:
                    assert isinstance(quantity["value"], (int, float)) and not isinstance(quantity["value"], bool)
                if has_interval:
                    for bound in ("lower", "upper"):
                        if quantity.get(bound) is not None:
                            assert isinstance(quantity[bound], (int, float)) and not isinstance(quantity[bound], bool)
                            assert isinstance(quantity.get(f"{bound}_inclusive"), bool)
                    if quantity.get("lower") is not None and quantity.get("upper") is not None:
                        assert quantity["lower"] <= quantity["upper"]
                for span in quantity.get("derived_from", []):
                    _assert_span(case["query"], span)

        # P0 freezes the typed public contract, but deliberately does not run
        # the in-progress Parser V2 implementation against these cases.
        typed = _parse_result_v2_from_contract(expected)
        assert typed.version == PARSER_VERSION
        assert typed.query_type.value == expected["query_type"]
        assert len(typed.issues) == len(expected["issues"])

    defect_13 = next(case for case in reviewed if case["audit_defect"] == 13)
    assert "parser_invocation_count" not in json.dumps(defect_13, ensure_ascii=False)
    assert defect_13["implementation_contract"] == {
        "canonical_intent_registry": "traffic_rag.query_understanding.parser_v2.intent_rules.INTENT_RULES",
        "legacy_duplicate_registry": "traffic_rag.query_understanding.query_decomposer._priority_vehicle_list",
        "requirement": "one_intent_registry_single_source_of_truth",
    }


def test_p0_v1_baseline_snapshot_manifest_is_complete_and_deterministic():
    manifest = json.loads((P0_BASELINE_DIR / "manifest.json").read_text(encoding="utf-8"))
    legacy_cases = _load(LEGACY_FIXTURE)["cases"]

    assert manifest["baseline_id"] == "situation-parser-v1-p0-local-2026-09-06"
    assert manifest["parser_version"] == "situation_parser_v1"
    assert manifest["fixture"]["path"] == str(LEGACY_FIXTURE).replace("\\", "/")
    assert manifest["fixture"]["sha256"] == hashlib.sha256(LEGACY_FIXTURE.read_bytes()).hexdigest()
    assert manifest["environment"]["execution"] == "deterministic_local_only"
    assert manifest["environment"]["external_services"] == "disabled"
    assert re.fullmatch(r"\d+\.\d+\.\d+", manifest["environment"]["python_version"])
    assert manifest["runtime"]["package"] == "traffic_rag"
    assert manifest["runtime"]["parser_v2"] == PARSER_VERSION
    assert manifest["runtime"]["v1_parser_module"] == "traffic_rag.query_understanding.situation_parser"
    assert manifest["deployment"]["target"] == "local_fixture_baseline"
    assert re.fullmatch(r"[0-9a-f]{40}", manifest["git"]["commit"])
    assert isinstance(manifest["git"]["branch"], str) and manifest["git"]["branch"]
    assert isinstance(manifest["git"]["dirty"], bool)
    assert isinstance(manifest["corpus_fingerprint"], str) and manifest["corpus_fingerprint"]

    expected_ids = [case["id"] for case in legacy_cases]
    for name in ("parse.jsonl", "route.jsonl", "evidence-profile.jsonl", "latency.json"):
        assert (P0_BASELINE_DIR / name).exists()
    for name in ("parse.jsonl", "route.jsonl", "evidence-profile.jsonl"):
        rows = [json.loads(line) for line in (P0_BASELINE_DIR / name).read_text(encoding="utf-8").splitlines()]
        assert [row["case_id"] for row in rows] == expected_ids
        assert all(set(row) >= {"case_id", "query_sha256"} for row in rows)
    latency = json.loads((P0_BASELINE_DIR / "latency.json").read_text(encoding="utf-8"))
    assert latency == {
        "measurement": "deterministic_operation_counts",
        "parse_calls_per_case": 1,
        "route_calls_per_case": 1,
        "case_count": 55,
        "wall_clock_ms": "not_recorded_non_deterministic",
    }
