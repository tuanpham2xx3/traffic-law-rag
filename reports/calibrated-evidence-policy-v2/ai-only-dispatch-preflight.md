# AI-only dispatch preflight — 2026-10-05

User allows exploratory AI-only evaluation; this changes evidence provenance,
not serving access, retry policy or accounting integrity.

## Verified existing data

Archived v1: all 72 cases and labels pass `validate_case` / `validate_label`.
Calibration strata: supported=8, contradicted=8, insufficient=8.
Evaluation strata: supported=16, contradicted=16, insufficient=16.
Reuse must retain AI-only and development-overlap provenance.

## Canonical source defect

`load_revision` keeps extra corpus metadata while protocol case sources are
nine-field native projections. Exact augmentation equality then rejects them.
The repair must project every corpus row consistently, retain original corpus
byte hash, and reject text, identity or locator differences. Loader code change
requires a new child revision, not mutation of the already-bound manifest.

## Accounting defect

Existing canary reports prompt/input=34, completion/output=5, total=162. Raw
provider fields must remain preserved, marked inconsistent; no inferred fix.
Both dispatch gates remain false. Missing/inconsistent usage cannot authorize
calls. The output cap of 3072 is distinct from total input+output tokens.

Historical fixture generation/review calls were not reserved by campaign
ledger. Their true attempt/token total is unavailable. They cannot be silently
treated as zero or excluded from a claim of 500-call total compliance.

## Minimum real dispatch contract

Authenticate job by reconstruction from revision files and coordinator ledger.
Validate exact model, prompt, worker and codec pins. Consume atomic dispatch
claim before export. Preserve first terminal outcome. Timeout/error is a failed
attempt, not an excuse for free retry. Parse complete batch identities before
stage data; a successful HTTP response is not a successful stage assessment.

This preflight makes no live benchmark or deployment claim.
