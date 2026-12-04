# Semantic coverage shadow experiment — 2026-10-04

**Outcome: useful diagnosis and better evidence coverage; NOT accepted for live deployment.**
Live BE remains `rag-v83-license-exam-citation-parity`. No serving code, auth,
numeric/polarity guard or Gold fixture was changed by this experiment.

Final read-only check: Daytona current symlink remains v83; internal
`/health/live` and `/health/ready` return 200, warmed/runtime/workers ready.
A terminal request to public `/health` returned403; it is not the same endpoint
or evidence that BE is down. Public end-to-end reachability was not re-certified
by this shadow experiment.

## Implemented

- Separate input-only planner: 1–4 aspects, exact input anchors, no invented
  numbers, URLs or corpus IDs. No Gold facts/answers supplied to the planner.
- Independent retrieval per aspect plus original query, fair union <=50.
- Evidence-only assessor with mandatory aspect IDs and exact supporting quotes.
- Strict schema/span validation, known-ID checks, controlled errors and budgets.
- One bounded input-only retrieval reformulation for unresolved aspects. It
  cannot change the supported query, role, anchor or aspect IDs.
- Extractive support pack excludes model reasons; source paragraph expansion
  preserves surrounding conditions without inserting external legal facts.
- Shadow answer generation and unchanged existing claim/numeric/polarity guards.
- Worker uses existing Daytona loopback Antigravity `gemini-3.7-flash-medium`,
  one provider attempt per job, sanitized errors, atomic resumable output.
  No AI Studio request, secret copy, restart or deployment.

## Results and failed hypotheses

| Experiment | Observation | Decision |
|---|---|---|
| Initial 3 questions, baseline/candidate | 3 valid plans; 6/6 valid evidence responses; no demonstrated coverage benefit | Not acceptance |
| Four synthetic controls, each repeated 3 times | 12/12 expected supported/missing/partial labels | Too easy to establish real legal quality |
| Real rental + road-eligibility case, initial assessor | Both roles marked supported from rental conditions alone | Wrong-action inference; rejected approach |
| Explicit legal-action scope, repeat 3 times | Rental role supported, road-driving role missing in both variants | Correctly reveals missing evidence |
| One query reformulation + source budget20 | Equivalent road-eligibility clauses in pool50 but absent from source20 | Evidence compression loses coverage |
| Same repaired queries + source budget50, repeat 3 times | Baseline missing road role 3/3; candidate has extractive support for both roles 3/3 | Positive evidence-level signal on ONE case |
| Three drafts from short quotes | Existing guards pass3/3, required-fact recall50% in every draft | Guard pass does not establish completeness |
| Three drafts retaining surrounding source paragraphs | Guards pass3/3; required-fact recall50%,50%,100% (mean66.67%) | Still unstable; do not promote |

The last comparison reuses the same three assessed packs; it tests source-context
compression, not a new retrieval index. Repeats of one question are not three
independent Gold questions. None of these results replace the expanded90 benchmark.

### Root causes demonstrated

1. The first model assessor inferred public-road eligibility from permission to
   rent a vehicle. Exact quotes alone did not prevent a wrong legal-action inference.
2. The requested eligibility clause exists in the corpus. For the repaired query,
   Article56(1)(a) is raw BM25 rank22. Equivalent clause1 preambles in points b/c/d
   survive the fused pool at ranks27/36/39 but disappear under source budget20.
   This is evidence-selection loss, not evidence that the PDF/corpus lacks the rule.
3. Short quotes and synthesis still narrow cumulative legal conditions to GPLX
   requirements. Preserving the paragraph helps only inconsistently. The missing
   age/health facts are visible in source text but not reliably expressed.
4. This Gold case uses old citation IDs (`LAW-TTATGTDB-2024` vs corpus partition
   `...-P2`, and rental suffix0708 vs0709). Original exact-ID citation recall and
   precision remain0 for these drafts. Source span validation is a different metric;
   it must not be substituted to make the legacy citation scores look better.
   No automatic Gold corrections were applied.

## Verification and resource accounting

- Related regression suite: **125/125 passed**. Not a rerun of all BE/FE suites.
- Calibration: 12 synthetic cases; does not test general draft correctness,
  unseen holdout, complete prompt injection security or legal truth.
- **50 distinct recorded provider calls, 50 completed**, deduplicating copied
  results by job ID + prompt SHA256. No generation retries.
- Provider-reported input118033, output15452, total168956 tokens. Reported total
  does not equal input+output; the unexplained remainder is not assumed to be
  thinking tokens. No billing-cost or quota-percentage claim is made.
- Individual-call P50 **3.78s**, P95 **6.18s**. NOT end-to-end chatbot latency.
  Sequential planner/assessor/synthesis/repair could exceed the live latency budget.
- Corpus hash is pinned in each `corpus-manifest.json`; jobs and model results
  preserve exact prompts and per-call usage. All old probe artifacts retained.

## Where to review

- [Final context-preserving drafts](semantic-shadow-rental-context/synthesis-report.json)
- [Matched full50 coverage, three repeats](semantic-shadow-rental-full50/report.json)
- [Short-quote drafts, unchanged guards](semantic-shadow-rental-full50/synthesis-report.json)
- [Synthetic calibration](semantic-shadow-calibration/report.json)
- [Initial pilot](semantic-shadow-pilot/report.json)
- [Planner repair and scope contracts](semantic-shadow-rental-repair/repair-contracts.json)

## Next gate — not completed

Before integrating into BE, add a separate **source-derived requirement ledger**:
extract cumulative applicable conditions with exact source spans, verify each
condition against the draft, and permit at most one scoped answer repair. Never
load Gold required facts into the serving prompt. Keep wrong-role, omitted
exception, wrong vehicle/number and negation drafts as calibrated counterexamples.

Then run matched unseen multi-role cases and expanded90 with unchanged scorer,
versioned citation-alias audit, provider usage and end-to-end latency. Only if
quality improves without unsafe inference, excessive refusal or latency regression
should runtime integration, security/dialogue/mobile/load and promotion proceed.

Presentation-list numeric handling, independent semantic draft judge, answer repair,
full90 evaluation, holdout, load and runtime promotion remain open. This experiment
does not solve all false refusals or establish that the overall project is done.
