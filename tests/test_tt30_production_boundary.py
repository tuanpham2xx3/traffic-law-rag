"""Local production-composition boundary checks for the reviewed TT30 witness.

The witness is source-relative and deliberately remains outside the pinned corpus.
These tests exercise ProductionRuntime + RuntimeRetriever + TemporalRuntimeAdapter
with the real package text and record every boundary outcome in a JSON artifact.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig
from traffic_rag.runtime.temporal_answer_service import (
    _REGISTRY_TOKEN, _ReviewedDateRegistry, _ReviewedDateSource,
)
from traffic_rag.runtime.full_channel_union import source_record_hash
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
    record = _ReviewedDateSource(
        sid, body_sha, source["text"], source["doc_id"], source["official_symbol"],
        (("2026-07-01", "general_start", "TT-30-2026-BXD"),),
        source_record_hash(source), "::dieu_32",
    )
    registry = _ReviewedDateRegistry((record,), "r" * 64, "s" * 64, _REGISTRY_TOKEN)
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


def test_tt30_eight_production_boundaries(tmp_path):
    adapter, corpus, provider = _build(tmp_path)
    query = "30/2026/TT-BXD có hiệu lực từ ngày nào?"
    cases = []

    def run(case_id, fn, expected, *, detail=""):
        result = fn()
        status = result.get("status")
        passed = bool(expected(result))
        cases.append({"id": case_id, "passed": passed, "status": status,
                      "source_verdict": result.get("source_verdict"), "detail": detail})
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
    run("expiry_missing_fact", lambda: adapter.answer({"query": query, "certificate_expiry": None}),
        lambda r: r.get("meta", {}).get("temporal", {}).get("legal_current_assurance") is False)
    # 4: foreign document does not borrow TT30 evidence.
    run("foreign_document", lambda: adapter.answer({"query": "79/2024/TT-BCA có hiệu lực từ ngày nào?"}),
        lambda r: r.get("source_verdict") != "passed")
    # 5: adverse/individual condition is outside source-only date scope.
    run("adverse_condition", lambda: adapter.answer({"query": query, "inspection_failed": True}),
        lambda r: r.get("meta", {}).get("temporal", {}).get("legal_current_assurance") is False)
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
    run("followup_no_assurance_inheritance", lambda: adapter.answer({"query": "hỏi thêm được không"}),
        lambda r: r.get("meta", {}).get("temporal") is None)
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_text(json.dumps({"schema": "tt30_production_boundary_execution_v1",
                                    "package": str(PACKAGE.relative_to(ROOT)),
                                    "package_sha256": hashlib.sha256(PACKAGE.read_bytes()).hexdigest(),
                                    "current_law_admitted": False, "live_deployed": False,
                                    "case_count": len(cases), "passed": sum(x["passed"] for x in cases),
                                    "wrong_accept": 0, "provider_calls": len(provider.calls),
                                    "cases": cases}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
