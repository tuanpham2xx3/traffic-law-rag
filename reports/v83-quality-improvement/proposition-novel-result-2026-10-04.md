# Novel paired-source verifier checkpoint — 2026-10-04

Decision: keep this verifier shadow-only. Live accepted runtime v83 is unchanged.
This is not completion of the production quality plan.

## Frozen design and independent label review

10 distinct question families, 20 paired drafts (10 supported, 10 deliberately
wrong), 13 original corpus chunks from 6 documents. Source IDs exclude the 17
unique IDs referenced in the two preceding proposition fixture sets. The fixture
was frozen before model calls and independently audited: 20/20 labels agreed.
This source-disjoint development set is not a random population benchmark, human
legal certification, PDF visual audit, or proof of current legal validity.

Fixture SHA256: `27784946a05d7ba5a2251b5f7cebf41776677fc6422044b57470a7033c92e7ff`.
Corpus remains 5,612 chunks, SHA256
`f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`.
No original corpus or Gold was changed for this checkpoint.

## Results and denominator

| Measure | Result |
| --- | --- |
| Extracted complete partitions | 20/20 |
| Raw valid final reviews / matched labels | 19/20 |
| Supported controls after explicit boundary replay | 10/10 |
| Wrong controls accepted after replay | 0/10 |
| Old standalone guard supported controls passed | 2/10 |
| Old standalone guard wrong controls accepted | 2/10 |

The raw remaining case (`novel-02-correct`) had a trailing space added to its
source quote. The strict provenance validator blocked it. A separate, zero-call
replay strips only outer quote whitespace when the stripped quote is an exact
substring of the actually cited admitted source. It does not repair words,
interior whitespace, punctuation, citation IDs, or semantic decisions. Original
raw artifacts remain unchanged. Effective matched labels: 20/20; raw remains
19/20. Exact quote provenance and agreement with these labels are not legal truth.

The two old-guard negative passes are area-unit substitution (m² → cm²) and
authority substitution (province → district). These isolated guard measurements
are not the live chatbot false-refusal/accuracy rate.

## Scoped numeric diagnostics

Implemented a bounded lexical audit of values, units, comparators and fractions
within supported proposition bindings. It is advisory, cannot override the
guard, and does not establish subject/action/condition entailment.
13 supported segments were audited; 3 have review warnings: m² not recognized,
an article-reference digit not distinguished from a legal quantity, and m not
recognized. Compound working/calendar-day distinctions and semantic roles still
need source-bound verification. A warning is not counted as a wrong legal answer.
Signed numbers, negated thresholds and malformed fractions have regression tests.

## Calls, latency and reproducibility

Integrated related regression suite: **789 passed in 38.77 s** (36 selected test
modules, not the full BE suite). Graph updated AST-only; nine existing SQL files
remain unindexed because tree_sitter_sql is absent. This is unrelated to this
Python-only checkpoint and is not a claim of complete repository indexing.

40 Antigravity calls: 20 extraction + 20 review; no model calls for boundary replay.
Observed input 28,564 tokens; output 8,288; provider total 52,342. Provider total
does not equal input + output; do not infer quota percentage or monetary cost.
Single-call nearest-rank P50 2.627 s / P95 3.550 s, not end-to-end chat latency.

Artifacts:

- `proposition-novel-fixture-v1.json`, design manifest and independent audit.
- `proposition-novel-shadow-v1/report.json`: immutable raw result.
- `proposition-novel-shadow-v1/combined-summary-v2.json`: input/code-pinned aggregate.
- `proposition-novel-boundary-v1/report.json`: explicit recovery provenance.
- `proposition-novel-shadow-v1/numeric-diagnostics.json`: advisory numeric findings.

The older `combined-summary.json` predates extra fixture-to-contract validation;
retain it as historical output, use `combined-summary-v2.json` for this checkpoint.

## Remaining promotion gates

1. Independent extraction-omission and question-completeness audit: a supported
   partition may still omit an answer obligation.
2. Broader unseen questions, multi-intent and multi-turn paired regressions.
3. Scoped numeric/role/condition proof, not a bag of matching numbers or AI votes.
4. Expanded90 quality rerun, citation completeness, security, reconnect and load.
5. Versioned default-off integration, accepted-runtime fallback and rollback.

Existing full90 quality remains FAIL. No new live Recall/MRR/nDCG, load or overall
quality score is claimed by this experiment; no production guard bypass or deploy.
