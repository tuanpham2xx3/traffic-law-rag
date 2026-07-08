import json

from traffic_eval.gates import rf2_wp0_freeze_gate as gate


def _report(decision, *, production_default_changed=False, promotion_gate=False):
    return {
        "decision": decision,
        "scope": {
            "production_default_changed": production_default_changed,
            "a2_protocol_changed": False,
            "promotion_gate": promotion_gate,
        },
        "metrics": {
            "gold_cases": 5,
            "candidate_required_fact_recall": 1.0,
            "candidate_citation_recall": 1.0,
        },
    }


def test_rf2_wp0_freeze_passes_with_existing_reports_and_clean_scope(tmp_path, monkeypatch):
    paths = []
    for name in ("doc.md", "fixture.yaml", "chunks.jsonl"):
        path = tmp_path / name
        path.write_text("content", encoding="utf-8")
        paths.append(path)
    reports = {
        "candidate": tmp_path / "candidate.json",
        "preflight": tmp_path / "preflight.json",
        "offline": tmp_path / "offline.json",
        "real_corpus": tmp_path / "real.json",
    }
    decisions = {
        "candidate": "framework_scenario_candidate_pass",
        "preflight": "framework_scenario_answer_preflight_pass",
        "offline": "framework_scenario_answer_offline_pass",
        "real_corpus": "framework_scenario_answer_real_corpus_pass",
    }
    for name, path in reports.items():
        path.write_text(json.dumps(_report(decisions[name])), encoding="utf-8")
    monkeypatch.setattr(gate, "REDACTION_SCAN_DIRS", [])

    report = gate.build_report(file_paths=paths, report_paths=reports)

    assert report["decision"] == "rf2_wp0_freeze_pass"
    assert report["checks"]["rf1_scopes_still_experimental"] is True
    assert all(item["sha256"] for item in report["files"].values())


def test_rf2_wp0_freeze_blocks_promoted_scope(tmp_path, monkeypatch):
    path = tmp_path / "doc.md"
    path.write_text("content", encoding="utf-8")
    reports = {
        "candidate": tmp_path / "candidate.json",
        "preflight": tmp_path / "preflight.json",
        "offline": tmp_path / "offline.json",
        "real_corpus": tmp_path / "real.json",
    }
    decisions = {
        "candidate": "framework_scenario_candidate_pass",
        "preflight": "framework_scenario_answer_preflight_pass",
        "offline": "framework_scenario_answer_offline_pass",
        "real_corpus": "framework_scenario_answer_real_corpus_pass",
    }
    for name, report_path in reports.items():
        report_path.write_text(
            json.dumps(_report(decisions[name], production_default_changed=name == "real_corpus")),
            encoding="utf-8",
        )
    monkeypatch.setattr(gate, "REDACTION_SCAN_DIRS", [])

    report = gate.build_report(file_paths=[path], report_paths=reports)

    assert report["decision"] == "rf2_wp0_freeze_blocked"
    assert report["checks"]["rf1_scopes_still_experimental"] is False
