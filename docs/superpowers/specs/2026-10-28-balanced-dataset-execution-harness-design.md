# Balanced Dataset Execution Harness Design

## Intent

Provide one deterministic, resumable runner for the balanced legal reranker
dataset plan. The runner executes only declared local stages, records durable
evidence, and refuses to advance when a dependency, source hash, artifact, or
gate is invalid.

## Goals

- Run implemented plan stages in dependency order without interactive prompts.
- Resume safely after interruption and skip only stages already proven PASS.
- Keep one atomic JSON ledger containing command, hashes, artifacts, metrics,
  gate, timestamps, and log path for every attempt.
- Prevent concurrent runs with a cross-platform single-process lock.
- Detect changes to the registry, plan, spec, and pinned source inputs.
- Stop with an explicit `STOP_NOT_MET_*` result; never infer PASS from exit 0.

## Non-goals

- Generate missing stage implementations.
- Repair arbitrary test or provider failures without an agent.
- Rewrite pinned corpus, Gold, relation, or manifest artifacts.
- Invoke a shell or accept command strings from the registry.
- Deploy or promote a trained model.

## Approach

Use a Python state machine backed by a versioned JSON registry. Commands are
arrays and run with `shell=False`. A stage passes only when its command exits
zero, all declared outputs exist, pinned inputs remain byte-identical, and its
gate JSON contains one of the stage's declared PASS gates. Writes use a
temporary sibling plus `os.replace`; the run lock uses `msvcrt` on Windows and
`fcntl` on POSIX.

The repository registry describes Tasks 1-9 even while their implementation
scripts are missing. `validate` therefore reports a controlled
`STOP_NOT_MET_STAGE_IMPLEMENTATION`; the harness itself is still testable with
temporary executable fixtures. Once a stage script lands, `run` or `resume`
can execute it without editing the supervisor.

## Observable contracts

- `validate`: schema/dependency/hash/implementation preflight only; no stage run.
- `status`: emit registry identity, ledger state, next stage, and blocker.
- `run`: start a new edition ledger; reject an incompatible existing ledger.
- `resume`: require matching registry/plan/spec hashes and continue after PASS.
- Every command receives one harness-issued execution ID; its gate must echo
  the same ID so stale outputs cannot satisfy a new attempt.
- Exit 0 means requested harness operation completed; controlled pipeline stops
  use exit 2; invalid configuration or integrity failures use exit 3.

## Safety

- Registry paths resolve inside the repository.
- Environment overrides are explicit and secret-looking keys are rejected.
- Logs may contain stdout/stderr but never the parent process environment.
- PASS stages are immutable within an edition.
- An interrupted `RUNNING` attempt is not replayed automatically; it stops for
  artifact/provider reconciliation. Each PASS pins its stage script hash.
- A changed registry, plan, spec, or pinned input requires a new edition or a
  corrected registry; downstream hashes are never silently updated.

