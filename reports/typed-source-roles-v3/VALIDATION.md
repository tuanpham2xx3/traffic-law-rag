# Validation ledger

Date: 2026-10-05 (user workspace timezone).

| Check | Outcome | Scope |
|---|---|---|
| New role tests, final code | 51 passed | Dates, quantity roles, exceptions, provenance, malformed inputs |
| Related policy/guard/trial suite, final code | 75 passed in 5.35 s | Includes all 51 new role tests |
| Full repository, pre-final prefix alignment | 3557 passed in 281.23 s | Before final `\\s+` to `\\s*` prefix fix and extra test |
| Final replay manifest | 6/6 hashes match | v3 only; old v1/v2 are prototype history |
| Previous unit-verification integration pins | 43/43 hashes match | Old modules/artifacts preserved |
| Independent review | Two review passes, fixes applied | Governing ordinal, source shape, envelope budget, conflicts |
| Provider usage this campaign | 0 calls | Offline replay; no generation/review reruns |
| Serving/deploy/commit | None | Live release unaffected |

The final prefix alignment is covered by tests for both `3.Khoản` and `3. Khoản`.
These are deterministic development tests, not a legal-accuracy percentage.
Model prose approval, user-assumption interpretation, current applicability,
full retrieval and live multi-turn/load/security/PDF E2E are NOT certified here.
