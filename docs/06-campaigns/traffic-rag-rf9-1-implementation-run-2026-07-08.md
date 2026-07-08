# RF9.1 Implementation Run - 2026-07-08

## Result

RF9.1 is implemented as a Graphiti sidecar bundle with final decision `graphiti_sidecar_bundle_complete`.

Graphiti sidecar enabled does not mean Graphiti is source of truth. The production route remains `langgraph_scenario_candidate`; Graphiti is a read-only sidecar for eligible natural scenario traffic only. Exact citation and validity traffic stays on `bm25_validity_location_locked_candidate`, and low-confidence or emergency rollback traffic stays on `bm25_safe_router`.

## Evidence

- Stage A: `graphiti_canary_package_ready`
- Stage B: `graphiti_controlled_canary_observed_pass`
- Stage C: `graphiti_sidecar_default_readiness_pass`
- Stage D: `graphiti_sidecar_attached`
- Stage E: `graphiti_post_attach_stable`
- Stage F: `graphiti_baseline_freeze_complete`

Materialized reports are under `data/laws/eval/rf9_1/`.

## Production Attach

The attach uses Option 1 from the plan:

- `production_route`: `langgraph_scenario_candidate`
- `graphiti_sidecar_enabled_for_langgraph`: `true`
- `graphiti_sidecar_mode`: `production_read_only_sidecar`
- `graphiti_source_of_truth`: `false`
- `online_writes_enabled`: `false`

The only allowed config changes are the sidecar enable flag, sidecar mode, prior sidecar enable marker, and config fingerprint.

## Verification

Targeted RF9.1 tests passed:

```text
8 passed
```

The RF9.1 bundle gate passed with `--materialize-bundle --ci --require-complete`.

Full-suite clean is not claimed in RF9.1. The frozen full-suite status explicitly records `full_suite_clean_claimed=false`.

