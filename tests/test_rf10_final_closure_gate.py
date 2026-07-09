import json
from pathlib import Path

from traffic_eval.gates.rf10_final_closure_gate import DECISION_BLOCKED, DECISION_CLOSED, build_report, write_artifacts
from traffic_rag.eval_ablation.answer_benchmark import CONTROL_VARIANT, PROMPT_VARIANT_FACT_SLOT_PLANNER_V4
from traffic_rag.eval_ablation.schemas import MODEL_LOCK


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def test_final_closure_gate_passes_cleaned_package(tmp_path: Path) -> None:
    eval_cases = tmp_path / "cases.json"
    answer = tmp_path / "answer.json"
    scale = tmp_path / "scale.json"
    triage = tmp_path / "triage.json"
    guard = tmp_path / "guard.json"
    retrieval = tmp_path / "retrieval.json"
    _write_json(eval_cases, [{"case_id": "case-1"}])
    _write_json(
        answer,
        {
            "model_id": MODEL_LOCK,
            "retrieval_control": CONTROL_VARIANT,
            "inputs": {"prompt_variant": PROMPT_VARIANT_FACT_SLOT_PLANNER_V4},
            "summary": {"cases": 100, "citation_faithfulness_rate": 1.0, "ok_rate": 1.0, "expected_citation_hit_rate": 0.9},
        },
    )
    _write_json(scale, {"decision": "rf10_4_scale_answer_benchmark_pass", "candidate": {"mean_required_fact_coverage": 0.995}})
    _write_json(triage, {"decision": "rf10_5_reviewed_answer_triage_complete", "low_coverage_count": 0})
    _write_json(guard, {"decision": "rf10_metadata_fact_guard_pass"})
    _write_json(retrieval, {"decision": "B_parser_only_router_guard_selected_for_RF10_1"})

    report = build_report(
        eval_cases=eval_cases,
        answer_report=answer,
        scale_gate=scale,
        triage_report=triage,
        metadata_guard=guard,
        retrieval_decision=retrieval,
        min_cases=100,
        min_coverage=0.99,
        min_citation_faithfulness=0.97,
    )
    write_artifacts(tmp_path / "out", report)

    assert report["decision"] == DECISION_CLOSED
    assert report["missing"] == []
    assert (tmp_path / "out" / "rf10_final_manifest.json").is_file()


def test_final_closure_gate_blocks_low_coverage(tmp_path: Path) -> None:
    eval_cases = tmp_path / "cases.json"
    answer = tmp_path / "answer.json"
    scale = tmp_path / "scale.json"
    triage = tmp_path / "triage.json"
    guard = tmp_path / "guard.json"
    retrieval = tmp_path / "retrieval.json"
    _write_json(eval_cases, [{"case_id": "case-1"}])
    _write_json(
        answer,
        {
            "model_id": MODEL_LOCK,
            "retrieval_control": CONTROL_VARIANT,
            "inputs": {"prompt_variant": PROMPT_VARIANT_FACT_SLOT_PLANNER_V4},
            "summary": {"cases": 100, "citation_faithfulness_rate": 1.0},
        },
    )
    _write_json(scale, {"decision": "rf10_4_scale_answer_benchmark_pass", "candidate": {"mean_required_fact_coverage": 0.9}})
    _write_json(triage, {"decision": "rf10_5_reviewed_answer_triage_complete", "low_coverage_count": 0})
    _write_json(guard, {"decision": "rf10_metadata_fact_guard_pass"})
    _write_json(retrieval, {})

    report = build_report(
        eval_cases=eval_cases,
        answer_report=answer,
        scale_gate=scale,
        triage_report=triage,
        metadata_guard=guard,
        retrieval_decision=retrieval,
        min_cases=100,
        min_coverage=0.99,
        min_citation_faithfulness=0.97,
    )

    assert report["decision"] == DECISION_BLOCKED
    assert any(row["requirement"] == "required_fact_coverage" for row in report["missing"])
