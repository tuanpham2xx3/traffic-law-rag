# Question-intent guard experiment — blocked candidate

2026-10-04. Livev83 unchanged. No original guard/corpus/Gold modification, deploy,
embedding rebuild or acceptance promotion. 440 related regression tests passed.

## Implemented in isolation

`query_intent_claims.py` retains context for exact subjectless attribute tails,
distinguishes point subtraction from exception syntax, and distinguishes a clearly
open modal question from an asserted obligation. Negation, explicit bounds,
yes/no validation and independent actor/action clauses remain unchanged by the
bounded grammar rules. Directional “bên phải” is not removed as a modal.
Original plans are retained beside candidates. This is query grammar, NOT proof
that an answer is legally entailed.

44 parser tests,10 immutable replay-driver tests,6 semantic-probe driver tests
were added. Unit success does not mean the candidate is safe to deploy.

## Frozen replay: candidate gate FAIL

Replay21 observations, no new generation calls:

| Group | Old guard | Grammar candidate | Meaning |
| --- | --- | --- | --- |
| Seven synthetic manually labeled negatives | Reject7/7 | Reject4/7 | Three unsafe new acceptances; promotion blocked |
| A1/D1 full-recovery drafts with bridge, four observations/two questions | Pass0/4 | Pass4/4 | Syntax removes false rejection, but this cannot outweigh safety regressions |
| Four incomplete recovery-source baseline drafts | Pass0/4 | Pass0/4 | Source-gap remains rejected |
| Theory comparison, six repeated development drafts | Pass0/6 | Pass0/6 | Attribute merges, but required recovery relation is still not cited |

Three newly accepted wrong answers:

1. Automobile simulation condition is attributed to motorcycle recovery.
2. “Không đạt yêu cầu” is treated as sufficient for recovery.
3. Existing number25, meaning question count, becomes a passing threshold instead
   of the source threshold21. Number presence is not numeric-role entailment.

Each negative has correct source ID/hash except deliberate citation controls.
Admitted/cited source provenance therefore cannot establish actor/action,
conditional polarity or numeric-role correctness. Old guard happens to reject
these open questions by literal modality; simply removing that restriction exposes
its answer-level blind spots. Thresholds were not lowered, yet effective safety
still regressed. No candidate serving path was added.

Controls are synthetic/manual, not independent legal adjudication or population
accuracy. The positive drafts are cached development observations, not holdout.
Hash-pinned cases, labels, dependencies and verifier code are retained in
`query-intent-guard-v1/`. Expected labels never enter verifier/generation input.

## Alternative semantic-proposition probe

Existing subject-bound reviewer was tested on those seven negatives plus one
positive source-bound control. Requirements are exact manual source excerpts for
the motorcycle condition and the threshold proposition, not Gold facts.
All eight outputs passed schema/span validation and matched expected complete/
noncomplete labels: negatives7/7 noncomplete, positive1/1 complete.

This is ONE calibration run on ONE synthetic source containing several roles.
Requirements are manually chosen, not evidence that automatic extraction is
complete. A missing numeric requirement can also make a draft noncomplete;
aggregate labels do not independently prove each error type was localized.
AI semantic judgments remain advisory. Do not combine candidate-pass and a model
vote to override old guards in production. The next phase must evaluate full
answer proposition coverage, not just a selected requirements list.

Eight real Antigravity review calls; no fresh answer generation. Input12942,
output1077, provider total19446. Total differs from sum; no cost/quota inference.
Call P50 2.80s, nearest-rank P95 7.87s; not end-to-end latency. Raw contracts,
source excerpt ledger, labels, prompts, outputs: `query-intent-semantic-probe-v1/`.

## Decision and next work

Do not promote this syntax candidate. New direction is an explicit source-bound
answer-proposition proof contract: actor/action/condition/polarity/numeric role,
plus necessary bridge citations. Keep conversation understanding flexible but
validate every factual output proposition against cited sources.

Detailed implementation/acceptance plan:
`docs/06-campaigns/source-proposition-verifier-plan-2026-10-04.md`.
Previous source/citation contracts are retained; merely loosening the query guard
or increasing citations is insufficient. Full90 and full release gates remain
open; no fresh Recall/MRR/nDCG score is claimed.

One numeric-parser control originally found legacy “khoản4 người...” misread as
“4 người”. The preservation control was reworded to isolate its intended scope;
that unrelated legacy defect was NOT fixed or hidden by a production patch.
GitNexus tools are unavailable; root causes were corroborated via graphify and
direct current-code replays. AST graph refresh also warns that nine unrelated SQL
files lack optional tree_sitter_sql extraction; no SQL code changed.
