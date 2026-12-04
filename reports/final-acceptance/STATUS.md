# Current checkpoint — 2026-10-04 (supersedes earlier checkpoint below)

NOT an acceptance certificate. E0 partial; E1 implemented with limited controls;
E2 bounded iteration closed, quality gates failed; E3 not promoted; E4 partial;
E5 research snapshot being prepared, not deployable accepted release.

Live `rag-v83-retention-pdf-map-v1` health200. Exactly two runtime files changed:
seven PDF mappings and two FK-safe retention predicates. 565 other release paths
unchanged. Existing v83 answering flow, corpus and provider unchanged. Oldv83
preserved but NOT a healthy blind rollback target: its retention startup bug also
fails with the current DB. Private backup stays server-only.

Fresh retrieval,87answerable cases: scenario route Recall20=89.46%,all-hit10=75/87,
MRR10=0.8471,nDCG10=0.8443. Separate bm25_safe_router experiment Recall20=95.21%,
all-hit10=79/87,MRR10=0.8822,nDCG10=0.8729. Neither meets every gate; neither is
matched complete production chat A/B.

Fresh90 isolated generation: heuristic fact81.51%, stable citation recall88.89%,
precision75.30%; strict review84/90 valid,83/90 supported; original hard verifier
39/90 pass. Four answerable refusal dispositions; expected-refusal match0/3.
Full90 independent completeness, live latency and full-flow success unmeasured.
Six invalid review contracts retained, not coerced/retried.

495/500 provider attempts, zero retries. Iteration closed; no hidden reset or new
batch. See E2/usage-checkpoint-v2.json and fresh-grounded90-v1/RESULT.md.
Security53/53, document PDF probes20/20, public object checks7/7 pass. Viewer DOM
14/14 checks pass but native PDF painting remains limited/unverified on mobile
and some desktop captures. Reconnect/TTL/load1/5/10users still pending.

Latest BE2839 tests pass234.93s; FE111 tests/15files,build/lint pass. Local tests
alone do not certify deployed FE parity. See ITERATION_CLOSEOUT.md for next gates.

---

# Earlier checkpoint (historical, no longer current)

This file is a checkpoint, not a release acceptance certificate.

| Step | State | Evidence / remaining |
| --- | --- | --- |
| E0 | PARTIAL | protocol and freeze-v2 pinned; live v83 and FE/API200 verified; existing90 inventory verified. Fresh matched A/B baseline pending. |
| E1 | PARTIAL / SMALL CONTROLS PASS | numeric v2 + independent-obligation contract implemented; omission5pairs/10drafts valid/matched10/10, extraction meaning audit5/5. Broader semantic/scope coverage pending E2. |
| E2 | IN PROGRESS | Narrow80 controls executed: support79/80 then80/80, completeness80/80; no wrong accepts. Prior novel20 regression20/20. Fresh retrieval and fresh90 grounded generation under preparation.20journeys/60turn design not approved/executed; full matched A/B pending. |
| E3 | NOT AUTHORIZED BY QUALITY GATE | No serving verifier integration or guard bypass; live unchanged. |
| E4 | BASELINE PROBES ONLY | Live guest security53/53 checks; viewer20/20 citations across6docs +phone test pass. All-document PDF probe running. No candidate deployed; no load/session-journey acceptance. |
| E5 | TODO | Prior clean research snapshots exist; final deployable release package not accepted. |

E0 metadata: `E0/freeze-v2/manifest.json`; freeze-v1 retained as first observation
with urllib HTTPError, subsequent httpx observation FE/API200. No original artifact
rewritten. `E0/protocol.md` freezes thresholds/budgets before any new model call.
Live release remains `rag-v83-license-exam-citation-parity`; fallback itself still
fails historical full90 quality. No new live quality numbers claimed.

Latest regression: second full BE suite2647 passed in225.10s, after initial
2448 passed in237.65s. Frontend directory `frontend`:111 tests/15 files pass,
build/lint exit0. Runtime/live FE asset parity still needs verification before
using local FE results to certify the deployed frontend. Vercel read-only inspection
confirms production project `traffic-rag-frontend`, deployment
`dpl_Z4fcZpgLc7ATQAi6vM1bNKE8EE31`; see E0/frontend-live-observation.json.

Current E1/E2 provider accounting:315 attempts, all transport results OK, no retries;
see E2/usage-checkpoint-v1.json.500-attempt iteration cap includes E1; remaining185.
Fresh90 component design must cap at180 generation/support calls, leaving5 unused;
full90 independent completeness cannot fit and must not be described as measured.
Deterministic draft partition avoids model extraction calls but does not perform
semantic claim extraction. Provider reported token totals differ from input/output
totals; no monetary cost or quota percentage inferred.

Read E2/CONTROL_RESULT.md for limited-control interpretation. Perfect paired-control
scores are not population accuracy, live answer quality or permission to bypass
hard verification.20actualdialogue journeys, full90newflow completeness, source
injection/contradiction controls and final release tests remain incomplete.
