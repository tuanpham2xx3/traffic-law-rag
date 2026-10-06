# Repository and Campaign Cleanup Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax.

**Goal:** Leave one reproducible, auditable research workspace with no stale campaign artifacts, no unsafe retry state, and a documented path to final benchmark.

**Architecture:** Preserve the original corpus and frozen protocol as immutable inputs. Separate source code, one active campaign, archived failed campaigns, and final reports. Never delete evidence; move obsolete artifacts to an explicitly named archive with a manifest.

**Tech Stack:** Python 3.12, pytest, SQLite ledger, Daytona worker, Graphify, Git.

**Spec:** `docs/superpowers/specs/2026-10-05-calibrated-evidence-policy-design.md`

## Global Constraints

- Do not modify the original `C:/PROJECT/GP` project or production BE/FE.
- Do not reset, delete, or increase the 500-attempt cap.
- Failed or claimed attempts remain in the denominator and are never retried by identity.
- AI-only outputs remain shadow/research evidence, not independent legal gold.
- Preserve corpus/protocol/case hashes; any changed code requires a new revision.
- Never print provider credentials or raw secret-bearing worker errors.

## Review Focus

- Stale campaign directories must not be accidentally selected as active input.
- A pre-claim auth failure must not become a terminal provider failure.
- A post-claim parse/transport failure must become exactly one terminal failure.
- Support/coverage jobs must authenticate reconstructed dependency context, not `{}`.
- Reports must distinguish legal-quality failures from transport/accounting failures.

---

### Task 1: Freeze the clean workspace boundary

**Files:**
- Create: `reports/cleanup-2026-10-06/workspace-manifest.json`
- Test: `tests/test_cleanup_workspace_manifest.py`

**Interfaces:**
- Produces a manifest listing active root, archived roots, Git commit, corpus/protocol hashes, and dirty user-owned paths.

- [ ] Write tests asserting the active workspace is `GP-calibrated-evidence-v1`, original `GP` is outside scope, and dirty paths are listed rather than deleted.
- [ ] Run `pytest tests/test_cleanup_workspace_manifest.py -q` and verify RED.
- [ ] Implement deterministic manifest generation; reject path traversal and existing manifest overwrite.
- [ ] Run the test and verify GREEN.
- [ ] Commit: `chore: freeze cleanup workspace boundary`.

### Task 2: Archive stale campaign attempts safely

**Files:**
- Create: `tools/eval/archive_stale_campaigns_v2.py`
- Create: `tests/test_archive_stale_campaigns_v2.py`
- Create: `reports/cleanup-2026-10-06/archive-manifest.json`

**Interfaces:**
- `archive_campaigns(source_root: Path, archive_root: Path, keep: set[str]) -> dict`.
- Must copy, hash, and verify before removing nothing; default is read-only copy.

- [ ] Test that v2/v3/v4/v5 campaign directories are classified as archived, active campaign is explicit, and repeated execution refuses overwrite.
- [ ] Implement copy-plus-SHA256 verification; no recursive delete and no mutation of source campaign directories.
- [ ] Run focused tests and verify every archived file hash matches.
- [ ] Commit: `chore: archive stale campaign artifacts`.

### Task 3: Make batch dispatch dependency-safe

**Files:**
- Modify: `tools/eval/dispatch_stage_batch_v2.py`
- Test: `tests/test_dispatch_stage_batch_v2.py`

**Interfaces:**
- `authenticate_reserved_job(loaded, ledger, candidate) -> {job, newly_reserved, trusted_context}`.
- Rebuild `_prior` and `_construct`; compare envelope, input, proposal, dependency IDs, and attempt ID.

- [ ] Keep tests for empty-context rejection, verified-context acceptance, candidate drift, and pre-claim failure preservation.
- [ ] Test raw result persistence before parse and exactly-once terminalization after claim.
- [ ] Run `pytest tests/test_dispatch_stage_batch_v2.py -q`.
- [ ] Run Graphify update after code changes.
- [ ] Commit: `fix: authenticate dependency context before dispatch`.

### Task 4: Establish one fresh active campaign

**Correction after ledger audit:** Do not create v6 automatically. The four
existing ledgers contain 316 dispatch claims; fresh IDs do not reset the original
shared budget. Use v5 as diagnostic evidence only until accounting and explicit
budget authority are resolved. See `reports/cleanup-2026-10-06/README.md`.

**Files:**
- Use: `tools/eval/create_fresh_campaign_v2.py`
- Create: `data/laws/eval/calibrated-evidence-policy-v6-fresh/` (generated, not committed as source code)
- Create: `reports/cleanup-2026-10-06/active-campaign.json`

- [x] Supersede fresh-campaign creation: retain v5 as diagnostic-only, dispatch disabled.
- [x] Record active campaign path; copy and verify v2/v3/v4 without deleting originals.
- [ ] Reconcile shared historical budget and audit batch usage enforcement before any new dispatch.

The v6 path above is an obsolete design proposal, not an execution instruction.

### Task 5: Execute calibration, then heldout, with bounded batches

**Files:**
- Use: `tools/eval/dispatch_stage_batch_v2.py`
- Create: `reports/cleanup-2026-10-06/execution-log.jsonl`

- [ ] Reserve and dispatch calibration stages in dependency order.
- [ ] Persist raw worker output before parse; record usage and elapsed time.
- [ ] Stop and terminalize on transport/validation failure; never retry the same attempt.
- [ ] Dispatch heldout only after calibration preconditions pass; preserve failed denominator.
- [ ] Verify ledger counts after every batch and stop before cap exhaustion.

### Task 6: Complete reports and acceptance gates

**Files:**
- Create: `reports/cleanup-2026-10-06/final-campaign-report.md`
- Create: `reports/cleanup-2026-10-06/release-manifest.json`

- [ ] Compute only metrics supported by completed, valid rows: stage completion, failure classes, usage, latency, and evidence-policy outcomes.
- [ ] Keep transport failures separate from legal answer quality.
- [ ] Mark independent-gold gate closed unless provenance is independently adjudicated.
- [ ] Run full `pytest -q`, Graphify update, and manifest hash audit.
- [ ] Commit reports and tag the research snapshot; do not deploy production from this branch.

## Exit Criteria

- One active campaign is named and all older campaigns are archived.
- No pending attempt has an unexplained status.
- All raw provider outputs used for scoring are retained and hashed.
- Full tests pass and release manifest is reproducible.
- Final report explicitly states any incomplete stage or closed gate.

## Execution status (2026-10-06)

- Task 1: deterministic generator implemented with 12 passing boundary tests; generated workspace-manifest-v2.json without overwriting the original snapshot. Original RED-first sequence was not performed.
- Task 2: copy-only archive completed, 69 files verified; two archive tests pass. Tests were added with implementation, not RED-first.
- Task 3: dependency authentication, independent worker pin, valid usage/output-cap rejection and persistence-before-parse implemented. Crash/revision-drift recovery remains open; no live dispatch authorization.
- Task 4: superseded by the diagnostic-only boundary above; no new campaign or budget reset.
- Task 5: blocked pending budget reconciliation and dispatch safety. No provider calls in this cleanup.
- Task 6: acceptance report records closed gates; full regression result recorded on completion. No production release or acceptance tag is authorized by offline tests alone.

This is partial plan completion with explicit remaining gates, not a completed live benchmark.
