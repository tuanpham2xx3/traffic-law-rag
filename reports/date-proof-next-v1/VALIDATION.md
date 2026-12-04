# Validation — 2026-10-05

- Focused tests: **132 passed**, 1.75 seconds (`date_statement_verifier`, `source_excerpt_policy`, `typed_source_roles`, `bounded_response_policy_v2`).
- Full suite: **3625 passed**, 291.74 seconds, using `C:/Users/phamt/AppData/Local/Programs/Python/Python312/python.exe -m pytest -q`.
- Initial full-suite attempt in `.venv` stopped during collection: five missing-dependency errors including `pypdf`. No source change or dependency upgrade was made to disguise this; the established project interpreter completed the full suite.
- `compileall` passed for the new verifier and replay tool.
- Frozen replay: 90/90 legacy report parity, one additional source-relative date proof, original canary 1/12 supported, completed-citation canary 2 supported, mutation false accepts 0/12 and existing negative-control false accepts 0/11.
- All **10/10** trial manifest pins matched after replay.
- Independent read-only reviewer found no actionable issue in the final verifier and server renderer. An earlier title-year alias issue was fixed and has dedicated regression tests.
- Graphify AST update completed: 16555 nodes, 53140 edges, 526 communities. Nine SQL files remain unindexed because `tree_sitter_sql` is absent; some community labels were deterministically refreshed by hub, not AI-labelled. This limitation is unrelated to the date proof.
- No provider calls, commit, deploy, restart, quota or rate-limit changes.

These are code/regression results, not a claim of 100% legal correctness. Source-relative proposition support is separate from question coverage, current applicability and live end-to-end acceptance. The serving hard gate remains **69/90**.

Public research artifacts are copied to `C:/PROJECT/GP-thesis-release-clean-v1/research/date-proof-2026-10-05-v1`. This is a pinned research snapshot, **not** a standalone deployment repository. Existing dirty runtime/corpus/benchmark files are preserved.
