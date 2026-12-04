# v73 false-refusal rerun — 2026-10-03

Artifact: `data/laws/eval/live_playwright_gold/20261003-v73-false-refusal-19/`

## Scope

Rerun 19 cases that were completed on v67 but regressed to refusal/clarification on v72.
The run used the active Daytona release `rag-v73-parser-boundary-hotfix`, FE `frontend-v2`,
and the approved expanded Gold fixture. Playwright itself passed `1/1` test file.

## Result

- Browser execution: `19/19` terminal.
- Fact recall: `17.54%`.
- Citation recall: `21.05%`.
- Citation precision: `21.05%`.
- Successful answer/refusal rate: `21.05%`.
- Hard failures: `16`.
- P50/P95 latency: `8.71s / 18.09s`.

Recovered after v73 parser boundary fixes:

- `gqv2_ret_nd168_alcohol_over_80`
- `gqv2_ret_nd168_refuse_alcohol_test`
- `gqv2_new_dev_005_old_a1_exchange`

The boundary-speed case now completes but still omits the requested fine amount:
`gqv2_rag_nd168_speed_20_to_35_penalty` (fact recall `0.333`, citation recall `1.0`).

## Interpretation

The remaining 15 refusals have empty evidence and citation arrays. They are not parser
boundary failures. They must be traced through `scope_policy -> evidence_profile ->
single/multi-leaf provenance -> source_verification`, with request-level safe telemetry
exposed in the benchmark artifact. Do not weaken the verifier globally and do not edit
Gold to hide them.

## Next action

1. Add a deterministic refusal reason/subclass to the live scorer artifact for every
   refused answer, preserving only safe codes.
2. Replay the 15 cases locally with the same corpus fingerprint and inspect the first
   failing gate.
3. Add one focused regression per root cause, then rerun this 19-case set.
4. Only after the rerun improves, repeat the full 90-case benchmark.
