# RF9.4 Plan - External Worktree Cleanup & Final Repository Clean Freeze

## Goal

RF9.4 closes the RF9 line after RF9.3 by proving whether the repository can be put into a final clean freeze without losing external work. The campaign is intentionally cleanup-only: it does not change routing, Graphiti behavior, LangGraph behavior, BM25 behavior, production retrievers, or source-of-truth rules.

## Intake

- Prior checkpoint: RF9.3 resolved the full-suite failures and recorded `release_freeze_complete_with_external_dirty`.
- Preserved invariant: natural scenario route remains `langgraph_scenario_candidate` with Graphiti as a read-only sidecar.
- Preserved invariant: exact validity remains `bm25_validity_location_locked_candidate`.
- Preserved invariant: rollback remains `bm25_safe_router`.

## Cleanup Rules

- Classify every visible dirty or untracked path before any action.
- Do not stage external feature work as RF9.4 cleanup.
- Do not delete or archive without a manifest and owner-review evidence.
- Treat runtime, frontend, Supabase, deployment, local Codex config, and production docs as owner-review paths unless they are explicitly RF9.4 files.
- Only claim `final_repo_clean_freeze_complete` when `git status --short` is empty after graphify update and final commit.

## Gates

- Inventory gate: all visible paths must be classified.
- Cleanup action gate: every path must have an action, and no external feature work can be committed as RF9.4.
- Route invariant gate: RF9/RF9.1/RF9.3 routing and Graphiti sidecar boundaries must remain unchanged.
- Final freeze gate: clean status, checkpoint commit/tag evidence, targeted verification, and no false full-suite claim.

## Decisions

- `final_repo_clean_freeze_complete`: repository is clean and no archive was needed.
- `final_repo_clean_freeze_with_external_archive`: repository is clean after reviewed archive actions with a manifest.
- `final_repo_cleanup_blocked`: visible dirty/untracked work remains, owner review is required, or verification/checkpoint evidence is incomplete.
