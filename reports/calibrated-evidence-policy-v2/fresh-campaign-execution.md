# Fresh campaign execution report

Campaign: `calibrated-evidence-policy-v3-fresh`

## Recorded state

- 216 attempts reserved in the fresh ledger; 216 slots remain available under
  the configured 500-attempt cap.
- 24 calibration `obligations` results were ingested successfully.
- 24 calibration `independent_intents` attempts and 48 heldout `obligations`
  attempts were claimed but the batch wrapper lost the result before ingest.
  They are recorded as `external_failure` and were not retried.
- 120 attempts remain pending (downstream stages are correctly blocked on the
  failed prerequisites).

These failures are transport/ingest failures, not legal-answer failures. No
quality, recall, or citation score is computed from this partial campaign.

## Required repair

The batch wrapper must persist the downloaded worker result bytes before parsing
and record a terminal transport outcome if parsing fails. A new campaign or
explicitly approved retry budget is required; the consumed attempts must stay in
the denominator. Production was not changed.
