# Cleanup inventory and active workspace

Workspace: `C:/PROJECT/GP-calibrated-evidence-v1`
Branch: `research/calibrated-evidence-policy-v1`
Baseline commit: `6a036ac`

No source, ledger, or original project file was deleted or moved. No provider
call was made during this cleanup inventory. Production is outside scope.

## Campaign classification (read-only SQLite audit)

| Campaign | Reserved | Dispatch claims | Pending | Failed | Classification |
| --- | ---: | ---: | ---: | ---: | --- |
| v2 | 4 | 4 | 0 | 3 | Historical evidence |
| v3-fresh | 216 | 96 | 120 | 72 | Historical incomplete run; pending are reservations, not proven calls |
| v4-fresh | 0 | 0 | 0 | 0 | Unused failed bootstrap |
| v5-fresh | 234 | 216 | 0 | 32 | Current diagnostic evidence; not dispatch-approved |

These are stored local claims, not independently verified provider invocation
counts. There are **316 dispatch claims across all four ledgers**. Creating new
IDs does not erase earlier consumption: a further 432 calls would imply at
least 748 claims, above the original shared 500 bound. Earlier untracked calls
remain unknown. Do not create v6 or reset accounting as a cleanup operation.

The 18 v5 support failures occurred before claim. They are immutable historical
wrapper failures, not 18 additional provider calls. Preserve them and label the
distinction. Do not silently replace their outcomes.

## Preserved dirty paths

- `data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.candidates.jsonl`
- `data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.jsonl`
- `tests/test_calibrated_evidence_trial_v2.py`
- `tools/eval/calibrated_evidence_trial_v2.py`
- Existing untracked campaign, parser, and research report directories.

Do not delete or broadly stage these user-owned changes.

## Execution order

1. Preserve this inventory and retain source evidence in place.
2. Add offline tests for fresh campaign copying, SQLite sidecars, overwrite,
   lineage and hash preservation before using the creator again.
3. Audit batch output persistence, usage rejection/output cap, independently
   approved worker pin, once-only claims, and sanitized errors. Existing canary
   tests do not establish that the batch wrapper enforces the same rules.
4. Run full regression and an offline six-stage transport roundtrip.
5. Only then classify and archive obsolete directories with per-file hashes;
   verify copies before proposing any deletion.
6. Do not dispatch another full run until the shared budget boundary is resolved.
   A separate explicit budget is a research protocol amendment, not cleanup.

Status: inventory complete; physical archive, full batch audit and benchmark
are **not complete**. No independent gold, production readiness or quality
improvement is claimed.
