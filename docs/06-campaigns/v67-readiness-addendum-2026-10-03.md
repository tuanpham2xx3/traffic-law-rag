# v67 readiness addendum — 2026-10-03

This addendum supersedes stale v56–v65 numbers in older reports without
rewriting historical artifacts.

## Verified on v67

- Active Daytona release: `rag-v67-wheelie-contract`.
- Backend regression: `1626/1626` passed (`py -m pytest -q`).
- Pinned live Gold: `15/15` terminal; fact recall, citation recall and
  citation precision `1.0`; refusal `3/3`.
- Functional live: `2/2` passed, including the wheelie reviewed contract and
  guest reload.
- Citation/PDF audit over the v65 expanded artifact: `100/100` unique citations
  resolved; `9` PDFs; `0` metadata/page/inline failures.
- v67 expanded live rerun: `90/90` terminal. The quality gate is intentionally
  **FAIL** at this stage: fact recall `69.54%`, citation recall `70.69%`,
  citation precision `65.29%`, successful answer/refusal rate `88.89%`,
  `30` hard failures, P50 `5.38s`, P95 `17.64s`.
- Citation/PDF audit over the v67 90-case rerun: `103/103` unique citations
  resolved; `10` PDFs; `0` metadata/page/inline failures.
- Frontend regression: `106/106` tests passed; lint and production build passed.
- Intake hardening: non-security model refusals are now admitted to the RAG
  evidence layer instead of terminating the chat. Security refusals remain
  deterministic and fail closed. Focused intake/runtime regression: `64/64`
  passed.
- Deployment note: the first v68 candidate was correctly rejected before
  promotion because it was copied from the older v67 tree and missed a newer
  `legal_evidence_profiles` dependency. Production was rolled back to v67;
  live readiness remained `200`. A valid v68 artifact must be built from the
  complete current source tree, not by patching an older release directory.
- Release archive and manifest: `reports/releases/rag-v67-wheelie-contract-hotfix.*`.
- Rollback rehearsal: v67 → v66 → v67; both readiness gates passed and the
  start script hash stayed unchanged.

## Still open

- Expanded quality remediation is still open. The final v67 rerun is complete,
  but its aggregate quality gate is below the acceptance target. Use the
  failure rows for reranker/false-refusal/citation remediation; do not promote
  it as a corpus-wide quality pass.
- Parser/follow-up matrix, v67 security suite, v67 resource load/cost evidence
  and full UX resilience (network loss, timeout, expiry, new tab) still need
  dedicated artifacts.
- 160-case thesis benchmark and final report remain after the 90-case quality
  remediation.

## v68-v72 remediation checkpoint

- The production generator was previously falling back to the mock provider
  whenever `GEMINI_PROVIDER=antigravity`. v68 adds the real OpenAI-compatible
  Antigravity adapter; live responses now report `gemini-3.7-flash-medium`
  usage instead of zero-token mock output.
- Temporal questions no longer fail at the planner merely because validity
  evidence must be checked. They proceed to retrieval with a validity caveat;
  the corresponding four historical RF15 Gold cases were updated from hard
  refusal to `proceed_with_caveat`.
- v69 fixes a corpus-wide citation resolver outage. Six generated appendix
  table IDs contain parenthesized row labels such as
  `table::TT-13-2025-BCA-P2::p2::t1::(1)`; the safe citation grammar now admits
  parentheses while continuing to reject path separators, traversal and
  control characters.
- v70 permits an older named law to appear in a repeal/replacement/transition
  question only when a newer named law is available in the corpus. This fixed
  the false refusal for the 2008 Road Traffic Law expiry question without
  admitting unknown future laws.
- FE deployment `dpl_Z4fcZpgLc7ATQAi6vM1bNKE8EE31` sends the stable tab-scoped
  demo identity on citation resolution. Citation buttons are now resolved by
  the browser instead of receiving `400 invalid citation id`.
- v72 uses at most two bounded citation-repair attempts for temporal answers.
  Each repair prompt is distinct to avoid deterministic/upstream prompt-cache
  replay. It never appends a source outside the closed evidence pack.
- Local backend regression after the v70 changes: `1632/1632` passed. FE:
  `106/106`, lint and production build passed.
- Focused v72 live stress for the previously intermittent roadwork question:
  `3/3` completed, visible citations `1-2`, unresolved citations `0`, browser
  console errors `0`; terminal latency `8.70-16.56s`.
- The preceding v70 10-case temporal set had `9/10` completed and all nine
  completed answers displayed citations with zero unresolved IDs. The sole
  intermittent `provider_empty_citations` case is the one covered by the v72
  stress result above; a fresh complete expanded benchmark remains required
  before an aggregate quality claim.
- Final v72 acceptance reran all ten targeted temporal/multi-hop cases:
  `10/10` completed, `10/10` displayed citation controls, `21` displayed
  citations, unresolved `0`, console errors `0`; P50 `9.95s`, P95 `10.40s`,
  max `12.53s`.
- Citation/PDF audit on that exact artifact: `19/19` unique citation IDs
  resolved across `4` PDFs, missing `0`, failures `0`, decision `PASS`.
- Final backend regression after distinct repair prompts: `1634/1634` passed.
  Final production FE regression: `106/106`, lint and build passed.
- Active backend release: `rag-v72-distinct-citation-repair`; readiness reports
  warmed runtime and `2/2` workers alive. Active FE deployment remains
  `dpl_Z4fcZpgLc7ATQAi6vM1bNKE8EE31` at `https://pl.tuanpq.com`.
- Expanded v72 run completed `90/90` browser cases, but the strict scorer marks
  only `86` terminal-clean rows and the aggregate decision remains **FAIL**:
  fact recall `63.03%`, citation recall `68.01%`, citation precision `67.43%`,
  successful answer/refusal `78.89%`, refusal correctness `3/3`, hard failures
  `37`, P50 `9.36s`, P95 `15.25s`. This is below v67 fact/citation/success and
  proves the targeted refusal fix must not be described as a corpus-wide
  quality improvement.
- Expanded citation/PDF audit resolves all `86/86` unique citation IDs, but one
  `TT-13-2025-BCA-P1` citation lacks a PDF URL, causing three related audit
  failures (`invalid_pdf_url`, `missing_pdf_url`, `pdf_page_url_mismatch`).

## Interpretation rule

Pinned 15-case success is a demo smoke gate, not a corpus-wide quality claim.
Expanded metrics must be reported with legal-unit citation scoring and with
false-refusal counts separated from lexical fact-scoring artifacts.
