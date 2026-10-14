# Bounded demo checkpoint — 2026-10-15

Status: **STOP_NOT_MET_PROVIDER_RESTORATION_AND_QUALITY**. Demo acceptance is incomplete.

## Verified progress

- PDF inventory: 20 distinct physical PDFs, 20 document IDs, valid page bounds. Earlier 19-file count corrected without adding sources.
- Gold60 selection: round-robin legal families, unique intent-group keys among selected legacy cases; 30 temporal plus 30 legacy answerable cases. Structural validation passes.
- Fresh query-only BM25 on 60 cases: canonical Recall20 0.947222, all-hit20 0.933333, MRR10 0.713122, nDCG10 0.754129.
- Fresh reranker v2 on same questions: canonical Recall20 0.944444, all-hit20 0.933333, MRR10 0.701362, nDCG10 0.750822. Ranking thresholds remain unmet. Model run is diagnostic; fallback instrumentation needs verification before promotion.
- Live functional: 2 Playwright tests pass. Guest security: 1 test pass. Load: baseline, 2 and 5 simultaneous guests plus recovery pass; one refusal observed. Ten-user load and resource/token accounting are outstanding.
- Gold60 browser campaign was interrupted after repeated provider_error responses; no full60 accuracy claim is made.

## Provider investigation and bounded repair

Old effective model gemini-3.7-flash-medium returned upstream404. A verified supported alias gemini-3.8-flash-high was configured with a config backup and API restart. Actual process environment confirms the new alias and gateway URL.

Public recheck command: Playwright live-gold-rag.spec.ts with PENTEST_CASE_IDS=temporal_001,temporal_004 and bounded live fixture.

Recheck outcomes: temporal_001 failed/provider_error (one attempt, zero tokens); temporal_004 refused/source_verification_failed. The browser test runner exited successfully but chatbot quality gate failed. Direct gateway probes also vary between HTTP error and 200; provider restoration has not been accepted.

Evidence: bounded-demo-provider-recheck/gold-results.jsonl and bounded-demo-provider-repair.json. Expected outputs and source fixtures were not adjusted to match failing responses.

## Remaining locked work

Inspect server-side failed generation model/task/error metadata, stabilize provider transport/model handling, and reproduce the two public cases. Resolve the separate source-verification failure. Then resume complete Gold60 answer/citation evaluation, reviewed metric gate, 10-user load/resource accounting, scope label verification and release/rollback acceptance. Current-law closure remains deferred by the user's bounded-scope decision.
