# Traffic-RAG — Source-Verified Vietnamese Road Traffic Law Q&A

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](traffic_rag/api/app.py)
[![React + TypeScript](https://img.shields.io/badge/Frontend-React%20%2B%20TS%20%2B%20Vite-61DAFB?logo=react&logoColor=black)](frontend/package.json)
[![ONNX INT8](https://img.shields.io/badge/Reranker-ONNX%20INT8%20CPU-005CED)](models/legal-reranker-int8/MANIFEST.json)
[![CI Workflow](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Traffic-RAG** is a production-hardened, citation-verified Retrieval-Augmented Generation system for Vietnamese road traffic law (**Luật Trật tự, an toàn giao thông đường bộ 2024**, **Nghị định 168/2024/NĐ-CP**, and implementing circulars).

It pairs deterministic Vietnamese legal query planning (**Parser V2 + RF15**), a quantized **CPU ONNX INT8 cross-encoder reranker** (`112.76 MB`), **P4 batched/deduplicated Claim-Wise Evidence Union**, and strict **refusal / numeric / transition / grounding verification guards** with a React + TypeScript web interface and PDF clause viewer.

> [!NOTE]
> **Production Branch (`main`):** Historical OCR curation artifacts, exploratory experiments, and raw training logs are archived on branch **`archive/research-full`**, keeping `main` focused on production code, deployment tooling, automated tests, and verified evaluation reports.

---

## Verified Key Results (`v1.0 → v1.1`)

All metrics below are backed directly by checked-in evaluation receipts in [`reports/v1.1/`](reports/v1.1/FINAL_E2E_REPORT.md):

| Area | `v1.0` Baseline | `v1.1` Production (`main`) | Impact / Receipt |
|---|---:|---:|---|
| **Multi-Claim CPU Latency (`Expanded90`, `n=87`)** | `P95 = 5691.18 ms` (`6/87 > 5s`) | **`P95 = 2827.30 ms`** (**`0/87 > 5s`**) | **`-50.32%` P95 latency** via batched/dedup ONNX ([`expanded90_v1_1_summary.json`](reports/v1.1/expanded90_v1_1_summary.json)) |
| **Retrieval Quality (`Expanded90` + P4, `n=87`)** | `Unit Recall@10 = 0.9061`, `MRR@10 = 0.8682` | `Unit Recall@10 = 0.9061`, **`MRR@10 = 0.8797`** | **`+0.0115` MRR@10**, `0` reranker fallbacks |
| **Offline Gate Completion (`n=90` / `Unseen Slang 16`)** | `85/87` (`97.70%`) / `14/16` (`87.50%`) | **`87/87` (`100%`)** / **`16/16` (`100%`)** | `3/3` OOS refusals, `0/2` transition violations |
| **Live Gemini E2E (`gemini-3.1-flash-lite`)** | *(offline only)* | Demo **`6/6`**, Slang **`16/16`**, Full **`85/87` (`97.70%`)** | **`0` ungrounded citations**, **`0` provider errors** ([`live_gemini_summary.json`](reports/v1.1/live_gemini_summary.json)) |
| **Concurrent Load (`1 / 5 / 10` workers)** | `1.167 req/s` (`10w`), `P95 = 12.07s` | **`1.502 req/s`** (`10w`), **`P95 = 8.23s`**, `0` errors | **`+28.7%` peak throughput**, `1.72 GB` Peak RSS |
| **VPS P6 Resource Benchmark (`CPU t=2 / t=4`)** | — | `112.76 MB` model, **`479–480 MB` Peak RSS**, **`493.5 / 299.0 ms` P95** | Passes P6 budget (`<=500 MB`, `<=2 GB`, `<=2s`) ([`p6_vps_benchmark.json`](reports/v1.1/p6_vps_benchmark.json)) |
| **Model Selection Discipline (Locked Test `n=100`)** | Locked test sealed | P5 `Case2A` kept **`RESEARCH_ONLY`** | Beats Canonical (`0.8828` vs `0.8167` nDCG@10) but fails vs PyTorch base on 2 doc groups ([`locked_test_receipt.json`](reports/v1.1/locked_test_receipt.json)) |

---

## System Architecture

```mermaid
flowchart LR
    U["User Query"] --> FE["React + Vite Web UI (frontend/)"]
    FE -->|"POST /v1/ask (SSE / Poll)"| API["FastAPI App (traffic_rag/api/)"]
    API --> PL["Parser V2 + RF15 Planner & OOS Refusal Guard"]
    PL --> BM25["BM25 Safe Router (4,825 verified chunks)"]
    BM25 --> ONNX["CPU ONNX INT8 Cross-Encoder (112.76 MB)"]
    BM25 --> P4["P4 Batched & Dedup Claim-Wise Union + Clause Expansion"]
    P4 --> ONNX
    ONNX --> LLM["Gemini Key-Pooled Generator + Fallback Rotation"]
    LLM --> VG["Deterministic Verification (Grounding, Role Numeric & Transition Guards)"]
    VG -->|"Verified Answer + PDF Citations"| FE
```

---

## Repository Layout (`main`)

```text
├── .github/workflows/ci.yml      # GitHub Actions CI (Backend Python 3.12 + Frontend Node 22)
├── LICENSE                       # MIT License
├── traffic_rag/                  # Core FastAPI backend, RF15 planner, P4 union, ONNX reranker, guards
├── traffic_corpus/               # Corpus chunking, schema & BM25 indexing runtime
├── traffic_eval/                 # Production Phase 7/10 rollout & cache gate modules
├── frontend/                     # React + TypeScript + Vite web app & PDF clause viewer
├── data/laws/runtime/corpus/     # Verified runtime corpus release (12 doc_ids, 4,825 chunks)
├── models/legal-reranker-int8/   # Canonical ONNX INT8 reranker manifest & metadata (SHA-256 verified)
├── config/                       # Non-secret YAML/JSON configs & *.env.example templates
├── deploy/                       # Production VPS/Daytona/Cloudflare scripts & DEPLOY_V1_1.md runbook
├── supabase/migrations/          # PostgreSQL schema migrations for encrypted chat history
├── tools/deploy/                 # Clean release bundle builder (build_v1_1_release_bundle.py)
├── tools/ops/                    # Release validation, smoke, and backup scripts
├── scripts/                      # Local Windows PowerShell verify & launch scripts
├── docs/                         # Curated engineering documentation & defense demo script
├── reports/v1.1/                 # Curated evaluation summaries, locked-test & VPS P6 receipts
└── tests/                        # Focused pytest verification suite
```

> [!IMPORTANT]
> **Canonical ONNX Weights:** Large binary artifacts under `models/legal-reranker-int8/` (`model-int8.onnx` at `112.76 MB` and `tokenizer.json` at `17.1 MB`) are excluded from git via `.gitignore` and pinned by exact size + SHA-256 in [`MANIFEST.json`](models/legal-reranker-int8/MANIFEST.json). CI and fresh checkouts verify the manifest, tracked metadata files, and runtime code while skipping weight-execution tests when the `.onnx` binary is absent; full local/production deployments verify all 6 files (`require_weights=True`).

---

## Quickstart

### Cross-Platform (Linux / macOS / CI)

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[production,dev]"

# Validate runtime legal corpus & ONNX manifest metadata
python -m traffic_rag.corpus_release validate data/laws/runtime/corpus/current
python -m pytest -q

# Start backend locally (defaults to BM25 safe router unless model-int8.onnx is placed under models/legal-reranker-int8/)
cp .env.example .env  # Add GEMINI_API_KEYS for live generation
uvicorn traffic_rag.api.local_main:app --host 127.0.0.1 --port 8000
```

### Windows PowerShell (One-Command Local Verify & Launch)

```powershell
# Verify Python 3.12, Node/npm, corpus, and ONNX SHA-256 manifest
powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -VerifyOnly

# Launch Backend (127.0.0.1:8000) + Frontend Vite Dev Server (127.0.0.1:5173)
Copy-Item .env.example .env
powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -EnableReranker
```

---

## Production Deployment (`v1.1`)

See [`deploy/DEPLOY_V1_1.md`](deploy/DEPLOY_V1_1.md) for full instructions covering:
1. **Clean Secret-Free Release Tarball (`tools/deploy/build_v1_1_release_bundle.py`):** Stages runtime sources, corpus, verified 6-file ONNX INT8 model, and built `frontend/dist/` while fail-closed blocking `.env`, keys, and raw research artifacts.
2. **VPS / Daytona + Supervisor + Cloudflare Tunnel (`HTTP/2`):** Includes [`deploy/daytona/preflight.sh`](deploy/daytona/preflight.sh) and instant symlink rollback (`rollback-app.sh` / `rollback-corpus.sh`).
3. **Frontend on Vercel:** Standalone SPA deployment (`frontend/vercel.json`) connecting to the tunneled API.

---

## Curated Engineering Documentation & Reports

| Document | Focus |
|---|---|
| [`docs/README.md`](docs/README.md) | Documentation index |
| [`docs/01-system-overview.md`](docs/01-system-overview.md) | System architecture, corpus, ONNX INT8 & UI overview |
| [`docs/02-research-journey.md`](docs/02-research-journey.md) | Retrieval & reranker experimentation journey |
| [`docs/03-e2e-evaluation-report.md`](docs/03-e2e-evaluation-report.md) | Consolidated `v1.0 → v1.1` E2E benchmarks & locked-test findings |
| [`docs/04-deployment-production.md`](docs/04-deployment-production.md) | Local flags, unseen slang & concurrent load benchmarks |
| [`docs/05-limitations-and-next-work.md`](docs/05-limitations-and-next-work.md) | Honest limitations, PDF coordinate status & roadmap |
| [`docs/06-defense-demo-script.md`](docs/06-defense-demo-script.md) | 6-query structured system walkthrough |
| [`reports/v1.1/FINAL_E2E_REPORT.md`](reports/v1.1/FINAL_E2E_REPORT.md) | Full Vietnamese E2E engineering sign-off report |

---

## Verification & Release Bundle Commands

```bash
# 1. Corpus & backend test suite
python -m traffic_rag.corpus_release validate data/laws/runtime/corpus/current
python -m pytest -q

# 2. Frontend unit/integration tests, lint & production build
cd frontend && npm test && npm run lint && npm run build && cd ..

# 3. Build self-contained secret-free deploy tarball (requires all 6 canonical ONNX files on disk)
python -m tools.deploy.build_v1_1_release_bundle --output-dir output/deploy-v1.2 --release-version v1.2.0
```
