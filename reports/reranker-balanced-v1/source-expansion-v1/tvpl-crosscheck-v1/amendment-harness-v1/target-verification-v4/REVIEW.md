# Exact target edition audit

Command: `python -m tools.data.verify_amendment_targets --output reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/target-verification-v4`

489 parent edges were accounted for once. 247 existing target segments and 10
addition parent/absence checks passed the structural and original-source segment
binding gate. 232 remain blocked:109 web/original scope differences,121 targets
outside article/clause/point scope and2 missing ND144 snapshots. No source or
parent edge verdict was rewritten; admitted remains false.

The HTML index uses explicit article anchors and paragraph-level clause/point
labels, carrying the article heading into every result. A point is verified only
when its entire parent clause uniquely resolves and matches a uniquely located
same-article section of pinned original OCR. A quote elsewhere in the document
or article is insufficient. This deliberately blocks many cases where source
formatting/OCR differences need a separate review; mismatch does not prove a
legal edition conflict.

Additions have separate semantics. A new clause/point must be absent while its
parent resolves; phrase insertion requires the existing target, not absence.
A new article must name an existing insertion neighbour in its operative quote.
Two new articles find the requested neighbour but remain blocked because the
neighbour's full web text does not exactly match the pinned original.

Revisions v1-v3 are retained as intermediate diagnostics and superseded by v4.
The final tightened point-parent check moved27 provisional results to blocked.
Nine regression tests pass, including wrong-article quote, absent clause,
parent-context loss, phrase addition and article insertion cases. This is a
target binding gate, not complete legal-effect/current-law certification.
