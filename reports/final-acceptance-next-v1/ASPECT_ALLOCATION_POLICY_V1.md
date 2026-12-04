# Offline aspect allocation policy v1

No serving integration or model calls. Input is ranked **full original records**,
not Gold targets, generated answers, or legal aliases. This module does not attest
semantic relevance, evidence support, completeness or current legal applicability.

A: `fuse_channels({'original': rows, 'aspect_1': rows, ...}, candidate_k=50)`.
Original channel weight2; maximum4aspect channels weight1; RRF denominator60+raw
rank. Duplicate exact IDs earn once per channel at their first original position.
Conflicting text/metadata for the same exact ID is rejected. Ties use original
rank, fixed channel/rank ordering, then exact ID. Full metadata/body preserved.
Unknown channels or direct Gold label fields are rejected. Original query remains
a search channel; this is not a promise that every original candidate fits Top50.

B: `expand_neighbors(pool, corpus, limit=10)`. Inputpool<=50; at most10 added
sources, at most2per seed, one hop, no generated expansion seed. To avoid circular
allocation, only first `min(poollength,50-limit)` direct sources can seed expansion.
This conservative eligibility prefix remains fixed even if fewer neighbours exist.
Parent before sibling; round-robin across seeds; exact ID tie-break. Final retains
first `min(poollength,50-expanded_count)` direct sources, then appends neighbours.
No seed used for expansion can be dropped by that final truncation. Direct tail
sources are restored when reservations are unused; tails are not expansion seeds.

Point seeds may gain parent clause or another point in the same clause. Clause
seeds may gain parent article or another clause. Article-only seeds do not expand.
Exact document/article, validated ID-versus-article_path metadata and exact
source/validity/date/status signatures must agree. Point d is not point dd/đ;
clause1 is not clause10; unknown/table atoms never approximate a structural match.
No cross-document or same-symbol partition aliases. Neighbor provenance explicitly
states structural relation, seed, one hop, and that semantic relevance is unproved.

Root may use source records from corpus by exact returned ID for reranking and
keep allocation provenance separately. Citation/source admission must still pass
the existing support/completeness/date policies; structural expansion is no bypass.
