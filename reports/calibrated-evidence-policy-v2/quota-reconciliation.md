# Quota reconciliation before campaign dispatch

Date: 2026-10-06 (Asia/Bangkok)

## Ledger-visible accounting

The bound SQLite ledger contains **4 attempts** and **4 durable dispatch claims**:

- `ai-only-native-v2`, obligations: 2 failed transport/accounting attempts and 1 successful shadow canary.
- `ai-only-native-v2-canary-2`, obligations: 1 failed transport attempt.
- Shared configured cap: 500 attempts.
- Planned six-stage campaign: 72 cases × 6 stages = 432 attempts.

The ledger alone would show 496 unused slots, but that number is not an
auditable provider quota because earlier Gemini generation/review calls happened
outside this ledger. Their count and token usage are not recoverable from the
bound artifacts. A successful smoke canary does not repair that missing history.

## Artifact evidence outside the ledger

The repository contains a 24-case AI-generated candidate set and a 48-row
secondary AI draft set. These prove that provider-backed work happened, but
they do not contain provider request IDs, per-call retry counts, key identity,
or authoritative quota snapshots. They therefore cannot be converted into an
exact attempt total. The older verification snapshot explicitly records
`external_measurements: unavailable` and `actual_provider_attempts: 0` for its
own campaign boundary; it must not be retroactively mixed with the newer four
ledger attempts.

## Decision

Do not dispatch the 432-call campaign from this ledger. Doing so would make the
claim “within the 500-attempt cap” unverifiable. Do not reset, delete, or raise
the cap, and do not replace failed attempts.

## Safe next step

Either (a) import provider/account usage records and reconcile the historical
calls, or (b) create a new campaign with a fresh, explicitly allocated quota
boundary and no inherited attempts. Until one of those is done, results remain
shadow-only research evidence and `dispatch_eligible=false`.
