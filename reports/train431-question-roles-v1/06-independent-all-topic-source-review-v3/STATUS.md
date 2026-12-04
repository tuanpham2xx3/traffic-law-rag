# TRAIN431 all-topic source review — 2026-11-05

Three independent reviewers assessed the 85-row lexical discovery packet against source context, TRAIN families, known historical evaluation families, and bound PDF pages where available. The review is source-only; it does not authorize question or pool creation.

- Candidate rows: **85**; unique source units after deduplication: **80**.
- Unique units provisionally suitable after topic correction and conservative conflict handling: **49**.
- Topic coverage among those source candidates: `{'amendment_validity': 2, 'fees_finance': 6, 'inspection_technical': 17, 'registration_plates': 1, 'road_infrastructure': 8, 'traffic_rules_safety': 12, 'transport_business': 3}`.
- PDF binding audit: 85/85 source hashes and page bounds pass; PDF text-layer search found 44 exact matches, 39 pages without text layer, and 2 text-layer mismatches. Independent visual checks are separately recorded by shard.
- No question, 50-candidate pool, split, TRAIN row, or locked-test content was created/read/changed.

## Decision

**HOLD.** Source review improved the shortlist, but it did not produce all-topic evaluation readiness. Registration, licensing-points, and sanctions each lack the minimum five reviewed source candidates; amendment/temporal remains source-relative and below target; no strict table-row candidate remains. The proposed split is unfrozen and current locked-test component identity is unavailable.

Several rows were reclassified from keyword suggestions: false positives include unrelated ND-184 criminal justice/security provisions; an article enumeration was not a table; some inspection, cargo, infrastructure, and traffic-rule provisions had been assigned to the wrong topic. Duplicate units and reviewer-conflicting candidates remain HOLD. Separately, context-v3 contains 1,267 exact-table chunks, but those chunks have not yet been audited as evaluation sources; R6 has 68 `unverified_table_fact` units and no table case is credited here.

No current-law/effect closure, exhaustive semantic novelty, or broad model-quality claim is made. Exact-family overlap checks are not exhaustive semantic deduplication.

See `reviewed-candidates.jsonl` for row-level reviewer dispositions and `unique-unit-dispositions.jsonl` for conservative deduplication.
