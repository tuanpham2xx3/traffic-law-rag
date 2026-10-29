# Reconcile the entire question pool

User intent: reuse the661 questions already authored before generating more.
The physical132-query TRAIN package is a subset, not the entire pool. The
purpose is an auditable dataset for the graduation project, with measurable
semantic coverage and independent evaluation.

## Approach and delegated decisions

The existing approach of accepting small independent waves hides historical
inventory and is discontinued for this campaign. Re-generating hundreds of
questions would waste reviewed work. Reconcile existing661 IDs in one pinned
registry, preserving revisions and all historical provenance, then repair or
exclude individual rows and fill only verified coverage gaps. This approach
implements the user's already stated request; no new corpus or model is chosen.

Initial sources: synthetic500 accepted.jsonl, coverage87 positives-new.jsonl,
and current132 train.jsonl. There are58 overlapping IDs: latest132 supersedes
those historical rows. Latest perID661, not719 or668 text revisions. IDs and
exact query matches are inventory, not semantic dedup certification.

## Contracts

Each row keeps all raw locations/row hashes, selected revision, query, facts,
positive passage, original source identifiers, current status and next action.
Missing or ambiguous metadata stays missing. Historical accepted/Silver flags
never become current admission. Retain the132 current admission receipts after
hash verification without certifying an unrun new semantic protocol.

Every final disposition must refer to this exact current row hash and a hashed
evidence file. Allowed decisions: train, validation, test, gold_reserved,
duplicate, excluded_domain, quarantined_source, quarantined_scope. A changed
query/fact/source revision invalidates receipts. Unknown IDs, duplicate review
IDs, string booleans or missing reasons fail closed. No count threshold can
replace source/semantic/token/split checks.

## Required stages and branches

1. Census661 with revision accounting. Corruption -> create new input edition;
   no source mutation or silent hash replacement.
2. Rebind every question to canonical source article and real runtime passage.
   Source mismatch -> repair/rejudge; Gold conflict -> reserve/excludeTRAIN;
   missing source -> quarantine. Amendment content remains usable source-relative.
3. Audit query/facts/scope/quotes and semantic duplicates; accepted rows receive
   verified positive/partial/negative labels, >=2 distinct zero-fact negatives.
4. Verify exact tokenizer384 and source-family/Gold/evaluation isolation.
5. Reconcile taxonomy and enumerate full normative answer-unit denominator for
   core+expansion accepted editions. Report covered units, unique questions and
   variants separately, never use topic/doc counts as a coverage percentage.
6. If gaps exist, allocate source-grounded questions only for eligible missing
   units and run the same gates. Otherwise freeze dataset. New question IDs
   belong to a new input revision beyond this661 initial census.
7. Independent validation/test and same-protocol baseline; learning curve uses
   validation to select models. Preserve test independence, disclose previously
   observed evaluation; create a fresh test when making new generalization claims.

## Terminal contract

Campaign PASS requires661 accounted dispositions with evidence, all stage
receipts verified, no unexplained source edits/leakage, full coverage-gap ledger
and defensible sufficiency assessment. Legitimate exclusions are dispositions,
not pressure to turn all661 intoTRAIN. READY_FOR_TRAINING is separate from
generation count, model improvement and production readiness.

The delivered harness starts with deterministic census and receipt-driven
stage control. It must report unfinished source/review/coverage work honestly;
it does not pretend to perform semantic review or run GPU training on init.
9router may author/judge packets with real receipts and bounded persistent
request budgets; Codex can review with its true identity if router fails.
