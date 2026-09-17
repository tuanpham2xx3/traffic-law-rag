import json
from pathlib import Path

from traffic_eval.holdout_v2.official_run import classify_decision, preflight_official_run, run_official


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
    config = {**DEFAULT_PROTOCOL, "vector_cache_sha256": "v", "corpus_sha256": "c"}
    (tmp_path / "frozen").mkdir()
    (tmp_path / "frozen" / "manifest.json").write_text(json.dumps({"official_run_count": 0, "corpus_sha256": "c"}))
    (tmp_path / "frozen" / "protocol.json").write_text(json.dumps(DEFAULT_PROTOCOL))
    assert not preflight_official_run(tmp_path, current_config=config)["allowed"]
    assert not preflight_official_run(tmp_path, current_config=config, expected_manifest_sha256="wrong")["allowed"]
    import hashlib
    anchor = hashlib.sha256((tmp_path / "frozen" / "manifest.json").read_bytes()).hexdigest()
    assert preflight_official_run(tmp_path, current_config=config, expected_manifest_sha256=anchor,
                                 expected_vector_cache_sha256="v")["allowed"]
    assert not preflight_official_run(tmp_path, current_config={**config, "answer_model": "wrong"},
        expected_manifest_sha256=anchor, expected_vector_cache_sha256="v")["allowed"]
    (tmp_path / "official-run").mkdir()
    assert "official_run_already_exists" in preflight_official_run(
        tmp_path, current_config=config, expected_manifest_sha256=anchor,
        expected_vector_cache_sha256="v")["errors"]


def test_reservation_is_single_use_and_receipt_redacted(tmp_path, monkeypatch):
    monkeypatch.setattr("traffic_eval.holdout_v2.official_run.preflight_official_run",
                        lambda *a, **k: {"allowed": True, "errors": []})
    (tmp_path / "frozen").mkdir()
    (tmp_path / "frozen" / "protocol.json").write_text(json.dumps({"thresholds": {"api_error_rate": .05,
        "any_recall_at_10": .95, "unsupported_decisive_claim_count": 0}, "answer_model": "m"}))
    metrics = {"api_error_rate": 0, "any_recall_at_10": 1, "unsupported_decisive_claim_count": 0}
    result = run_official(tmp_path, current_config={}, expected_manifest_sha256="a" * 64,
                          benchmark=lambda _: {"metrics": metrics, "question": "SECRET QUESTION"})
    assert result["decision"] == "PASS_DEMO_CANDIDATE"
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
    assert result["decision"] == "INVALID_INFRASTRUCTURE_RUN"
    assert "SECRET QUESTION" not in (tmp_path / "official-run" / "receipt.json").read_text()
    assert not run_official(tmp_path, current_config={}, expected_manifest_sha256="a" * 64, benchmark=fail)["allowed"]
