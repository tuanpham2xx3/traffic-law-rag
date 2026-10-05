# Task 1 review package

Base: `ccb503b`; changes are new, uncommitted files.

Read the full contents of:
- `tools/eval/calibrated_ai_campaign_v2.py`
- `tests/test_calibrated_ai_campaign_v2.py`

Requirements: pure strict adapter, no file/network/ledger IO, no semantic label
manufacture, no independent/production claims, exact source hash/quote binding,
projected corpus SHA separate from raw input SHA, rejection remains visible in
denominator. Sidecars must reconstruct with same projected corpus sources.

Smoke result: new QA drafts cannot currently bind to archived corpus (different
snapshot) and current corpus has no page locators. This is a reported rejection,
not experiment readiness. Archived balanced evidence cases are a separate path.

Reviewer must check spec compliance and quality, especially source schema and
rejected-row identity/schema spoofing. Do not rerun historical provider calls.
