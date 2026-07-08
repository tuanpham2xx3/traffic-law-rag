import argparse

from traffic_eval.gates import framework_scenario_answer_real_corpus_gate as gate
from traffic_eval.gates.framework_scenario_answer_offline_gate import PASS_DECISION as OFFLINE_PASS_DECISION


def _report():
    return {
        "campaign": "framework_scenario_answer_offline_gate",
        "decision": OFFLINE_PASS_DECISION,
        "checks": {
            "missing_responses_zero": True,
            "fact_recall_not_lower": True,
            "citation_recall_not_lower": True,
            "artifact_redaction_passed": True,
        },
        "metrics": {
            "gold_cases": 5,
            "evaluated_cases": 5,
            "candidate_required_fact_recall": 1.0,
            "candidate_citation_recall": 1.0,
            "control_required_fact_recall": 0.8,
            "control_citation_recall": 0.8,
            "candidate_latency_p95_ms": 10.0,
        },
        "scope": {
            "fixture_backed": True,
            "production_default_changed": False,
            "a2_protocol_changed": False,
        },
        "config": {
            "answer_generator": "deterministic_context_baseline",
            "top_k": 10,
            "candidate_k": 50,
        },
    }


def test_real_corpus_gate_adapts_offline_pass_to_real_corpus_pass():
    args = argparse.Namespace(chunks=gate.DEFAULT_CHUNKS_PATH, min_cases=5, top_k=10, candidate_k=50)

    report = gate.adapt_report(_report(), args)

    assert report["campaign"] == "framework_scenario_answer_real_corpus_gate"
    assert report["decision"] == "framework_scenario_answer_real_corpus_pass"
    assert report["scope"]["fixture_backed"] is False
    assert report["scope"]["promotion_gate"] is False
    assert report["checks"]["real_corpus_chunks_used"] is True
    assert report["checks"]["gold_case_count_min"] is True
    assert report["checks"]["frozen_context_policy"] is True


def test_real_corpus_gate_blocks_non_default_chunks():
    args = argparse.Namespace(chunks=gate.DEFAULT_CHUNKS_PATH.with_name("other.jsonl"), min_cases=5, top_k=10, candidate_k=50)

    report = gate.adapt_report(_report(), args)

    assert report["decision"] == "framework_scenario_answer_real_corpus_blocked"
    assert report["checks"]["real_corpus_chunks_used"] is False
