"""Local frozen-driver checks; no provider calls or live changes."""
import copy
import hashlib
import json

import pytest

from tools.eval import source_relation_shadow as driver
from traffic_rag.runtime.source_relation_obligations import relation_catalogue


def save(root, name, data):
    (root / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def frozen(root):
    source = {"chunk_id": "TT-65-2024-BCA::dieu_6::khoan_5::0001",
              "doc_id": "TT-65-2024-BCA", "text": "Theo khoản 3 Điều này."}
    target = {"chunk_id": "TT-65-2024-BCA::dieu_6::khoan_3::0001",
              "doc_id": "TT-65-2024-BCA", "text": "Kiểm tra lý thuyết."}
    chunks = [source, target]
    files = {
        "sources.json": chunks,
        "catalogue.json": relation_catalogue(chunks, [target["chunk_id"]]),
        "contracts.json": [{"id": "control", "kind": "manual_control",
                            "plan": {"aspects": [{"id": "a1"}]}}],
        "control-labels.json": [{"id": "control", "expected_relations": []}],
        "jobs.json": [{"id": "control", "prompt": "Frozen prompt"}],
    }
    for name, data in files.items():
        save(root, name, data)
    save(root, "manifest.json", {"pins": {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in files}})
    record = {"id": "control", "ok": True,
              "prompt_sha256": hashlib.sha256(b"Frozen prompt").hexdigest(),
              "response": {"aspects": [{"aspect_id": "a1", "relations": []}]}}
    save(root, "results.json", {"results": [record]})
    return record


def test_valid_manual_control_matches_without_draft_or_model(tmp_path):
    frozen(tmp_path)
    driver.review_report(tmp_path)
    report = driver.read(tmp_path / "review-report.json")
    assert len(report["rows"]) == 1
    assert report["rows"][0]["expected_matched"] is True
    assert driver.read(tmp_path / "draft-jobs.json") == []


@pytest.mark.parametrize("name", ["sources.json", "catalogue.json", "contracts.json", "control-labels.json", "jobs.json"])
def test_any_frozen_input_drift_rejected_before_writing_report(tmp_path, name):
    frozen(tmp_path)
    (tmp_path / name).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="frozen_input_drift"):
        driver.review_report(tmp_path)
    assert not (tmp_path / "review-report.json").exists()


@pytest.mark.parametrize("records", ["duplicate", "unknown"])
def test_duplicate_or_unknown_results_fail_closed(tmp_path, records):
    record = frozen(tmp_path)
    if records == "duplicate":
        rows = [record, copy.deepcopy(record)]
    else:
        record["id"] = "unknown"
        rows = [record]
    save(tmp_path, "results.json", {"results": rows})
    with pytest.raises(ValueError, match="duplicate_or_unknown_result"):
        driver.review_report(tmp_path)


@pytest.mark.parametrize("failure", ["missing", "provider", "prompt", "schema", "missing_response"])
def test_failed_result_remains_in_review_denominator(tmp_path, failure):
    record = frozen(tmp_path)
    if failure == "missing":
        rows = []
    else:
        rows = [record]
        if failure == "provider":
            record["ok"] = False
        elif failure == "prompt":
            record["prompt_sha256"] = "wrong"
        elif failure == "missing_response":
            record.pop("response")
        else:
            record["response"] = {"aspects": []}
    save(tmp_path, "results.json", {"results": rows})
    driver.review_report(tmp_path)
    report = driver.read(tmp_path / "review-report.json")
    assert len(report["rows"]) == 1
    assert report["rows"][0]["error_class"]
    assert "expected_matched" not in report["rows"][0]


def test_repeated_report_cannot_overwrite_frozen_review_evidence(tmp_path):
    record = frozen(tmp_path)
    driver.review_report(tmp_path)
    before = (tmp_path / "review-report.json").read_bytes()
    record["ok"] = False
    save(tmp_path, "results.json", {"results": [record]})
    with pytest.raises(ValueError, match="draft_contracts_already_frozen"):
        driver.review_report(tmp_path)
    assert (tmp_path / "review-report.json").read_bytes() == before
