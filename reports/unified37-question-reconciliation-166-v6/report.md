# Question-pool reconciliation V6

Gate: `PENDING_NOT_TRAIN_READY`. V6 closes the 78-row source-to-bounded-unit crosswalk gap; it does not admit TRAIN or mutate question/source/Silver bytes. The uncommitted V5 trial is retained but invalidated because its review-file hash binding covered only appended rows and its question/fact digest fields used inconsistent semantics.

Reviewed 100/100 merged candidates. The 78 new rows have verified source quotes and mapped supported ledger units: 73 complete-for-request (including 8 multi-unit unions), 5 scoped subsets. The prior 22 dispositions are preserved. Six V3 facts were independently checked against their full source clauses; all remain proposals, with zero ledger appends.

Global gates remain closed: V72 fact mappings, the two ND-156 Appendix-I family/source/split issues, exact candidate split/protected lineage, validation headroom, and an independent test set. Gold/test text remained sealed; provider calls=0.
