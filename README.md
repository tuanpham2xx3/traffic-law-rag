# Traffic-RAG v1.0 — Vietnamese Road Traffic Law Q&A

**Traffic-RAG** is a source-verified retrieval-augmented generation system for Vietnamese road traffic law, combining a structured statutory corpus, a CPU-packaged ONNX INT8 cross-encoder reranker, label-blind **P4 Claim-Wise Evidence Union**, and deterministic refusal/numeric/transition verification guards.

> [!NOTE]
> Full Vietnamese thesis & defense documentation lives in [`docs/09-thesis-demo/`](docs/09-thesis-demo/README.md), including the [6-query defense demo script](docs/09-thesis-demo/06-defense-demo-script.md).

---

## Quickstart (Local Verify & Run)

Prerequisites:
- **Python 3.12** (`py -3.12`) with `fastapi`, `onnxruntime`, `pytest`, `tokenizers`, `uvicorn`
- **Node.js & npm** with dependencies installed in [`frontend/`](frontend/) (`npm ci`)
- Validated runtime corpus at [`data/laws/runtime/corpus/current/`](data/laws/runtime/corpus/current/) and canonical ONNX model at [`models/legal-reranker-int8/`](models/legal-reranker-int8/)

### 1. Verify Environment, Corpus & ONNX SHA-256

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -VerifyOnly
```

This verifies Python 3.12 dependencies, Node/npm + `frontend/node_modules`, `traffic_rag.corpus_release validate`, and byte sizes + SHA-256 checksums for all 6 files in [`models/legal-reranker-int8/MANIFEST.json`](models/legal-reranker-int8/MANIFEST.json) (including `model-int8.onnx`: `6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`).

### 2. Configure `.env` & Launch Local BE + FE

```powershell
Copy-Item .env.example .env
# Edit .env to add your LLM provider key if running live generation
powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -EnableReranker
```

Defaults:
- Backend (`traffic_rag.api.local_main:app`): `http://127.0.0.1:8000`
- Frontend (Vite dev server from `frontend/`): `http://127.0.0.1:5173`
- Flags: `-SkipFrontend`, `-BackendPort <port>`, `-FrontendPort <port>`, `-VerifyOnly`, `-EnableReranker`

---

## P4 & Runtime Feature Flags

Configured via environment variables (see [`.env.example`](.env.example) and [`traffic_rag/runtime/retriever.py`](traffic_rag/runtime/retriever.py)):

| Variable | Default | Description |
|---|---|---|
| `RETRIEVER_VARIANT` | `bm25_safe_router` | Safe-routed BM25 first-stage retriever |
| `TRAFFIC_RAG_RF15_ENABLED` | `true` | RF15 situation planner and scope/leaf policy |
| `TRAFFIC_RAG_PARSER_V2_MODE` | `serve` | Parser V2 (`TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT=100`, `KILL_SWITCH=false`) |
| `TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE` | `serve` | Evidence-candidate retrieval path for non-profile reference queries |
| `TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD` | `true` | Role-aware numeric verification (strips list ordinals `1.`, `2)`) |
| `TRAFFIC_RAG_RERANKER_ENABLED` | `false` | Enable CPU ONNX INT8 cross-encoder reranker (`-EnableReranker` sets `true`) |
| `TRAFFIC_RAG_RERANKER_MODEL_PATH` | `models/legal-reranker-int8/model-int8.onnx` | Canonical ONNX INT8 model path |
| `TRAFFIC_RAG_RERANKER_CANDIDATE_K` | `20` | First-stage candidates passed to reranker |
| `TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS` | `5000` | CPU reranker timeout budget in ms (use `15000` for CPU P4 multi-claim) |
| `TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED` | `false` | **Opt-in P4:** Label-blind atomic claim decomposition & budgeted evidence union |
| `TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED` | `false` | **Opt-in P4:** Pull sibling clauses/points from the same cited article |
| `TRAFFIC_RAG_ARTICLE_CLAUSE_PULL_MAX` | `3` | Max sibling clauses pulled per article (`1..10`) |
| `TRAFFIC_RAG_PDF_BASE_URL` | `""` | Base URL for public PDF assets used by `/viewer?citation=...` |

---

## Git Flow Workflow

This repository follows **Git Flow**:
- `main`: Protected release branch (tagged releases such as `v1.0`).
- `develop`: Integration branch where validated phases and feature PRs merge (`main` ← `develop` ← `feat/*` / `fix/*` / `chore/*`).
- Work is developed on scoped feature branches (e.g. `feat/p4-claim-evidence-union`, `feat/p4-runtime-integration`, `fix/expanded90-refusal-and-ui`, `chore/runtime-packaging-and-cleanup`, `feat/final-acceptance-benchmark`, `docs/v1-release-and-defense-script`) and merged into `develop` only after passing the pre-release test gates.

---

## Verified v1.0 Metrics

All metrics below are directly sourced from the committed reports on `develop`:

| Area | Metric / Decision | Source |
|---|---|---|
| **Corpus & Packaging** | `37` unified source files / `33` instruments ([`unified37/v1`](data/laws/unified37/v1/README.md)); runtime corpus [`corpus-v1-validity-candidate-20260704-v8`](data/laws/runtime/corpus/current/corpus-manifest.json) (`12` `doc_id`s, `14` files, `4,825` chunks); ONNX INT8 `model-int8.onnx` (`sha256=6e40bc00...`) | [`MANIFEST.json`](models/legal-reranker-int8/MANIFEST.json), [`corpus_v1_stats.json`](data/laws/runtime/corpus/current/corpus_v1_stats.json) |
| **Reranker Selection (`TRAIN431` & `anchoring-v1`)** | `RETAIN_BASELINE` → `RETAIN_BASELINE_FINAL` (`locked_test_read=false`, `model_promoted=false`). Anchoring recovered `v3-val-026` (`12→4`) and moved `v3-val-007` (`23→11`), keeping frozen Base (`70/70` `All-fact@10`) as canonical | [`COLAB_RESULT_2026-12-04.md`](reports/train431-learning-curve-v1/anchoring-v1/COLAB_RESULT_2026-12-04.md) |
| **P4 on `validation70`** | Multi-claim slice (`5/70`): `All-fact@5` **`80.00% → 100.00%`**, `All-fact@3` **`60.00% → 80.00%`**, `Fact recall@5` **`90.00% → 100.00%`** (`v3-val-007` rank `6→4`, `v3-val-026` rank `4→3`) | [`comparison.md`](reports/p4-claim-evidence-union-v1/comparison.md) |
| **P4 on `Expanded90` (`n=87` answerable, offline extractive)** | `Unit Recall@10`: **`0.8889 → 0.9061`** (`+0.0172`); `All-Required-Unit Hit@10`: **`0.8391 → 0.8506`** (`+0.0115`); `Unit MRR@10`: **`0.8510 → 0.8682`**; `0` reranker fallbacks (`6/87` multi-claim queries >5s on CPU) | [`BENCHMARK_REPORT.md`](reports/phase4-final-acceptance/BENCHMARK_REPORT.md), [`summary.json`](reports/phase4-final-acceptance/summary.json) |
| **Phase 2 Refusal / Transition / UI Gates (`n=90`)** | `answerable_completed`: **`85/87` (`97.70%`)** (`1` false refusal + `1` over-clarification remaining); `3/3` OOS refusals preserved; `transition_forbidden_claim_triggered`: **`0/2`**; single `frontend/` with `request_controls_stuck` fixed | [`AUDIT.md`](reports/phase2-refusal-audit/AUDIT.md), [`summary.json`](reports/phase4-final-acceptance/summary.json) |
| **Phase 4 Unseen Slang & Load (`1/5/10` workers)** | Unseen suite: **`14/16` (`87.50%`)** pass (`11/12` answerable, `4/4` OOS); Concurrent load (`10/15/20` requests): **`0` errors**, Peak RSS **`733.09 / 1157.32 / 1696.19 MB`** | [`BENCHMARK_REPORT.md`](reports/phase4-final-acceptance/BENCHMARK_REPORT.md), [`load_test.json`](reports/phase4-final-acceptance/load_test.json) |

---

## Pre-Release Verification Commands

```powershell
# 1. Local environment, corpus & ONNX SHA-256 check
powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -VerifyOnly

# 2. TRAIN431 role-aware selection contract
py -3.12 -B -m tools.eval.verify_train431_learning_curve `
  --bundle reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5 `
  --cpu-fixture reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v5.json

# 3. Backend focused acceptance suite
py -3.12 -B -m pytest `
  tests/test_claim_evidence_union.py `
  tests/test_p4_runtime_integration.py `
  tests/test_phase2_refusal_and_transition_fixes.py `
  tests/test_phase3_packaging.py `
  tests/test_phase4_benchmark.py `
  tests/test_traffic_rag_runtime_api.py -q

# 4. Frontend tests, lint & production build
Set-Location frontend
npm test
npm run lint
npm run build
```

---

## Ingestion & Embedding Tools (Historical Stage 2 Utilities)

For offline PDF ingestion (`traffic_corpus.ingestion`) and local `intfloat/multilingual-e5-base` index experiments (`embedding.embed_index`), see [`pyproject.toml`](pyproject.toml) and [`docs/03-corpus-data/`](docs/03-corpus-data/ingestion-readme.md):

```powershell
py -3.12 -m traffic_corpus.ingestion --manifest data/laws/corpus_v1_manifest.yaml --dry-run
py -3.12 -m embedding.embed_index --device cpu
```
