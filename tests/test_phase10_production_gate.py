import json

from research.phase10_production_gate import main


def test_phase10_gate_completes_local_automation_and_requires_environment(tmp_path):
    out_dir = tmp_path / "phase10"

    assert main(["--out-dir", str(out_dir)]) == 0

    report = json.loads((out_dir / "phase10-report.json").read_text(encoding="utf-8"))
    assert report["decision"] == "phase10_blocked_environment_required"
    assert report["scope_completed"] == "repository_automation"
    assert report["production_default_changed"] is False
    assert report["preflight"]["shadow_slo_pass"] is True
    assert report["preflight"]["fault_source_triggers_rollback"] is True
    assert report["preflight"]["fault_latency_triggers_pause"] is True
    assert report["preflight"]["rollback_rehearsal_pass"] is True
    assert report["artifact_redaction_scan_ok"] is True
    assert report["controller"]["state"] == "shadow_passed"

    for name in (
        "phase10-config.json",
        "phase10-preflight.json",
        "phase10-events.jsonl",
        "phase10-metrics.jsonl",
        "phase10-alerts.jsonl",
        "phase10-rollback.json",
        "phase10-report.json",
        "phase10-summary.md",
        "phase10-decision.md",
    ):
        assert (out_dir / name).exists()


def test_phase10_gate_does_not_accept_incomplete_deployment_evidence(tmp_path):
    evidence = tmp_path / "evidence.json"
    evidence.write_text(json.dumps({"environment": "local"}), encoding="utf-8")

    out_dir = tmp_path / "phase10"
    assert main(["--out-dir", str(out_dir), "--deployment-evidence", str(evidence), "--owner-approved"]) == 0
    report = json.loads((out_dir / "phase10-report.json").read_text(encoding="utf-8"))
    assert report["deployment_evidence_valid"] is False
    assert report["decision"] == "phase10_blocked_environment_required"


def test_phase10_gate_rejects_unknown_deployment_evidence_fields(tmp_path):
    evidence = tmp_path / "evidence.json"
    evidence.write_text(json.dumps({"environment": "local", "deployment_token": "not-allowed"}), encoding="utf-8")

    try:
        main(["--out-dir", str(tmp_path / "phase10"), "--deployment-evidence", str(evidence)])
    except ValueError as error:
        assert "unknown deployment evidence fields" in str(error)
        assert "not-allowed" not in str(error)
    else:
        raise AssertionError("unsafe deployment evidence should be rejected")


def test_phase10_artifacts_do_not_contain_raw_subject_or_secret_fields(tmp_path):
    out_dir = tmp_path / "phase10"
    main(["--out-dir", str(out_dir)])

    combined = "\n".join(path.read_text(encoding="utf-8") for path in out_dir.glob("phase10-*") if path.is_file())
    assert "local-shadow-subject" not in combined
    assert "GEMINI_API_KEYS" not in combined
    assert '"raw_query"' not in combined
