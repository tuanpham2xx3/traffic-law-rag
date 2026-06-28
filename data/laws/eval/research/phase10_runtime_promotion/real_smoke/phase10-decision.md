# Phase 10 decision

Decision: `phase10_blocked_environment_required`

- Phase 10 repository automation and local hardening gates are complete.
- Production/default retrieval was not changed by this gate.
- Rollback remains `bm25_safe_router`.
- Real deployment evidence is required for `phase10_runtime_promoted`.

## Preflight

- `phase9_entry_decision`: `phase9_ready_for_runtime_promotion`
- `config_valid`: `True`
- `config_fingerprint_recorded`: `True`
- `safe_default_candidate_disabled`: `True`
- `rollback_retriever_ok`: `True`
- `shadow_slo_pass`: `True`
- `fault_source_triggers_rollback`: `True`
- `fault_latency_triggers_pause`: `True`
- `rollback_rehearsal_pass`: `True`
- `real_gemini_smoke_pass`: `True`
