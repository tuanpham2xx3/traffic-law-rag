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

1. The 24-case candidate set is now frozen for review. It still requires independent human/expert adjudication before any formal claim.
2. The archived v1 campaign can be copied immutably, but v2 validation rejects it because its `original_sources` payload uses a legacy text/schema representation that does not byte-match the current corpus. It remains an archive/reference, not a valid v2 revision.
3. Independent human/expert adjudication and a true held-out run are still required for any formal claim.

## Next gate

See `e2e-audit-2026-10-05.md` for the current authoritative audit. Candidate review/freeze is complete; real campaign packaging, trusted budget dispatch and independent alignment are not. The candidate file is not a protocol-valid v2 revision and cannot be passed directly to `load_revision`. Keep dispatch closed and do not claim live benchmark completion.
