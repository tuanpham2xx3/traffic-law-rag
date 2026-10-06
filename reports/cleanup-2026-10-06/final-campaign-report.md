# Cleanup acceptance report

## Completed

- Workspace, dirty paths and active diagnostic campaign recorded in JSON manifests.
- 69 files from v2/v3/v4 copied to `archives/cleanup-2026-10-06` and SHA-256 verified.
- All source campaigns retained unchanged; no destructive cleanup performed.
- V5 is the sole named diagnostic campaign; no v6 created.
- Archive/auth tests: 21 passed. Source corpus, protocol and legal labels unchanged.
- Full regression: 2376 passed, 6 subtests passed in 423.40 seconds.
- Archive re-audit: all 69 original and copied file hashes match the manifest.
- Graphify AST-only update completed; SQL parsing was unavailable for nine files.
- Follow-up verification: 80 cleanup/batch/canary tests passed; after adding two
  evidence-persistence integration cases, all 33 batch tests passed. The previous
  2376-test full regression predates these follow-up edits, not a new full-suite result.
- Deterministic workspace generator: 12 tests passed; new inventory and safety
  manifests preserve the previous snapshots and bind the edited files by SHA-256.

## Closed gates and remaining work

- Provider dispatch is disabled in the active-campaign manifest. Across campaign
  ledgers there are 316 claims; historical usage is not independently reconciled.
- Full live 24/48 evaluation is not completed. No final legal accuracy reported.
- V3's 120 pending reservations are retained as historical unexecuted/unknown
  work, not converted to calls or overwritten.
- Batch now requires an independently supplied approved-worker SHA-256, uploads
  verified bytes to a unique path and checks the remote hash before execution.
  Usage must include valid completion accounting within the output cap; unknown
  accounting fails closed. These checks do not authorize shared-budget spending.
- Raw output is exclusively created, flushed and fsynced before parsing; POSIX
  also fsyncs the containing directory. Windows directory-entry power-loss
  durability is not guaranteed. Remote output remains when local persistence fails.
- Remaining safety limitation: crash or revision/dependency drift can prevent
  fallback ingestion from terminalizing claimed rows. Recovery must reconcile
  claims without retrying them. No crash-recovery guarantee is claimed.
- Output-cap validation rejects a completed response; it does not undo spend or
  prove a provider's hidden reasoning-token expenditure. Live dispatch stays closed.
- Source worktree remains dirty with preserved pre-existing user changes. This
  is an audited research workspace, not a clean production release.
- Archive operation is copy-only. Original paths stay available for compatibility;
  physical deletion/moving is deferred until consumers are audited.

## Acceptance boundary

Inventory, archive preservation and offline auth verification are complete.
Tasks requiring new budget authority or full live quality results remain blocked,
not silently marked done. Production BE/FE and original GP were untouched.
