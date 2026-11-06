from __future__ import annotations

import pytest
import hashlib

from tools.eval.train431_learning_curve import (
    choose_validation_winner,
    paired_bootstrap_delta,
    score_validation,
    _write_json,
)


def fixture_rows(*, explicit_groups: bool = False, query_count: int = 2):
    rows = []
    scores = {}
    for q in range(query_count):
        candidates = []
        for i in range(50):
            verdict = "SUPPORTS_ALL" if i == 0 else "SUPPORTS_PARTIAL" if i == 1 else "ZERO_FACT"
            candidates.append({
                "chunk_id": f"chunk-{q}-{i}", "rank": i + 1,
                "relevance_verdict": verdict,
                "fully_supported_fact_indices": [0, 1] if i == 0 else [],
                "supported_fact_indices": [0, 1] if i < 2 else [],
            })
            # Deliberately retain query identity: chunk ids may repeat across pools in production.
            scores[(f"q-{q}", f"chunk-{q}-{i}")] = float(100 - i)
        row = {"query_id": f"q-{q}", "query": f"fixture query {q}",
               "required_facts": [{"fact": "a"}, {"fact": "b"}], "candidates": candidates}
        if explicit_groups:
            row["topic"] = "topic-a"
            row["risk_tier"] = "high"
        rows.append(row)
    return rows, scores


def fixture_roles(rows):
    roles = []
    for index, row in enumerate(rows):
        style = "colloquial" if index == len(rows) - 1 else "direct"
        diagnostic_roles = ["actor_vehicle_scope"]
        if style == "colloquial":
            diagnostic_roles.append("natural_language_robustness")
        roles.append({
            "query_id": row["query_id"], "split": "validation", "process_role": "validation_selection",
            "query_sha256": hashlib.sha256(row["query"].encode("utf-8")).hexdigest(),
            "topic": "traffic_rules_safety", "legal_risk": "R2", "difficulty": "D2",
            "style": style, "diagnostic_roles": diagnostic_roles,
            "review_status": "INDEPENDENT_LABEL_REVIEW_PASS",
        })
    return roles


def test_metrics_use_first_supports_all_and_fact_union():
    rows, scores = fixture_rows()
    metrics = score_validation(rows, scores)
    assert metrics["query_count"] == 2
    assert metrics["macro"]["mrr10"] == 1.0
    assert metrics["macro"]["ndcg10"] == 1.0
    assert metrics["macro"]["all_fact_coverage10"] == 1.0
    assert metrics["macro"]["fact_recall10"] == 1.0
    assert metrics["macro"]["fact_recall20"] == 1.0
    assert metrics["topic_risk_groups"] is None


def test_metric_fails_on_missing_query_chunk_score():
    rows, scores = fixture_rows()
    scores.pop(("q-1", "chunk-1-0"))
    with pytest.raises(ValueError, match="candidate_score_missing_or_invalid"):
        score_validation(rows, scores)


def test_metric_fails_on_unknown_verdict():
    rows, scores = fixture_rows()
    rows[0]["candidates"][0]["relevance_verdict"] = "MAYBE"
    with pytest.raises(ValueError, match="candidate_verdict_invalid"):
        score_validation(rows, scores)


def test_fact_recall_requires_full_support_not_partial_mentions():
    rows, scores = fixture_rows()
    row = rows[0]
    for candidate in row["candidates"][:2]:
        candidate["relevance_verdict"] = "SUPPORTS_PARTIAL"
        candidate["fully_supported_fact_indices"] = []
        candidate["supported_fact_indices"] = [0, 1]
    metrics = score_validation([row], scores)
    assert metrics["macro"]["all_fact_coverage10"] == 0.0
    assert metrics["macro"]["fact_recall10"] == 0.0
    assert metrics["macro"]["fact_recall20"] == 0.0


def test_bootstrap_is_paired_and_deterministic():
    base = [{"query_id": "a", "ndcg10": 0.2}, {"query_id": "b", "ndcg10": 0.8}]
    candidate = [{"query_id": "a", "ndcg10": 0.3}, {"query_id": "b", "ndcg10": 0.9}]
    first = paired_bootstrap_delta(base, candidate, iterations=500)
    second = paired_bootstrap_delta(base, candidate, iterations=500)
    assert first == second
    assert first["mean_delta"] == pytest.approx(0.1)
    assert len(first["bootstrap_samples"]) == 500
    with pytest.raises(ValueError, match="bootstrap_query_alignment_mismatch"):
        paired_bootstrap_delta(base, candidate[:1], iterations=20)


def test_selection_holds_when_authoritative_topic_risk_labels_absent():
    assert choose_validation_winner({"topic_risk_groups": None}, []) ["decision"] == "HOLD_MISSING_TOPIC_RISK_LABELS"


def test_selection_tie_breaks_to_smaller_subset_then_earlier_epoch():
    rows, scores = fixture_rows(explicit_groups=True)
    metrics = score_validation(rows, scores)
    baseline = metrics
    results = [
        {"run_id": "S300-epoch1", "train_query_count": 300, "epoch": 1, "metrics": metrics},
        {"run_id": "S150-epoch2", "train_query_count": 150, "epoch": 2, "metrics": metrics},
        {"run_id": "S150-epoch1", "train_query_count": 150, "epoch": 1, "metrics": metrics},
    ]
    decision = choose_validation_winner(baseline, results)
    assert decision["decision"] == "SELECT_VALIDATION_WINNER"
    assert decision["winner"]["run_id"] == "S150-epoch1"


def test_selection_holds_if_group_labels_change():
    rows, scores = fixture_rows(explicit_groups=True)
    baseline = score_validation(rows, scores)
    candidate_rows, candidate_scores = fixture_rows()
    candidate = score_validation(candidate_rows, candidate_scores)
    decision = choose_validation_winner(baseline, [{"run_id": "candidate", "train_query_count": 150, "epoch": 1, "metrics": candidate}])
    assert decision["decision"] == "HOLD_GROUP_LABEL_MISMATCH"


def test_role_sidecar_scores_independent_slices_and_small_groups_are_descriptive():
    rows, scores = fixture_rows(query_count=5)
    roles = fixture_roles(rows)
    metrics = score_validation(rows, scores, roles)
    assert metrics["role_group_counts"]["topic"] == {"traffic_rules_safety": 5}
    assert metrics["role_group_counts"]["risk"] == {"R2": 5}
    assert metrics["role_group_counts"]["style"] == {"colloquial": 1, "direct": 4}
    decision = choose_validation_winner(metrics, [{
        "run_id": "S150-epoch1", "train_query_count": 150, "epoch": 1, "metrics": metrics,
    }])
    assert decision["decision"] == "SELECT_VALIDATION_WINNER"
    assert decision["guarded_group_count"] >= 1
    assert ("style", "direct", 4) in [tuple(row) for row in decision["descriptive_only_groups"]]
    assert ("style", "colloquial", 1) in [tuple(row) for row in decision["descriptive_only_groups"]]


def test_role_sidecar_query_hash_mismatch_holds():
    rows, scores = fixture_rows(query_count=2)
    roles = fixture_roles(rows)
    roles[0]["query_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="validation_role_query_hash_mismatch"):
        score_validation(rows, scores, roles)


def test_create_only_writer_refuses_existing_output(tmp_path):
    output = tmp_path / "receipt.json"
    output.write_text("already frozen", encoding="utf-8")
    with pytest.raises(FileExistsError, match="immutable_output_exists"):
        _write_json(output, {"gate": "PASS"})
