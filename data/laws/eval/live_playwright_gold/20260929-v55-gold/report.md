# Live demo pentest report

Decision: **PASS**

- Run: 20260929-v55-gold
- Target: https://pl.tuanpq.com/chat -> https://apipl.tuanpq.com
- Branch/commit: wip/pre-demo-no-auth-ip-history / 4e79de6c985f18235a3a9ec83997e4c410285dd9
- Preflight: FE 200, API 200
- Gold: 15/15 terminal; fact 1.000; citation 1.000/1.000; refusal 3/3; p95 9102 ms
- Functional: not run
- Security: not run
- Load: not run
- Known gap: guest history persistence by Chrome/IP is not implemented.

Commands: gold-export=0, gold-browser=0, gold-score=0
