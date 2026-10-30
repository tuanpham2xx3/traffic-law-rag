# Coverage reconciliation groundwork

Gate: `STOP_DENOMINATOR_NOT_VERIFIED`. This is independent groundwork, not a
Task5 completion or a campaign stage receipt. No source files were changed.

Command: `py -m tools.data.question_pool_coverage_inventory --output reports/question-pool-coverage-inventory-v2`.
Verification: `py -m pytest --confcutdir=tests tests/test_question_pool_coverage_inventory.py -q` — 4 passed.

Inputs: core P0-inventory-v4 legal-unit candidates, expansion coverage-inventory-v2
answer units, P2-propositions-v6 reviewed references, expansion source-edition-v3
revision ledger, and the immutable 661-question census. `manifest.json` pins
all input bytes and machine output bytes. Hashing is provenance capture, not
verification that historical source claims remain current.

There are 5,597 core candidate rows and 3,754 expansion rows, totaling 9,351
structural units. Identity deduplication requires both known family and identical
text; unknown-family rows stay distinct. These counts are not independent legal
propositions or a denominator. Document/part counts are not coverage metrics.

505 question variants have same-claimed-family exact matches for every fact
quote within at least one unit, involving 347 units. These are tentative hits;
they do not verify subject, exhaustive enumeration, exceptions, runtime384,
fact meaning, canonical source rebinding or eligibility. The other 9,004 units
have no tentative hit, which does not prove semantic gaps. Every question has
an explicit missing-context ledger. There are 327 reviewed proposition references,
kept separately because a sample of propositions does not establish exhaustiveness.

No verified coverage percentage can be published. Core taxonomy is explicitly
provisional; expansion taxonomy freezes heuristic markers, without individual
scope review. Neither supplies a verified unified taxonomy. Protected/uncovered
counts remain unknown until the current Gold registry and canonical binding are
joined and verified. Historical exclusions are retained as claims, not renewed
scope decisions. No quota allocation, generation or TRAIN admission is authorized
by these outputs. Subject/vehicle/action/condition/threshold/exception matrix
requires semantic review; existing topic labels cannot fill those dimensions.

Revision history: v1 incorrectly merged 11 same-text rows with unknown family.
A failing regression reproduced that behavior, then the identity rule was fixed.
v1 is preserved as superseded, and v2 is the usable groundwork revision. There
were no question/source edits, provider calls, or coverage-stage receipts.

Next: use source-rebind proof and authoritative Gold-blocked registry to classify
protected units; review atomic proposition/domain/taxonomy scope across accepted
core+expansion editions; then review exact query/fact/unit mappings. Until then,
retain uncertain statuses and do not convert no-hit rows into gap-generation jobs.
