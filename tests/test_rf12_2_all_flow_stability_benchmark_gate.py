from traffic_eval.gates.rf12_2_all_flow_stability_benchmark_gate import DECISION_BLOCKED, DECISION_PASS, build_report
from traffic_rag.eval_ablation.production_e2e_reporter import write_jsonl


def _row(index: int, *, group: str = "natural_legal_scenario", context_sensitive: bool = False) -> dict:
    return {
        "case_id": f"case-{index}",
        "group": group,
        "decision": "pass",
        "status": "pass",
        "ok": True,
        "route": "legal_answer",
        "expected_route": "legal_answer",
        "source_verdict": "passed",
        "citations": ["chunk-1"],
        "provider_called": True,
        "gemma_called": True,
        "rag_called": True,
        "rf11_enabled": group.endswith("_RF11") or group in {"scenario_validity", "followup_context_limited"},
        "rf11_audit_pass": True if group.endswith("_RF11") or group in {"scenario_validity", "followup_context_limited"} else None,
        "context_sensitive": context_sensitive,
        "context_fingerprint_present": context_sensitive,
        "cache_hit": False,
        "latency_ms": 10.0,
        "tokens": 120,
        "failures": [],
        "invented_citation_count": 0,
        "out_of_pack_citation_count": 0,
        "legal_unit_id_citation_count": 0,
        "required_fact_covered": True,
        "expected_citation_hit": True,
        "repair_attempt_count": 0,
        "fail_closed": False,
        "previous_answer_as_source": False,
    }


def test_rf12_2_benchmark_gate_passes_200_plus_rows(tmp_path):
    rows = [_row(index) for index in range(190)]
    rows.extend(_row(190 + index, group="followup_context_limited", context_sensitive=True) for index in range(10))
    write_jsonl(tmp_path / "runs" / "rf12_2_all_flow_results.jsonl", rows)

    report = build_report(run_dir=tmp_path / "runs", metrics_dir=tmp_path / "metrics", out_dir=tmp_path / "decision")

    assert report["decision"] == DECISION_PASS
    assert report["hard_safety_pass"] is True
    assert report["metrics"]["context_fingerprint_present_rate"] == 1.0


def test_rf12_2_benchmark_gate_blocks_smalltalk_provider_call(tmp_path):
    rows = [_row(index) for index in range(199)]
    bad = _row(200, group="deterministic_smalltalk")
    bad.update(
        {
            "route": "smalltalk",
            "expected_route": "smalltalk",
            "source_verdict": "not_required",
            "citations": [],
            "provider_called": True,
            "gemma_called": False,
            "rag_called": False,
        }
    )
    rows.append(bad)
    write_jsonl(tmp_path / "runs" / "rf12_2_all_flow_results.jsonl", rows)

    report = build_report(run_dir=tmp_path / "runs", metrics_dir=tmp_path / "metrics", out_dir=tmp_path / "decision")

    assert report["decision"] == DECISION_BLOCKED
    assert report["hard_safety_pass"] is False
