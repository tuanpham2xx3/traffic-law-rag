# RF13.1 Extended Canary Evidence & Limited-Scope Rollout Decision Plan

RF13.1 follows RF13's `rf13_ready_for_extended_canary` decision. It collects prod-like/live-ready evidence for deciding whether limited-scope rollout is allowed.

## Scope

- Supabase context evidence with context-limited caveat when no live Supabase env is present.
- Extended 25 percent canary evidence for eligible legal-location/enumeration/explicit lookup traffic.
- Live observation schema and redaction scan.
- Rollback rehearsal with kill switch to `bm25_safe_router`.
- Final limited-scope rollout decision.

## Non-Goals

- No answer logic changes.
- No Gemini model or prompt changes.
- No retrieval baseline changes.
- No RF11 all-traffic enablement.
- No all-traffic rollout.
- No raw plaintext logs.

## Verification

```powershell
py -3 -m pytest `
  tests/test_rf13_1_inventory_gate.py `
  tests/test_rf13_1_supabase_context_evidence_gate.py `
  tests/test_rf13_1_extended_canary_gate.py `
  tests/test_rf13_1_live_redaction_gate.py `
  tests/test_rf13_1_rollback_rehearsal_gate.py `
  tests/test_rf13_1_rollout_decision_gate.py `
  -q

py -3 -m traffic_eval.gates.rf13_1_inventory_gate --ci
py -3 -m traffic_eval.gates.rf13_1_supabase_context_evidence_gate --ci
py -3 -m traffic_eval.gates.rf13_1_extended_canary_gate --ci
py -3 -m traffic_eval.gates.rf13_1_rollback_rehearsal_gate --ci
py -3 -m traffic_eval.gates.rf13_1_live_redaction_gate --ci
py -3 -m traffic_eval.gates.rf13_1_rollout_decision_gate --ci
```
