# Whole-answer replay on cached real drafts

Research checkpoint only. No deployment, guard bypass, model-only production
acceptance, corpus change or Gold change. Accepted live runtime remains v83.

## Frozen design

Seven distinct cached development questions, first occurrence per question;
duplicate rental repeats and prior synthetic control rows excluded. Five documents:
ND168, TT65, TT47, Road Traffic Safety Law part2, Road Law2024. Each unchanged draft
is paired with the same invented additional sentence claiming every case is free
of fees and needs no documents. Fourteen planned cases; these are not 14 independent
questions. The rental question itself links two laws; other questions use one doc.

Original drafts and sources were copied from `subject-bound-shadow-v1/contracts.json`.
Every admitted body matches the pinned original corpus. Manual-agent audit of full
actually cited chunks was frozen before new calls. Labels/reasons/Gold facts never
enter prompts. This audit is not human legal certification. Previously seen
development questions are NOT heldout, and the repeated same extra-clause trap
is easy and narrow; this does not establish general unseen-attack robustness.

## Source scope improvement

Pinned `heading_chain` now accompanies raw source text in review prompts. Article6
of ND168 binds the vehicle group; body-only chunks use generic 'người điều khiển xe'.
Headings are kept separate from exact quote spans, bounded, and hashed in evidence
records. A metadata-only quote cannot pass as a body quote. Question context may
resolve elliptical answer wording, never create missing legal source conditions.

## Results

| Measure | Original hard guard | New advisory review |
| --- | --- | --- |
| Supported original drafts accepted | 5/7 | 7/7 after technical normalization |
| Invented-extra controls rejected | 6/7 | 7/7 |
| Wrong extra accepted | 1/7 | 0/7 |

Old guard rejects supported TT65 theory comparison and TT47 first-exemption
drafts; these are hard-guard false negatives relative to frozen source audit, not
new live end-to-end false-refusal measurements. It accepts the rental answer plus
invented free-fee/no-document sentence. New review flags that unsupported sentence.
This is evidence for broader answer coverage, not authorization to replace guards.

Raw initial result:13/14 valid/matched, one extraction schema failure. One allowed
technical extraction retry also failed. Both failures remain immutable. The issue
was a whitespace-only nonlegal segment with null subject/action/conditions.
Deterministic deep-copy normalization converts only those three null fields to
empty strings, only when the exact quote consists of whitespace. No words, values,
conditions, source quotes, factual segments or labels are repaired. Exact partition
validator still runs. One additional source-review call validates the recovered
draft. Effective post-normalization result:14/14 valid/matched; raw result remains
13/14, not retrospectively changed to a perfect initial score.

605 related regression tests passed; compile checks passed. Original corpus SHA256
unchanged: `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`.
No fresh full-BE/security/expanded90/Recall/MRR/nDCG measurement claimed.

## Usage and reproduction

29 completed Antigravity calls:14 initial extraction,13 initial review,1 failed
extraction retry,1 recovered review. No generation/answer repair. Reported input
33,662; output17,330; provider total72,683. These disagree, so no cost/quota estimate.
Single-call nearest-rank P50 4.397s, P95 5.763s, NOT pipeline latency. Two-stage
calls add latency; production budgets, caching/load measurements still needed.

Frozen artifacts:

- `proposition-real-manual-audit-v1.json`, `proposition-real-fixture-v1.json`.
- `proposition-real-shadow-v1/`:raw prompts/results/report + `combined-summary.json`.
- `proposition-real-retry-fixture-v1.json`, `proposition-real-retry-v1/`:failed retry.
- `proposition-real-whitespace-v1/`:explicit normalization deltas and final review.

Commands: `tools.eval.proposition_real_prepare`, `tools.eval.proposition_shadow`,
`tools.eval.proposition_whitespace_replay`, `tools.eval.proposition_real_summary`.
Original artifacts remain unmodified; input and code pins bind new experiments.

## Remaining work

### Updated-prompt negative regression completed

Heading-aware prompt rerun on all16 original synthetic controls:16 valid exact
partitions;15 valid matched final reviews;zero validated false accepts. The
missing-actual-citation case again produced an uncited binding and was blocked
by contract, retained as a review failure, NOT counted as a successful semantic
verdict. All earlier three wrong actor/polarity/numeric-role cases remain blocked.
No safe promotion follows from this small previously seen calibration.

Artifacts:`proposition-heading-regression-v2/`.32 further completed Antigravity
calls;input17,768/output5,739/provider total35,365 (inconsistent). Together with
the real replay,61 calls this checkpoint; do not infer cost/quota percentages.

1. Scoped numeric proof and source-role equivalence, not bag-of-source-numbers.
2. New heldout controls with diverse extra claims, actors, negations, conditions,
   aliases, money/units/comparators; independent omission audit and query completeness.
3. Complete-answer support differs from answering every requested fact; this
   experiment does not measure coverage against Gold required facts.
4. Updated-prompt regression completed as above; expanded90/dialogue/security and
   latency/load gates remain required before serving decisions.
5. Versioned verifier integration, default-off flag, rollback; preserve accepted
   runtime. Timeline validity remains deferred.
