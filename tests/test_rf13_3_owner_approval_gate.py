import json

from traffic_eval.gates.rf13_3_owner_approval_gate import DECISION_BLOCKED, DECISION_PASS, DECISION_WAITING, build_report, decide, validate_rollout_window


def _approval():
    return {"evidence_type": "human_owner_approval", "approved": True, "approved_by": "Quang Tuan", "approved_at": "2026-07-10T03:00:00Z", "rollout_window": "2026-07-10T04:00:00Z/2026-07-10T06:00:00Z", "limited_scope_only": True, "all_traffic_approved": False, "rf11_all_traffic_approved": False, "context_limited_caveat": True, "generated_by_checkpoint": False}


def test_owner_gate_waits_without_evidence():
    assert decide(approval_present=False, approval_valid=False, window_valid=False) == DECISION_WAITING


def test_owner_gate_blocks_invalid_window():
    assert decide(approval_present=True, approval_valid=True, window_valid=False) == DECISION_BLOCKED
    assert validate_rollout_window("bad") is False


def test_owner_gate_accepts_quang_tuan_approval(tmp_path):
    path = tmp_path / "approval.json"
    path.write_text(json.dumps(_approval()), encoding="utf-8")
    report = build_report(out_dir=tmp_path / "out", approval_path=path)
    assert report["decision"] == DECISION_PASS
    assert report["approved_by"] == "Quang Tuan"
