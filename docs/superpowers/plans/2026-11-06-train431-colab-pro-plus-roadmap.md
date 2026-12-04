# TRAIN431 Colab Pro+ training roadmap

Date: 2026-11-06  
Status: ready for implementation  
Authority: bounded follow-up to the completed TRAIN431 learning curve  

## 1. Objective

Improve reranking without sacrificing complete evidence for multi-claim questions. The current
production choice remains the pinned baseline until a candidate passes every frozen validation
gate and then the one-time locked test.

This plan uses Colab Pro+ for compute, not as permission to increase experimental scope. A faster
GPU must not compensate for weak supervision, validation leakage, or repeated tuning on the same
70 validation questions.

## 2. Frozen inputs

- Immutable bundle: `reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5/`.
- TRAIN: 431 questions / 1,349 pairs; exactly one positive passage per question.
- Validation: 70 questions with reviewed role metadata.
- Locked test: 100 questions, unopened and excluded from training artifacts.
- Baseline model SHA256: `5daeca2481a76b5976a2bdc32f0a78532b6716da4f8cd3ff59460ef8d2f359b4`.
- Existing result: `RETAIN_BASELINE`; S431 epoch2 improved aggregate nDCG but lost complete evidence
  for `v3-val-007` and `v3-val-026`.
- Diagnostic receipt:
  `reports/train431-learning-curve-v1/postmortem-v1/train-partial-supervision-audit.json`.

No corpus, TRAIN labels, validation rows, role metadata or production files may be mutated.
Every new artifact must be a derivative with its own manifest and hashes.

## 3. Execution graph

```text
P0 freeze experiment contract and environment
  -> P1 build base-teacher score cache on TRAIN only
      -> P2 train one anchored S431 candidate, max 2 epochs
          -> P3 frozen validation70 evaluation
              |-- all gates pass -> freeze winner -> open locked test once
              |                     |-- pass -> export student -> runtime benchmark
              |                     `-- fail -> RESEARCH_ONLY, keep baseline
              `-- any gate fails -> RETAIN_BASELINE_FINAL
                                     -> P4 claim-wise architecture experiment
                                         -> P5 optional teacher-student dataset revision
```

P4/P5 are not automatically authorized by available GPU. They start only after the P3 terminal
receipt records `RETAIN_BASELINE_FINAL`.

## 4. P0 — contract and Colab preflight

Create a new experiment contract binding:

- all frozen input hashes;
- one intervention only: base-model anchoring/distillation;
- one S431 configuration and seed;
- maximum two epochs;
- one declared anchoring coefficient;
- no parameter sweep and no repeated validation-driven adjustment;
- identical validation metrics and role-group guard thresholds;
- test-open count initially zero.

Recommended hardware:

- T4 or L4 is sufficient for P1–P3 because the current cross-encoder is small;
- A100 is preferred only for faster execution and larger effective batch;
- H100 provides little expected quality benefit for this model and dataset;
- mixed precision may be used, while deterministic seed and score ordering remain fixed.

Preflight must verify CUDA, dependency versions, bundle hashes, available disk, output directory,
and that locked-test labels are absent. Failure is operational: repair and rerun P0.

**P0 PASS:** immutable contract and environment receipt exist, with optimizer steps = 0.

## 5. P1 — TRAIN-only teacher cache

Use the pinned baseline as teacher and score all 1,349 TRAIN pairs. Store raw teacher logits with:

- `query_id`, `pair_id`, label and input hash;
- baseline model hash and tokenizer hash;
- max length and truncation flag;
- deterministic row ordering;
- aggregate cache hash.

Do not score validation to construct training targets. Validation remains selection-only.

Verify cache completeness 1,349/1,349, unique pair IDs, finite logits, zero input mismatch and zero
test access.

**P1 PASS:** a hash-bound teacher cache and verifier receipt exist.

## 6. P2 — one anchored S431 run

Train from the same pinned baseline using the existing admitted binary labels plus a teacher
anchoring term. The purpose is to learn admitted labels while limiting destructive changes to the
baseline ordering.

Freeze before training:

- binary loss definition;
- anchoring/distillation loss definition;
- one anchoring coefficient;
- learning rate, effective batch, max length, seed and optimizer;
- epoch checkpoints 1 and 2 only;
- selection remains validation-only.

The implementation must log binary loss, anchoring loss, total loss, gradient norm, learning rate,
examples processed and optimizer steps. It must reject NaN/Inf and refuse silent resume from an
unbound checkpoint.

No Gold question, validation passage or expected fact may enter the teacher cache or training
loader.

**P2 PASS:** exactly one run produces epoch1 and epoch2 checkpoints with hashes and complete logs.

## 7. P3 — unchanged validation and terminal decision

Evaluate baseline, anchored epoch1 and anchored epoch2 on the same validation70 contract. Selection
uses no new metric or threshold.

Required gates:

1. Complete-fact coverage@10 must be at least baseline: 70/70.
2. Both `v3-val-007` and `v3-val-026` must contain all required evidence within Top-10.
3. No candidate-set mismatch or unresolved citation/evidence binding.
4. MRR@10 and nDCG@10 must not regress beyond the existing contract limits.
5. Every adequately sized role group must pass its regression guard.
6. No locked-test label may have been read or exported.

Decision:

- If no checkpoint passes all gates: write `RETAIN_BASELINE_FINAL`; stop reranker fine-tuning.
- If exactly one or more pass: select by the frozen policy, write and hash `selection.json`, then
  authorize one locked-test run for the selected checkpoint only.
- If locked test fails: write `RESEARCH_ONLY`, retain baseline and do not tune on test failures.
- If locked test passes: write `PASS_RELEASE_CANDIDATE` and proceed to export/runtime acceptance.

## 8. P4 — claim-wise architecture branch after D3 failure

This branch addresses the structural limitation that a pairwise cross-encoder cannot coordinate
multiple complementary passages.

Build a separate, label-blind claim decomposition and evidence-union layer:

1. Split a user query into atomic claims without using Gold required facts.
2. Retrieve and rerank candidates independently per claim with the retained baseline.
3. Admit at least one evidence candidate per claim when available.
4. Merge, deduplicate and cap the final context while preserving claim-to-citation trace.
5. Compare against the unchanged validation70 as a new architecture experiment.

Do not call this a reranker-model improvement. It is orchestration improvement. If validation is
used to design the decomposition rules, create a new untouched evaluation set before a release
claim.

## 9. P5 — optional large-GPU teacher–student revision

Only after P4 evidence identifies a remaining scoring problem should Colab Pro+ train a stronger
teacher/student system.

Required data redesign:

- TRAIN-only multi-positive questions with independently verified passage-level support;
- useful-partial labels separated from zero-fact negatives;
- reviewed hard negatives from the actual retriever;
- no validation/test content or semantic aliases;
- a newly frozen validation revision if the old validation influenced authoring.

Compute design:

- A100 preferred for the larger teacher and batch scoring;
- teacher remains offline and produces soft labels/rank margins;
- small student is distilled for CPU ONNX/INT8 deployment;
- VPS never needs to host the teacher;
- H100 is optional speed, not a quality requirement.

This stage must run a learning curve rather than one maximum-size training run. Stop increasing
data/model size when validation gain plateaus or group regressions appear.

## 10. Runtime acceptance after a genuine winner

Before production promotion:

- export ONNX and INT8 derivative;
- verify score/rank parity against PyTorch on a frozen fixture;
- benchmark CPU latency and memory on the intended VPS class;
- run end-to-end retrieval, citation and multi-turn checks;
- record model, tokenizer, corpus and runtime hashes;
- prepare rollback to the current baseline.

Promotion is forbidden if ONNX parity, evidence coverage or rollback verification fails.

## 11. Deliverables

- `00-contract/`: immutable experiment configuration and hashes.
- `01-colab-preflight/`: environment and GPU receipt.
- `02-teacher-cache/`: TRAIN-only logits plus verifier.
- `03-anchored-run/`: two checkpoints and training logs.
- `04-validation-selection/`: complete metrics, role groups, two-case traces and decision.
- `05-locked-test/`: created only if validation authorizes it.
- `06-runtime-acceptance/`: created only for a test-passing candidate.
- `BAO_CAO.md`: method, resources, metrics, failures, decision and thesis-ready interpretation.

## 12. Stop conditions

Work stops only at one of these states:

- `RETAIN_BASELINE_FINAL`;
- `RESEARCH_ONLY`;
- `PASS_RELEASE_CANDIDATE`;
- `NEEDS_USER_COLAB_RUN` after a verified notebook and immutable bundle are ready;
- a concrete external blocker that cannot be repaired locally.

Dependency/install/runtime errors are repaired and resumed. They are not scientific outcomes.
More GPU, more epochs or another model are not valid reactions to a failed quality gate unless a
new evidence-backed contract explicitly authorizes the next branch.
