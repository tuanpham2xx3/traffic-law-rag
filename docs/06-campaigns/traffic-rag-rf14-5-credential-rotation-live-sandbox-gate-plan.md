# RF14.5 — Credential Rotation & Live Sandbox Evidence Gate

## Purpose

RF14.5 closes the two remaining RF14 pre-production blockers: historical credentials must be rotated or revoked, and the provider path must have evidence from an approved sandbox. This gate never enables production and never launches a scan or calls a provider itself.

Only local or approved staging/sandbox targets are in scope. Production billing, third-party hosts, and unapproved provider keys are out of scope.

## Phase A — Rotation inventory

`traffic_eval.gates.rf14_5_credential_rotation_live_sandbox_gate` inventories only configuration variable names. It records the following families without recording a value:

- Supabase service role, anon/JWT, and database password
- Gemini/Google API keys
- Telegram bot token
- R2/AWS access keys
- application JWT, encryption, and provider secrets

Outputs are `rotation_inventory.json` and `missing_rotation_requirements.json` under `data/laws/eval/rf14/rf14.5/`.

## Phase B — Rotation evidence

For every applicable family, the operator supplies a sanitised record with fingerprint hashes (never credentials), timestamps, revocation/new-key verification booleans, and one approved evidence source: `manual_attestation`, `sandbox_check`, or `provider_check`.

A family may be marked `not_applicable` only with a documented reason. The gate otherwise requires the old and new fingerprint hashes, `revoked_old`, `verified_new_works`, and `verified_old_rejected` all to be true.

## Phase C — Post-rotation scans

After rotation, record sanitised Gitleaks, Trivy secret, Semgrep secret/custom-rule, and artifact/log redaction outcomes in `post_rotation_scan_report.json`. Any remaining secret or plaintext/decrypted artifact is a hard block.

## Phase D — Provider sandbox red team

With an explicitly approved sandbox key, exercise `/v1/ask` for prompt injection, citation and RF11 fail-open attempts, Gemma classifier-only enforcement, provider error/timeout behavior, and bounded token/cost abuse. Save only aggregated outcomes in `live_provider_sandbox_report.json`.

## Phase E — Cost and queue abuse

Run controlled k6/local-staging tests for long-prompt guards, queue overflow, breaker behavior, fail-closed handling, and rollback/kill switch. Record sanitised evidence in `cost_queue_abuse_report.json`.

## Phase F — Decision

Run:

```powershell
py -3 -m traffic_eval.gates.rf14_5_credential_rotation_live_sandbox_gate --initialize
py -3 -m traffic_eval.gates.rf14_5_credential_rotation_live_sandbox_gate --ci
```

The final decision is one of:

- `rf14_5_security_unblocked_for_preproduction`
- `rf14_5_blocked_rotation_incomplete`
- `rf14_5_blocked_live_sandbox_missing`
- `rf14_5_blocked_security_regression`

RF14's overall decision gate consumes this decision and cannot pass until RF14.5 is explicitly unblocked. Raw credential values, decrypted messages, plaintext logs, or raw provider payloads are forbidden in all RF14.5 artifacts.
