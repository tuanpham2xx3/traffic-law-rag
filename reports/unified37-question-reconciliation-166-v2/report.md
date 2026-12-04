# Reconciliation V72 + merged100 — revision 2

Gate: `PENDING_NOT_TRAIN_READY`. 66 V72 decisions + 100 merged candidates = 166 unique IDs, not 166 admitted TRAIN rows.

Manual crosswalk: 22/22 direct source quote checks pass; 7 full-scope unit mappings, 11 scoped/subset/shared-consequence mappings, and 4 gap proposals. The 8 scoped rows are not counted as full unit coverage. No Silver ledger changes were made.

Two ND-156 questions are structurally mislabeled: their passages are Appendix I notes on printed/OCR page 17, not Article 29 (Article 29 is on page 13; Appendix I begins page 14). This is a parser/family mapping problem, not established OCR corruption. Source frontmatter remains `unapproved_overlay_draft`; no image verification. Both rows stay blocked pending a new family/source-group/split revision and label rejudgment.

TRAIN remains locked: V72 has 4 fact/unit mapping issues across 3 questions; the merged100 still has 78 rows without completed manual crosswalk adjudication; validation40 has no +0.02 nDCG headroom because the target exceeds 1.0; no independent test40 artifact was found by name. Gold/test content stayed sealed; provider calls=0.

Next: source-bound revisions for bounded-ledger gaps, appendices and V72 mappings; then create valid independent validation/test sets and rerun the global split/admission gates.
