import json
from pathlib import Path

import yaml

from traffic_eval.gates import rf2_scenario_answer_gold_gate as gate
from traffic_eval.gates import rf2_issue_evidence_gate


def _case(case_id: str, group: str = "group_a"):
    return {
        "id": case_id,
        "status": "frozen",
        "split": "dev",
        "taxonomy_group": group,
        "domain": "sanctions",
        "reasoning_type": "single_hop",
        "question": f"RAW QUESTION {case_id}",
        "answerable": True,
        "expected_citations": [f"{case_id}::chunk"],
        "issues": [
            {
                "issue_id": "issue_1",
                "vehicle_type": "motorcycle",
                "actor_role": "driver",
                "expected_route_decision": "scenario_decomposed",
            }
        ],
        "answer_units": [{"unit_id": "unit_1", "issue_id": "issue_1", "required_text": "fact text"}],
    }


def _row(case, fact: float, citation: float | None = None, *, leak=False, refused_correct=True):
    citation = fact if citation is None else citation
    chunk = case["expected_citations"][0]
    return {
        "case_id": case["id"],
        "domain": case["domain"],
        "reasoning_type": case["reasoning_type"],
        "required_fact_recall": fact,
        "forbidden_claim_rate": 0.0,
        "citation_recall": citation,
        "citation_precision": 1.0,
        "refusal_correct": refused_correct,
        "expected_citations": [chunk],
        "actual_citations": [chunk],
        "internal_term_leak": leak,
        "failure_buckets": ["internal_term_leak"] if leak else [],
    }


def _report(rows):
    by_reasoning = {}
    by_domain = {}
    for row in rows:
        by_reasoning.setdefault(row["reasoning_type"], []).append(row)
        by_domain.setdefault(row["domain"], []).append(row)
    return {
        "gold_cases": len(rows),
        "evaluated_cases": len(rows),
        "missing_response_ids": [],
        "overall": gate._summarize_eval_rows(rows),
        "by_domain": {key: gate._summarize_eval_rows(value) for key, value in by_domain.items()},
        "by_reasoning_type": {key: gate._summarize_eval_rows(value) for key, value in by_reasoning.items()},
        "results": rows,
    }


def _response(case, *, latency=10.0, retriever=gate.CANDIDATE, extra_meta=None):
    meta = {
        "retriever": retriever,
        "latency_ms": latency,
        "scenario_route": {"decision": "scenario_decomposed"},
    }
    if extra_meta:
        meta.update(extra_meta)
    return {
        "id": case["id"],
        "answer": "fact text",
        "citations": list(case["expected_citations"]),
        "refused": False,
        "meta": meta,
    }


def _issue_report(**metrics):
    base_metrics = {
        "unsupported_issue_answer_count": 0,
        "strict_filter_false_negative_count": 0,
        "strict_filter_false_negative_rate": 0.0,
        "cross_issue_citation_count": 0,
        "route_mismatch_count": 0,
    }
    base_metrics.update(metrics)
    decision = (
        rf2_issue_evidence_gate.PASS_DECISION
        if not any(base_metrics.values())
        else rf2_issue_evidence_gate.BLOCK_DECISION
    )
    return {"decision": decision, "metrics": base_metrics, "issues": []}


def _paths(tmp_path):
    gold = tmp_path / "gold.yaml"
    chunks = tmp_path / "chunks.jsonl"
    gold.write_text("cases: []\n", encoding="utf-8")
    chunks.write_text("", encoding="utf-8")
    return [gold], chunks


def _write_gold(path: Path, cases):
    path.write_text(yaml.safe_dump({"cases": cases}, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _write_jsonl(path: Path, rows):
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows) + "\n", encoding="utf-8")


def _evaluate(tmp_path, control_rows, candidate_rows, cases=None, candidate_responses=None, issue_report=None, **kwargs):
    cases = cases or [_case("case_a", "group_a"), _case("case_b", "group_b")]
    gold_paths, chunks_path = _paths(tmp_path)
    control_responses = [_response(case, retriever=gate.CONTROL) for case in cases]
    candidate_responses = candidate_responses or [_response(case) for case in cases]
    return gate.evaluate_runs(
        cases=cases,
        gold_paths=gold_paths,
        chunks_path=chunks_path,
        control_report=_report(control_rows),
        candidate_report=_report(candidate_rows),
        control_responses=control_responses,
        candidate_responses=candidate_responses,
        issue_evidence_report=issue_report or _issue_report(),
        min_cases=1,
        **kwargs,
    )


def test_wp4_passes_clean_candidate_with_margin(tmp_path):
    cases = [_case("case_a", "group_a"), _case("case_b", "group_b")]
    control = [_row(cases[0], 0.8), _row(cases[1], 0.8)]
    candidate = [_row(cases[0], 0.9), _row(cases[1], 0.9)]

    report = _evaluate(tmp_path, control, candidate, cases=cases)

    assert report["decision"] == gate.PASS_DECISION
    assert report["checks"]["taxonomy_group_margin_passed"] is True
    assert report["metrics"]["group_level_regression_count"] == 0


def test_wp4_blocks_group_level_regression_even_when_aggregate_passes(tmp_path):
    cases = [_case("case_a", "group_a"), _case("case_b", "group_b")]
    control = [_row(cases[0], 0.2), _row(cases[1], 0.8)]
    candidate = [_row(cases[0], 1.0), _row(cases[1], 0.7)]

    report = _evaluate(tmp_path, control, candidate, cases=cases)

    assert report["decision"] == gate.RETRIEVAL_DECISION
    assert report["checks"]["taxonomy_group_margin_passed"] is False
    assert report["metrics"]["group_level_regression_count"] >= 1
    assert any(row["group"] == "group_b" for row in report["group_failures"])


def test_wp4_enforces_high_control_margin_rule(tmp_path):
    cases = [_case("case_a", "group_a")]
    control = [_row(cases[0], 1.0)]
    candidate = [_row(cases[0], 0.99)]

    report = _evaluate(tmp_path, control, candidate, cases=cases)

    assert report["decision"] == gate.RETRIEVAL_DECISION
    assert report["checks"]["overall_fact_margin_passed"] is False
    assert report["metrics"]["high_control_margin_violation_count"] >= 1


def test_wp4_blocks_duplicate_or_extra_candidate_response(tmp_path):
    cases = [_case("case_a", "group_a"), _case("case_b", "group_b")]
    control = [_row(cases[0], 0.8), _row(cases[1], 0.8)]
    candidate = [_row(cases[0], 0.9), _row(cases[1], 0.9)]
    duplicated = [_response(cases[0]), _response(cases[0]), _response(cases[1]), {"id": "extra", "meta": {"retriever": gate.CANDIDATE}}]

    report = _evaluate(tmp_path, control, candidate, cases=cases, candidate_responses=duplicated)

    assert report["decision"] == gate.INVALID_DECISION
    assert report["checks"]["response_cardinality_passed"] is False
    assert report["metrics"]["response_cardinality_issue_count"] == 2


def test_wp4_blocks_payload_redaction_leak_and_writes_sanitized_artifacts(tmp_path):
    cases = [_case("case_a", "group_a")]
    control = [_row(cases[0], 0.8)]
    candidate = [_row(cases[0], 0.9)]
    responses = [_response(cases[0], extra_meta={"raw_query": cases[0]["question"]})]

    report = _evaluate(tmp_path, control, candidate, cases=cases, candidate_responses=responses)
    out_dir = tmp_path / "out"
    gate.write_artifacts(out_dir, report, raw_queries=[cases[0]["question"]])
    artifact_text = "\n".join(path.read_text(encoding="utf-8") for path in out_dir.rglob("*") if path.is_file())

    assert report["decision"] == gate.INVALID_DECISION
    assert report["checks"]["candidate_payload_redacted"] is False
    assert cases[0]["question"] not in artifact_text
    assert '"raw_query"' not in artifact_text
    assert json.loads((out_dir / "report.json").read_text(encoding="utf-8"))["decision"] == gate.INVALID_DECISION


def test_wp4_blocks_latency_regression_with_quality_tied(tmp_path):
    cases = [_case("case_a", "group_a")]
    control = [_row(cases[0], 1.0)]
    candidate = [_row(cases[0], 1.0)]
    responses = [_response(cases[0], latency=100.0)]

    report = _evaluate(
        tmp_path,
        control,
        candidate,
        cases=cases,
        candidate_responses=responses,
        latency_floor_ms=50.0,
        latency_multiplier=1.5,
    )

    assert report["decision"] != gate.PASS_DECISION
    assert report["checks"]["latency_regression_passed"] is False


def test_wp4_blocks_issue_evidence_false_negative(tmp_path):
    cases = [_case("case_a", "group_a")]
    control = [_row(cases[0], 1.0)]
    candidate = [_row(cases[0], 1.0)]

    report = _evaluate(
        tmp_path,
        control,
        candidate,
        cases=cases,
        issue_report=_issue_report(strict_filter_false_negative_count=1, strict_filter_false_negative_rate=1.0),
    )

    assert report["decision"] == gate.EVIDENCE_DECISION
    assert report["checks"]["issue_evidence_shadow_passed"] is False
    assert report["metrics"]["strict_filter_false_negative_count"] == 1


def test_wp4_blocks_unsupported_issue_answer(tmp_path):
    cases = [_case("case_a", "group_a")]
    control = [_row(cases[0], 1.0)]
    candidate = [_row(cases[0], 1.0)]

    report = _evaluate(tmp_path, control, candidate, cases=cases, issue_report=_issue_report(unsupported_issue_answer_count=1))

    assert report["decision"] == gate.EVIDENCE_DECISION
    assert report["checks"]["unsupported_issue_answer_zero"] is False


def test_wp4_blocks_case_regression_when_control_pass_candidate_fails(tmp_path):
    cases = [_case("case_a", "group_a"), _case("case_b", "group_b")]
    control = [_row(cases[0], 1.0), _row(cases[1], 0.2)]
    candidate = [_row(cases[0], 0.5), _row(cases[1], 1.0)]

    report = _evaluate(tmp_path, control, candidate, cases=cases)

    assert report["decision"] == gate.RETRIEVAL_DECISION
    assert report["checks"]["case_level_regression_zero"] is False
    assert report["metrics"]["case_level_regression_count"] == 1


def test_wp4_strict_shadow_drops_uncited_support_rows_before_issue_gate(tmp_path):
    case = _case("case_a", "group_a")
    cited_chunk = case["expected_citations"][0]
    uncited_chunk = "outside::chunk"
    case["answer_units"][0]["supported_by"] = [cited_chunk]
    case["issue_expected_citations"] = {"issue_1": [cited_chunk]}
    gold = tmp_path / "gold.yaml"
    responses = tmp_path / "strict.jsonl"
    _write_gold(gold, [case])
    raw_response = _response(
        case,
        extra_meta={
            "ranked_chunk_issue_support": [
                {"chunk_id": cited_chunk, "scenario_supported_issue_ids": ["issue_1"]},
                {"chunk_id": uncited_chunk, "scenario_supported_issue_ids": ["issue_1"]},
            ]
        },
    )
    strict = gate.build_strict_shadow_responses([case], [raw_response])
    _write_jsonl(responses, strict)

    report = rf2_issue_evidence_gate.evaluate_issue_evidence(
        gold_paths=[gold],
        responses_path=responses,
        min_frozen_cases=1,
    )

    assert len(raw_response["meta"]["ranked_chunk_issue_support"]) == 2
    assert strict[0]["meta"]["ranked_chunk_issue_support"] == [
        {"chunk_id": cited_chunk, "scenario_supported_issue_ids": ["issue_1"]}
    ]
    assert report["decision"] == rf2_issue_evidence_gate.PASS_DECISION
    assert report["metrics"]["citation_outside_source_verified_context"] == 0


def test_wp4_strict_shadow_keeps_emitted_wrong_issue_support(tmp_path):
    case = _case("case_a", "group_a")
    chunk_a = "case_a::chunk_a"
    chunk_b = "case_a::chunk_b"
    case["expected_citations"] = [chunk_a, chunk_b]
    case["issues"].append(
        {
            "issue_id": "issue_2",
            "vehicle_type": "motorcycle",
            "actor_role": "driver",
            "expected_route_decision": "scenario_decomposed",
        }
    )
    case["answer_units"] = [
        {"unit_id": "unit_1", "issue_id": "issue_1", "required_text": "fact a", "supported_by": [chunk_a]},
        {"unit_id": "unit_2", "issue_id": "issue_2", "required_text": "fact b", "supported_by": [chunk_b]},
    ]
    case["issue_expected_citations"] = {"issue_1": [chunk_a], "issue_2": [chunk_b]}
    gold = tmp_path / "gold.yaml"
    responses = tmp_path / "strict.jsonl"
    _write_gold(gold, [case])
    raw_response = _response(
        case,
        extra_meta={
            "ranked_chunk_issue_support": [
                {"chunk_id": chunk_a, "scenario_supported_issue_ids": ["issue_1"]},
                {"chunk_id": chunk_b, "scenario_supported_issue_ids": ["issue_1"]},
            ]
        },
    )
    strict = gate.build_strict_shadow_responses([case], [raw_response])
    _write_jsonl(responses, strict)

    report = rf2_issue_evidence_gate.evaluate_issue_evidence(
        gold_paths=[gold],
        responses_path=responses,
        min_frozen_cases=1,
    )

    assert len(strict[0]["meta"]["ranked_chunk_issue_support"]) == 2
    assert report["decision"] == rf2_issue_evidence_gate.BLOCK_DECISION
    assert report["metrics"]["cross_issue_citation_count"] >= 1


def test_wp4_writes_raw_candidate_and_filtered_strict_shadow_responses(tmp_path):
    cases = [_case("case_a", "group_a")]
    control = [_row(cases[0], 1.0)]
    candidate = [_row(cases[0], 1.0)]
    cited_chunk = cases[0]["expected_citations"][0]
    raw_response = _response(
        cases[0],
        extra_meta={
            "ranked_chunk_issue_support": [
                {"chunk_id": cited_chunk, "scenario_supported_issue_ids": ["issue_1"]},
                {"chunk_id": "outside::chunk", "scenario_supported_issue_ids": ["issue_1"]},
            ]
        },
    )
    strict_response = gate.build_strict_shadow_responses(cases, [raw_response])[0]
    report = _evaluate(
        tmp_path,
        control,
        candidate,
        cases=cases,
        candidate_responses=[raw_response],
        strict_shadow_responses=[strict_response],
    )
    out_dir = tmp_path / "out"
    gate.write_artifacts(out_dir, report, raw_queries=[cases[0]["question"]])

    raw_rows = [json.loads(line) for line in (out_dir / "candidate_metadata" / "responses.jsonl").read_text(encoding="utf-8").splitlines()]
    strict_rows = [json.loads(line) for line in (out_dir / "candidate_strict_shadow" / "responses.jsonl").read_text(encoding="utf-8").splitlines()]

    assert len(raw_rows[0]["meta"]["ranked_chunk_issue_support"]) == 2
    assert len(strict_rows[0]["meta"]["ranked_chunk_issue_support"]) == 1
