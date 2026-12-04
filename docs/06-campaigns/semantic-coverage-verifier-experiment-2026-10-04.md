# Next direction: semantic coverage, not more keyword bonuses

Status: bounded shadow experiment implemented and executed; NOT accepted for live.
Results: `reports/v83-quality-improvement/semantic-shadow-result-2026-10-04.md`.
Per-aspect evidence improved on one hard case, but final drafts remain incomplete
in 2/3 context-preserving repeats. Next: source-derived requirement ledger and
independent draft-completeness checks, before runtime adoption or full90 claims.
Parent: `v83-quality-improvement-plan-2026-10-04.md`, P3/P4.

## Evidence motivating the change

- v87 focused5: fact 80%, citation recall 63.33%, precision 80%, hard failure 1.
- v87 pinned15: fact 80.56%, citation recall/precision 79.17%, hard failure 1.
- Rental/road eligibility can be collapsed into one claim; splitting paired
  obligations alone still maps both roles to the same rental source.
- A source pack can be relevant yet miss the independent requested legal role.
- Keyword fact scoring can award 100% while a conditional exception is omitted.
- One Gold citation uses the wrong clause; amendment evidence can be valid but
  differ from exact expected citation IDs. Preserve raw scores and version fixes.
- Numeric guard hardening must distinguish source body values from labelled
  provenance references and zero-padded template identifiers; v88 exposed this
  as two explicit `legal_candidate_number_unsupported` refusals. v89 is a probe,
  not acceptance evidence yet.

## Bounded implementation experiment

Before changing production again, collect private draft/evidence diagnostics for
answerable refusals. Do not infer that the draft was legally correct merely
because the task is answerable. Current public reports expose issue codes, not
the rejected draft; that limits root-cause attribution.

Offline counterexample on v89: a source-supported sentence passes without an
enumerator, but `1. <same sentence>` is rejected as
`legal_candidate_number_unsupported` when the source has no digit1. This proves
one presentation/proposition distinction is missing; it does not prove that this
caused either observed live refusal. Add paired positive/adversarial tests before
any fix: structural list labels vs substantive fines, dates, thresholds and
article/clause references. Keep unit/condition checking; do not whitelist all
numbers or remove the guard.

1. Build an input-only structured question plan: requested roles, predicates,
   conditions, alternatives and follow-up context. No statutory conclusions.
   Reuse the existing model gateway; no AI Studio pool or new secret copies.
2. Retrieve each meaningful subquestion independently, merge with original
   retrieval using a bounded shared budget (<=50 candidates). Record per-role
   candidate hits. No Gold-target injection into runtime.
3. Run an evidence-only coverage assessor for ambiguous multi-role/conditional
   packs. Output claim IDs, support chunk IDs, exact supporting spans, missing
   aspects and contradictions. It cannot answer users or relax hard guards.
4. Deterministically verify each selected span is present in the admitted source,
   all IDs are allowed, and numeric/polarity/provenance contracts remain intact.
   Separate presentation labels, legal references and factual quantities. An
   extractive span alone does not establish role/condition applicability; the
   semantic vote is advisory and known wrong-role/condition/number drafts are
   required counterexamples.
5. Generate the user answer from that verified pack. Permit at most one bounded
   repair if the draft omits an aspect; then verify again. Exhausted repair must
   return a scoped partial answer/question, not invent a rule or loop forever.
6. Add an independent semantic completeness evaluator, calibrated with known
   wrong drafts (missing exception, wrong role, swapped vehicle, invented number).
   Model votes are advisory; exact provenance and adversarial tests remain hard
   gates. Report judge disagreement rather than averaging it away.

## Evaluation before adoption

### Implemented shadow checkpoint

Source requirement ledger, independent draft review and max-one repair are
implemented. Rental repeated drafts improve 0.5/0.5/1.0 -> 1.0/1.0/1.0 after
two repairs; four further questions need none. A bounded claim-context fix
removes one false hard rejection. 209 relevant tests pass. Only five distinct
questions; citation IDs and extraction completeness remain unresolved.
Live remains v83; no serving integration or promotion.
Report: `reports/v83-quality-improvement/requirement-ledger-result-2026-10-04.md`.

- Fix verified Gold citation errors in a versioned correction manifest; retain
  immutable original fixtures and both old/corrected score outputs.
- Describe required factual propositions semantically, not loose keyword bags.
- Freeze development and unseen holdout sets. Run matched baseline/candidate
  samples with fresh versioned caches; repeat borderline cases >=3 times.
- Report per-aspect recall, wrong-condition rate, citation support/completeness,
  refusal taxonomy, provider attempts/tokens and P50/P95 in addition to existing
  retrieval and legacy answer scores.
- Require pinned, expanded90, security, dialogue/mobile/load and rollback gates
  from the parent plan before release. A tiny focused probe cannot substitute.
- If the assessor fails span validation, over-refuses, or breaks the latency
  budget, keep it shadow-only and retain the accepted runtime. Do not promote
  based on a better keyword score.

## Files to extend

`traffic_rag/runtime/legal_claims.py`, `legal_candidate_selector.py`,
`legal_candidate_verifier.py`, retriever/runtime integration, and eval tools.
Keep semantic planner/assessor in separate modules with strict JSON schemas and
unit tests, rather than continuing to enlarge the main runtime method.

## Research grounding (verified primary pages)

- [ALCE, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/): distinguishes
  correctness and citation quality in end-to-end retrieval/generation evaluation.
  Application here: a resolved PDF endpoint or matching ID does not establish
  complete support for each requested aspect.
- [RAGAs, EACL 2024](https://aclanthology.org/2024.eacl-demo.16/): evaluates
  distinct retrieval/generation dimensions rather than a single output score.
  Application here: keep context coverage, groundedness and answer relevance
  separate; an automated judge is diagnostic, not legal authority.
- [Fine-grained grounded citations, Findings ACL 2024](https://aclanthology.org/2024.findings-acl.838/):
  investigates grounding supporting quotes before generating attributed answers.
  Application here: require extractive support spans before synthesis. This is
  an adaptation to test, not evidence that it will meet this project's targets
  or work automatically for Vietnamese legal amendments.
