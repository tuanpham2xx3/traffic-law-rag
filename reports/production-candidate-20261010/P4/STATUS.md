# Gold100 author/source checkpoint — 2026-10-10

Status: STOP_NOT_MET_GOLD_PREPARATION. Bounded repair and second full review completed; NOT sealed/approved. No backend model/config/live change.

## Current checkpoint

- Final v3:100/100case reviews present;91 source-relative AI-reviewed,7pending,2rejected. Raw reviewer result was89/7/4; two erroneous out-of-scope-control rejections were independently adjudicated with explicit provenance while retaining original reviews. See `draft-v3/gold100-review-adjudicated-report.json` and `draft-v3/gold100-review-adjudicated.html`. Answerable preparation71/80; policy controls20/20. These are not chatbot accuracy metrics.
- Remaining9IDs:041,042,043,045,046,047,055,056 (procedure/source fit or missing oracle);072 (source quote omits the consequence of the24-month condition). These are Gold design/oracle failures, not demonstrated BE answer failures.
- V3 physical PDF bounds80/80,9PDFs; lexical diagnostics1036historical questions,0exact collision/0high-similarity flags.80source chunks span54article groups; do not claim100 independent samples or semantic novelty certification.
- Provider accounting closed166reserved/166confirmed gateway attempts of10000. Both v3 author timeouts preserved; source-bound fallback authoring is separately attributed and still independently reviewed. No workers remain running.
- Official P4 benchmark NOT_RUN, no Gold freeze and no release. The bounded preparation endpoint was reached without meeting100valid-case gate. Do not silently promote91cases into Gold100, change denominator, lower thresholds or start a third repair round.
- Next locked action: review the procedure-slice/source-split design before another campaign; current unseen-family pool cannot honestly fill the promised slice with the proposed sources. Preserve the accepted cases, corpus and live runtime. This is a dataset-design decision, not a reason to fine-tune or rewrite the chatbot.
- Final workflow regression suite58/58pass; compile checks pass. Paired source-review comparison is `source-review-comparison-final.json`; it explicitly forbids interpreting changed questions/sources as a matched RAG improvement.

## First complete review checkpoint

- V2 source review completed: all50 gateway review jobs /100 case reviews present.63 cases source-relative AI-reviewed;26 rejected;11 pending. This is Gold preparation quality, NOT chatbot accuracy. `draft-v2/gold100-review.html` includes every case and original-page PDF links.
- Lexical novelty:1036 historical questions;0 exact collisions,0 high similarity flags. This diagnostic does not certify semantic novelty.
-96/10000 gateway attempts reserved/completed at this checkpoint; no claims about exact upstream attempts or billed tokens.
- Mechanical quote limits caused omitted conditions; some questions asked full procedures from split chunks. Next bounded repair increases necessary quote span, makes facts atomic, narrows questions to supported steps, and replaces invalid procedure sources. V2 stays immutable. Eleven replacement source proposals remain unapproved; institutional procedures must not be misrepresented as citizen-facing forms.
- Integrated protocol/preparation/recovery/partition/report tests:34 passed. Graph AST updated16918nodes/54509edges;9SQL files skipped because tree_sitter_sql unavailable; no semantic API used.

- `ag/gemini-3.8-flash-high` generation works through authorized local 9router. Earlier 3.7 errors remain recorded; this is an isolated Gold author worker, not a backend model switch.
- Discarded v1 as an independent holdout: 61/80 source slots overlapped historical article families. Draft-v2 excludes 408 article families from 66 historical inputs. Its 80 unique chunks belong to 61 new article groups; group dependence must be reported, not treated as 100 independent samples.
- Actual PDF audit resolves 80/80 source citations with valid physical page bounds across 9 PDFs. Only 15 slots have a PDF text layer; 65 require original-page image review. HTTP/page-bound success is not legal approval.
- Author jobs 12 and 14 timed out. Job12's single transport retry also timed out; original errors remain immutable. Source-bound fallback authoring is separate and provisional. Remaining unattempted jobs continue; rejected non-procedural sources are not silently promoted.
- Preparation/protocol tests: 10 passed. Gold100 source review, category fit, question novelty and final acceptance are still pending; no new quality benchmark result is claimed.

Historical next action (completed): one separate repair round with changed-page audit and second full independent review. Budget reservations/completions are authoritative in the parent `provider-budget-ledger.json` (limit10000).

## Earlier checkpoint (historical)

- Downloaded actual live chunks17,284,536bytes; pin is in draft-manifest.json.
- Prepared80 source-bound answer slots,20 policy cases (10personal-record gaps,10outside domain);20 author jobs.148 known article families excluded from inventoried fixtures. Full historical training/semantic novelty audit is still pending; do not call this independent holdout.
- Article family/source ID/page range/text SHA stored per source; PDF byte SHA and actual visual source match still pending. Raw source can include footnotes and split-context risks; source review must catch these, not certify OCR by hash.
- Procedures/slang/multi-intent require actual source fit; author is allowed to reject a source. No filling category by inventing facts.
- VPS20 author attempts failed provider_error (no authored cases). Local unauthenticated canary401 preserved; found existing local API key read-only without secret export, authenticated medium and high canaries each503.23 gateway-attempt reservations/completions recorded. Unknown internal gateway retries/upstream attempts, not billed-token count.
- `/models`200 advertises models, but does not prove generation health. Metadata inspection of active localAntigravity accounts showed404/unavailable, medium model locks. No account resets/re-enables, no disabled403accounts changed.
- Use `author_high/local...` result names exactly as persisted; failed first outputs remain immutable. No retries to get a passing semantic answer; high check changed only isolated authoring worker, not benchmark BE model.

Next locked action: restore a working authorized Antigravity model endpoint, run one source-only canary, then resume not-attempted author jobs. After authoring, source/adversarial reviews +PDF/novelty gates are mandatory before freezing100. User authorization is not fabricated per-case independent legal approval.

Artifacts: `source-selection.json`, `draft-manifest.json`, `author-jobs.json`, `author-results.json`, `author-local-results.json`, `author-local-authenticated-results.json`, `author-local-high-results.json`, `provider-probe.json`, parent `provider-budget-ledger.json`.
