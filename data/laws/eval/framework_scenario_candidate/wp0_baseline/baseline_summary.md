# RF1 WP0 Baseline

Date: 2026-07-07

Status: `captured`

## Runtime invariants

- Production default retriever: `bm25_safe_router`
- Rollback retriever: `bm25_safe_router`
- Current exact/validity candidate: `bm25_validity_location_locked_candidate`
- Experimental scenario route: `framework_scenario_candidate`

## Smoke verification

The RF1 tranche was started from a green targeted smoke baseline:

```text
python -m traffic_eval.gates.situation_parser_gate --ci --min-cases 50
Situation Parser: 55/55 passed across 11 groups

python -m traffic_eval.gates.framework_scenario_candidate_gate --ci --max-latency-p95-ms 1000
decision: framework_scenario_candidate_pass
candidate recall_at_10: 1.0
candidate scenario_decision_accuracy: 1.0
candidate p95 latency ms: ~80.77 on the latest warm-index smoke run
```

## Artifact locations

```text
data/laws/eval/situation_parser/
data/laws/eval/framework_scenario_candidate/
```

## Scope note

This baseline does not promote the experimental route. It only records that
WP1 parser coverage and WP2 runtime comparison can execute locally without
weakening the production default or rollback retriever.
