# RF15 implementation run — 2026-07-11

## Resumable checklist

- [x] Baseline audit: preserve unrelated dirty worktree changes.
- [x] Add RF15 deterministic schema, flags and pure planner.
- [x] Block RF15 clarification decisions before the router/retriever.
- [x] Add bounded car/motorcycle scenario retrieval fan-out with query hashes only.
- [x] Focused planner and existing situation-parser tests.
- [x] Enforce RF15 clarification before production cache/retriever/provider.
- [x] Add fail-closed production branch executor with isolated scenario calls.
- [x] Add versioned golden fixtures and deterministic missing-policy gate.
- [x] Verify runtime branch isolation and RF11/RF13 regression subset.
- [x] Add and enforce a fail-closed branch-isolation audit.
- [x] Emit an RF15 local-planning decision artifact; no promotion is possible.
- [x] Add API observability/redaction contract gate.
- [x] Add an explicit parse-only parser phase before RF15 planning.
- [x] Route approved RF15 branch scenarios through API intake while retaining
  BE-15 durable clarification for blocking cases.
- [x] Run source verification and isolation audit per RF15 scenario; preserve
  existing RF11/RF13 limited scope without all-traffic promotion.
- [x] Add 80-case deterministic fixture corpus, local gates and observability
  contracts; focused regression suite is recorded below.
- [x] Run full suite and update the Graphify code graph.

## Checkpoint evidence

`python -m pytest -q tests/test_rf15_planner.py tests/test_situation_parser.py`

Result: `33 passed` (`test_rf15_planner`, `test_situation_parser`, and
`test_traffic_rag_runtime_api`).

Latest focused checkpoint: `20 passed` plus
`rf15_2_missing_policy_pass`.

Latest runtime/regression checkpoint: `40 passed`, including RF11 citation,
RF13 rollout, RF15 planner/policy, and production-runtime branch tests.

Latest local-decision checkpoint: `43 passed` and
`rf15_local_planning_pass`; the decision records that RF11 all-traffic and
all-traffic rollout remain disabled.

Latest integration checkpoint: `60 passed` across RF15 planner/audit/gates,
runtime/API, BE-15 clarification persistence, RF11 citation, and RF13 rollout
regression subsets.

Fixture expansion checkpoint: 80 generated golden cases pass the missing-policy
and local-decision gates.

BE-15 compatibility checkpoint: `20 passed` across clarification gate and
repository tests plus RF15 planner/audit/decision tests.

Full `python -m pytest -q` was attempted on this machine but exceeded the
60-second command limit; it is not recorded as a full-suite pass.

Final verification used a background runner to avoid that foreground command
limit: `1217 passed in 166.57s`. `graphify update .` also completed: AST
re-extraction covered 752 files and rebuilt `graphify-out/graph.json` and
`GRAPH_REPORT.md` with 7,181 nodes, 20,383 edges and 327 communities. HTML
visualization was intentionally skipped because the graph exceeds its 5,000
node safety limit.

## Resume guidance

Start with the unchecked parser/decomposer contract. Do not broaden RF11 scope;
RF15 branches outside RF13-approved scope use normal source verification but
must remain citation-isolated. Preserve the default-off RF15 flag and the
existing rollback path.
