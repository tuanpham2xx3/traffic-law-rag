# Calibrated evidence v2 — final gate status

Date: 2026-10-05

## Completed

- Candidate campaign regenerated through 9Router/Gemini: 24 draft cases across 12 documents.
- Fresh 9Router review completed on the exact regenerated file: 24/24 pass after replacing three truncated-source rows.
- Candidate calibration metadata frozen with `formal_proof=false`; it remains shadow-only and not independent gold.
- Deterministic corpus audit: 24/24 citation chunk IDs resolve and 24/24 exact quotes are contained in the current corpus.
- Budget gate repaired and tested fail-closed: no provider can authorize dispatch from a self-reported or locally hashed usage proof.
- Focused v2 regression suite: 47/47 passed.
- Graphify index updated after code changes.

## Safety status

- Candidate labels remain AI-adjudicated only; they are not independent gold labels.
- `formal_proof=false`, `eligible_for_independent_pilot=false`, `shadow_only=true`, and `may_override_guard=false` remain mandatory.
- The live/provider path is not promoted by this work.

## Explicit blockers

1. Independent human/expert adjudication is still required for formal claims, but user has approved AI-only exploratory evaluation; it is not a blocker for that explicitly limited experiment.
2. Source schema/binding defects are repaired. The new `ai-only-native-v2` child loads both archived splits (24/48), preserving frozen artifact bytes and campaign ledger identity. The earlier `v1-import` remains unchanged.
3. Real provider campaign remains unexecuted: trusted dispatch accounting/canary and historical untracked attempt provenance are unresolved. Same-model AI review is not independent gold.

## Next gate

See `ai-only-execution-progress.md` for the latest implementation progress and `e2e-audit-2026-10-05.md` for the earlier audit. Archived balanced cases now load in a new AI-only child; the separate new Q/A candidate file still is not a balanced evidence-policy campaign. Finish trusted bounded dispatch before claiming provider benchmark completion.
