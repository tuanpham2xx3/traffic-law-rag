# Whole-answer proposition shadow checkpoint

Prototype only; no promotion, deploy, serving import or guard bypass. Live remains
v83. Original corpus SHA256 unchanged:
`f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`.

## Implementation

`proposition_review.py` partitions the entire raw draft into exact ordered spans,
then a separate invocation reviews every segment against full admitted sources
and actual citation IDs. Extraction records subject/action/conditions and quantity
value/unit/role/comparator/scope. Missing, overlapping, reordered or altered spans,
missing/duplicate checks, fabricated IDs and uncited/inexact bindings fail closed.
Draft/source hashes retained. Exact provenance is NOT semantic entailment.

Numeric roles and actor/condition truth remain advisory model judgments. Scoped
deterministic numeric equivalence, independent omission audit, multi-document
holdout and integration are not implemented. Multiple propositions can remain
inside one segment; full text coverage alone does not prove logical completeness.

## Frozen calibration, not population accuracy

16 synthetic manually labelled drafts: 2 positive, 14 negative, including the
seven earlier negatives. Labels/reasons are excluded from prompts. Added traps:
unsupported extra facts, role/unit/comparator swaps, omitted conditions and actor
transfer. All controls share a synthetic source, not independent legal review.
The 22-point control means an unsupported specific claimed score, NOT that a
score above the 21-point threshold is forbidden.

| Measure | Result |
| --- | --- |
| Exact full-text extraction partition | 16/16 |
| Valid final reviews | 15/16 |
| Expected match, all planned cases denominator | 15/16 |
| Positive advisory support | 2/2 |
| Negative valid non-support verdict | 13/14 |
| Negative contract failure, blocked | 1/14 |
| Wrong answers accepted after validation | 0/14 |
| Earlier three newly accepted negatives now non-supported | 3/3 |
| Related regression tests | 520 passed |

Missing-actual-citation is NOT a successful semantic verdict. Gemini returned
supported with an admitted source not actually cited. Membership validation
blocked it. Raw output retained: AI votes cannot replace citation contracts.
These numbers do not establish that the serving guard can safely be replaced.

## Calls and reproducibility

32 completed Antigravity calls, 16 extraction +16 review, one attempt each;
no generation/repair. Same-model separate invocations are not independent truth.
Reported input 16,792; output 5,940; provider total 33,915. Totals differ; no cost
or quota inference. Nearest-rank call P50 2.336s, P95 3.947s, not pipeline latency.

Frozen artifacts: `proposition-controls-v1.json`, `proposition-shadow-v1/` public
contracts, labels, prompts, raw outputs, partitions, manifests and report.
`python -m tools.eval.proposition_shadow`: prepare, review-prepare, report.
Immutable run directory, input/source and response prompt hash checks; missing
and invalid records stay in the denominator. No Gold facts in prompts.

## Remaining gates

Real cached drafts across documents, held-out actor/condition/quantity controls,
independent omission audit and scoped numeric proof are next. Old guard, Gold and
corpus unchanged. Expanded90, dialogue/security/UI/load gates still outstanding;
no fresh Recall/MRR/nDCG or production legal correctness claimed.
