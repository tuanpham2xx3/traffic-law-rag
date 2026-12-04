# Unified37 — 33-instrument relation closure audit v2

As of 2026-11-02. Codex local reconciliation; provider calls = 0. This is a new report revision and does not mutate OCR, corpus, Gold, heldout, or TRAIN artifacts.

## Verified now

- Registry: 33 canonical instruments; source manifest contains 37 Markdown and 37 PDF files.
- File hash check: all selected source bytes match manifest = **True**.
- Existing relation inventory: 533 integrated edges; 5 source instruments and 2 target instruments are outside the 37-file corpus.
- Final acceptance queue: 15 obligations; statuses: `{'blocked_remaining_evidence': 11, 'resolved_scoped_obligation': 4}`. The four resolved items remain scoped resolutions, not whole-graph closure.
- Protected scope metadata: 283 protected families in split-v4 audit; V72 records 404 Gold-reserved and 66 current train decisions. New batch split issued: **no**.

## Gate result

**BLOCKED — relation closure is not complete, so no new split was issued and no new questions were drafted.** The old discovery manifest explicitly says incoming/outgoing closure for all 33 instruments and external targets is unverified; the 533 existing edges are not exhaustive closure proof.

The 37/37 Markdown and 37/37 PDF source hashes match the unified37 source manifest. This proves byte identity for the selected files only; it does not prove their legal relations are exhaustive or current.

## Per-instrument mapping

See `instrument-map.jsonl` for every canonical instrument, source file/hash bindings, known inbound/outbound edge counts, missing endpoint counts, Gold/protected-family counts, and the explicit not-closed disposition. A zero edge count is labeled not closed, never ‘no amendments’.

## Exact blockers and next actions

See `closure-obligations.jsonl` for the 15 existing obligations and their source-backed dispositions. The unresolved work includes ND236 exact target/payload and reverse closure; all-marker closure for BCA and BXD; TT17/TT19 appendix payload verification; reverse searches for ND218/ND220; and ND135 target edition plus its incoming/outgoing chain. See `summary.json` for the full locked action list.

## Gold/heldout and split handling

Protected question wording exposure is uncertain because a prior broad search printed a question-like field. The previous audit revision is invalidated for its nonexposure claim; see the v1 disposition receipt. V2 excludes that observed content from decisions. Existing relation-map-v2 is `PASS_FAMILY_MAP_ONLY`, not an admission gate; split-v4 is scoped to its earlier 120-unit candidate set. Neither is reused as a witness for the next batch. No candidate is admitted by this audit.

## Reproducibility

Run `py -3 reports/unified37-33-relation-closure-audit-v2/build_audit.py` from the repository root. Then verify the hashes in `manifest.json`. This command only reads pinned inputs and writes this new report directory.
