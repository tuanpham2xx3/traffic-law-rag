# Pre-LangGraph Retrieval Improvement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Improve corpus-v2 retrieval through deterministic legal-scope locking, guarded Gemini query rewriting, and a rebuilt BM25/E5 hybrid before adding LangGraph.

**Architecture:** Each capability is an isolated candidate behind a benchmark path. The original query and `bm25_safe_router` remain available, every candidate runs on Common Gold plus the 24-case fee suite, and runtime exposure happens only after regression gates pass.

**Tech Stack:** Python 3.12, pytest, current BM25 implementation, multilingual E5, Gemini/9Router for offline rewrite generation, JSONL/YAML benchmark artifacts.

**Spec:** `docs/03-corpus-data/corpus-v2/pre-langgraph-retrieval-research-2026-09-23.md`

## Global Constraints

- Do not alter the frozen 5,612-chunk corpus or release fingerprint.
- Keep `bm25_safe_router` as production default and rollback.
- A promoted candidate must retain fee/inspection All Recall@10 `1.00`.
- Never replace the original query with an LLM rewrite; fuse both lists.
- Do not hard-code Gold IDs or target chunks.
- Runtime must remain viable on a 2-vCPU/2-GB VPS with one worker.

## Review Focus

- Accented, unaccented, symbolic, and split-law aliases lock only the intended document family.
- Ambiguous Điều/Khoản/Điểm references fail open instead of returning empty results.
- Invalid or timed-out rewrites leave original-query retrieval unchanged.
- E5 caches with another corpus fingerprint or chunk ordering are rejected.
- Multi-evidence expansion improves coverage without evicting all exact top results.

---

### Task 1: Deterministic document/location lock

**Files:**
- Create: `traffic_rag/runtime/pre_langgraph_retriever.py`
- Modify: `traffic_rag/runtime/retriever.py`
- Create: `tests/test_pre_langgraph_retriever.py`
- Modify: `tests/test_retriever_runtime.py`

**Interfaces:**
- Consumes: `parse_legal_location`, `infer_doc_id`, and `search`.
- Produces: `resolve_legal_scope(query, index) -> LegalScope` and `search_document_locked(index, query, top_k, query_date=None)`.

- [ ] Write failing tests proving explicit TT79 queries lock `TT-79-2024-BCA`, split-law aliases stay in one family, and an isolated “Điểm b” does not over-lock.
- [ ] Run `py -3 -m pytest tests/test_pre_langgraph_retriever.py -q`; expect import/behavior failures.
- [ ] Implement an immutable `LegalScope`; accept only document aliases present in the index and legal locations with unambiguous parsed levels.
- [ ] Write failing tests for strict-location → document → full-corpus fallback, including a nonexistent point.
- [ ] Implement the fallback order with `normalized_rerank`; record every relaxation in returned filters.
- [ ] Add `bm25_text_normalized_location_locked` as an allowed runtime candidate without changing the default.
- [ ] Run `py -3 -m pytest tests/test_pre_langgraph_retriever.py tests/test_retriever_runtime.py -q`; expect all pass.
- [ ] Commit only Task 1 files with message `feat(retrieval): add conservative legal scope lock candidate`.

### Task 2: Reproducible B0/B1 benchmark gate

**Files:**
- Create: `scripts/benchmark_pre_langgraph_retrieval.py`
- Create: `tests/test_benchmark_pre_langgraph_retrieval.py`
- Generate: `data/laws/workspace_v2/eval/pre_langgraph_retrieval_20260923/phase_b1/`

**Interfaces:**
- Consumes: candidate names, corpus JSONL, Common Gold, and fee Gold.
- Produces: `benchmark.json`, `cases.jsonl`, `failures.md`, and `gate.json`.

- [ ] Write failing tests that reject fee recall below `1.00` and list fixed/regressed case IDs.
- [ ] Run `py -3 -m pytest tests/test_benchmark_pre_langgraph_retrieval.py -q`; expect failures.
- [ ] Implement a runner that evaluates B0 and B1 with identical corpus/top-k and never auto-promotes.
- [ ] Run Common Gold and fee smoke using `data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl` and the existing Gold YAML files.
- [ ] Inspect every regression by comparing expected chunks/docs, both top-10 lists, and scope-relaxation traces; fix only general resolver defects.
- [ ] Run focused tests; commit with `test(retrieval): add pre-langgraph ablation gate`.

### Task 3: Guarded offline Gemini query rewrite

**Files:**
- Create: `traffic_eval/retrieval/legal_query_rewrite.py`
- Create: `scripts/build_legal_query_rewrite_cache.py`
- Create: `tests/test_legal_query_rewrite.py`
- Modify: `scripts/benchmark_pre_langgraph_retrieval.py`

**Interfaces:**
- Produces `LegalQueryRewrite(rewritten_query, terms, confidence, source_query_hash)` and candidate B2 using original/rewrite RRF.

- [ ] Write failing tests rejecting rewrites that invent legal numbers, penalties, citations, or mismatch the source hash; invalid records must reproduce B1 results.
- [ ] Run `py -3 -m pytest tests/test_legal_query_rewrite.py -q`; expect failures.
- [ ] Implement strict validation: bounded Vietnamese text, maximum eight terms, no new legal number/citation/amount, typed rejection reasons.
- [ ] Implement an offline 9Router cache builder whose JSON-only prompt asks for terminology normalization, never an answer; persist model metadata but no key.
- [ ] Implement rank-only RRF over original and rewrite branches, preserving at least one original exact top result.
- [ ] Generate cache for benchmark queries and run B2; provider failure falls back per case to B1.
- [ ] If gates pass, expose the candidate and commit. If not, keep only reusable validator/benchmark code and document rejection.

### Task 4: Rebuild fingerprinted corpus-v2 E5 hybrid

**Files:**
- Modify: `traffic_eval/retrieval/embedding_vector_ablation.py`
- Create: `tests/test_corpus_v2_e5_manifest.py`
- Modify: `scripts/benchmark_pre_langgraph_retrieval.py`
- Generate: `data/laws/workspace_v2/vectors/corpus_v2_20260923_e5/manifest.json`

**Interfaces:**
- Produces vectors plus a manifest containing corpus SHA-256, ordered chunk IDs, model/revision, dimension, dtype, and count.

- [ ] Write failing tests rejecting wrong corpus hashes and reordered chunk IDs.
- [ ] Run `py -3 -m pytest tests/test_corpus_v2_e5_manifest.py -q`; expect failures.
- [ ] Add strict cache-manifest generation and loading validation.
- [ ] Build multilingual E5 embeddings offline from the exact frozen release; do not embed on VPS.
- [ ] Benchmark E5 alone, B1+E5 RRF, and B2+E5 RRF only if B2 passed; use a small predeclared fusion sweep.
- [ ] Record index size, cold/warm latency, and RSS with E5-small/base query encoders.
- [ ] Run retrieval regressions and commit with `feat(retrieval): rebuild fingerprinted corpus-v2 E5 hybrid` only when artifacts match the release.

### Task 5: Structural completion and final gate

**Files:**
- Modify: `traffic_rag/runtime/pre_langgraph_retriever.py`
- Modify: `tests/test_pre_langgraph_retriever.py`
- Create: `docs/03-corpus-data/corpus-v2/pre-langgraph-retrieval-results-2026-09-23.md`

**Interfaces:**
- Produces bounded direct-parent/direct-child completion and the final promote/reject report.

- [ ] Write failing tests: exhaustive-list queries add direct children only; atomic queries add no neighbors; expansion never crosses document families.
- [ ] Implement completion only for exhaustive/exception/simultaneous-evidence wording, with bounded reserved slots.
- [ ] Run the full matrix and citation smoke. Gates: Common All Recall@10 `>=0.85`, chunk recall `>=0.88`, MRR `>=0.70`, fee `24/24`, valid PDF/page `1.00`, and no sealed-holdout regression.
- [ ] Report accepted/rejected variants, fingerprints, commands, fixed/regressed IDs, latency/RSS, limitations, and runtime flag.
- [ ] Run `graphify update .` and focused/full retrieval tests.
- [ ] Commit the final candidate/report with `feat(retrieval): finalize pre-langgraph retrieval candidate`.
