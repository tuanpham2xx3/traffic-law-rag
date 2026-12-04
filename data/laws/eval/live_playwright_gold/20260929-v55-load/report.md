# Live demo pentest report

Decision: **PASS**

- Run: 20260929-v55-load
- Target: https://pl.tuanpq.com/chat -> https://apipl.tuanpq.com
- Branch/commit: wip/pre-demo-no-auth-ip-history / 4e79de6c985f18235a3a9ec83997e4c410285dd9
- Preflight: FE 200, API 200
- Gold: not run
- Functional: not run
- Security: not run
- Load: 0 failures; health 200
- Known gap: guest history persistence by Chrome/IP is not implemented.

Commands: load=0
