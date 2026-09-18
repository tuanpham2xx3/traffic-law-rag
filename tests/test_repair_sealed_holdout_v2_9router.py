import json
from copy import deepcopy
from pathlib import Path

import pytest

from scripts import repair_sealed_holdout_v2_9router as repair


def _case():
    return {
        "id": "c1", "split": "holdout_candidate", "question_type": "direct",
        "source_provenance": {"origin": "fixture"}, "question": "Q?", "answerable": True,
        "expected_answer": "Alpha. Beta.", "clarification_fields": [], "covered_scenarios": [],
        "required_facts": [
            {"text": "Alpha", "supported_by": ["a", "b"]},
            {"text": "Beta", "supported_by": ["a", "b"]},
        ],
        "expected_citations": ["a", "b"],
    }


def _chunks():
    return {"a": {"chunk_id": "a", "text": "Alpha"}, "b": {"chunk_id": "b", "text": "Beta"}}


def _audit(flag=True):
    return {"c1": {"case_id": "c1", "pass_1_verdict": "pass",
                    "pass_2_verdict": "fail" if flag else "pass",
                    "pass_1_reasons": [], "pass_2_reasons": ["citation minimality"] if flag else [],
                    "needs_human_review": flag}}


def test_citation_minimality_is_repaired_without_router():
    calls = []
    result = repair.repair_candidate({"cases": [_case()]}, _audit(), _chunks(),
                                     router=lambda **kw: calls.append(kw), model="m", prompt="p")
    assert calls == []
    fixed = result.candidate["cases"][0]
    assert fixed["required_facts"][0]["supported_by"] == ["a"]
    assert fixed["required_facts"][1]["supported_by"] == ["b"]
    assert fixed["expected_citations"] == ["a", "b"]


def test_scope_repair_may_change_only_allowed_fields():
    original = _case()
    audit = _audit()
    audit["c1"]["pass_1_reasons"] = ["question scope vehicle procedure ambiguity"]
    response = deepcopy(original)
    response["question"] = "Scoped Q?"
    response["expected_answer"] = "Alpha. Beta."
    response = {key: response[key] for key in repair.EDITABLE_FIELDS}
    result = repair.repair_candidate({"cases": [original]}, audit, _chunks(),
                                     router=lambda **kw: {"repair": response, "usage": {"total_tokens": 3}},
                                     model="m", prompt="p", deterministic=False)
    fixed = result.candidate["cases"][0]
    assert fixed["question"] == "Scoped Q?"
    assert fixed["id"] == original["id"]
    assert fixed["source_provenance"] == original["source_provenance"]


def test_stale_cache_is_not_reused(tmp_path):
    case = _case()
    key = repair.cache_key(case, _audit(), prompt="p", model="m")
    (tmp_path / f"{key}.json").write_text(json.dumps({"original_case_sha256": "stale", "repair": {}}))
    calls = []
    repair.repair_candidate({"cases": [case]}, _audit(), _chunks(), cache_dir=tmp_path,
                            router=lambda **kw: calls.append(kw) or {"status": "unresolved"},
                            model="m", prompt="p", deterministic=False)
    assert len(calls) == 1


def test_clean_cases_are_byte_for_byte_logically_unchanged():
    case = _case()
    result = repair.repair_candidate({"cases": [case]}, _audit(False), _chunks(),
                                     router=lambda **kw: pytest.fail("router called"), model="m", prompt="p")
    assert result.candidate["cases"][0] == case


def test_atomic_failure_preserves_existing_candidate(tmp_path, monkeypatch):
    path = tmp_path / "candidate.yaml"
    path.write_text("old\n", encoding="utf-8")
    monkeypatch.setattr(repair.os, "replace", lambda *_: (_ for _ in ()).throw(OSError("boom")))
    with pytest.raises(OSError):
        repair.atomic_write_yaml(path, {"cases": [_case()]})
    assert path.read_text(encoding="utf-8") == "old\n"


def test_invalid_repair_is_rejected():
    raw = {field: deepcopy(_case()[field]) for field in repair.EDITABLE_FIELDS}
    raw["required_facts"][0]["supported_by"] = ["missing"]
    with pytest.raises(ValueError, match="corpus"):
        repair.validate_repair(_case(), raw, _chunks())

