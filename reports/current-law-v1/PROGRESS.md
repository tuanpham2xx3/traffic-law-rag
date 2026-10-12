# Checkpoint ledger — current-law coverage plan 2026-10-13

Plan: `docs/plans/current-law-coverage-and-promotion-2026-10-13.md`.
Baseline commit: `cb8fc6c` (plan), implementation baseline `662041f`.

## G0 — PASS

- Command: `py -m tools.eval.current_law_coverage init` with pinned corpus, reviewed candidate, rebuilt candidate and `baseline-pins.json`.
- Artifact: `g0/baseline-manifest.json`, `g0/document-inventory.jsonl`.
- Counts: 5,612 chunks; 20 physical IDs; 18 canonical identities. Reviewed/rebuilt byte hash identical `9fa3d2bd35cbbda75d71ebc8924a4666d044469b4d54eeeb822d0ac3a88663d3`.
- Focused temporal regression: 151 passed in 13.49 seconds in this execution.
- First collector run failed because table/form chunks omit symbol metadata. Fix does not rewrite corpus or infer legal validity: inherit identity only from a unique nonempty symbol within the exact approved canonical family. Conflicting nonempty symbols and unanchored identities remain rejected.
- Ruling: correct plan typo 20/20 identities to18/18 identities +20/20 physical IDs; cost if wrong: canonical split mapping must be re-reviewed, no legal status is admitted.

## G1 — IN_PROGRESS / promotion blocked

- Primary research: `research-fees.md`, `research-registration.md`; main core sources in `core-source-entries.json`.
- Input schema failure (`sources` vs `entries`, free-form role and symbol IDs) isolated at research→snapshot boundary. Added explicit transport-role mapping and candidate target mapping; original research retained.
- Normalizer RED: missing module; GREEN:4 normalization tests, collector/pdf/normalizer focused suite **33 passed in 1.20 seconds**.
- Snapshot evidence: HTTP200 does not prove document-specific content. Legacy VBPL URLs return the same80001-byte Next.js landing/loading shell. Raw snapshots retained; collector assesses placeholder content and requires independent review.
- Newly discovered missing instruments: Law118/2025/QH15; ND89/2026/ND-CP; TT37/2026/TT-BCA; TT76/2025/TT-BCA partial repeal. These are research candidates, not admitted runtime events.
- Source PDF review: ND89 physicalp14 includes Article26(1)/(2) start/ND166 expiry and Article25(4) preserved pre-start dossier application; Law118 physicalp28 includes Article11 general start and exception targeting pointa clause20 Article7.
- Independent9router PDF reviewer queued, raw results retained. No current-applicability Gold authored before chain closure.
- Full regression after this checkpoint: **4,030 passed, 5 subtests passed in 345.43 seconds** (`tmp/current-law-full-pytest.log`).
- Ruling: remain in existing approved WIP branch with scoped paths; unrelated dirty work is preserved. Moving partly completed artifacts to a new worktree would lose local pinned corpus/PDF inputs; cost if wrong: broader dirty baseline is not a clean release.
- Workers encountered provider usage limit during follow-up investigations. Main continues local integration; no claim that interrupted source investigations completed.

## Locked next actions

1. Finish snapshot normalization/merge and generate coverage matrix for18 identities.
2. Independently verify original new instruments and exact target scope; do not admit a whole-document active status from a portal label.
3. Resolve new VBPL public navigation/history or use issuer + Công báo as approved alternatives. Resolve TT40 maximum-price dependency and upstream price-law scope.
4. Only after reviewed G2/G3 closure create current-law Gold60; retain fail-closed source-relative adapter meanwhile.

Live BE/FE, corpus pins and temporal runtime are unchanged. G4–G7 are NOT_RUN, not passed.
