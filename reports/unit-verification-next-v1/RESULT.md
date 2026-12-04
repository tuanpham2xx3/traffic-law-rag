# Unit verification — measured results

2026-10-05 (Asia/Bangkok). No serving deployment or guard override.

## Implemented

- V2 response policy binds server-created decisions to query, trusted context,
  complete ledger/unit, complete admitted source dictionaries (body, heading,
  document, location and validity), and rule versions. It recomputes pure hard
  checks when consuming a decision; forged verdict/check hashes are rejected.
- Narrow exact-antecedent negation-inversion guard. It can only add rejection.
  V2 excludes balanced quoted/explicitly disclaimed statements from unqualified
  assertion matching; paraphrases/ambiguous attribution remain unresolved.
- Frozen controls, unchanged90 replay,60 newly generated source-relative chat
  inputs,12-case oracle-evidence canary and separate model reviews.

## Measurements

| Test | Result | Boundary |
|---|---|---|
| Attested incorrect controls |11/11 rejected after patch|Before:1 false accept; after:0 in this small set |
| Correct attested controls |2/5 passed|3 still rejected; copying the old gate per unit is unsuitable |
| Frozen90 guard passes |69/90 →69/90|No new rejections; answers/citations unchanged |
| New synthetic chat inputs |60 frozen|15 each colloquial, underspecified, multi-aspect, follow-up |
| Canary valid generated answers |12/12|Supplied/oracle evidence, not actual retrieval/live |
| Canary valid semantic reviews |12/12|All12 supported_advisory; same provider, not independent legal certification |
| Canary hard response outcomes |8 answered /4 evidence_gap|A substantial gate-versus-review conflict remains |
| Full local tests |3507 passed in327.34s|24 new tests; not live E2E acceptance |

The planned full60 trial was NOT expanded:4/12 advisory-positive answers became
hard evidence gaps, exceeding the predeclared2-case expansion limit. The48 unrun
questions are preserved, not counted as passes. No favourable cases substituted.

## Four conflicts inspected

- `pack2-n11`: source says21/25 or above; query asks the minimum score. Query
  polarity/coverage matching rejects despite the answer preserving the fatal-
  question exception. This is not missing numerical source evidence.
- `pack3-n11`: general and exception commencement dates are both cited, but the
  question target d10k3 is confused with the answering source d88k2.
- `pack2-n16`:22/25 is a USER scenario score, not the legal threshold21/25. Flat
  number membership rejects the restated scenario; result/permission wording
  also mismatches. A typed scenario-versus-norm check is necessary, not a global
  exemption for query numbers.
- `pack3-n16`: follow-up date/year and source document name/context are handled
  without a complete context-bound role check. Do not invent a current-law
  validity conclusion merely because the source date is present.

## Crucial negative result

The reference-only override is rejected. Swapping2025/2026 between general
commencement and d10k3 still leaves both year values in the cited bodies. Removing
only the query-location issue would pass BOTH the original and this WRONG answer.
See reference-override-counterexample/report.json. Correct target resolution is
necessary but not sufficient; provision-to-date assignment must be checked.

## Provider usage and recovery

- Antigravity only, `gemini-3.7-flash-medium`; no AI Studio pool calls.
-29 recorded calls:3 question batches +2 explicit6144-token schema recovery
  calls +12 generations +12 reviews. Original truncated outputs are retained.
- Provider-reported totals:62459 total tokens,27801 input and16938 output.
  Totals do not equal the known component sum; no missing usage is fabricated.
  These are not a dollar cost or quota-percent calculation.
- An attempted generation launch before the question-freeze stage failed had
  no local jobs file and made no generation/provider call. The later recovered
  run uses a different immutable remote identifier.

## Live and acceptance

Read-only check confirmed `/app/current` still points to
`rag-v83-retention-pdf-map-v1`; live/ready both200. No restart, feature enablement,
old-runtime overwrite or commit. Candidate source relative checks do not certify
all legal truth or current applicability.

**Decision:** reject promotion of the strict per-unit adapter and reference-only
override. Keep the security/provenance and contradiction improvements as local
candidates. Next implementation must check ANSWER propositions and typed source
roles, not re-run query-word matching as a universal answer-truth test. NEXT.md
specifies the bounded path and gates. This campaign is not end-to-end complete.
