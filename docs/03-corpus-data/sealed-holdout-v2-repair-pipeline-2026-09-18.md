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

## Round 1 safety revision

Round 1 removed lexical citation selection entirely. Every flagged case now
requires a semantic repair response followed by a separate evidence-verifier
response. The verifier must pass scope, answer support, and every fact-to-cited
chunk mapping; this explicitly rejects negated or unrelated evidence.

Before any repair request, the command requires exactly 60 unique candidate IDs,
the fixed quota distribution, two complete current audit passes, matching case
hashes, prompt hashes, model IDs, recognized verdicts, and merged-audit equality.
Missing or malformed evidence fails closed. Corrupt cache entries are quarantined
and ignored; cache records include a schema and full provenance.

Publication is staged and rollback-capable. An unresolved or verifier-rejected
case writes only a separate failure diagnostic/cache and leaves candidate,
audits, review artifacts, and report untouched. Successful publication archives
the current checkpoints and installs the repaired candidate/report as one
recoverable transaction. The report explicitly provides the fresh dual-audit
command; repair does not silently perform re-audit or freeze.

## Round 2 cache hardening

Valid JSON cache records with any mismatched schema, provenance, response hash,
case/audit hash, model, prompt, or round are moved to a `.invalid` quarantine
file before a fresh request proceeds. Fresh records carry a response hash and
the round in their provenance. This keeps stale cache data out of the active
namespace while preserving the active candidate unchanged.

The audit case-hash check now uses the exact serialization emitted by the audit
writer (sorted keys with its default JSON separators). Compact canonical hashes
remain reserved for repair/cache provenance, avoiding false stale-audit failures.
