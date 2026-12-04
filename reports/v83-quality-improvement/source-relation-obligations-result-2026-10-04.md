# Source-attested relation obligations — experiment checkpoint

Date2026-10-04. Shadow only, livev83 unchanged. No deployment, original corpus
change, rebuilt embedding or Gold mutation. 380 related regression tests pass.

## Implementation

`source_relation_obligations.py` rebuilds a bounded same-document reference
catalogue from actual source bodies. AI can choose zero relations. A chosen
relation must match exact source/reference offsets, hashes, legal IDs and targets;
all selected targets must already support that aspect. The added bridge retains
its source context. Citation diagnostics require both bridge and selected target
IDs, separately from the unchanged serving guard. Semantic necessity is advisory,
not deterministically proven by matching source text.

Tests cover forged IDs/quotes, wrong targets/aspects, external scope, repeated
reference spans, budgets, stale hashes, original whitespace, tampered support,
missing provider output and freeze/re-run protection. Three new test modules:
62 tests. Full related suite including prior tests:380/380.

## Frozen control results

Five manual source-derived necessity controls match5/5 in one model run:

- A1 theoretical duration: no bridge necessary.
- D1 theoretical threshold: no bridge necessary.
- Simulation threshold alone: no bridge necessary.
- Full A1 recovery: motorcycle clause5a → theoretical clause3a.
- Full D1 recovery: automobile clause5b → theoretical clause3e + simulation clause4.

These are calibration cases from one document, not unseen general-law accuracy.
Expected labels stay outside prompts. Structural relation membership does not
establish correct vehicle scope; an exact-source but semantically wrong selection
can still pass provenance checks. Old guards are never overridden.

## Draft experiments

| Experiment | Baseline | Candidate | Interpretation |
| --- | --- | --- | --- |
| Original A1/D1 theory comparison, three repeats/arm | Fact1.0; hard0/3 | Fact1.0; hard0/3 | Reviewer selects zero relations; no meaningful evidence expansion or hard improvement |
| A1/D1 full recovery, two repeats/case/arm | Necessary relationship citations0/4; hard0/4 | Relationship citations4/4; hard0/4 | Citation obligation mechanism works, but old guard still fails |

The comparison question does not itself require simulation evidence merely to
compare theoretical thresholds. Forcing every closure node would add irrelevant
citations. No false score improvement is claimed for this null experiment.

The recovery experiment adds source bridge evidence AND changes advisory support
status from partial to supported along with the obligation prompt. Source/context
budgets therefore vary by arm. This is a bundle/mechanism demonstration, not a
controlled causal estimate of the prompt alone. Baseline citation incompleteness
also does not prove hallucination: a partial-evidence answer may correctly state
its gap. No Gold/semantic correctness rate is measured for these eight drafts.

## Exact old-guard root causes

Current selector already implements GPLX → giấy phép lái xe alias. An initial
audit hypothesis blaming this acronym was wrong and corrected before conclusions.

Original theory comparison:

- With two numeric source chunks, claim1 lacks only required phrase “phục hồi điểm”.
- Adding genuine clause5a/5b citations covers claim1, reducing two guard issues
  to one. However its mapping chooses5b alone; it does not prove both vehicle
  pathways. More citations are not full subject-bound verification.
- Detached claim2 is only `dat, nguong`: overlap1/2, no adjacent phrase, below
  required two distinctive terms. Numeric evidence exists, but the planner loses
  the test/vehicle subject of “ngưỡng đạt”. Every one of the nine sources still
  fails that abstract fragment. Do not lower the overlap threshold.

Full recovery controls:

- A1 bridge: overlap11/15=.7333, longest phrase8, required phrases present.
- D1 bridge: overlap13/15=.8667, longest phrase8, required phrases present.
- Both fail only `polarity_mismatch`: question “phải đạt ...” becomes required,
  while source says conditional entitlement “được phục hồi ... khi có ... đạt
  yêu cầu”, without literal phải/cần/mang theo. Literal modal matching confuses
  the wording of a question with polarity/conditions of the source proposition.
- Claim type also becomes exception because `trừ` matches `bị trừ hết điểm`.
  This is a classification bug but not the selector's blocking reason here.

## Revised next gate

Stop treating more source/citation expansion as the fix for these remaining
failures. Next isolated experiment must distinguish question modality from an
asserted prohibition/obligation and retain inherited subject for coordinated
attribute fragments. Freeze controls for “phải/cần”, conditional entitlement,
real prohibition, opposite polarity, `bị trừ điểm` versus genuine exceptions,
wrong vehicle and missing numeric threshold before changing any verifier.

Never use model votes to waive a hard guard. Keep source-attested relation
contracts, original scores and limits; require held-out negative controls and
expanded evaluation before serving integration. Production remains unpromoted.

## Invocation and observed usage

Prepare/report drivers:
`python -m tools.eval.source_relation_shadow prepare|review-report|draft-report --dir ...`
and `python -m tools.eval.source_relation_control_drafts prepare|report --dir ...`.
Execution uses isolated existing Daytona Antigravity worker, not AI Studio keys.

20 real calls:6 relation reviews,6 comparison drafts,8 recovery drafts.20 provider
envelopes succeed. Input34750/output4713/provider total47936. Total differs from
input+output; no cost/quota-percent inference. Call P50 2.81s, nearest-rank P95
4.96s; not pipeline latency. One preparation attempt failed locally on trailing
source whitespace and a transport invocation then failed because no job file
existed; no provider result was generated for that failed attempt. Validation was
fixed to retain original source whitespace, covered by regression tests.

Raw artifacts: `source-relation-obligations-v1/` and
`source-relation-control-drafts-v1/`. Hash-pinned input contracts, labels, prompts,
results and reports preserve denominators. No full90/Recall/MRR/nDCG refresh is
claimed here. Clean research snapshot is not an accepted production release.

Graph AST refresh completed; nine unrelated SQL files remain unindexed because
the optional tree_sitter_sql dependency is absent. No SQL behavior changed here.
