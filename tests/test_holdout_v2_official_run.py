import json
from pathlib import Path

from traffic_eval.holdout_v2.official_run import classify_decision, preflight_official_run, run_official, score_case_reports
from traffic_eval.holdout_v2.freeze import DEFAULT_PROTOCOL
from traffic_eval.holdout_v2.validation import HOLDOUT_V2_QUOTAS
import yaml
import pytest


def test_decision_order_and_missing_metrics():
    thresholds = {"api_error_rate": .05, "any_recall_at_10": .95,
                  "unsupported_decisive_claim_count": 0}
    good = {"api_error_rate": 0, "any_recall_at_10": 1,
            "unsupported_decisive_claim_count": 0}
    assert classify_decision(good, thresholds) == "PASS_DEMO_CANDIDATE"
    assert classify_decision({**good, "api_error_rate": .1}, thresholds) == "INVALID_INFRASTRUCTURE_RUN"
    assert classify_decision({**good, "any_recall_at_10": .9}, thresholds) == "FAIL_QUALITY"
    assert classify_decision({"api_error_rate": 0}, thresholds) == "INVALID_PROTOCOL"


def test_preflight_requires_external_anchor_and_denies_existing_run(tmp_path, monkeypatch):
    monkeypatch.setattr("traffic_eval.holdout_v2.official_run.verify_frozen_bundle",
                        lambda *a, **k: {"passed": True})
    from traffic_eval.holdout_v2.freeze import DEFAULT_PROTOCOL
    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text("corpus")
    vectors = tmp_path / "vectors.bin"
    vectors.write_text("vectors")
    import hashlib
    corpus_sha = hashlib.sha256(corpus.read_bytes()).hexdigest()
    vector_sha = hashlib.sha256(vectors.read_bytes()).hexdigest()
    config = {**DEFAULT_PROTOCOL, "vector_cache_path": str(vectors), "corpus_path": str(corpus)}
    (tmp_path / "frozen").mkdir()
    (tmp_path / "frozen" / "manifest.json").write_text(json.dumps({"official_run_count": 0, "corpus_sha256": corpus_sha,
        "source_paths": {"corpus": str(corpus.resolve())}, "vector_cache_sha256": vector_sha}))
    (tmp_path / "frozen" / "protocol.json").write_text(json.dumps(DEFAULT_PROTOCOL))
    assert not preflight_official_run(tmp_path, current_config=config)["allowed"]
    assert not preflight_official_run(tmp_path, current_config=config, expected_manifest_sha256="wrong")["allowed"]
    anchor = hashlib.sha256((tmp_path / "frozen" / "manifest.json").read_bytes()).hexdigest()
    assert preflight_official_run(tmp_path, current_config=config, expected_manifest_sha256=anchor,
                                 expected_vector_cache_sha256=vector_sha)["allowed"]
    assert not preflight_official_run(tmp_path, current_config={**config, "answer_model": "wrong"},
        expected_manifest_sha256=anchor, expected_vector_cache_sha256=vector_sha)["allowed"]
    (tmp_path / "official-run").mkdir()
    assert "official_run_already_exists" in preflight_official_run(
        tmp_path, current_config=config, expected_manifest_sha256=anchor,
        expected_vector_cache_sha256=vector_sha)["errors"]


def test_reservation_is_single_use_and_receipt_redacted(tmp_path, monkeypatch):
    monkeypatch.setattr("traffic_eval.holdout_v2.official_run.preflight_official_run",
                        lambda *a, **k: {"allowed": True, "errors": []})
    (tmp_path / "frozen").mkdir()
    (tmp_path / "frozen" / "protocol.json").write_text(json.dumps({"thresholds": {"api_error_rate": .05,
        "any_recall_at_10": .95, "unsupported_decisive_claim_count": 0}, "answer_model": "m"}))
    metrics = {"api_error_rate": 0, "any_recall_at_10": 1, "unsupported_decisive_claim_count": 0}
    result = run_official(tmp_path, current_config={}, expected_manifest_sha256="a" * 64,
                          benchmark=lambda _: {"metrics": metrics, "question": "SECRET QUESTION"})
    assert result["decision"] == "INVALID_PROTOCOL"
    assert "SECRET QUESTION" not in (tmp_path / "official-run" / "receipt.json").read_text()
    assert not run_official(tmp_path, current_config={}, expected_manifest_sha256="a" * 64,
                            benchmark=lambda _: {"metrics": metrics})["allowed"]


def test_failed_adapter_consumes_reservation(tmp_path, monkeypatch):
    monkeypatch.setattr("traffic_eval.holdout_v2.official_run.preflight_official_run",
                        lambda *a, **k: {"allowed": True, "errors": []})
    (tmp_path / "frozen").mkdir()
    (tmp_path / "frozen" / "protocol.json").write_text(json.dumps({"thresholds": {"api_error_rate": .05}}))
    def fail(_):
        raise RuntimeError("SECRET QUESTION")
    result = run_official(tmp_path, current_config={}, expected_manifest_sha256="a" * 64, benchmark=fail)
    assert result["decision"] == "INVALID_PROTOCOL"
    assert "SECRET QUESTION" not in (tmp_path / "official-run" / "receipt.json").read_text()
    assert not run_official(tmp_path, current_config={}, expected_manifest_sha256="a" * 64, benchmark=fail)["allowed"]


@pytest.fixture
def complete_report(tmp_path):
    cases = [{"id": f"{kind}-{i}", "question_type": kind,
              "expected_citations": [f"D::c-{kind}-{i}"]}
             for kind, count in HOLDOUT_V2_QUOTAS.items() for i in range(count)]
    holdout = tmp_path / "holdout.yaml"
    holdout.write_text(yaml.safe_dump({"cases": cases}), encoding="utf-8")
    retrieval = [{"case_id": c["id"], "variant": DEFAULT_PROTOCOL["candidate_variant"],
                  "retrieval_call_count": 1, "retrieved_citations": c["expected_citations"],
                  "latency_ms": 1} for c in cases]
    answers = [{"case_id": c["id"], "model_id": DEFAULT_PROTOCOL["answer_model"],
                "answer_call_count": 1, "citations": c["expected_citations"],
                "citation_faithful": True, "required_fact_coverage": 1,
                "insufficient_context_acknowledged": True, "unsupported_decisive_claim": False,
                "latency_ms": 1, "api_error": False} for c in cases]
    report = {"retrieval_rows": retrieval, "answer_rows": answers,
              "candidate_variant": DEFAULT_PROTOCOL["candidate_variant"],
              "answer_model": DEFAULT_PROTOCOL["answer_model"],
              "individual_retry_allowed": False}
    return holdout, report


def test_complete_case_scoring_and_group_minimum(complete_report):
    holdout, report = complete_report
    scored = score_case_reports(holdout, report, DEFAULT_PROTOCOL)
    assert scored["case_count"] == 60
    assert classify_decision(scored["metrics"], DEFAULT_PROTOCOL["thresholds"]) == "PASS_DEMO_CANDIDATE"
    report["retrieval_rows"][0]["retrieved_citations"] = []
    report["retrieval_rows"][1]["retrieved_citations"] = []
    report["retrieval_rows"][2]["retrieved_citations"] = []
    report["retrieval_rows"][3]["retrieved_citations"] = []
    scored = score_case_reports(holdout, report, DEFAULT_PROTOCOL)
    assert scored["metrics"]["per_group_any_recall_at_10"] == .75
    assert classify_decision(scored["metrics"], DEFAULT_PROTOCOL["thresholds"]) == "FAIL_QUALITY"


def test_incomplete_or_duplicate_case_cannot_pass(complete_report):
    holdout, report = complete_report
    report["answer_rows"][-1] = dict(report["answer_rows"][0])
    with pytest.raises(ValueError):
        score_case_reports(holdout, report, DEFAULT_PROTOCOL)
