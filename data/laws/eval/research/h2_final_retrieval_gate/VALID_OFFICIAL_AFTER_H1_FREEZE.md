# H2 valid official run after H1 freeze

Status: `complete`

Decision: `keep_frozen_control`

Canonical valid official output:

- `data/laws/eval/research/h2_final_retrieval_gate/official_after_h1_freeze/`

This is the first valid official H2 run after H1 was frozen with `H1-B033v4`.
Earlier H2 outputs in this directory tree that were produced before the final H1
freeze remain invalid/superseded for C1 promotion decisions.

Important result:

- Candidate: `calibrated_doc_guard`
- Control: `bm25_safe_router`
- Cases: `30`
- Outcome: do not promote C1; keep frozen control.
- Gate failures:
  - `zero_regression_vs_control = false`
  - `chunk_recall_gte_control = false`

Consequence:

- Do not proceed to C1 answer-gate promotion or runtime default switch.
- A1/R1 may only be reopened after a new retrieval candidate passes a future
  final retrieval gate under a fresh protocol.
