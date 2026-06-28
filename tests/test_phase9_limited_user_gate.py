import json

from traffic_eval.gates.phase9_limited_user_gate import main


def test_phase9_limited_user_gate_mock_writes_safe_artifacts(tmp_path):
    out_dir = tmp_path / "phase9"

    rc = main(["--out-dir", str(out_dir), "--create-sample", "--owner-approved", "--router-variant", "rule_router", "--promote-router"])

    assert rc == 0
    report = json.loads((out_dir / "phase9-report.json").read_text(encoding="utf-8"))
    traces = (out_dir / "phase9-traces.jsonl").read_text(encoding="utf-8")
    runs = (out_dir / "phase9-run.jsonl").read_text(encoding="utf-8")

    assert report["campaign"] == "phase9_limited_user_test"
    assert report["decision"] == "phase9_ready_for_runtime_promotion"
    assert report["checks"]["trace_redaction_scan_ok"] is True
    assert report["checks"]["rollback_available"] is True
    assert "Xe máy vượt đèn đỏ" not in traces
    assert "GEMINI_API_KEYS" not in traces
    assert "query_sha256" in runs
    assert (out_dir / "phase9-summary.md").exists()
    assert (out_dir / "phase9-decision.md").exists()
    assert (out_dir / "phase9-intake.csv").exists()
    assert (out_dir / "phase9-feedback.csv").exists()
