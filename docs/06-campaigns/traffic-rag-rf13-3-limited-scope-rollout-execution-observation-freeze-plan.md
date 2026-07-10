# RF13.3 Limited-Scope Rollout Execution, Observation and Final Freeze

## Goal

Close the RF13 campaign with one evidence-driven workflow covering owner approval intake, rollout config preparation, live observation, redaction, rollback verification, final decision, and release checkpoint freeze.

## Boundaries

- Candidate scope is limited to legal-location, enumeration, and explicit point/clause/article/validity lookup.
- `TRAFFIC_RAG_CANARY_PERCENT=100` means all eligible allowlisted traffic, not all traffic.
- RF11 remains legal-location only.
- All-answer generation and all-traffic rollout remain disabled.
- `context_limited_caveat=true` remains recorded.
- RF13.3 never synthesizes owner approval, live config application, or live observation evidence.

## Evidence Flow

1. Intake the separately supplied RF13.2 owner approval and validate its rollout window.
2. Freeze the exact config and fingerprint. A separate operator-created `live_config_apply_evidence.json` is required to claim application.
3. Read a separate operator-created `live_rollout_evidence.json`. Require at least 24 hours, 100 eligible requests, complete metrics, and zero hard safety failures.
4. Scan observation, router, provider, RF11, and rollback logs for forbidden plaintext and secrets.
5. Rehearse the kill switch and safe route one final time.
6. Emit the final decision and a checksummed freeze manifest.

## Local Expected Decision

The Quang Tuan approval is valid, but no live config-apply or observation evidence exists locally. The truthful local decision is therefore `rf13_3_ready_for_rollout_execution`; production remains disabled by Codex.

## Release Hygiene

After gates and regressions pass, stage and commit only RF13, RF13.1, RF13.2, and RF13.3 implementation, tests, docs, and artifacts. Preserve all unrelated dirty files. Tag the scoped commit only when the freeze manifest allows the corresponding checkpoint tag.
