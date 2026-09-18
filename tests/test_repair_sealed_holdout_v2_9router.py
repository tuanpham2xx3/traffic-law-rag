import subprocess
import sys
import json
from copy import deepcopy

import pytest

from scripts import repair_sealed_holdout_v2_9router as repair
from scripts.audit_sealed_holdout_v2_9router import PROMPTS
from traffic_eval.holdout_v2.validation import HOLDOUT_V2_QUOTAS


def bundle():
    cases = []
    for kind, count in HOLDOUT_V2_QUOTAS.items():
        for n in range(count):
            cases.append({"id": f"{kind}-{n}", "split": "holdout_candidate", "question_type": kind,
                          "question": "Q", "answerable": kind != "insufficient_context", "expected_answer": "A",
                          "clarification_fields": ["x"] if kind == "insufficient_context" else [],
                          "covered_scenarios": ["one", "two"] if kind == "insufficient_context" else [],
                          "required_facts": [{"text": "fact", "supported_by": ["chunk"]}],
                          "expected_citations": ["chunk"], "source_provenance": {"origin": "test"}})
    return {"schema_version": "test", "blueprint": dict(HOLDOUT_V2_QUOTAS), "cases": cases}


def audits(payload, verdict="pass"):
    rows = []
    for number in (1, 2):
        prompt_hash = repair.hashlib.sha256(PROMPTS[number].encode()).hexdigest()
        rows.append([{"case_id": c["id"], "audit_pass": number, "model_id": "m", "prompt_sha256": prompt_hash,
                      "case_sha256": repair.audit_case_hash(c), "verdict": verdict, "reasons": []} for c in payload["cases"]])
    merged = {c["id"]: {"case_id": c["id"], "pass_1_verdict": verdict, "pass_2_verdict": verdict,
                         "pass_1_reasons": [], "pass_2_reasons": []} for c in payload["cases"]}
    return rows[0], rows[1], merged


def test_exact_coverage_and_missing_audits_fail_closed():
    payload = bundle(); one, two, merged = audits(payload)
    with pytest.raises(ValueError): repair.validate_audit_coverage(payload["cases"], one[:-1], two, merged, model="m")
    with pytest.raises(ValueError): repair.validate_audit_coverage(payload["cases"], one, two, {"extra": {}}, model="m")


def test_negated_or_unrelated_chunk_cannot_pass_semantic_verifier():
    raw = {field: deepcopy(bundle()["cases"][0][field]) for field in repair.EDITABLE_FIELDS}
    raw["required_facts"] = [{"text": "drivers must wear helmet", "supported_by": ["chunk"]}]
    with pytest.raises(ValueError, match="verifier"):
        repair.validate_verification(raw, {"verdict": "fail", "scope_supported": False, "answer_supported": False,
                                            "facts": [{"fact_index": 0, "supported": False, "citation_ids": ["chunk"]}]})


def test_verifier_accepts_equivalent_positive_pass_boolean():
    raw = {field: deepcopy(bundle()["cases"][0][field]) for field in repair.EDITABLE_FIELDS}
    repair.validate_verification(raw, {"pass": True, "scope_supported": True, "answer_supported": True,
                                       "facts": [{"fact_index": 0, "supported": True, "citation_ids": ["chunk"]}]})


def test_repair_requires_independent_verifier_and_clean_cases_unchanged():
    payload = bundle(); _, _, merged = audits(payload, "risk"); calls = []
    def router(**kwargs):
        calls.append(kwargs["prompt"]); case = kwargs["payload"].get("case") or kwargs["payload"]["original_case"]
        fixed = {field: deepcopy(case[field]) for field in repair.EDITABLE_FIELDS}
        if kwargs["prompt"] == repair.REPAIR_PROMPT: return {"repair": fixed}
        return {"verdict": "pass", "scope_supported": True, "answer_supported": True,
                "facts": [{"fact_index": 0, "supported": True, "citation_ids": ["chunk"]}]}
    result = repair.repair_candidate(payload, merged, {"chunk": {"chunk_id": "chunk", "text": "fact"}}, router=router, verifier=router, model="m")
    assert len(calls) == 120 and result.report["unresolved"] == []


def test_repair_accepts_direct_field_response_from_the_repair_prompt():
    payload = bundle()
    payload["cases"][0]["question"] = "cần sửa"
    _, _, merged = audits(payload)
    merged[payload["cases"][0]["id"]].update({
        "pass_1_verdict": "risk", "pass_2_verdict": "risk",
        "pass_1_reasons": ["scope"], "pass_2_reasons": ["scope"],
    })

    def router(**kwargs):
        case = kwargs["payload"].get("case") or kwargs["payload"]["original_case"]
        fixed = {field: deepcopy(case[field]) for field in repair.EDITABLE_FIELDS}
        fixed["question"] = "đã sửa"
        if kwargs["prompt"] == repair.REPAIR_PROMPT:
            fixed["usage"] = {"total_tokens": 1}
            return fixed
        return {"verdict": "pass", "scope_supported": True, "answer_supported": True,
                "facts": [{"fact_index": 0, "supported": True, "citation_ids": ["chunk"]}]}

    result = repair.repair_candidate(
        payload, merged, {"chunk": {"chunk_id": "chunk", "text": "fact"}},
        router=router, verifier=router, model="m",
    )

    assert result.report["unresolved"] == []
    assert result.candidate["cases"][0]["question"] == "đã sửa"


def test_direct_repair_normalizes_transport_metadata_and_citation_union():
    fixed = {field: deepcopy(bundle()["cases"][0][field]) for field in repair.EDITABLE_FIELDS}
    fixed["required_facts"] = [
        {"text": "one", "supported_by": ["chunk-a", "chunk-b"]},
        {"text": "two", "supported_by": ["chunk-b", "chunk-c"]},
    ]
    fixed["expected_citations"] = ["wrong"]
    fixed["usage"] = {"total_tokens": 1}
    result = repair.normalize_direct_repair(fixed)
    assert set(result) == set(repair.EDITABLE_FIELDS)
    assert result["expected_citations"] == ["chunk-a", "chunk-b", "chunk-c"]


def test_unresolved_round_does_not_publish(tmp_path):
    path = tmp_path / "candidate.yaml"; path.write_text("old", encoding="utf-8")
    with pytest.raises(OSError):
        repair.publish_transaction(candidate_path=path, candidate=bundle(), report_path=tmp_path/"report.json", report={}, active_dir=tmp_path, round_number=1,
                                   inject=lambda stage: (_ for _ in ()).throw(OSError("injected")) if stage == "before_commit" else None)
    assert path.read_text(encoding="utf-8") == "old"


def test_transaction_rolls_back_after_archive_failure(tmp_path, monkeypatch):
    path = tmp_path / "candidate.yaml"; path.write_text("old", encoding="utf-8"); (tmp_path / "audit-pass-1.jsonl").write_text("audit", encoding="utf-8")
    original = repair.os.replace
    monkeypatch.setattr(repair.os, "replace", lambda src, dst: (_ for _ in ()).throw(OSError("archive failure")) if str(dst).endswith("round-1") else original(src, dst))
    with pytest.raises(OSError): repair.publish_transaction(candidate_path=path, candidate=bundle(), report_path=tmp_path/"report.json", report={}, active_dir=tmp_path, round_number=1)
    assert path.read_text(encoding="utf-8") == "old" and (tmp_path / "audit-pass-1.jsonl").read_text(encoding="utf-8") == "audit"


def test_direct_cli_help():
    result = subprocess.run([sys.executable, "scripts/repair_sealed_holdout_v2_9router.py", "--help"], capture_output=True, text=True)
    assert result.returncode == 0 and "--audit-pass-1" in result.stdout


def test_valid_but_mismatched_cache_is_quarantined_and_request_proceeds(tmp_path):
    provenance = {"case_sha256": "case", "audit_sha256": "audit", "prompt_sha256": "prompt", "model": "m", "round": 1}
    key = repair.canonical_hash({"kind": "repair", **provenance})
    path = tmp_path / f"{key}.json"
    path.write_text(json.dumps({"schema": repair.CACHE_SCHEMA, "provenance": {**provenance, "round": 99},
                                "response": {"status": "stale"}, "response_sha256": repair.canonical_hash({"status": "stale"})}), encoding="utf-8")
    calls = []
    result = repair._request_cached(tmp_path, "repair", provenance, lambda **kwargs: calls.append(kwargs) or {"status": "fresh"},
                                    prompt="p", payload={}, model="m")
    assert result == {"status": "fresh"} and len(calls) == 1
    assert path.exists() and list(tmp_path.glob(path.name + ".invalid*"))


def test_real_audit_writer_case_hash_is_accepted():
    import json
    from pathlib import Path
    import yaml
    root = Path("data/laws/workspace_v2/eval/sealed_holdout_v2/candidate")
    payload = yaml.safe_load((root / "provisional.yaml").read_text(encoding="utf-8"))
    cases = {str(case["id"]): case for case in payload["cases"]}
    row = json.loads((root / "audit-pass-1.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert row["case_sha256"] == repair.audit_case_hash(cases[row["case_id"]])
