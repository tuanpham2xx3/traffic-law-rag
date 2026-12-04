# Live demo pentest report

Decision: **FAIL**

- Run: 20260905T110408Z
- Target: https://hoidapgiaothong.pqt69.site/chat -> https://apihoidapgiaothong.pqt69.site
- Branch/commit: wip/pre-demo-no-auth-ip-history / 4e79de6c985f18235a3a9ec83997e4c410285dd9
- Preflight: FE 200, API 200
- Gold: 15/15 terminal; fact 0.472; citation 0.542/0.625; refusal 1/3; p95 26099 ms
- Functional: 7/8 checks passed; feedback click produced no `/v1/feedback` request (run `20260905T110701Z`)
- Security: baseline passed with 0 verification failures; CSP/HSTS/frame protection present, `X-Content-Type-Options: nosniff` absent
- Load: baseline + 2 concurrent + 5 concurrent + recovery all completed; API health 200 (run `20260905T110618Z`)
- Known gap: guest history persistence by Chrome/IP is not implemented.

Commands: gold-export=0, gold-browser=0, gold-score=1

## Top findings

- Five answerable cases scored below 0.50 required-fact recall.
- Four cases triggered a forbidden-claim rule and require answer/evaluator review before demo sign-off.
- Two of three insufficient-evidence cases returned `completed` rather than `refused`.
- Three answerable prompts returned clarification text inside a `completed` result instead of the clarification contract.
- All 15 Gold requests terminated, no composer/skeleton hang occurred, and latency p95 was 26.099 seconds.
- No unresolved citation or citation-outside-served-evidence-pack finding was observed.
- The deployed feedback control is visible and enabled, but the tested click did not issue a feedback request.

## Repository verification

- Gold dev + validation validator: 90 cases, 0 issues.
- Exporter tests: 2 passed.
- Frontend unit tests: 121 passed.
- Frontend lint: passed.
- Frontend build: passed.
- Production route smoke: 5 passed.
- Existing clarification smoke: 4 failed because deployed responses did not enter the expected clarification state.
