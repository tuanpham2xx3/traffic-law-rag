# RF9.2 Plan - Repository Hygiene, Full-suite Status & Release Freeze

## Goal

RF9.2 freezes the repository baseline after RF9.1. It does not add product features, does not change routing, and does not promote Graphiti beyond the RF9.1 read-only sidecar attach.

The preserved release state is:

- Natural scenario route: `langgraph_scenario_candidate` with Graphiti read-only sidecar.
- Exact and validity route: `bm25_validity_location_locked_candidate`.
- Safe fallback and rollback route: `bm25_safe_router`.
- Graphiti is not source of truth, not a production retriever/default, not a direct answer engine, and not an online write path.

## Phases

1. Repository hygiene inventory: capture `git status --short`, `git diff --stat`, `git diff --name-only`, and untracked files; classify every path.
2. Baseline invariant check: verify RF9.1 decision and route invariants.
3. Regression and full-suite status: record regression subset status and full-suite status honestly.
4. Release freeze gate: decide `release_freeze_complete`, `release_freeze_with_waiver`, or `release_freeze_blocked`.

## Decision Rules

- `release_freeze_complete`: hygiene pass, RF9.1 baseline valid, route invariants pass, regression subset pass, and full suite actually ran clean.
- `release_freeze_with_waiver`: hygiene pass, RF9.1 baseline valid, route invariants pass, regression subset pass, and full-suite status is honest but not clean or not run.
- `release_freeze_blocked`: hygiene blocker, invariant failure, regression failure, missing RF9.1 artifact, or a false full-suite clean claim.

## Artifacts

Artifacts are written under `data/laws/eval/rf9_2/`:

- `hygiene/`
- `baseline/`
- `regression/`
- `release_freeze/`
- `decision/`

The gate is `traffic_eval.gates.rf9_2_release_freeze_gate`.

