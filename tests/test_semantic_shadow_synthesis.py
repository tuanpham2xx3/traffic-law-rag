import hashlib
import json
from unittest.mock import Mock

import pytest

from tools.eval import semantic_shadow_synthesis as tool
from traffic_rag.runtime.semantic_coverage import (
    CoverageContractError, evidence_payload, synthesis_prompt, verified_support_pack,
)


@pytest.fixture
def contract():
    question = "What conditions govern driving and what exception applies?"
    plan = {"aspects": [
        {"id": "a1", "source_span": "conditions govern driving", "role": "driver", "query": "driving conditions"},
        {"id": "a2", "source_span": "what exception applies", "role": "driver with exception", "query": "driving exception"},
    ]}
    chunk = {
        "chunk_id": "source-1", "text": "Drivers must satisfy age and health conditions; hold a valid licence appropriate to their vehicle.\n\nUNRELATED_PARAGRAPH must never be admitted by this quote.",
        "doc_id": "original-law", "article_path": {"article": "Article 7", "clause": "2"},
        "effective_date": "2025-01-01", "effective_date_verified": True,
        "validity": {"status_hint": "in_force"}, "heading_chain": ["ORIGINAL_METADATA_ONLY"],
    }
    coverage = {"coverage": [
        {"aspect_id": "a1", "status": "supported", "supports": [{"chunk_id": "source-1", "quote": "hold a valid licence appropriate to their vehicle."}], "reason": "MODEL_REASON_NOT_EVIDENCE"},
        {"aspect_id": "a2", "status": "missing", "supports": [], "reason": "MODEL_REASON_MISSING"},
    ]}
    return {"question": question, "plan": plan, "chunks": [chunk], "coverage": coverage}


def test_support_pack_excludes_model_reason_and_source_metadata(contract):
    pack = verified_support_pack(contract["coverage"], contract["plan"], contract["chunks"])
    serialized = json.dumps(pack)
    assert "MODEL_REASON" not in serialized
    assert "ORIGINAL_METADATA_ONLY" not in serialized
    assert "effective_date" not in serialized
    assert "original-law" not in serialized
    support = pack["aspects"][0]["extractive_supports"][0]
    assert support["chunk_id"] == "source-1"
    assert support["quote"] == contract["coverage"]["coverage"][0]["supports"][0]["quote"]
    assert support["source_context"] == contract["chunks"][0]["text"].split("\n\n")[0]
    assert "age and health" in support["source_context"]
    assert support["context_expanded"] is True
    assert support["context_review_required"] is False
    assert "UNRELATED_PARAGRAPH" not in serialized
    assert pack["semantic_vote_advisory"] is True


def test_forged_quote_is_rejected(contract):
    contract["coverage"]["coverage"][0]["supports"][0]["quote"] = "Drivers are exempt from holding any driving licence."
    with pytest.raises(CoverageContractError, match="support_not_exact_source_span"):
        verified_support_pack(contract["coverage"], contract["plan"], contract["chunks"])


def test_missing_aspect_is_preserved_and_cannot_be_omitted(contract):
    pack = verified_support_pack(contract["coverage"], contract["plan"], contract["chunks"])
    missing = pack["aspects"][1]
    assert missing["aspect_id"] == "a2"
    assert missing["status"] == "missing"
    assert missing["extractive_supports"] == []
    assert missing["requested_query"] == "driving exception"
    contract["coverage"]["coverage"].pop()
    with pytest.raises(CoverageContractError, match="incomplete_aspect_coverage"):
        verified_support_pack(contract["coverage"], contract["plan"], contract["chunks"])


def test_synthesis_prompt_uses_bounded_source_supports_only(contract):
    pack = verified_support_pack(contract["coverage"], contract["plan"], contract["chunks"])
    prompt = synthesis_prompt(contract["question"], pack)
    instructions, encoded = prompt.split("\n", 1)
    assert json.loads(encoded) == {"question": contract["question"], "support_pack": pack}
    assert "Use only exact extractive source supports" in instructions
    assert "Cite only IDs supplied in extractive supports" in instructions
    assert "If an aspect is missing/partial" in instructions
    assert "MODEL_REASON" not in prompt
    assert "ORIGINAL_METADATA_ONLY" not in prompt
    assert "original-law" not in prompt
    with pytest.raises(CoverageContractError):
        synthesis_prompt("x" * 8001, pack)


def _write(directory, name, value):
    (directory / name).write_text(json.dumps(value), encoding="utf-8")


def _invoke(monkeypatch, directory, stage, chunks):
    monkeypatch.setattr("sys.argv", ["semantic_shadow_synthesis", stage, "--dir", str(directory), "--chunks", str(chunks)])
    tool.main()


def test_prepare_never_loads_gold_and_retains_missing_aspects(tmp_path, monkeypatch, contract):
    loader = Mock(side_effect=AssertionError("Gold must not be loaded during prepare"))
    monkeypatch.setattr(tool, "load_cases", loader)
    _write(tmp_path, "questions.json", [{"id": "case-1", "question": contract["question"]}])
    _write(tmp_path, "packs.json", [{"id": "job-1", "case_id": "case-1", "variant": "per_aspect", "plan": contract["plan"], "sources": evidence_payload(contract["chunks"])}])
    _write(tmp_path, "assessor-results.json", {"results": [{"id": "job-1", "ok": True, "response": contract["coverage"]}]})
    _invoke(monkeypatch, tmp_path, "prepare", tmp_path / "unused-corpus.jsonl")
    loader.assert_not_called()
    jobs = json.loads((tmp_path / "synthesis-jobs.json").read_text(encoding="utf-8"))
    contracts = json.loads((tmp_path / "synthesis-contracts.json").read_text(encoding="utf-8"))
    assert len(jobs) == 1
    assert contracts[0]["support_pack"]["aspects"][1]["status"] == "missing"
    assert contracts[0]["admitted_chunks"] == evidence_payload(contract["chunks"])
    assert "MODEL_REASON" not in jobs[0]["prompt"]


@pytest.fixture
def report_files(tmp_path, contract):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(json.dumps(contract["chunks"][0]) + "\n", encoding="utf-8")
    _write(tmp_path, "corpus-manifest.json", {"sha256": hashlib.sha256(chunks.read_bytes()).hexdigest()})
    _write(tmp_path, "synthesis-contracts.json", [{"id": "job-1", "case_id": "case-1", "question": contract["question"], "admitted_chunks": evidence_payload(contract["chunks"])}])
    _write(tmp_path, "synthesis-results.json", {"results": [{"id": "job-1", "ok": True, "response": {"answer": contract["chunks"][0]["text"], "citations": ["source-1"]}, "usage": {"total_tokens": 10}, "elapsed_ms": 100}]})
    return tmp_path, chunks


def test_report_rehydrates_original_metadata_for_hard_verifier(report_files, monkeypatch, contract):
    directory, chunks = report_files
    gold_case = {"id": "case-1", "report_only_gold": True}
    loader = Mock(return_value=[gold_case])
    verifier = Mock(return_value={"verdict": "passed"})
    evaluator = Mock(return_value={"score": 1})
    monkeypatch.setattr(tool, "load_cases", loader)
    monkeypatch.setattr(tool, "verify_claim_aware_answer", verifier)
    monkeypatch.setattr(tool, "evaluate_answer", evaluator)
    _invoke(monkeypatch, directory, "report", chunks)
    assert loader.call_count == 2
    assert verifier.call_args.kwargs["admitted_chunks"] == contract["chunks"]
    assert verifier.call_args.kwargs["admitted_chunks"][0]["effective_date_verified"] is True
    assert verifier.call_args.kwargs["admitted_chunks"][0]["article_path"]["clause"] == "2"
    assert evaluator.call_args.args[0] == gold_case
    report = json.loads((directory / "synthesis-report.json").read_text(encoding="utf-8"))
    assert report["shadow_only"] is True
    assert report["promoted"] is False
    assert report["rows"][0]["hard_verifier"]["verdict"] == "passed"


def test_report_rejects_corpus_hash_drift_before_verification(report_files, monkeypatch):
    directory, chunks = report_files
    monkeypatch.setattr(tool, "load_cases", Mock(return_value=[]))
    verifier = Mock()
    monkeypatch.setattr(tool, "verify_claim_aware_answer", verifier)
    chunks.write_text(chunks.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Corpus hash drift"):
        _invoke(monkeypatch, directory, "report", chunks)
    verifier.assert_not_called()
    assert not (directory / "synthesis-report.json").exists()


def test_report_rejects_admitted_body_drift_even_with_valid_manifest(report_files, monkeypatch):
    directory, chunks = report_files
    monkeypatch.setattr(tool, "load_cases", Mock(return_value=[{"id": "case-1"}]))
    verifier = Mock()
    monkeypatch.setattr(tool, "verify_claim_aware_answer", verifier)
    contracts = json.loads((directory / "synthesis-contracts.json").read_text(encoding="utf-8"))
    contracts[0]["admitted_chunks"][0]["text"] = "Forged source body."
    _write(directory, "synthesis-contracts.json", contracts)
    with pytest.raises(ValueError, match="Source body drift"):
        _invoke(monkeypatch, directory, "report", chunks)
    verifier.assert_not_called()
