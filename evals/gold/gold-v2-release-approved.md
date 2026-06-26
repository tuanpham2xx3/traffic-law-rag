# Gold Question v2 approved release

- Release date: `2026-06-26`
- Dataset version: `2.0`
- Release status: `gold_v2_approved`
- Human reviewer(s): `Tuan`
- Human approval decisions: `{'approved': 120}`

## Coverage

- Total cases: `120`
- Answerable / unanswerable: `105 / 15`
- Dev / validation / test: `70 / 20 / 30`
- Reasoning: `{'adversarial': 10, 'multi_hop': 25, 'refusal': 15, 'single_hop': 50, 'temporal': 20}`
- Status: `{'human_approved': 120}`

## Domain distribution

- `driver_license`: 7
- `inspection`: 9
- `license_points_recovery`: 14
- `road_infrastructure`: 12
- `sanctions`: 12
- `traffic_rules`: 10
- `validity_action_required`: 7
- `validity_effective_date`: 7
- `validity_license`: 7
- `validity_repeal`: 7
- `validity_replacement`: 7
- `validity_transition`: 9
- `vehicle_registration`: 12

## Quality gates

- Schema/chunk integrity validator: pass.
- Human-approval validator with `--require-approval`: pass.
- Full test suite: `82 passed`.
- Internal evaluator leakage scan (`indexed`, `chunk`, `corpus_v1`): pass.

## Release artifacts

- `evals/gold/dev.yaml`
- `evals/gold/validation.yaml`
- `evals/gold/test.yaml`
- `evals/gold/review-log.yaml`
- `evals/gold/human-approval-workbook.final.csv`
- `evals/gold/human-approval-workbook.final.html`
- `evals/gold/manifest.json`

## Caveat

The test split has already been consumed for the RC1 retrieval decision. Before future model/retrieval tuning cycles, replace or refresh the sealed test split to avoid tuning leakage.

## Approved retrieval benchmark

- Benchmark decision: `keep_bm25_baseline`
- True baseline: `bm25_baseline`
- Best Phase 4 candidate: `graph_bm25_e5_safe_full_top20`
- Benchmark report: `evals/gold/gold-v2-approved-benchmark.md`
- Decision report: `data/laws/eval/research/gold_v2_approved_decision/decision.md`
