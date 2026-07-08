import json

import traffic_eval.gates.framework_scenario_answer_preflight_gate as gate
from traffic_eval.gates.framework_scenario_answer_preflight_gate import (
    RAW_QUERY_SENTINEL,
    SECRET_SENTINEL,
    main,
    response_surface_leaks,
)
from traffic_rag.runtime.retriever import RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE


def test_framework_scenario_answer_preflight_gate_writes_artifacts(tmp_path):
    out_dir = tmp_path / "rf1-answer-preflight"

    assert main(["--out-dir", str(out_dir), "--ci"]) == 0

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in (out_dir / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert report["decision"] == "framework_scenario_answer_preflight_pass"
    assert report["checks"]["framework_route_forced_in_gate"] is True
    assert report["checks"]["success_rows_use_framework_variant"] is True
    assert report["checks"]["scenario_answer_happy_path_passes"] is True
    assert report["checks"]["fallback_no_fake_issue_bucket"] is True
    assert report["checks"]["dirty_provider_cases_fail_closed"] is True
    assert report["checks"]["source_pass_rate_100"] is True
    assert report["checks"]["surface_leak_count_zero"] is True
    assert report["scope"]["forced_gate_retriever"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
    assert report["scope"]["production_default_changed"] is False
    assert report["pass_criteria"]["scenario_support_metadata_rows"] >= 1
    assert report["pass_criteria"]["scenario_supported_issue_count"] >= 2
    assert rows
    assert "query" not in rows[0]
    assert rows[0]["query_sha256"]
    scenario = next(row for row in rows if row["case_id"] == "scenario_answer_happy_path")
    assert scenario["ok"] is True
    assert scenario["scenario_decision"] == "scenario_decomposed"
    assert scenario["scenario_support_metadata_present"] is True
    fallback = next(row for row in rows if row["case_id"] == "fallback_low_confidence_no_issue_bucket")
    assert fallback["ok"] is True
    assert fallback["scenario_decision"] == "fallback_safe_router"
    assert fallback["scenario_support_metadata_present"] is False


def test_framework_scenario_answer_preflight_artifacts_are_redacted(tmp_path):
    out_dir = tmp_path / "rf1-answer-preflight"

    assert main(["--out-dir", str(out_dir), "--ci"]) == 0

    combined = "\n".join(path.read_text(encoding="utf-8") for path in out_dir.glob("*") if path.is_file())
    assert RAW_QUERY_SENTINEL not in combined
    assert SECRET_SENTINEL not in combined
    assert '"prompt"' not in combined
    assert "provider_response" not in combined


def test_framework_scenario_answer_preflight_ci_flag_controls_blocked_exit(monkeypatch, tmp_path):
    def blocked_report(args):
        return {
            "campaign": "framework_scenario_answer_preflight_gate",
            "decision": "framework_scenario_answer_preflight_blocked",
            "answer_preflight_decision": "framework_scenario_answer_preflight_blocked",
            "scope": {"production_default_changed": False},
            "pass_criteria": {},
            "checks": {"forced_block": False, "raw_query_not_in_artifacts": True},
            "rows": [],
        }

    monkeypatch.setattr(gate, "run_gate", blocked_report)

    assert main(["--out-dir", str(tmp_path / "local")]) == 0
    assert main(["--out-dir", str(tmp_path / "ci"), "--ci"]) == 1


def test_framework_scenario_answer_preflight_detector_flags_response_surface_leaks():
    leaks = response_surface_leaks({"ok": True, "answer": f"BM25 chunk leaked {RAW_QUERY_SENTINEL}"})

    assert RAW_QUERY_SENTINEL.casefold() in leaks
    assert "bm25" in leaks
    assert "chunk" in leaks
