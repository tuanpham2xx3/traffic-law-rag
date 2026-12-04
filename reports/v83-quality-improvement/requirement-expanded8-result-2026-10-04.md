# Expanded development probe: eight questions and twenty reviewer controls

Decision: **do not promote**. Live v83 remains unchanged. This extension reveals
limits of the ledger-only repair approach; further work needs source-relationship
coverage and subject-bound claims, not looser lexical thresholds.

## Frozen scope and observed numbers

Eight questions were selected before viewing outputs, excluding the five used
to tune ledger prompts. They were already used in older project benchmarks;
this is not an unseen external holdout. `requirement-expanded8/SAMPLE_PROTOCOL.md`
records the budgets. Gold is loaded only in reporting, never generation prompts.

- Planner 8/8 valid, paired assessor 16/16 schema/span valid.
- Assessor all-aspects-supported votes: baseline 8/8, per-aspect 7/8. One partial
  vote concerns vehicle scope; model voting is not evidence of superiority.
- Drafts 8/8 generated; unchanged hard guards pass **6/8**.
- Legacy raw fact recall mean **0.875**; citation recall/precision means **0.375**.
  Scores are measured on drafts, not delivered responses: a hard-rejected draft
  cannot be counted as a successful user answer.
- Ledger accepted **6/8**, two invalid quotes exceed the frozen160-character
  contract (161 and165). No trimming, larger budget or retry to hide failures.
- Reviewer marks all listed requirements covered in6/6 valid cases. This means
  only6/8 reviewable cases; zero answer repairs are requested. It does not prove
  source applicability, exhaustive extraction or hard-guard pass.
- Six unchanged final-review jobs are identical to original jobs; reused review
  outputs are cached reuse, **not independent rejudgements**.
- Expanded manual calibration **20/20 expected decisions**, ten trap/paraphrase
  pairs, seven source chunks across three documents. One repetition, manual
  atomic requirements only; not retrieval/extractor/complete-answer acceptance.

Code now explicitly marks review scope as `listed_requirements_only` and reports
missing/partial source aspects separately. A partial aspect cannot have an empty
ledger. Covered known requirements cannot silently certify unanswered aspects.

## Root causes retained in the results

1. **Motorcycle point recovery:** cited examination clauses contain the theory
   thresholds, but omit the clause5 bridge linking examination requirements to
   point recovery. Additionally, the detached `nguong dat` claim loses subject
   context. Do not call this wholly a false refusal. Preserve source relationships
   and actor/class-specific numeric tuples; do not add an unrelated simulation
   requirement to a theory-only question.
2. **First-inspection exemption:** the abstract exclusion tail has no lexical
   overlap with explicit `khong bao gom` source exclusions, despite their presence
   in source/draft. Raw fact0.5 also reflects paraphrase mismatch. Keep raw scores;
   contextualized source claims need independent adversarial verification.
3. **Overtaking:** draft states the safety conditions but omits the label `khoan3`;
   Gold scorer treats3 as a required number. Raw fact0.5 stays intact, with scorer
   disagreement recorded, not repaired by injecting Gold phrases.
4. **Alcohol-test refusal:** same support span gets supported/partial votes in
   paired runs. The partial reviewer points to missing explicit car scope. This
   needs article-scope provenance and repeated calibration, not a forced pass.

Diagnosis uses pinned full corpus chunks; trimmed contract evidence lacks
eligibility metadata and must not be used to claim hard-verifier failure causes.

## Citation audit of previous five questions

`citation-identity-audit-v1/audit.json` preserves both original scores and input
hashes. Eight per-case Gold citation occurrences: one exact ID, seven unique
legal-location matches. Document partition matching requires an explicit equal
official symbol; it is not arbitrary suffix removal.

Three location occurrences have equal source bodies (two LAW art56 occurrences
plus rental LAW-DUONGBO art78); four TT79 bodies differ. The supplied legacy file
is hashed but not established as the original Gold-authoring snapshot. Same
location alone proves neither equivalent text nor semantic support.

**Rental citation interpretation:** LAW art56 point_a matching candidate is absent
from all rental drafts, before and after repairs. However, cited point_b0314
contains the same full khoản1 eligibility introduction as point_a0313, followed
by the GPLX requirement. An absent mapped Gold ID therefore does **not** prove
an unsupported answer proposition. The earlier working interpretation of a real
omission was too strong; this requires proposition-level equivalent-support audit.
Keep original scores and identity diagnostics separate from semantic support.
Gold remains unchanged; PDF/page metadata is copied, not independently validated.

## Execution accounting

66 real model invocations, all returned successful provider envelopes:
8 planner +16 assessor +8 draft +8 ledger +6 reviewer +20 calibration.
Zero repair invocations; cached final reviews excluded.
Antigravity `gemini-3.7-flash-medium`, no AI Studio pool.
Provider usage input162492/output13592/total211022; total differs from the sum.
No cost or remaining-quota inference. Call P50 2952ms/P95 5425ms nearest-rank;
not complete chat latency or model-error-free legal accuracy.

No deployment, restart, Gold mutation, guard relaxation or unrelated cleanup.
Relevant regression suite: **224 passed**. Graph AST refresh completed; nine SQL
files are not indexed because optional `tree_sitter_sql` is unavailable.
Artifacts: `requirement-expanded8/`, `requirement-expanded8-ledger/`,
`requirement-calibration-expanded-v1/`, `citation-identity-audit-v1/`.

## Next implementation track

See `docs/06-campaigns/source-bound-claim-coverage-plan-2026-10-04.md`.
This round is complete as a diagnostic experiment; overall release gates remain
open. A larger live benchmark without resolving these structural issues would
mostly reproduce known failures.
