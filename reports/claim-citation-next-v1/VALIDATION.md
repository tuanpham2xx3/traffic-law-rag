# Validation

2026-10-05 (Asia/Bangkok).

- Full local suite: **3483 passed in272.84s (4m32s)**.
- Focused newly added tests: **26 passed**.
- Deterministic reference locator controls: **60/60**,15 positive/45 negative.
  These are correlated development controls, not legal accuracy or fresh Gold.
- Replay target probe:6 of21 failing claims have exact body-bound target resolution;
  no guard override and no change to frozen90 answers, citations or69/90 passes.
- Provider calls:0. Read-only live/ready checks both200. No deployment/restart.
- AST graph update:16371 nodes,52479 edges,530 communities; no LLM calls.
 9 SQL files were skipped because optional tree_sitter_sql is absent; graph SQL
 coverage is incomplete. Community names partly reused/hub-labelled, not relabelled
 by an LLM.
- Existing dirty files were preserved. The serving verifier/selector/claim planner
 were not modified by this campaign.

The new response policy is an isolated candidate. Hash checks do not establish
legal truth. Server-side hard per-unit verification, actual session persistence,
new holdout and live E2E promotion gates remain incomplete.
