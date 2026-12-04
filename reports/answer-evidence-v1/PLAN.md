# Answer evidence v1 — frozen staged improvement

Baseline: source-aware K,90 unchanged queries,87 answerable, pending matched
Gold edition. Canonical retrieval Recall20=99.4253%; heuristic fact recall
88.8889%, citation recall95.4023%, precision82.4156%. Do not equate those with
legal accuracy. Source/model/query/raw draft/Gold remain immutable.

Research: [RAGChecker](https://arxiv.org/abs/2408.08067) diagnoses retrieval and
generation separately; [ALCE](https://aclanthology.org/2023.emnlp-main.398/)
evaluates citation quality apart from answer correctness. Our exact quote checks
are provenance contracts, not proof of semantic entailment. No promised gain.

## A. Diagnosis before repair

Extract obligations from ALL90 question/context inputs only, never draft,
sources or Gold. Validate exact origin spans. Review baseline89 valid drafts
against independently extracted obligations and exact cited source bodies.
Maximum179 Antigravity jobs,1 attempt/job,0 repair/retry. Missing/invalid ledger
or review stays a failed stage in denominator90. Publish every stage error and
model-advisory gap; do not silently discard it. Same model review is correlated
and not independent human verification. Keep all old scores unchanged.

Audit heuristic false positives separately (negation/inline ID numbers, Gold
expected citation IDs vs actual source support). Do not change production guards
or retroactively recalculate the original result to manufacture a pass.

## B. Evidence-bound generation contract

Pure, isolated contract: exactly one output unit per validated obligation;
legal answer/partial units require allowed original source IDs and exact quotes;
limitations/conversation have no legal bindings. No sources outside K admission,
no document metadata substituted for quoted body, no guessed numbers/dates.
Renderer constructs citation arrays from verified bindings and retains exact
source identity. Exact quotation alone does not certify the stated conclusion.
Unknown/unsupported claims need a separate semantic support check.

## C. Frozen paired candidate experiment after A

Use same K sources and original questions, ledger without Gold; fresh generation
ALL eligible questions, with per-intent evidence units. Review support/completeness
separately. At most1 extra repair per actually diagnosed case, budget fixed before
running; no repair of provider/contract errors disguised as first attempts.
Compare on denominator90, keep technical failure scores zero, exact/canonical
citation scores and case diffs. Report previously inspected Gold, not holdout.
Inspect new held-out questions before any production acceptance.

## D. Acceptance and operational integration

Fact>=85%,citation recall>=90%,precision>=85%,0 hard source-identity violations;
no answerable-refusal regression, no invented partial answers. Advisory votes
cannot override hard verifier. Measure real latency/token/cost separately;
query encoding,1/5/10 concurrency,full BE/FE context/security/PDF still required.
No deployment from component metrics. Keep v83 live and rollback unchanged.
