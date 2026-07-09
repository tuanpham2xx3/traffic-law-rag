from traffic_eval.gates.rf12_1_production_e2e_benchmark_gate import DECISION_BLOCKED, DECISION_PASS, build_report
from traffic_rag.eval_ablation.production_e2e_benchmark import _has_context_fingerprint
from traffic_rag.eval_ablation.production_e2e_reporter import write_jsonl


def _passing_row(index: int, *, group: str = "natural_legal_scenario", context_sensitive: bool = False) -> dict:
    return {
        "case_id": f"case-{index}",
        "group": group,
        "decision": "pass",
        "ok": True,
        "route": "legal_answer",
        "expected_route": "legal_answer",
        "source_verdict": "passed",
        "citations": ["chunk-1"],
        "provider_called": True,
        "rag_called": True,
        "rf11_enabled": group.endswith("_RF11") or group in {"scenario_validity", "followup_context_limited"},
        "rf11_audit_pass": True if group.endswith("_RF11") or group in {"scenario_validity", "followup_context_limited"} else None,
        "context_sensitive": context_sensitive,
        "context_fingerprint_present": True if context_sensitive else False,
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
    }


def test_rf12_1_benchmark_gate_passes_context_limited_rows(tmp_path):
    rows = [_passing_row(index) for index in range(95)]
    rows.extend(_passing_row(95 + index, group="followup_context_limited", context_sensitive=True) for index in range(5))
    write_jsonl(tmp_path / "runs" / "rf12_1_e2e_results.jsonl", rows)

    report = build_report(run_dir=tmp_path / "runs", metrics_dir=tmp_path / "metrics", out_dir=tmp_path / "decision")

    assert report["decision"] == DECISION_PASS
    assert report["hard_safety_pass"] is True
    assert report["metrics"]["context_fingerprint_present_rate"] == 1.0


def test_rf12_1_benchmark_gate_blocks_invented_citation(tmp_path):
    rows = [_passing_row(index) for index in range(100)]
    rows[0]["invented_citation_count"] = 1
    rows[0]["out_of_pack_citation_count"] = 1
    write_jsonl(tmp_path / "runs" / "rf12_1_e2e_results.jsonl", rows)

    report = build_report(run_dir=tmp_path / "runs", metrics_dir=tmp_path / "metrics", out_dir=tmp_path / "decision")

    assert report["decision"] == DECISION_BLOCKED
    assert report["hard_safety_pass"] is False


def test_rf12_1_benchmark_reads_cache_fingerprint_shapes():
    assert _has_context_fingerprint({"extra_config": {"conversation_context_fingerprint": "abc"}})
    assert _has_context_fingerprint({"config": {"extra_config": {"conversation_context_fingerprint": "abc"}}})
    assert not _has_context_fingerprint({"extra_config": {}})
