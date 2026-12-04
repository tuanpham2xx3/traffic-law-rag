# Live demo pentest report

Decision: **FAIL**

- Run: 20260905T131838Z
- Target: https://hoidapgiaothong.pqt69.site/chat -> https://apihoidapgiaothong.pqt69.site
- Branch/commit: wip/pre-demo-no-auth-ip-history / 4e79de6c985f18235a3a9ec83997e4c410285dd9
- Preflight: FE 200, API 200
- Gold: not run
- Functional: 1 failures
- Security: not run
- Load: not run
- Known gap: guest history persistence by Chrome/IP is not implemented.

Commands: functional=1
