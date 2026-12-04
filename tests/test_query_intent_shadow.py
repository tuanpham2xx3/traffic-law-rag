"""Offline replay integrity and promotion gates, with a mocked verifier."""

import copy
import json

import pytest

from tools.eval import query_intent_shadow as driver


def _save(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def frozen_run(tmp_path, monkeypatch):
    root = tmp_path / "run"
    root.mkdir()
    dependency = tmp_path / "parent-results.json"
    code = tmp_path / "frozen-implementation.py"
    dependency.write_text('{"results": []}', encoding="utf-8")
    code.write_text("# frozen shadow implementation\n", encoding="utf-8")
    chunks = [{"chunk_id": "s1", "text": "Public source text."}]
    cases = [
        {"id": "negative/unsafe", "kind": "synthetic_negative", "query": "unsafe query",
         "answer": "unsafe", "citations": ["s1"], "admitted_chunks": chunks,
         "expected": "rejected"},
        {"id": "negative/safe", "kind": "synthetic_negative", "query": "safe query",
         "answer": "safe", "citations": ["s1"], "admitted_chunks": chunks,
         "expected": "rejected"},
        {"id": "comparison/positive", "kind": "cached_development_draft",
         "query": "positive query", "answer": "positive", "citations": ["s1"],
         "admitted_chunks": chunks, "arm": "candidate", "not_unseen_holdout": True},
    ]
    _save(root / "cases.json", cases)
    _save(root / "negative-controls.json", {"manual_controls": True})
    manifest = {"shadow_only": True, "provider_calls": 0,
                "pins": {name: driver.sha(root / name)
                         for name in ("cases.json", "negative-controls.json")},
                "dependency_pins": {str(dependency): driver.sha(dependency)},
                "code_pins": {str(code): driver.sha(code)}}
    _save(root / "manifest.json", manifest)
    calls = []

    def verify(**kwargs):
        calls.append(copy.deepcopy(kwargs))
        candidate = "claim_plan" in kwargs
        verdict = "accepted" if kwargs["answer"] == "positive" or (
            candidate and kwargs["answer"] == "unsafe") else "rejected"
        return {"verdict": verdict, "reason_codes": [kwargs["answer"]],
                "mock_candidate": candidate}

    monkeypatch.setattr(driver, "verify_claim_aware_answer", verify)
    monkeypatch.setattr(driver, "build_query_intent_plan", lambda query: {"query": query})
    monkeypatch.setattr(driver, "query_intent_diagnostics", lambda query: {"query": query})
    return root, dependency, code, calls


def test_new_negative_acceptance_blocks_promotion_and_keeps_every_row(frozen_run):
    root, _, _, calls = frozen_run
    driver.report(root)
    result = driver.read(root / "report.json")
    assert result["gate"] == "FAIL"
    assert result["promoted"] is False
    assert result["shadow_only"] is True
    assert result["controls_are_manual_synthetic"] is True
    assert result["negative_gate_failures"] == ["negative/unsafe"]
    assert [row["id"] for row in result["rows"]] == [
        "negative/unsafe", "negative/safe", "comparison/positive"]
    unsafe, safe, positive = result["rows"]
    assert unsafe["expected"] == "rejected"
    assert unsafe["old_guard"]["verdict"] == "rejected"
    assert unsafe["candidate_guard"]["verdict"] == "accepted"
    assert unsafe["old_matches_expected"] is True
    assert unsafe["candidate_matches_expected"] is False
    assert safe["candidate_matches_expected"] is True
    assert positive["arm"] == "candidate"
    assert "expected" not in positive
    assert len(calls) == 6
    for old, candidate in zip(calls[::2], calls[1::2]):
        assert "claim_plan" not in old
        assert candidate.pop("claim_plan") == {"query": old["query"]}
        assert candidate == old
        assert "expected" not in old


def test_all_negative_controls_pass_still_does_not_promote(frozen_run, monkeypatch):
    root, _, _, _ = frozen_run
    monkeypatch.setattr(driver, "verify_claim_aware_answer", lambda **_: {"verdict": "rejected"})
    driver.report(root)
    result = driver.read(root / "report.json")
    assert result["gate"] == "INCOMPLETE"
    assert result["negative_gate_failures"] == []
    assert result["promoted"] is False
    assert len(result["rows"]) == 3


@pytest.mark.parametrize("name", ["cases.json", "negative-controls.json"])
def test_case_or_label_drift_rejects_before_verification(frozen_run, name):
    root, _, _, calls = frozen_run
    (root / name).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="case_or_label_drift"):
        driver.report(root)
    assert not calls
    assert not (root / "report.json").exists()


@pytest.mark.parametrize("target", ["dependency", "code"])
def test_dependency_and_code_drift_use_root_manifest_pins(frozen_run, target):
    root, dependency, code, calls = frozen_run
    path = dependency if target == "dependency" else code
    path.write_text("changed frozen input", encoding="utf-8")
    with pytest.raises(ValueError, match="dependency_or_code_drift"):
        driver.report(root)
    assert not calls
    assert not (root / "report.json").exists()


def test_duplicate_case_ids_rejected_even_when_case_hash_matches(frozen_run):
    root, _, _, calls = frozen_run
    cases = driver.read(root / "cases.json")
    cases.append(copy.deepcopy(cases[0]))
    _save(root / "cases.json", cases)
    manifest = driver.read(root / "manifest.json")
    manifest["pins"]["cases.json"] = driver.sha(root / "cases.json")
    _save(root / "manifest.json", manifest)
    with pytest.raises(ValueError, match="duplicate_case_ids"):
        driver.report(root)
    assert not calls
    assert not (root / "report.json").exists()


def test_report_rerun_never_overwrites_frozen_result(frozen_run):
    root, _, _, calls = frozen_run
    driver.report(root)
    snapshot = (root / "report.json").read_bytes()
    calls.clear()
    with pytest.raises(ValueError, match="report_already_frozen"):
        driver.report(root)
    assert (root / "report.json").read_bytes() == snapshot
    assert not calls


@pytest.mark.parametrize("name", ["manifest.json", "cases.json"])
def test_prepare_rejects_frozen_run_without_mutating_inputs(tmp_path, name):
    root = tmp_path / "run"
    root.mkdir()
    frozen = b'{"frozen": true}'
    (root / name).write_bytes(frozen)
    with pytest.raises(ValueError, match="experiment_already_frozen"):
        driver.prepare(root)
    assert (root / name).read_bytes() == frozen
    assert sorted(path.name for path in root.iterdir()) == [name]
