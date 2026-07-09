# RF10.5a Metadata Gold Cleanup Review

Date: 2026-07-09

Decision: `rf10_5a_metadata_gold_cleanup_review_ready`

## Purpose

RF10.5 found that all three low-coverage cases in the reviewed 100-case RF10.4a run are caused by metadata-only `expected_required_facts`. RF10.5a prepares a review pack so those facts can be corrected with owner approval before any benchmark gold mutation.

## Scope

Review rows: `3`

Case IDs:

- `retrieval_bm25_hardening_gold_v2_dev_validation::gqv2_dev_gqv2_new_dev_002_mortgaged_vehicle_registration_copy`
- `retrieval_bm25_hardening_gold_v2_dev_validation::gqv2_dev_gqv2_val_vehicle_registration_expired_exchange`
- `retrieval_bm25_hardening_gold_v2_dev_validation::gqv2_dev_gqv2_new_dev_004_tt79_repeals_tt28_article2`

## Outputs

- CSV: `data/laws/eval/rf10_5a/metadata_gold_cleanup_review/rf10_5a_metadata_gold_cleanup_review.csv`
- HTML: `data/laws/eval/rf10_5a/metadata_gold_cleanup_review/rf10_5a_metadata_gold_cleanup_review.html`
- Report: `data/laws/eval/rf10_5a/metadata_gold_cleanup_review/rf10_5a_metadata_gold_cleanup_review_report.json`
- Summary: `data/laws/eval/rf10_5a/metadata_gold_cleanup_review/rf10_5a_metadata_gold_cleanup_review_summary.md`

## Review Rule

The proposed facts are review candidates only. Do not apply them automatically to the official reviewed eval set. The CSV must be owner-reviewed by filling `review_status` with `accept`, `edit`, or `reject`, and `owner_note` should contain the replacement text when `edit` is selected.

## Next Implementation Target

After owner review:

1. Add an RF10.5a apply tool for accepted/edited rows.
2. Produce a new reviewed eval set artifact under `data/laws/eval/rf10_5a/eval_set_reviewed_cleaned`.
3. Rescore the 100-case answer run without new Gemini calls when prompt hash and answers are unchanged.
4. Rerun RF10.4 scale gate and RF10.5 triage.
