import pytest

from traffic_eval.gates.phase9_feedback import (
    FeedbackLabel,
    IntakeQuestion,
    feedback_metrics,
    load_feedback,
    load_intake,
    merge_feedback,
    write_feedback,
    write_intake,
)


def test_intake_and_feedback_round_trip(tmp_path):
    intake_path = tmp_path / "intake.csv"
    feedback_path = tmp_path / "feedback.csv"
    questions = [IntakeQuestion("q1", "Hoi ve muc phat", "penalty", "answer_with_citation")]
    labels = [FeedbackLabel("q1", "accepted_with_minor_issue", ("ux_or_schema_issue",))]

    write_intake(intake_path, questions)
    write_feedback(feedback_path, labels)
    merged = merge_feedback(load_intake(intake_path), load_feedback(feedback_path))
    metrics = feedback_metrics(merged)

    assert merged[0]["question_id"] == "q1"
    assert metrics["feedback_count"] == 1
    assert metrics["accepted_or_minor_rate"] == 1.0
    assert metrics["unsafe_or_wrong_count"] == 0


def test_intake_rejects_duplicate_question_id(tmp_path):
    path = tmp_path / "intake.csv"
    path.write_text(
        "question_id,query,category,expected_behavior,owner_note\n"
        "q1,question one,lookup,answer,\n"
        "q1,question two,lookup,answer,\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="duplicate question_id"):
        load_intake(path)


def test_feedback_rejects_invalid_label_and_secret_like_value(tmp_path):
    invalid_label = tmp_path / "invalid-label.csv"
    invalid_label.write_text(
        "question_id,label,issue_categories,reviewer_note\n"
        "q1,maybe,citation_issue,\n",
        encoding="utf-8",
    )
    secret = tmp_path / "secret.csv"
    secret.write_text(
        "question_id,label,issue_categories,reviewer_note\n"
        "q1,accepted,,GEMINI_API_KEYS=secret\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="invalid feedback label"):
        load_feedback(invalid_label)
    with pytest.raises(ValueError, match="secret-like"):
        load_feedback(secret)
