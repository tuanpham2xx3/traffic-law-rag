# Source-bound denominator groundwork

Command: `py -m tools.data.question_pool_coverage_inventory --source-groundwork --output reports/question-pool-coverage-source-inventory-v2`.
Tests: `py -m pytest --confcutdir=tests tests/test_question_pool_coverage_inventory.py -q` — 7 passed.

This adapter verifies every input/output hash of source-rebind-v4 before reading
its pinned canonical core and expansion corpora. It also recomputes explicit
Gold families from the pinned Gold inputs and frozen validation/test registries.
It creates no new questions and makes no provider calls.

10,488 canonical source records become 10,403 distinct source bodies after exact
body deduplication within canonical article family. Non-article records never
deduplicate across unknown families. Source-body identity is structural, not an
atomic proposition. Full source records, body hashes, aliases and group/split
claims remain visible in `source-body-inventory.jsonl`.

Structural dispositions: 4,372 protected bodies; 619 non-article context bodies;
364 missing source group; 278 inherited TRAIN-source review candidates; 4,770
split-pending bodies. Protected families take precedence over a local TRAIN
claim. The registry contains 413 protected families, including families outside
these source records. None of these counts certifies road-domain relevance.

`semantic-review-jobs.jsonl` contains 586 minimal canonical-article scope packets
for nonprotected article families. Each includes exact deduplicated body bytes,
headings as source metadata, source locators and inherited split/group claims.
Review must produce zero or more atomic propositions, exclusions or uncertainty;
never equate one chunk/body with one proposition. Required review dimensions:
road traffic domain, complete enumeration/heading scope, subject, vehicle,
action, condition, threshold, exception, and taxonomy crosswalk. Pending split
jobs remain separate from TRAIN admission; amendment content is retained for
source-relative review, not automatically excluded.
The packets contain 5,412 nonprotected article bodies. Of the 586 family packets,
31 contain inherited TRAIN-source review candidates; 555 require split/group
resolution as well as semantic review. Start the 31-family review track while
source/split resolution proceeds independently for the remaining families.

All 327 prior proposition references have exact current supporting chunk/quote
bindings. Their semantic reviews are not reused: original packet/fact revision,
full scope and review protocol still need verification. The corresponding
ledger states that limitation explicitly. Source quote binding alone cannot
establish fact meaning, missing exceptions, runtime visibility or exhaustiveness.

Gate is `CONTINUE_DENOMINATOR_SEMANTIC_REVIEW`: a concrete reproducible review
queue now exists. The verified semantic denominator and coverage percentage
remain unknown until these scope packets are reviewed. No COVERAGE receipt,
gap-generation quota, legal validity claim or TRAIN admission is emitted.

Source-inventory-v1 is superseded: it omitted `proposed_prior_split` when
classifying core inherited TRAIN groups. A failing regression caught the issue;
v2 recognizes those review candidates while preserving Gold precedence.
No source manifest was rewritten; all outputs are new revisions.
