# H3 Final Retrieval Gate Plan — `routed_intent_rerank`

Date: 2026-06-27

## 1. Purpose

H3 is the final retrieval gate for the C3 shortlisted candidate
`routed_intent_rerank`.

H3 does not tune the candidate. H3 verifies whether the C3 dev/validation gain
generalizes to a fresh independent holdout.

## 2. Current context

Completed campaigns:

- H1: frozen holdout created and used.
- H2: valid official run completed; C1 `calibrated_doc_guard` failed promotion.
- C3: research campaign completed; `routed_intent_rerank` shortlisted and frozen.

C3 dev/validation result:

| Metric | Control `bm25_safe_router` | C3 `routed_intent_rerank` |
|---|---:|---:|
| All R@10 | 0.655 | 0.678 |
| Chunk R@10 | 0.711 | 0.734 |
| Doc R@10 | 0.828 | 0.828 |
| MRR@10 | 0.616 | 0.630 |
| P95 latency | 57.1 ms | 55.3 ms |
| Pass-to-fail regressions | — | 0 |

H3 tests whether this improvement survives a new holdout.

## 3. Candidate and control

Candidate:

- Name: `routed_intent_rerank`
- Implementation: `traffic_eval.retrieval.phase4_targeted_rerank.run_variant`
- Frozen config:
  - `top_k = 10`
  - `candidate_k = 50`

Control:

- Name: `bm25_safe_router`
- Implementation: `traffic_eval.retrieval.ablation.search_variant`

Reference:

- Name: `bm25_baseline`
- Purpose: report-only reference, not default runtime.

Explicitly forbidden:

- C1 `calibrated_doc_guard` promotion by proxy.
- C2 reranker.
- Graph/P5 runtime path.
- Any tuning using H1 official holdout.

## 4. Non-negotiable rules

1. Do not reuse H1 holdout as H3 official holdout.
2. Do not tune candidate after H3 protocol is registered.
3. Do not mutate gold after lock.
4. Do not run official H3 more than once.
5. Do not change runtime default from H3 alone; answer gate must pass after H3.
6. Any hash mismatch makes the run invalid.
7. Any missing case/runtime exception makes the run invalid unless covered by a
   pre-registered infrastructure-error rule.

## 5. H3 phases

## H3.1 — Fresh independent holdout

Goal: create a new locked holdout that has not been used to tune C1/C2/C3.

Requirements:

- Gold Owner owns final approval.
- Questions must be in project scope: Vietnamese road traffic / road transport
  corpus only.
- No railway-only cases.
- No NĐ81/2026 railway-only dependency unless explicitly marked out-of-scope
  and excluded from the benchmark.
- Source-verified expected citations.
- Independent review before freeze.
- Novelty check against:
  - historical dev/validation/test;
  - H1 holdout;
  - C3 analysis artifacts;
  - existing fixtures.
- Lock with SHA-256.

Recommended composition:

| Reasoning type | Target count |
|---|---:|
| single-hop | 10 |
| multi-hop | 8 |
| temporal / validity | 6 |
| adversarial / negative | 3 |
| refusal / out-of-scope | 3 |
| Total | 30 |

Coverage targets:

- vehicle registration;
- driver license / points;
- sanctions under NĐ168;
- inspection / emission;
- road infrastructure;
- road transport business obligations;
- validity / transition rules.

Artifacts:

- `evals/gold/h3/question-briefs.yaml`
- `evals/gold/h3/holdout-candidates.yaml`
- `evals/gold/h3/gold-owner-review-sheet.csv`
- `evals/gold/h3/gold-owner-review-workbook.html`
- `evals/gold/h3/source-review.yaml`
- `evals/gold/h3/novelty-report.yaml`
- `evals/gold/h3/holdout-frozen.yaml`
- `evals/gold/h3/h3-holdout-manifest.yaml`

Exit gate:

- 30 approved cases.
- 0 missing citations.
- 0 duplicate/near-duplicate intents above threshold.
- 0 out-of-scope included cases.
- manifest frozen with `max_runs = 1`.

## H3.2 — Pre-register H3 protocol

Goal: create final decision protocol before official holdout run.

Protocol fields:

- candidate name and implementation;
- control name and implementation;
- reference name;
- corpus path and SHA-256;
- H3 holdout path and SHA-256;
- H3 holdout manifest SHA-256;
- candidate config hash;
- control config hash;
- dependency/runtime versions;
- exact command;
- valid decisions;
- invalid-run rules.

Required gate checks:

- zero pass-to-fail regression vs control;
- All R@10 >= control;
- Chunk R@10 >= control;
- Supporting Doc R@10 >= control;
- MRR@10 >= control;
- empty result rate = 0;
- no missing cases;
- candidate deterministic;
- control deterministic;
- P95 latency <= 100 ms.

Valid decisions:

- `final_retrieval_pass`
- `keep_frozen_control`
- `invalid_run`

Artifacts:

- `evals/workflow/h3-final-retrieval-gate.yaml`
- `data/laws/eval/research/h3_final_retrieval_gate/h3-gate-protocol.yaml`

Exit gate:

- protocol committed/locked before official holdout run.
- protocol hashes match current inputs.

## H3.3 — Rehearsal without H3 holdout

Goal: test the harness and reports without opening the official holdout.

Inputs:

- `evals/gold/dev.yaml`
- `evals/gold/validation.yaml`

Checks:

- loader works;
- candidate/control/reference run from same inputs;
- metrics are computed correctly;
- determinism pass;
- report files generated;
- no debug output leaks H3 holdout content;
- no C2 path imported/used;
- candidate config is frozen.

Artifacts:

- `data/laws/eval/research/h3_final_retrieval_gate/rehearsal_dev_validation/`

Exit gate:

- rehearsal pass.
- no code/config changes needed after rehearsal.

## H3.4 — Freeze official run manifest

Goal: capture exact state immediately before official run.

Manifest fields:

- git commit;
- dirty status;
- corpus SHA-256;
- index/corpus config SHA-256;
- H3 holdout SHA-256;
- H3 holdout manifest SHA-256;
- candidate config SHA-256;
- control config SHA-256;
- Python version;
- dependency lock hashes;
- exact official command.

Artifact:

- `data/laws/eval/research/h3_final_retrieval_gate/h3-freeze-manifest.yaml`

Exit gate:

- all hashes verified.

## H3.5 — Official H3 run

Goal: run the locked holdout exactly once.

Run order:

1. Verify protocol hash.
2. Verify corpus hash.
3. Verify H3 holdout hash.
4. Verify H3 holdout manifest hash.
5. Run control.
6. Run candidate.
7. Run reference.
8. Compute metrics.
9. Emit per-case comparison.
10. Emit final decision.

No rerun rule:

- Do not change config and rerun official H3.
- If infrastructure error occurs, mark `invalid_run` only if matching the
  pre-registered invalid-run rules.

Required artifacts:

- `h3-control-run.jsonl`
- `h3-candidate-run.jsonl`
- `h3-reference-run.jsonl`
- `h3-per-case-comparison.csv`
- `h3-metrics-summary.yaml`
- `h3-determinism-report.yaml`
- `h3-final-decision.md`
- `h3-official-run-manifest.yaml`

## 6. H3 decision logic

H3 passes only if all are true:

- zero regression vs control;
- All R@10 >= control;
- Chunk R@10 >= control;
- Supporting Doc R@10 >= control;
- MRR@10 >= control;
- P95 latency <= 100 ms;
- determinism pass;
- no missing cases;
- no runtime errors;
- no empty results.

If pass:

- decision = `final_retrieval_pass`;
- candidate may proceed to Answer Gate A2;
- runtime still does not change yet.

If fail:

- decision = `keep_frozen_control`;
- keep `bm25_safe_router`;
- candidate remains research-only.

If invalid:

- decision = `invalid_run`;
- do not use metrics for promotion;
- repair infrastructure and create a new protocol if required.

## 7. A2 — Answer Gate after H3 pass only

Open A2 only if H3 decision is `final_retrieval_pass`.

A2 candidate:

- retriever: `routed_intent_rerank`
- generator: same frozen answer generator as control
- context policy: pre-registered

A2 required metrics:

- required fact recall no regression;
- citation recall >= control;
- citation precision no regression;
- forbidden legal claim rate = 0;
- refusal accuracy no regression;
- internal-term leak = 0;
- missing responses = 0;
- end-to-end latency within SLA.

If A2 fails:

- do not promote runtime;
- open separate answer-generation campaign.

## 8. R2 — Runtime integration after H3 + A2 pass only

Runtime work only starts if both H3 and A2 pass.

Minimum runtime requirements:

- feature flag:
  - `RETRIEVER_VARIANT=bm25_safe_router`
  - `RETRIEVER_VARIANT=routed_intent_rerank`
- rollback to `bm25_safe_router`;
- structured logs:
  - request ID;
  - retriever variant;
  - candidate config hash;
  - latency;
  - retrieved chunks;
  - citations;
  - refusal;
  - fallback/error.
- no sensitive prompt logging by default.

Release sequence:

1. integration tests;
2. local/API smoke tests;
3. shadow run;
4. canary;
5. monitor;
6. default switch only after release gate.

## 9. Risks

| Risk | Mitigation |
|---|---|
| H3 holdout accidentally overlaps C3 dev/validation | novelty + contamination screen |
| Candidate only improves dev/validation | fresh independent H3 holdout |
| Reranker introduces latency spike | P95 SLA gate |
| Candidate improves average but causes regressions | zero-regression gate |
| H1 official holdout reused by accident | protocol forbidden input + hash check |
| Answer quality does not improve despite retrieval pass | separate A2 gate |

## 10. Completion criteria

H3 campaign is complete when one of these is true:

1. `final_retrieval_pass` with all artifacts written and A2 authorized.
2. `keep_frozen_control` with all artifacts written and candidate remains
   research-only.
3. `invalid_run` with root cause documented and no promotion decision made.

No silent default/runtime changes are allowed in H3.
