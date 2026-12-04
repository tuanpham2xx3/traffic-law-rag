from tools.data.train432_readiness_supervisor import inspect
import tools.data.train432_readiness_supervisor as supervisor


def test_supervisor_cannot_open_review_stage_from_status_flags_alone(monkeypatch):
    monkeypatch.setattr(supervisor, "verify_replacement_questions", lambda: {"gate": "HOLD_REPLACEMENT_QUESTION_REVIEW", "errors": ["stale_review_query_sha256"]})
    result = inspect()
    assert result["gate"] == "STOP_REPLACEMENT_AUTHORING"
    assert result["completed_stages"] == 3
    assert result["current_stage"] == "S3_AUTHOR_AND_REVIEW_14_REPLACEMENTS"
    assert result["model_training_authorized"] is False
    assert result["provider_calls"] == 0
    assert result["mutations"] == 0
    assert "global current-law/effect closure remains explicitly uncertified" in result["stages"][1]["evidence"]
    assert "immutable allocation verifier PASS" in result["stages"][2]["evidence"]
    assert result["stages"][3]["passed"] is False
    assert "stale_review_query_sha256" in result["stages"][3]["blockers"]


def test_baseline_contract_is_evidence_backed():
    result = inspect()
    baseline = result["stages"][0]
    assert baseline["passed"] is True
    assert "evaluation=170x50" in baseline["evidence"]
    assert "exposure union=14 (8 validation, 6 test)" in baseline["evidence"]
