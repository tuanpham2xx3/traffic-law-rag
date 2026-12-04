# Live demo pentest report

Decision: **FAIL**

- Run: 20260905T203100Z-parser-v2-final
- Target: https://hoidapgiaothong.pqt69.site/chat -> https://apihoidapgiaothong.pqt69.site
- Branch/commit: wip/pre-demo-no-auth-ip-history / 4e79de6c985f18235a3a9ec83997e4c410285dd9
- Preflight: FE 200, API 200
- Gold: 15/15 terminal; fact 0.681; citation 0.764/0.875; refusal 3/3; p95 6481 ms
- Functional: not run
- Security: not run
- Load: not run
- Known gap: guest history persistence by Chrome/IP is not implemented.

Commands: gold-export=0, gold-browser=0, gold-score=1
