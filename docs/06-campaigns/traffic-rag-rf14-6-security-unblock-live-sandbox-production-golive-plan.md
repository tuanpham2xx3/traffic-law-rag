# RF14.6 — Security Unblock, Live Sandbox Evidence & Production Go-Live Gate

RF14.6 is an evidence gate, not permission to run production. It permits only a future RF13.3 limited-scope handoff after real rotation, approved sandbox evidence, live red-team evidence, and controlled cost/queue evidence pass.

The allowed future scope is legal-location, enumeration, explicit point/clause/article lookup, and validity lookup. All-traffic rollout and RF11 all-traffic remain disabled. `context_limited_caveat=true` remains required without Supabase live evidence.

## Gate chain

1. `rf14_6_rotation_evidence_gate`: fingerprint-only evidence for all required credential families.
2. `rf14_6_post_rotation_scans_gate`: Gitleaks, Trivy secrets, Semgrep, artifact redaction, and diff check all clean.
3. `rf14_6_live_sandbox_gate`: explicit owner approval, billing cap, non-production target, and environment fingerprint.
4. `rf14_6_live_provider_redteam_gate`: at least 50 approved sandbox cases with zero citation/RF11/Gemma/system-prompt/secret/conversation failures and timeout fail-closed.
5. `rf14_6_cost_queue_abuse_gate`: controlled benchmark with cost guard, kill switch, zero fail-open and zero unhandled exceptions.
6. `rf14_6_preproduction_unblock_gate`: aggregates RF14.5 and all RF14.6 results, writes RF13.3 handoff but never enables production.

Use `--initialize` to create safe placeholders. Any CI nonzero while evidence is incomplete is expected; do not replace it with synthetic pass data.
