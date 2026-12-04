# Live demo pentest report

Decision: **FAIL**

- Run: 20260928-remediation-baseline-r2
- Target: https://pl.tuanpq.com/chat -> https://apipl.tuanpq.com
- Branch/commit: wip/pre-demo-no-auth-ip-history / 4e79de6c985f18235a3a9ec83997e4c410285dd9
- Preflight: FE 200, API 200
- Gold: 14/15 terminal; fact 0.611; citation 0.528/0.364; refusal 1/3; p95 14257 ms
- Functional: not run
- Security: not run
- Load: not run
- Known gap: guest history persistence by Chrome/IP is not implemented.

Commands: gold-export=0, gold-browser=0, gold-score=1
