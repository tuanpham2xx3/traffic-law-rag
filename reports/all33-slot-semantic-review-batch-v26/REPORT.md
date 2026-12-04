# All33 semantic review batch v26

This version corrects the disposition counts in the v25 report; the 17 receipt rows and source bindings are byte-for-byte unchanged from v25.

## New source review

- 17 new source-bound candidates from 17 previously uncovered, unprotected instruments.
- Eligible: 7; needs context: 3; needs relation context: 3; relation quarantine: 2; excluded: 2.
- Exact source-file SHA and UTF-8-sig decoded source-span quote hashes matched the pinned unit ledger. Self-review, not independent legal certification.
- TT73 remains protected and untouched.

## Cumulative position

- 547/7,827 structural candidates have review receipts. Receipts now include at least one item from each of the 32 unprotected instruments; this is instrument presence only, not complete unit coverage.
- Applying the independent v22-v24 adjudication overlay changes five prior `needs_context` rows to narrow `eligible` rows. Effective counts: eligible 432; needs_context 26; needs_atomization 42; quarantine_relation 5; quarantine_source_quality 7; needs_source_quality 5; needs_table_review 2; needs_relation_context 4; exclude 24.
- No new questions or TRAIN admissions. Split remains unfrozen; no current-law certification.
