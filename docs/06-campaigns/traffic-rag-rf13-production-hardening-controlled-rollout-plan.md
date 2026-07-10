# RF13 Production Hardening & Controlled Rollout Plan

RF13 verifies production readiness after RF12.2 passed all-flow stability under `context_limited=true`.

## Scope

- Supabase-backed context persistence evidence.
- Feature flags and rollback switch.
- Sanitized live observation logs.
- Redaction/privacy scan.
- Shadow mode.
- Controlled 5 percent canary.
- Rollout decision.

## Guardrails

- Do not change answer logic.
- Do not change Gemini model or prompts.
- Do not change retrieval baseline.
- Do not enable RF11 for all traffic.
- Do not allow Gemma to answer legal claims.
- Do not use context as legal evidence.
- Do not log raw plaintext.
- Do not roll out directly to 100 percent.

## Gate Chain

```powershell
py -3 -m traffic_eval.gates.rf13_inventory_gate --ci
py -3 -m traffic_eval.gates.rf13_supabase_context_gate --ci
py -3 -m traffic_eval.gates.rf13_flags_rollback_gate --ci
py -3 -m traffic_eval.gates.rf13_live_observation_gate --ci
py -3 -m traffic_eval.gates.rf13_shadow_gate --ci
py -3 -m traffic_eval.gates.rf13_canary_5_percent_gate --ci
py -3 -m traffic_eval.gates.rf13_rollout_decision_gate --ci
```

## Artifacts

All RF13 artifacts are written under `data/laws/eval/rf13/`.

The decision gate may recommend extended canary when Supabase evidence is local or limited rather than live production-like evidence.
