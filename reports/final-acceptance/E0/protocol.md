# Frozen final-acceptance protocol v1

Frozen before new model calls: 2026-10-04. This protocol is not a PASS result.
Primary plan: `docs/06-campaigns/end-to-end-final-acceptance-plan-2026-10-04.md`.

## Baseline and sample isolation

Accepted fallback is live v83, not quality-accepted. Historical90 aggregate is
fact0.6829501916, citation recall0.7049808429, precision0.6848659004, success
0.8555555556. Fresh matched baseline remains pending; historical score cannot
substitute a new controlled A/B run.
Corpus SHA256 f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e.
Gold and existing90 stay unchanged. Previously seen fixtures are development.
Independent labels must be frozen before outputs; generation/review prompts
exclude labels/required facts and Gold source IDs. Paired drafts share a question,
so20 controls are10 question families, not20 independent observations.

## Thresholds (retain original gates)

Full90: fact>=85%, citation legal-unit ID recall>=90%, precision>=85%, successful
answer/expected refusal>=95%, answerable refusal<=2, overclarification0,
expected refusal3/3, hard reasons0, terminal P95<=15s.
Additional: known wrong actor/unit/polarity/condition controls accepted0,
Recall@20>=99%, all-hit@10>=90%, MRR/nDCG no baseline regression, semantic citation
coverage>=95%, new-set false refusal<=5%, journeys>=95% success. Critical omission
controls accepted as complete0. No threshold change after observing outputs.

## Provider and bounds

Shadow: existing Antigravity loopback worker, model gemini-3.7-flash-medium,
max output3072 tokens, timeout60s/call, one attempt/job. Per-root-cause iterations
<=2; <=500 calls/iteration. Schema retry<=1 and answer repair<=1, separately logged;
default current experiment has neither automatic retry nor repair. Missing result,
schema error and timeout remain in denominator. Resume does not retry attempted jobs.
No switch to AI Studio pool, no account cycling to evade provider rate limits.

Production pipeline deadline/call budget is NOT yet selected: E3/E4 stay pending
until measured full-pipeline latency can support a bounded configuration. Shadow
call timeout60s is not the chatbot target15s and must not be silently promoted.

## Score semantics

Grounding and query completeness measured separately. Exact source substring is
provenance, not legal entailment. Semantic votes are advisory; frozen counterexample
labels are an audit sample, not legal certification. Partial/clarify is not full
completion; unsupported source distinct from out-of-domain/provider failure.
Numeric lexical match is not actor/condition proof. No model-only old guard bypass.
Compare raw first-pass and separate recovered final outputs. Wrong-control recovery
must not create support. Cite only actual admitted evidence, no generated IDs.

## Logging and final decision

Pin code/prompt/data/model/evaluator per run. Whole denominator and each reason
remain inspectable. Usage observed input/output/provider total reported separately;
do not infer cost/quota% when totals differ or fields are missing. Source/draft
fixtures are public; guest traces/tokens/credentials excluded from clean snapshot.
No promotion before E1/E2 quality gates, versioned E3 tests, E4 staging/live checks.
If experiment fails: mark experiment completed, release NOT ACCEPTED; keep fallback.
