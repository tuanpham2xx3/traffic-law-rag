# Sealed holdout v2 pre-freeze repair pipeline

Implemented `scripts/repair_sealed_holdout_v2_9router.py` as a pre-freeze-only
repair stage. It selects only cases where either independent audit is not a
pass, preserves all non-editable case fields, and records case hashes, both
audit reason lists, token usage, repair method, and unresolved IDs.

The first repair path is deterministic and limited to unambiguous atomic-fact
citation remapping against the supplied corpus chunks. Semantic or scope edits
use an evidence-only 9Router prompt. Cache entries bind the original case hash,
merged audit hash, prompt hash, and model. Repair validation fails closed on
unknown evidence, non-minimal citation unions, more than three sources per
fact, missing sources, and invalid insufficient-context structure.

Candidate output uses an fsynced temporary file and atomic replacement. Before
re-audit, current audit/review artifacts are moved into a round-numbered archive,
which also invalidates audit checkpoints so changed cases cannot reuse stale
rows. The command does not freeze, tune, or execute the holdout.

Offline verification against the provisional 60-case candidate selected all 19
flagged cases. Sixteen citation repairs were deterministic; three cases remained
for the semantic router path. No live API was called during implementation.

Tests cover citation-minimality repair, scoped-field preservation, stale-cache
rejection, unchanged clean cases, atomic-write failure, and invalid repair
rejection. The focused repair/audit/validation suite passes 27 tests.
