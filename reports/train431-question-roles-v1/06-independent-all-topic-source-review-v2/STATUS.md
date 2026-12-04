# TRAIN431 all-topic source review — 2026-11-05

Three independent reviewers assessed the 85-row lexical discovery packet against source context, TRAIN families, known historical evaluation families, and bound PDF pages where available. The review is source-only; it does not authorize question or pool creation.

- Candidate rows: **85**; unique source units after deduplication: **80**.
- Unique units provisionally suitable after topic correction and conservative conflict handling: **49**.
- Topic coverage among those source candidates: `{'amendment_validity': 2, 'fees_finance': 6, 'inspection_technical': 17, 'registration_plates': 1, 'road_infrastructure': 8, 'traffic_rules_safety': 12, 'transport_business': 3}`.
- PDF binding audit: 85/85 source hashes and page bounds pass; 39 pages lack text-layer confirmation and 2 text-layer excerpts need visual passage review.
- No question, 50-candidate pool, split, TRAIN row, or locked-test content was created/read/changed.

## Decision

**HOLD.** Source review improved the shortlist, but it did not produce all-topic evaluation readiness. Registration, licensing-points, and sanctions each lack the minimum five reviewed source candidates; amendment/temporal remains source-relative and below target; no strict table-row candidate remains. The proposed split is unfrozen and current locked-test component identity is unavailable.

Several rows were reclassified from keyword suggestions: false positives include unrelated ND-184 criminal justice/security provisions; an article enumeration was not a table; some inspection, cargo, infrastructure, and traffic-rule provisions had been assigned to the wrong topic. Duplicate units and reviewer-conflicting candidates remain HOLD.

No current-law/effect closure, exhaustive semantic novelty, or broad model-quality claim is made. Exact-family overlap checks are not exhaustive semantic deduplication.

See `reviewed-candidates.jsonl` for row-level reviewer dispositions and `unique-unit-dispositions.jsonl` for conservative deduplication.
