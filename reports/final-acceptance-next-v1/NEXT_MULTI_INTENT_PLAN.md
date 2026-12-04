# Next experiment: source-aware multi-intent retrieval and citation allocation

Status: designed, not executed or deployed. Identity phase failed99%Recall20 and
nDCG-no-drop gates. Preserve its results rather than iteratively changing labels.

## Hypothesis and separation

Four pool misses have corpus content; query/candidate generation is limiting.
Four other all-hit10 misses are evidence allocation/ranking. A larger reranker
alone cannot retrieve an absent candidate. Do not hardcode these8questionIDs,
their Gold targets, exact article numbers or expected facts into routing.

## Two generic candidates maximum

A: independent user-query aspect extraction, each aspect anchored to an exact
original input span; at most4nonduplicate subqueries plus original. Preserve actor,
vehicle, negation, time and numeric units. Query intake cannot answer the user or
invent law/source IDs. Reuse existing intention/obligation schema; reject invalid
output and fall back to original query. No generated answer used as search input.

B: same intake with source-aware legal-neighbour allocation. Expand neighbours
only from an actually retrieved unit's structural relation; bounded sibling/parent
evidence, original dates/status retained. No global article/paragraph alias. Mark
expanded source versus directly matched source separately, do not imply relevance
or applicability merely because texts share an article.

Freeze candidate construction and RRF/allocation policy BEFORE next benchmark.
Both cap final pool50 and final20; retain original search as one channel. No
best-of Gold selection; report latency and any truncation/fallback. Query rewriting
is a new generic candidate, not another post-hoc source-pack repair.

## Tests before provider execution

Exact origin-span validation; absent/injected source IDs; hallucinated facts;
actor/vehicle/negation drift; empty/duplicate/overbudget aspects; correct single
question unchanged; malformed response falls back; legal time/unit preservation;
all source body/metadata/date pins. Citation allocation must not turn admission
into support: uncited bridges remain uncovered, unsupported claims remain blocked.

## Evaluation and accounting

Use same pending5613/Goldedition and90development IDs,87answerable; labels and
original expected refusals unchanged. Freeze new code/prompt/input pins, daily
provider ledger and bounded attempt budget before calls. Prior495attempt iteration
and current zero-call phase are distinct, never reset or conflated.
Measure candidate50coverage,Recall10/20,MRR10,nDCG10,allhit10,per-aspect source
coverage, hard support/completeness, false refusal and citation coverage. Inspect
development-split tuning separately from validation; inspected validation is not
an unseen holdout. Report baseline on same dataset/date, not old-label score.

Start targeted negative/positive controls, then matched90full-flow+approved20
journeys. No source-gap response scored as a supported legal answer, no supported
status with zero bindings, no citation enrichment of frozen outputs. Preserve
actor/purpose/conditional-versus-exclusive distinctions identified in contract audit.

Stop/promote rule: thresholds unchanged; at most2generic candidates, count every
planned case/failure/retry. If no quality gain, close bounded iteration and diagnose
missing facets/source policy; no deploy solely because controls are perfect.
Live remains v83 operational-hotfix release until full-flow gates pass.
