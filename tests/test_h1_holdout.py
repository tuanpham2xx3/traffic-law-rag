import hashlib

from traffic_eval.gates.h1_holdout import (
    REASONING_QUOTA,
    canonical_question_hash,
    lexical_scores,
    normalize_question,
    validate_dataset_shape,
    validate_manifest,
    validate_novelty,
    validate_reviews,
)


def case(case_id="h1_001", intent_id="intent_001", question="Xe nào phải đăng ký?"):
    return {
        "id": case_id,
        "intent_id": intent_id,
        "question": question,
        "split": "test",
        "reasoning_type": "single_hop",
        "as_of_date": "2026-06-27",
        "case_version": 1,
        "draft_checksum": "a" * 64,
        "author": "author-a2",
    }


def evidence(case_id="h1_001", score=0.4):
    return {
        "case_id": case_id,
        "nearest_historical_case_id": "old_001",
        "semantic_score": score,
        "fingerprint_comparison": {
            "user_goal": "different",
            "legal_issue": "different",
            "actor": "different",
            "action_object": "different",
            "conditions_exceptions": "different",
            "time": "different",
            "requested_outcome": "different",
            "gold_source": "different",
        },
        "semantic_reviewers": [],
        "structured_intent_verdict": "distinct",
        "a5a_verdict": "passed",
        "a5b_verdict": "passed",
    }


def reviews(case_id="h1_001"):
    common = {"case_id": case_id, "case_version": 1, "checksum": "a" * 64, "issues": []}
    return {
        "records": [
            {**common, "role": "A3", "reviewer": "reviewer-a3", "verdict": "passed"},
            {**common, "role": "A4", "reviewer": "reviewer-a4", "verdict": "passed"},
            {**common, "role": "gold_owner", "reviewer": "user", "verdict": "approved"},
        ]
    }


def test_normalization_is_deterministic_and_handles_policy_aliases():
    left = "ĐIỀU 10: tốc độ 50 kmh."
    right = "dIỀU 10 tốc độ 50 km/h"
    assert normalize_question(left) == normalize_question(right)
    assert canonical_question_hash(left) == canonical_question_hash(right)


def test_lexical_scores_are_deterministic():
    first = lexical_scores("Thủ tục đăng ký xe mới", "Thủ tục đăng ký xe mới")
    second = lexical_scores("Thủ tục đăng ký xe mới", "Thủ tục đăng ký xe mới")
    assert first == second
    assert first == {
        "token_jaccard": 1.0,
        "character_ngram_cosine": 1.0,
        "sequence_similarity": 1.0,
    }


def test_l0_l1_and_lexical_hard_duplicates_fail():
    fresh = [case(question="Thủ tục đăng ký xe mới?")]
    historical = [case("old_001", "old_intent", "Thủ tục đăng ký xe mới.")]
    issues = validate_novelty(fresh, historical, {"h1_001": evidence()})
    codes = {issue.code for issue in issues}
    assert "normalized_exact_duplicate" in codes
    assert "lexical_hard_duplicate" in codes


def test_semantic_evidence_is_required_fail_closed():
    issues = validate_novelty([case()], [case("old_001", "old_intent", "Câu khác")], {})
    assert "missing_novelty_evidence" in {issue.code for issue in issues}


def test_semantic_review_band_requires_two_independent_reviewers():
    record = evidence(score=0.85)
    record["semantic_reviewers"] = [
        {"reviewer": "same", "verdict": "distinct"},
        {"reviewer": "same", "verdict": "distinct"},
    ]
    issues = validate_novelty(
        [case()], [case("old_001", "old_intent", "Một câu hoàn toàn khác")], {"h1_001": record}
    )
    assert "insufficient_semantic_review" in {issue.code for issue in issues}
    record["semantic_reviewers"][1]["reviewer"] = "other"
    issues = validate_novelty(
        [case()], [case("old_001", "old_intent", "Một câu hoàn toàn khác")], {"h1_001": record}
    )
    assert "insufficient_semantic_review" not in {issue.code for issue in issues}


def test_semantic_hard_score_cannot_be_overridden_by_reviews():
    record = evidence(score=0.91)
    record["semantic_reviewers"] = [
        {"reviewer": "one", "verdict": "distinct"},
        {"reviewer": "two", "verdict": "distinct"},
    ]
    issues = validate_novelty(
        [case()], [case("old_001", "old_intent", "Một câu hoàn toàn khác")], {"h1_001": record}
    )
    assert "semantic_hard_duplicate" in {issue.code for issue in issues}


def test_review_completeness_version_checksum_and_separation():
    assert validate_reviews([case()], reviews()) == []
    bad = reviews()
    bad["records"][1]["reviewer"] = "author-a2"
    bad["records"][2]["checksum"] = "b" * 64
    issues = validate_reviews([case()], bad)
    codes = {issue.code for issue in issues}
    assert {"separation_of_duties", "stale_review"} <= codes


def test_only_configured_gold_owner_can_approve():
    bad = reviews()
    bad["records"][2]["reviewer"] = "agent"
    issues = validate_reviews([case()], bad)
    assert "invalid_gold_owner" in {issue.code for issue in issues}


def test_shape_enforces_exact_30_and_reasoning_quota():
    cases = []
    index = 0
    for reasoning_type, count in REASONING_QUOTA.items():
        for _ in range(count):
            item = case(f"h1_{index:03}", f"intent_{index:03}", f"Câu hỏi duy nhất {index}?")
            item["reasoning_type"] = reasoning_type
            cases.append(item)
            index += 1
    assert validate_dataset_shape(cases) == []
    assert "entry_count" in {issue.code for issue in validate_dataset_shape(cases[:-1])}


def test_manifest_verifies_hashes_and_freeze_metadata(tmp_path):
    artifact = tmp_path / "holdout.yaml"
    artifact.write_text("cases: []\n", encoding="utf-8")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    manifest = {
        "entries": 30,
        "unique_intents": 30,
        "status": "frozen",
        "max_runs": 1,
        "artifact_hashes": {"holdout.yaml": digest},
    }
    assert validate_manifest(manifest, tmp_path) == []
    manifest["artifact_hashes"]["holdout.yaml"] = "0" * 64
    assert "hash_mismatch" in {issue.code for issue in validate_manifest(manifest, tmp_path)}
