# Live LLM End-to-End Verification & Production Readiness v1.1 Report

- **Branch:** `feat/overnight-2026-12-07`
- **Provider / Model:** `google_gemini` / `gemini-3.1-flash-lite` (10-key pool loaded internally via `traffic_rag.runtime.gemini`)
- **Canonical ONNX Model:** `models/legal-reranker-int8/model-int8.onnx` (`sha256=6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`)
- **Direction B P4 & Phase 2 Flags:** `TRAFFIC_RAG_RERANKER_ENABLED=true`, `TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED=true`, `TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED=true`, `TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS=15000`, `TRAFFIC_RAG_RF15_ENABLED=true`, `TRAFFIC_RAG_PARSER_V2_MODE=serve`, `TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE=serve`, `TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD=true`

## 1. Live End-to-End Verification Summary (Post-Fix)

| Suite | Passed | Answerable Completed | OOS Refused | Ungrounded Citations | Forbidden Claims | Numeric Guard Errors | E2E P50 / P95 (ms) | Live Gemini E2E P50 / P95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Defense Demo (`n=6`) | **6/6 (100.0%)** | **4/4 (100.0%)** | **2/2** | 0 | 0 | 0 | 9.99 / 3544.36 | 2302.27 / 3544.36 |
| Unseen Slang (`n=16`) | **16/16 (100.0%)** | **12/12 (100.0%)** | **4/4** | 0 | 0 | 0 | 2837.37 / 9707.85 | 3719.02 / 9707.85 |
| Expanded90 Stratified Slice (`n=30`) | **30/30 (100.0%)** | **27/27 (100.0%)** | **3/3** | 0 | 0 | 0 | 19.08 / 5866.07 | 3799.97 / 5866.07 |
| Expanded90 Full (`n=90`) | **87/90 (96.67%)** | **85/87 (97.70%)** | **3/3** | 0 | 1* | 0 | 2886.46 / 19847.74 | 3794.16 / 21207.72 |

- **Stratified Slice Coverage (`n=30`):** Covered all 9 P4 multi-claim cases, both transition cases (`gqv2_val_tt79_old_registration_forms_until_2025`, `gqv2_new_dev_016_old_a1_unexchanged_scope` — `0/2` forbidden claims), all 3 OOS cases (`3/3` refused), plus alcohol, speeding, license-points recovery, validity (`effective_date`, `repeal`, `replacement`), inspection, traffic rules, and road infrastructure.
- **Full Expanded90 Live Run (`n=90`, completed across all 90 queries with 0 provider errors):**
  - **Answerable Completed:** `85/87` (**97.70%**, target `>= 95%`), **OOS Refused:** `3/3` (**100%**), **Transition Forbidden Claims:** `0/2`, **Ungrounded Citations:** `0`, **Numeric Guard Errors:** `0`, **Provider Errors:** `0` (`69` live Gemini calls across `58` non-contract cases).
  - **3 Remaining Non-Passing Rows (`expanded90_results.jsonl`):**
    1. `gqv2_val_040_rental_driver_license_requirements`: Runtime completed (`status=completed`, `source_verdict=passed`, expected citations `0933`, `0934` present); Gold lexical `forbidden_claim_match` falsely flagged the negated answer clause `"không thực hiện trừ điểm ... đang trong thời hạn bị tước quyền sử dụng"` (`*` above — false positive in lexical matcher, not a runtime error).
    2. `gqv2_new_dev_019_first_inspection_exemption`: Runtime failed closed (`source_verification_failed` / `source_required_fact_unsupported`).
    3. `gqv2_val_045_clean_vehicle_inspection_transition`: Runtime failed closed (`source_verification_failed` / `provider_empty_citations`).
- **Defense Demo Situation 6 Citation Resolution:** `4/4` unique returned citations resolved cleanly via `CitationResolver` with `TRAFFIC_RAG_PDF_BASE_URL` enabled (`0` missing).

## 2. Genuine Live LLM Bugs Found & Fixed

Initial live execution uncovered three real production defects (masked under `OfflineGroundedGenerator` / mock tests):

1. **Invalid API key in pool stalled all subsequent requests (`traffic_rag/runtime/gemini.py`):**
   - *Symptom:* One key in the pool returned HTTP `400 INVALID_ARGUMENT` (`API_KEY_INVALID`). `UrlLibGeminiProvider` mapped it to `provider_error`, which never rotated and never put the bad key on cooldown, leaving `_next_key_index` pinned on the bad key for every later query.
   - *Fix:* Added `_http_error_class()` to classify HTTP 400 API-key errors as `invalid_api_key` (without leaking raw keys/bodies), rotate via `rotate_on_quota_exceeded`, and place the bad key on `KEY_COOLDOWN_ERRORS` cooldown.
   - *Regression Test:* `tests/test_gemini_runtime.py::test_invalid_api_key_rotates_and_cools_down_without_stalling_pool`.

2. **Pre-rebuild reviewed contract chunk IDs broke `/v1/citations/resolve` (`traffic_rag/runtime/__init__.py`):**
   - *Symptom:* `demo_01_car_speed_20_to_35` returned `ND-168-2024::dieu_6::khoan_6::diem_a::0121` from `reviewed_demo_contract_answer()`, which did not exist in the rebuilt `corpus_v1_chunks.jsonl` (`0103`), causing `CitationResolver` to report it missing (404 on `/viewer`).
   - *Fix:* Extracted shared `_resolve_corpus_chunk_ids()` helper used by both `_pin_reviewed_profile_targets()` and the `reviewed_contract` return path in `ProductionRuntime.answer()`, mapping pre-rebuild chunk IDs (and `-P1`/`-P2` suffixes) onto active corpus IDs (e.g. `0121 -> 0103`).
   - *Regression Test:* `tests/test_traffic_rag_runtime_api.py::test_reviewed_demo_contract_resolves_rebuilt_corpus_chunk_ids`.

3. **Numeric guard rejected query-echoed temporal labels (`traffic_rag/runtime/legal_candidate_gate.py`):**
   - *Symptom:* Under Live Gemini on `gqv2_val_044_tt47_replacement_date` and `trans_02_gplx_a1_old_scope`, when the LLM naturally echoed the user's reference date (`Ngày 20/12/2024`) or year (`năm 2020`, `năm 2025`), `verify_legal_candidate_answer()` rejected valid answers with `legal_candidate_number_unsupported`.
   - *Fix:* Exempted exact calendar dates (`DD/MM/YYYY`, `ngày DD tháng MM năm YYYY`) and `năm YYYY` temporal labels echoed from `query` when not followed by a quantity unit (`đồng`, `triệu`, `điểm`, `km`, `mg`, etc.).
   - *Regression Test:* `tests/test_candidate_reference_numbers.py::test_query_reference_date_and_year_echo_are_exempted_only_as_temporal_labels`.

## 3. Local Deploy & API Smoke Check (`127.0.0.1:8011`)

Launched `py -3.12 -B -m uvicorn traffic_rag.api.local_main:app --host 127.0.0.1 --port 8011` with P4 + Canonical ONNX reranker + `TRAFFIC_RAG_PDF_BASE_URL` enabled (`smoke_check.json`):
- `GET /health/live` -> HTTP `200` (`{"ok": true}`)
- `GET /health/ready` -> HTTP `200` (`ok=true`, `warmed=true`, `runtime_version=traffic-rag-production-runtime-v5`, `retriever_variant=bm25_safe_router`)
- `POST /api/chat` (live Gemini round-trip, `Host: apihoidapgiaothong.pqt69.site`) -> HTTP `200`, `ok=true`, `status=completed`, `source_verdict=passed`, `provider_attempts=1`, `model_id=gemini-3.1-flash-lite`, `citations=["LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_a::0624"]`, latency `9718.82 ms`
- `POST /v1/citations/resolve` -> HTTP `200`, `2/2` resolved (`missing=[]`), `pdf_url` populated and `verified=true` for `/viewer?citation=...`
- Process terminated cleanly and TCP port `8011` verified closed (`0` active connections).

## 4. Verification Checks

- `powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -VerifyOnly`: **PASS (4/4)** (Python 3.12.10, Node v24.22.3, corpus validated, canonical ONNX SHA-256 verified).
- Backend pytest acceptance + regression suites (13 test files): **202 passed, 0 failed** in `33.71s`.
- Secrets hygiene: zero API keys, `.env` contents, or PEM tokens read, printed, or stored in any artifact.
