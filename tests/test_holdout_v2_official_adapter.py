from __future__ import annotations

import json
from pathlib import Path

import yaml

from traffic_eval.holdout_v2 import official_adapter


def test_answer_case_maps_frozen_schema() -> None:
    mapped = official_adapter._answer_case({
        "id": "c1", "question": "Q?", "question_type": "direct", "answerable": True,
        "expected_citations": ["DOC::1"],
        "required_facts": [{"text": "fact", "supported_by": ["DOC::1"]}],
    })
    assert mapped["case_id"] == "c1"
    assert mapped["query"] == "Q?"
    assert mapped["expected_required_facts"] == ["fact"]
    assert mapped["expected_refusal"] is False


def test_refusal_without_citation_is_not_unsupported_claim() -> None:
    assert official_adapter._unsupported_decisive_claim(
        {"answer": "Dữ liệu không đủ thông tin để xác định.", "citations": []},
        insufficient_context=False,
    ) is False


def test_hardened_prompt_contains_citation_guard() -> None:
    prompt = official_adapter._harden_prompt('{"rules": []}', insufficient_context=False)
    assert "MUST have at least one exact citation" in prompt


def test_adapter_emits_one_bound_row_per_case(tmp_path: Path, monkeypatch) -> None:
    corpus = tmp_path / "chunks.jsonl"
    chunk = {"chunk_id": "DOC::1", "doc_id": "DOC", "text": "fact", "enriched_text": "fact"}
    corpus.write_text(json.dumps(chunk) + "\n", encoding="utf-8")
    holdout = tmp_path / "holdout.yaml"
    holdout.write_text(yaml.safe_dump({"cases": [{
        "id": "c1", "question": "Q?", "question_type": "direct", "answerable": True,
        "expected_citations": ["DOC::1"], "required_facts": [{"text": "fact"}],
    }]}, allow_unicode=True), encoding="utf-8")
    monkeypatch.setattr(official_adapter, "build_bm25_index", lambda *a, **k: {})
    monkeypatch.setattr(official_adapter, "build_vector_retriever", lambda *a, **k: object())
    monkeypatch.setattr(
        official_adapter,
        "run_vector_variant",
        lambda **kwargs: ([{"chunk_id": "DOC::1"}], {}),
    )
    benchmark = official_adapter.build_official_benchmark(
        corpus_path=corpus,
        vector_cache_dir=tmp_path,
        router_key="key",
        candidate_variant="locked",
        answer_model="ag/gemini-3-flash",
        retrieval_top_k=10,
        context_chunks=18,
        context_chars=1200,
        request_answer=lambda **kwargs: ({"answer": "fact", "citations": ["DOC::1"]}, {}),
    )
    report = benchmark(holdout)
    assert report["individual_retry_allowed"] is False
    assert report["retrieval_rows"][0]["retrieval_call_count"] == 1
    assert report["answer_rows"][0]["answer_call_count"] == 1
    assert report["answer_rows"][0]["required_fact_coverage"] == 1.0
    assert report["answer_rows"][0]["citations"] == ["DOC::1"]
