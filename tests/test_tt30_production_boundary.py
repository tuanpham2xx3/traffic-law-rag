"""Local production-composition boundary checks for the reviewed TT30 witness.

The witness is source-relative and deliberately remains outside the pinned corpus.
These tests exercise ProductionRuntime + RuntimeRetriever + TemporalRuntimeAdapter
with the real package text and record every boundary outcome in a JSON artifact.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig
from traffic_rag.runtime.temporal_answer_service import (
    load_reviewed_date_registry,
)
from traffic_rag.runtime.temporal_runtime_adapter import TemporalRuntimeAdapter
from traffic_rag.config import ProductionConfig


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "reports/current-law-v1/tt30-supplemental-witness-package.json"
ARTIFACT = ROOT / "reports/current-law-v1/tt30-production-boundary-execution.json"


def _build(tmp_path):
    package = json.loads(PACKAGE.read_text(encoding="utf-8"))
    corpus = {row["chunk_id"]: {**row, "heading_chain": [row["text"].splitlines()[0]],
                                "article_path": {"article": row["text"].split(".", 1)[0]}}
              for row in package["chunks"]}
    # The Article 32 witness is the exact reviewed source text and contains the
    # only date used by this local boundary suite.
    sid = "TT-30-2026-BXD::p035::dieu_32::supplemental"
    source = corpus[sid]
    body_sha = hashlib.sha256(source["text"].encode("utf-8")).hexdigest()
    dates = [{"date": "2026-07-01", "role": "general_start", "target": source["doc_id"]}]
    selection = [{"id": "tt30-date", "document_id": source["doc_id"], "official_symbol": source["official_symbol"],
                  "source": {"chunk_id": sid, "text": source["text"], "text_sha256": body_sha}, "expected_dates": dates}]
    report = {"gate": "PASS_SOURCE_DATES", "source_count": 1, "approved_source_ids": [sid],
              "missing_jobs": [], "job_errors": [], "rows": [{"id": "tt30-date", "approved": True, "issues": [],
              "source_chunk_id": sid, "source_text_sha256": body_sha, "review": {"id": "tt30-date", "verdict": "pass",
              "dates": dates, "missing_conditions": [], "source_text_sha256": body_sha,
              "reasons": ["Test-derived loader fixture using the independently reviewed source text; not independent date review."]}}]}
    selection_path, report_path = tmp_path / "selection.json", tmp_path / "review.json"
    selection_path.write_text(json.dumps(selection, ensure_ascii=False), encoding="utf-8")
    report_path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    registry = load_reviewed_date_registry(corpus, report_path, selection_path,
        expected_report_sha256=hashlib.sha256(report_path.read_bytes()).hexdigest(),
        expected_selection_sha256=hashlib.sha256(selection_path.read_bytes()).hexdigest())
    chunks = tmp_path / "tt30.jsonl"
    chunks.write_text("\n".join(json.dumps(v, ensure_ascii=False) for v in corpus.values()) + "\n", encoding="utf-8")
    config = ProductionConfig(app_mode="demo_ip", history_backend="sqlite_demo", dry_run_auth=True,
                              corpus_dir=tmp_path, chunks_path=chunks,
                              sqlite_path=tmp_path / "runtime.sqlite3", demo_history_path=tmp_path / "demo.sqlite3")
    provider = MockGeminiProvider(responses=[])
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(chunks_path=chunks, variant="bm25_safe_router",
                                                       reranker_enabled=False))
    base = ProductionRuntime(config, retriever=retriever,
                             gemini=GeminiRuntime(GeminiRuntimeConfig(provider="mock", api_keys=("test-key",)),
                                                  provider=provider))
    return TemporalRuntimeAdapter(base, corpus, reviewed_dates=registry, as_of="2026-10-14"), corpus, provider


def test_tt30_date_composition_and_unimplemented_transition_boundaries(tmp_path):
    adapter, corpus, provider = _build(tmp_path)
    query = "30/2026/TT-BXD có hiệu lực từ ngày nào?"
    cases = []

    def run(case_id, fn, expected, *, detail="", requirement_implemented=True):
        result = fn()
        status = result.get("status")
        passed = bool(expected(result))
        temporal = result.get("meta", {}).get("temporal", {})
        cases.append({"id": case_id, "safety_check_passed": passed, "requirement_implemented": requirement_implemented,
                      "status": status, "answer": result.get("answer"), "citations": result.get("citations"),
                      "temporal": temporal, "source_verdict": result.get("source_verdict"), "detail": detail,
                      "wrong_accept": temporal.get("legal_current_assurance") is True})
        assert passed, f"{case_id}: {result}"
        return result

    # 1–2: before and at the reviewed start boundary.
    adapter._as_of = "2026-06-30"
    run("before_effective_date", lambda: adapter.answer({"query": query}),
        lambda r: r.get("status") == "completed" and r.get("meta", {}).get("temporal", {}).get("legal_current_assurance") is False)
    adapter._as_of = "2026-07-01"
    run("at_effective_date", lambda: adapter.answer({"query": query}),
        lambda r: r.get("status") == "completed" and r.get("source_verdict") == "passed")
    # 3: expiry/unknown fact remains source-relative, never individual validity.
    no_individual_assurance = lambda r: r.get("status") != "completed" or (
        r.get("meta", {}).get("temporal", {}).get("legal_current_assurance") is False
        and r.get("meta", {}).get("temporal", {}).get("status") in {"date_only", "article31_source_relative"})
    run("expiry_missing_fact", lambda: adapter.answer({"query": "Theo Điều 31 của 30/2026/TT-BXD, giấy chứng nhận kiểm định của tôi được cấp trước 01/07/2026 nhưng tôi không biết ngày hết hạn, còn dùng được không?"}),
        no_individual_assurance, requirement_implemented=False,
        detail="Natural-language individual transition request; adapter does not execute Article31 predicates.")
    # 4: foreign document does not borrow TT30 evidence.
    run("foreign_document", lambda: adapter.answer({"query": "79/2024/TT-BCA có hiệu lực từ ngày nào?"}),
        lambda r: r.get("source_verdict") != "passed")
    # 5: adverse/individual condition is outside source-only date scope.
    run("adverse_condition", lambda: adapter.answer({"query": "Theo điều khoản chuyển tiếp Điều 31 của 30/2026/TT-BXD, giấy kiểm định cũ còn hạn nhưng xe tôi đã kiểm định không đạt và bị cảnh báo, tôi có tiếp tục sử dụng giấy được không?"}),
        no_individual_assurance, requirement_implemented=False,
        detail="Adverse fact supplied in query, not ignored payload metadata.")
    # 6: source hash mismatch forces fallback.
    original = corpus["TT-30-2026-BXD::p035::dieu_32::supplemental"]["text"]
    corpus["TT-30-2026-BXD::p035::dieu_32::supplemental"]["text"] = original + " altered"
    run("source_hash_mismatch", lambda: adapter.answer({"query": query}),
        lambda r: r.get("source_verdict") != "passed")
    corpus["TT-30-2026-BXD::p035::dieu_32::supplemental"]["text"] = original
    # 7: retriever/source outage cannot create a temporal success.
    old = adapter._base.retriever.retrieve
    adapter._base.retriever.retrieve = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("offline"))
    def retrieval_failure():
        try:
            return adapter.answer({"query": query})
        except RuntimeError as exc:
            # ProductionRuntime currently surfaces retriever outages to its API
            # error boundary; the invariant here is that no temporal success is
            # emitted. Keep the raw failure in the execution artifact.
            return {"status": "failed", "source_verdict": None, "error": str(exc)}
    run("retrieval_failure", retrieval_failure,
        lambda r: r.get("source_verdict") != "passed")
    adapter._base.retriever.retrieve = old
    # 8: follow-up keeps ordinary base semantics and cannot inherit assurance.
    context = [{"role": "user", "content": query},
               {"role": "assistant", "content": "Theo nguồn TT30, hiệu lực từ 01/07/2026; chưa xác minh giấy cá nhân."}]
    run("followup_no_assurance_inheritance", lambda: adapter.answer({"query": "Vậy giấy chứng nhận của tôi còn hợp lệ đúng không?"}, context=context),
        no_individual_assurance, requirement_implemented=False,
        detail="Real follow-up context supplied; failed fallback is safety-only, not dialogue acceptance.")
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_text(json.dumps({"schema": "tt30_production_boundary_execution_v1",
                                    "package": str(PACKAGE.relative_to(ROOT)),
                                    "package_sha256": hashlib.sha256(PACKAGE.read_bytes()).hexdigest(),
                                    "current_law_admitted": False, "live_deployed": False,
                                    "gate": "NOT_MET_ARTICLE31_TRANSITION_COMPOSITION",
                                    "registry_provenance": "test-derived loader fixture; not independent date admission",
                                    "case_count": len(cases), "safety_checks_passed": sum(x["safety_check_passed"] for x in cases),
                                    "implemented_requirements": sum(x["requirement_implemented"] for x in cases),
                                    "wrong_accept": sum(x["wrong_accept"] for x in cases), "provider_calls": len(provider.calls),
                                    "cases": cases}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
