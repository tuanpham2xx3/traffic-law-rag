# Source-bound claim coverage: next implementation track

Status: tasks1/2/3/4 have offline/shadow prototypes; relationship-specific citation
obligations and release integration remain unimplemented. Parent semantic-ledger experiment remains shadow-only;
live v83 unchanged. Evidence for this decision is in
`reports/v83-quality-improvement/requirement-expanded8-result-2026-10-04.md`.

Implementation checkpoint:
`reports/v83-quality-improvement/source-reference-and-schema-result-2026-10-04.md`.
261 relevant tests pass. Actual source closure finds A1 bridge but D1 clause4
target is absent from corpus structure; no guessed target. Schema retry recovers
one of two cases and preserves original6/8 first-attempt validity. No promotion.

## Why change direction

Query-intent experiment now blocks syntax-only promotion:440 related tests pass,
but frozen negative safety gate FAIL (three new wrong acceptances among seven).
Source-bound reviewer calibration matches8/8 on the synthetic probe; advisory
only. See `reports/v83-quality-improvement/query-intent-guard-result-2026-10-04.md`.
Next detailed track is `source-proposition-verifier-plan-2026-10-04.md`: validate
every answer proposition's actor/action/condition/polarity/numeric role. Grammar
or bridge citation presence alone must not authorize a legal answer.

Relation-obligation checkpoint:
`reports/v83-quality-improvement/source-relation-obligations-result-2026-10-04.md`.
380 related tests pass. Source-attested necessity controls5/5; full recovery
relation citations improve0/4→4/4 on two manual controls with two repetitions.
Old hard pass stays0/4. Theory comparison stays fact1.0/hard0/3 in both arms;
no unnecessary relations selected. Task3 has a tested shadow obligation mechanism,
not production acceptance. Task5 only has small source controls/development replays.

The next blocker is query-claim decomposition and modality, not adding sources:
detached “ngưỡng đạt” loses its subject; question “phải” mismatches conditional
entitlement in source; “bị trừ điểm” is classified as exception. Freeze polarity,
conditional-entitlement, anaphoric-attribute and vehicle/number counterexamples
before a new isolated verifier candidate. Preserve old thresholds/guard reports.

Latest checkpoint: `reports/v83-quality-improvement/subject-bound-and-tt65-result-2026-10-04.md`.
318 related tests pass. Subject-bound provenance and actual-citation review exist
in shadow: controls20/20 and6/6, advisory-complete8/9 vs unchanged hard-pass7/9.
Two raw preparation failures remain visible. These are not acceptance rates.
Original PDF confirms TT65 missing clause4 heading; a derivative candidate restores
it and resolves both bridges, but its replay still fails the old guard.

Next gate: freeze relationship controls; carry only necessary source-attested
bridge obligations into assessor/ledger/draft contracts; compare identical inputs
and budgets, preserving fact/citation/guard results. Do not require all closure
nodes, treat AI votes as hard truth, rewrite Gold, or weaken guards.

Ledger repair can repair a missing answer condition, but cannot repair a missing
governing relationship, article scope or lexical claim decomposition on its own.
All six valid ledger reviews passed while two drafts failed hard verification.
Do not add question-specific exceptions or weaken numeric/polarity/source gates.

## Ordered tasks and acceptance

1. **Source relationship closure, offline first.** Parse explicit article/clause
   references from pinned source text, retaining exact referring spans and full
   chunk hashes. Restrict expansion to unambiguous same-document legal locations;
   cap added sources/characters. Keep unresolved/ambiguous references visible.
   Include original article/vehicle scope only when attested by the source corpus,
   never inferred solely from model knowledge. Cross-document amendments and
   temporal validity are separate unimplemented gates.
   Test correct bridge, wrong article, missing target, ambiguous target and loops.
2. **Subject-bound aspects.** Map planner-requested aspects to cited source
   propositions using actor/action/vehicle/condition fields and exact source spans.
   Elliptical exclusions/thresholds retain their subject. AI proposes mappings;
   deterministic provenance validates them. Do not override old verifier output;
   compare the new binding in shadow beside it.
   Test unrelated actor, A1 vs D1, motorcycle vs car, exclusions with opposite
   polarity, wrong threshold, fabricated source and injected instructions.
3. **Citation completeness, before answer acceptance.** Preserve every required
   proposition's actual supporting source ID and any necessary bridge. Only cited
   admitted evidence can support the delivered proposition. Ledger coverage is
   not citation coverage. Detect rental and examination-bridge omissions without
   consulting Gold in generation.
4. **Bounded technical-schema recovery.** In a new protocol version, allow one
   source-only ledger schema retry for overlength quotes; retain original failure
   and separate retry metrics. Never silently truncate quotes or expand limits
   after observing scores. Answer repair remains independently capped at one.
5. **Matched evaluation.** Freeze new source-derived counterexamples and positive
   paraphrases before output. Measure relation precision/recall, aspect coverage,
   false rejection, wrong actor/vehicle/number, original citation scores and audited
   location diagnostics separately. Compare baseline/candidate on identical inputs,
   budgets and hashes; repeat borderline cases. Existing eight are development,
   not unseen holdout. No automatic Gold rewrite.
6. **Integration only after wider pass.** Feature flag defaults off, fallback to
   accepted runtime, capped total calls/time, provider/schema failure handling.
   Measure complete pipeline latency/tokens and run expanded90, security, dialogue,
   mobile/reconnect/load, PDF audit and rollback before production promotion.

Stop criteria: unresolved source ambiguity, actor/vehicle counterexample accepted,
or unacceptable latency/call growth means retain shadow and revise the design.
No model review alone can authorize serving an ungrounded legal conclusion.
