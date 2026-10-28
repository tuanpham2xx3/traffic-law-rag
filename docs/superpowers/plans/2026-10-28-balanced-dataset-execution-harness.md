# Balanced Dataset Execution Harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a deterministic fail-closed runner that can validate, execute, stop, and resume the nine-stage balanced reranker dataset plan.

**Architecture:** A reusable Python engine consumes a versioned JSON stage registry and writes an atomic edition ledger. A thin CLI supplies `validate`, `status`, `run`, and `resume`; the repository registry binds it to the approved balanced-dataset plan.

**Tech Stack:** Python 3.12 standard library, JSON, pytest, subprocess with `shell=False`.

**Spec:** `docs/superpowers/specs/2026-10-28-balanced-dataset-execution-harness-design.md`

## Global Constraints

- Do not modify pinned corpus, Gold, candidate-v5, relations-v2, or frozen299.
- Commands are argv arrays; never use a shell.
- Exit zero alone never proves a stage PASS.
- Every write to the ledger is atomic and every attempt has a durable log.
- Existing unrelated dirty files are user-owned and remain untouched.

## Review Focus

- Interrupted ledger write must preserve the last valid JSON.
- Two concurrent runners must not execute the same stage.
- A stale PASS must not survive registry, plan, spec, or pinned-input drift.
- A zero-exit command with a missing/wrong gate must stop, not pass.
- Resume must skip PASS stages and retry only the first unfinished stage.

---

### Task 1: Harness engine

**Files:**
- Create: `tools/ops/stage_harness.py`
- Test: `tests/test_stage_harness.py`

**Interfaces:** `load_registry(path) -> PipelineRegistry`; `PipelineHarness.validate()`; `PipelineHarness.status()`; `PipelineHarness.run(resume: bool, max_stages: int | None) -> RunResult`.

- [x] Write failing behavior tests for schema/path safety, dependency order, atomic ledger, lock contention, PASS gate validation, pinned-input drift, timeout, and resume.
- [x] Run tests and verify failure because the engine does not exist.
- [x] Implement the minimum standard-library engine.
- [x] Run the focused tests and commit Task 1.

### Task 2: Balanced-plan registry and CLI

**Files:**
- Create: `tools/ops/balanced_dataset_pipeline.json`
- Create: `tools/ops/balanced_dataset_supervisor.py`
- Test: `tests/test_balanced_dataset_supervisor.py`
- Modify: `docs/superpowers/plans/2026-10-28-balanced-legal-reranker-dataset.md`

**Interfaces:** CLI subcommands `validate`, `status`, `run`, `resume`; default ledger `reports/reranker-balanced-v1/execution-ledger.json`.

- [ ] Write failing CLI/integration tests with a temporary registry and fake stages.
- [ ] Run tests and verify failure because the CLI/registry do not exist.
- [ ] Implement CLI and Tasks 1-9 registry; record exact readiness semantics in the parent plan.
- [ ] Run focused tests, then the relevant operations test set.
- [ ] Run `graphify update .`, inspect the diff, commit, and request one fresh final review.

## Completion gate

`PASS_HARNESS` requires focused tests green, relevant operations tests green,
CLI fixture run/resume evidence, real-registry `validate` returning only the
expected missing-stage implementation blocker, and final review with no open
Critical or Important finding.

