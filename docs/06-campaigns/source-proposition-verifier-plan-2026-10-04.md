# Source-bound answer propositions — next shadow verifier plan

Status: shadow implemented and evaluated; production integration NOT done.
Final orchestration: `end-to-end-final-acceptance-plan-2026-10-04.md`.
Supersedes the hypothesis that
query-grammar repair alone can safely eliminate false refusal. Evidence:
`reports/v83-quality-improvement/query-intent-guard-result-2026-10-04.md`.
Livev83, original corpus, Gold and old guards remain fixed.

## Boundary

The conversational planner interprets natural language; it is not a legal source.
The answer draft can use only admitted source material. Citation presence is
necessary but not sufficient. Validate answer propositions, not whether the user
used a modal word also present in the statute. Never infer a general obligation
from a conditional entitlement or silently drop its condition.

## Implementation tracks and acceptance

1. **Freeze broader controls before changing contracts.** Preserve the existing
   seven negatives and add paired positives/negatives from several source documents.
   Include same-chunk multiple actors, motorcycle/car and licence classes,
   theory/simulation, actor permission versus duty, true exceptions versus point
   subtraction, missing antecedents, threshold/question-count and fine/age/time
   collisions, ranges/boundary operators, and follow-up context. Keep development
   separate from held-out controls, expected labels outside prompts. A repeated
   question does not add a distinct case. Do not rewrite Gold to make a gate pass.
2. **Answer-proposition extraction contract.** Independently enumerate factual
   draft spans, preserving subject/action, outcome, conditions, exceptions and
   quantity tuples `(value, unit, role, comparator, vehicle/actor scope)`. Every
   returned quote must be an exact draft span; record all covered intervals and
   explicitly flag factual prose not mapped. Greetings/disclaimers are separate
   nonlegal spans, not excuse to skip factual assertions. Cap propositions and
   characters; overflow is explicit incomplete review, never silently truncate.
3. **Source-bound proof proposal.** Bind each proposition to actual cited chunk
   ID + exact source span + full surrounding paragraph hash. Necessary legal
   applicability bridges also carry source span/hash and selected targets.
   Body/index metadata/location equality alone cannot prove applicability. Keep
   actor/action/condition/polarity and numeric role tuples source-attested.
   Proof proposal may be AI-generated, but exact provenance does not certify its
   semantic interpretation. No source text or OCR corrections are generated here.
4. **Validation and independent semantic assessment.** Reject fabricated or
   uncited IDs, nonexact spans, hash drift, unknown/dropped propositions, incomplete
   mappings and invalid numeric/unit/operator formats deterministically. Compare
   quantities within the same scoped proposition, not a global bag of numbers.
   A second review checks entailment/contradiction/unknown against complete source
   context. Matching two AI votes is not independent legal truth. Retain raw votes,
   disagreement, missing conditions, manual labels and original hard-guard results.
   Do not grant acceptance through a model-only override.
5. **Bounded development replay.** Reuse frozen drafts first: zero generation
   cost when only evaluating a verifier. Then compare fresh drafts with identical
   sources/model/budgets, including multi-intent and dialogue. Max one technical
   schema retry and one answer repair; original failure stays in denominator.
   Report per-error false acceptance, false rejection, proposition coverage,
   extraction omissions, source gaps, numeric-role errors and citation completeness
   separately. Record input/output/provider total, calls and pipeline latency;
   never infer quota percentage or cost from inconsistent provider totals.
6. **Production decision only after wider evidence.** Required: no known negative
   regression, held-out tests, existing numeric/polarity/citation/security controls,
   expanded90 quality and conversation regressions. A small calibration score is
   not permission to replace the guard. If an old query guard blocks a proven
   supported answer, reconcile through an explicitly versioned verifier contract,
   not an unconditional bypass. Feature flag defaults off, accepted-runtime fallback,
   time/call budgets, rollback manifest, load/resource and UI reconnect tests.

## Failure behavior

### Implementation checkpoint: whole-answer shadow v1

Real-draft follow-up:7 distinct cached questions across5 documents, paired with
7 invented-extra controls. Old hard guard supported positives5/7 and accepted
one negative; new advisory reviewer supports7/7 and rejects7/7 after explicit
whitespace-null metadata normalization. Raw initial result13/14 remains frozen,
one extraction retry failed.605 related tests pass. Source heading context is now
retained separately from exact body quotes. These are previously seen development
drafts, NOT heldout. Scoped numeric proof, independent omission/completeness audit,
updated prompt negative regressions, expanded90 and production gates remain.
Report:`reports/v83-quality-improvement/proposition-real-result-2026-10-04.md`.

Updated heading-aware prompt regression subsequently completed on16 previous
synthetic controls:15 valid matched final reviews,one uncited-binding failure
blocked,zero accepted negatives. The original seven negative regression step is
now done for this prompt; new heldout/omission/numeric and production gates remain.

Exact entire-draft partition and second full-source review implemented in
`traffic_rag/runtime/proposition_review.py`; pinned replay driver
`tools/eval/proposition_shadow.py`. 16 synthetic controls: 15 valid final reviews
matched, one uncited binding failure blocked; zero post-validation false accepts.
520 related tests pass. See
`reports/v83-quality-improvement/proposition-shadow-result-2026-10-04.md`.
Tracks 1/2/3/4/5 only partially implemented: quantity roles remain semantic
advisory fields, not deterministic proof. Multi-document holdout, independent
omission audit, real-draft replay and production gate remain undone. No deploy.

Provider failure, schema uncertainty or unresolved source means incomplete
verification, not assumed support. Respond with a limited explanation of the
verified part/evidence gap where safe, retaining conversation context. User input
should not need legal terminology or numeric units to ask a question. An unknown
rule is distinct from out-of-domain, missing user facts, technical timeout and
contradictory evidence. Preserve existing refusal categories and guest/session flow.

## Stop criteria and thesis reporting

### New source-disjoint checkpoint

20 frozen paired cases across10 question families/13 chunks/6 documents, independent
labels audited before calls. Raw19/20 valid matched; one exact-quote trailing-space
failure recovered by separate zero-call outer-boundary replay. Effective positives
10/10 supported and negatives0/10 accepted; old standalone guard positives2/10,
negatives2/10 accepted. This is selected control performance, not live accuracy.
Scoped lexical numeric audit implemented advisory-only; m/m², reference digits,
compound units and semantic roles remain limits. Full90/security/load/integration
and independent omission/completeness gates remain; no deploy.
Report: `reports/v83-quality-improvement/proposition-novel-result-2026-10-04.md`.

Any newly accepted wrong actor, reversed condition/polarity or numeric-role swap
blocks promotion immediately, even when positive hard-pass improves. Extraction
coverage failure or growing cost/latency requires revising the design. Timeline
validity remains separately deferred; no claim of current-law verification from
these experiments. Record unsuccessful approaches and counterexamples alongside
positive results in the thesis log and isolated clean research snapshots.
