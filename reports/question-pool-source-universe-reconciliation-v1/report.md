# Source universe reconciliation V1 - 2026-11-01

## Result

The complete structural body inventory has been reconciled against the current bounded Silver ledger. Only exact identity matches are linked. This **does not establish semantic answer-unit coverage**.

- Source inventory: **10,403** structural body records.
- Exact match requires both canonical family and body SHA-256.
- Matching inventory bodies: **531/10,403 (5.10%)**.
- Bounded Silver unit rows: **613**; linked to inventory: **607**; not linked: **6**.
- The 6 unlinked Silver rows have 2 hash-pinned source files and exact source spans verified separately; they remain outside the 10,403-body inventory and need explicit inventory/source-edition reconciliation.
- Structural disposition counts: `{"non_article_context": 619, "protected": 4372, "source_group_pending": 364, "train_source_review_candidate": 278, "split_pending": 4770}`.
- Among the **278** structural `train_source_review_candidate` bodies, **130** exactly match the bounded Silver ledger by family plus body hash; **148** do not. These span 31 families, 18 with any match and 13 with none. A match says only that a body is already in the bounded ledger; an unmatched body is a review candidate, not a confirmed missing answer unit. The unmatched family counts are recorded in `summary.json` for deterministic follow-up.
- The **148** unmatched bodies split into **28** article-heading context bodies and **120** substantive bodies awaiting proposition review. The full 278-row queue is `train-candidate-review-queue-v1.jsonl`; all rows remain `not_reviewed` and are explicitly not dataset admissions.
- Among the **278** structural `train_source_review_candidate` bodies, **130** exactly match the bounded Silver ledger by family plus body hash; **148** do not. These span 31 families, 18 with any match and 13 with none. A match says only that a body is already in the bounded ledger; an unmatched body is a review candidate, not a confirmed missing answer unit. The unmatched family counts are recorded in `summary.json` for deterministic follow-up.

The source inventory contains whole/article/source bodies, not atomic legal answer units. Therefore the structural percentage above must never be reported as legal-content coverage. The 10,403-body queue still requires atomic proposition extraction, domain/taxonomy disposition, heading/list/exception review, and split/protected reconciliation. Existing Silver data and historical pins were not changed.

Verifier: `py -X utf8 reports/question-pool-source-universe-reconciliation-v1/verify_universe.py`.
Provider calls: 0. TRAIN additions: 0. Semantic denominator: pending. Train-ready: false.
