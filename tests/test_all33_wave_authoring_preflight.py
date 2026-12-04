import hashlib
import json
from pathlib import Path

from tools.data.all33_wave_authoring_preflight import REQUIRED_ARTIFACTS, _verify_stage_manifest, check_authoring_preflight


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_stops_when_coverage_prerequisites_are_missing(tmp_path):
    reports = tmp_path / "all33"
    legacy = tmp_path / "legacy.json"
    _write(legacy, json.dumps({"new_question_quota": 0}))
    result = check_authoring_preflight(reports_root=reports, legacy_ledger=legacy, requested_count=50)
    assert result["passed"] is False
    assert result["status"] == "STOP_PREREQUISITES_INCOMPLETE"
    assert result["legacy_locked_split_quota"] == 0
    assert "02-answer-units/answer-units.jsonl" in result["missing_prerequisites"]


def test_dummy_pass_flags_and_fifty_slots_cannot_authorize_questions(tmp_path):
    reports = tmp_path / "all33"
    for rel in REQUIRED_ARTIFACTS:
        _write(reports / rel, "" if rel.endswith(".jsonl") else json.dumps({"passed": True}))
    slots = [{"slot_id": f"S-{i}", "split": "train", "status": "authorized", "authoring_authorized": True} for i in range(50)]
    _write(reports / "05-allocation/question-slots.jsonl", "\n".join(json.dumps(row) for row in slots))
    result = check_authoring_preflight(reports_root=reports, legacy_ledger=tmp_path / "absent.json", requested_count=50)
    assert result["passed"] is False
    assert result["status"] == "STOP_PINNED_ARTIFACT_INTEGRITY_FAILED"
    assert len(result["integrity_issues"]) == 4


def test_historical_proposal_detects_stale_pinned_inputs():
    result = check_authoring_preflight()
    assert result["passed"] is False
    assert result["status"] == "STOP_PINNED_ARTIFACT_INTEGRITY_FAILED"
    assert result["missing_prerequisites"] == []
    assert result["integrity_issues"]


def test_bounded_reviewed_revision_authorizes_at_least_fifty_slots():
    reports = Path("reports/all33-coverage-v2-r24-semantic-closed")
    result = check_authoring_preflight(
        reports_root=reports,
        legacy_ledger=Path("reports/train33-eligibility-ledger-v4/summary.json"),
        requested_count=50,
    )
    assert result["passed"] is True
    assert result["status"] == "PASS_AUTHORIZED_TRAIN_SLOTS"
    assert result["authorized_train_slots"] >= 50
    assert result["integrity_issues"] == []


def test_output_edit_is_detected_even_if_manifest_says_pass(tmp_path):
    source = tmp_path / "source.txt"
    _write(source, "source")
    stage = tmp_path / "stage"
    _write(stage / "rows.jsonl", "original")
    manifest = {"passed": True, "files": [{"path": "rows.jsonl", "sha256": hashlib.sha256(b"original").hexdigest()}],
                "inputs": [{"path": str(source), "sha256": hashlib.sha256(b"source").hexdigest()}]}
    _write(stage / "manifest.json", json.dumps(manifest))
    assert _verify_stage_manifest(stage) == []
    _write(stage / "rows.jsonl", "edited")
    assert _verify_stage_manifest(stage) == ["manifest_output_hash_mismatch:stage:rows.jsonl"]
