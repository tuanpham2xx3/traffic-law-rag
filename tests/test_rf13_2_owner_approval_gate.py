import json

from traffic_eval.gates.rf13_2_owner_approval_gate import DECISION_MISSING, DECISION_READY, build_report, validate_owner_approval


def _approval(**overrides):
    payload = {
        "evidence_type": "human_owner_approval",
        "approved": True,
        "approved_by": "release-owner",
        "approved_at": "2026-07-10T01:00:00Z",
        "rollout_window": "2026-07-10T02:00:00Z/2026-07-10T04:00:00Z",
        "limited_scope_only": True,
        "all_traffic_approved": False,
        "rf11_all_traffic_approved": False,
        "context_limited_caveat": True,
        "generated_by_checkpoint": False,
    }
    payload.update(overrides)
    return payload


def test_owner_approval_is_missing_when_no_human_evidence_exists(tmp_path):
    report = build_report(out_dir=tmp_path / "out", approval_path=tmp_path / "missing.json")
    assert report["decision"] == DECISION_MISSING
    assert report["approval_not_synthesized"] is True


def test_valid_human_owner_approval_is_ready(tmp_path):
    approval_path = tmp_path / "owner.json"
    approval_path.write_text(json.dumps(_approval()), encoding="utf-8")
    report = build_report(out_dir=tmp_path / "out", approval_path=approval_path)
    assert report["decision"] == DECISION_READY


def test_generated_approval_is_rejected():
    valid, missing = validate_owner_approval(_approval(generated_by_checkpoint=True))
    assert valid is False
    assert "not_generated_by_checkpoint" in missing
