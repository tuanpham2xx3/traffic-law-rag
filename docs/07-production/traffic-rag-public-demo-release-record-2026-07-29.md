# Public demo release record — 2026-07-29

Trạng thái: `PUBLIC_DEMO_LIVE_GUARDED`

## Phạm vi đã hoàn thành

- Branch: `demo/no-auth-ip-history`
- Worktree demo: `C:\PROJECT\GP-demo-no-auth`
- Base: `79da83d`
- Production/WIP cũ được giữ nguyên tại `C:\PROJECT\GP`
- Vercel project riêng: `traffic-rag-public-demo`
- WSL distro/root: `Ubuntu` / `/home/tuan/traffic-rag-demo`
- Tunnel riêng: `traffic-rag-demo`
- Tunnel ID: `6a0ec25a-994c-4a59-a6f0-7c06ad4c6edb`
- Runtime `cloudflared`: `2026.6.1`
- Runtime binary SHA-256:
  `5861a10a438fe8ddcfebb3b830f83966cbf193edafce0fe2eeb198fbae1f7a22`
- Ingress: config validation pass; API chỉ trỏ `127.0.0.1:8010`; catch-all
  `http_status:404`
- Corpus: `corpus-v1-validity-candidate-20260704-v8`
- Corpus fingerprint:
  `8f54b275119790807577223272239413559965b5fac2040a9785e12d748a2a44`
- Identity: `ip_plus_cookie`; không lưu raw IP
- History: SQLite WAL riêng, AES-GCM at-rest, TTL 7 ngày
- Runtime: Python 3.12 virtualenv + Supervisor trong user home, không Docker,
  không sudo

Ba secret nội bộ độc lập đã được sinh trực tiếp trong WSL và giữ mode `0600`.
Tunnel credential JSON và Cloudflare config cũng giữ mode `0600`. Không giá trị
secret, database hoặc credential nào được đưa vào Git.

## Vercel environment đã cấu hình

- `VITE_TRAFFIC_RAG_APP_MODE=demo_ip`
- `VITE_TRAFFIC_RAG_API_BASE=https://apihoidapgiaothong.pqt69.site`
- `VITE_TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site`
- `VITE_TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site`
- `VITE_TRAFFIC_RAG_MOCK=false`
- `VITE_GA4_ENABLED=false`

`VITE_TURNSTILE_SITE_KEY` đã set. Production deployment hiện tại:

- Deployment ID: `dpl_7DuhtAGDPU79rGEG9Nv8d4SrHzmo`
- Custom domain: `https://hoidapgiaothong.pqt69.site`
- FE DNS: CNAME tới Vercel, Cloudflare proxy bật, record ID
  `a6ec3a576f7a2485f1bd9a56035aac00`
- API: `https://apihoidapgiaothong.pqt69.site`
- API DNS: CNAME proxied tới tunnel demo, record ID
  `4fba0ed8d7c4d342b99415cb6471da99`
- Activated backend release: `20260729-104906-e6b753a59521`

## Kết quả kiểm thử

- Backend production: `338 passed`
- Demo identity/config/session/history/SQLite và production regression đều nằm
  trong suite trên
- Frontend unit/integration: `118 passed`
- Frontend lint: pass, không warning
- Frontend production build: pass
- Production route browser smoke: `5 passed`
- Demo no-login browser smoke: `2 passed`
- Live public headless-bot gate: `1 passed`
- Correct Origin + empty Turnstile token: `403`, no cookie
- Evil Origin: `403`, no cookie
- FE response: `x-vercel-id` và `cf-ray`
- API response: `cf-ray`
- Supervisor API/Tunnel restart drill: pass
- App rollback drill and re-promotion: pass
- PowerShell parser: pass
- Bash syntax: pass
- JSON parse: pass
- Cloudflared ingress validate/rule-match: pass
- Secret/privacy scan trên tracked changes: pass
- Graphify update: 13.520 node, 26.567 edge, 1.096 community

Full non-production historical suite suy ra sau targeted rerun là
`957 passed, 9 failed`. Cả 8 lỗi RF15 multi-issue cũng tái hiện trên
worktree WIP gốc, nên được ghi là baseline RF15 chưa hoàn tất, không phải
regression của demo. Lỗi còn lại là RF15 release-manifest trong clean worktree
còn hash drift
do hai fixture reviewed đang là thay đổi local/skip-worktree ở worktree gốc.
Không tự động commit các fixture đó vào nhánh demo.

## Commit theo mốc

- `62db1c5` docs: plan
- `26cd778` config: profile fail-closed
- `c5c5178` security: anonymous identity
- `4e3a0b4` history: encrypted repository
- `faf83b4` API: guarded no-login chat
- `914a2c8` frontend: public demo experience
- `1f5cb68` deploy: isolated WSL profile
- `049c149` deploy: safe local secret generation
- `53bbe6f` frontend: production history compatibility
- `534b8a3` intake: carry forward pending clarification escape
- `94f5fe2` runtime: carry forward task-aware Gemini calls
- `88512c9` deploy: no-sudo WSL bootstrap
- `120c088` test: deterministic production route smoke
- `fc253c5` test: demo route smoke
- `8ecd4a7` deploy: first-release local smoke
- `09b2e8c`–`b091c3e` deploy: harden Windows/WSL promotion
- `2444000` deploy: Host-allowlisted smoke
- `6783693` test: live public bot gate
- `a23a13b` deploy: PID-safe restart drill
- `fda099f` frontend: full-page Turnstile gate trước workspace
- `e6b753a` deploy: dùng canonical FE/API domains

## Giá trị kích hoạt đã nạp từ lab

Preflight đã pass với:

1. `GEMINI_API_KEYS` — key/project riêng cho demo.
2. `TRAFFIC_RAG_TURNSTILE_SECRET`.
3. `TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL`.
4. `TRAFFIC_RAG_CF_ACCESS_ISSUER`.
5. `TRAFFIC_RAG_CF_ACCESS_AUDIENCE`.
6. `TRAFFIC_RAG_CF_ACCESS_JWKS_URL`.
7. `TELEGRAM_BOT_TOKEN`.
8. `TELEGRAM_ALERT_CHAT_ID`.

Turnstile đang fail closed trên domain public: headless browser không tạo
`/v1/session`; app shell, composer, sidebar và history không được render; không
có console/hostname error. Origin,
session, CSRF, IP+cookie identity, application rate limits và provider budgets
vẫn là lớp bảo vệ phía origin.

## Việc vận hành còn lại

1. Dùng trình duyệt người thật mở custom domain và hoàn tất Turnstile để smoke
   một lượt ask/citation/history.
2. Tạo Cloudflare WAF Custom Rule chỉ cho
   `http.host eq "hoidapgiaothong.pqt69.site"` với action Managed Challenge nếu
   muốn challenge trước cả FE HTML. Token hiện tại trả `403` cho Rulesets và
   không có browser session, nên chưa có rule ID/evidence.
3. Xác minh Cloudflare Access owner-only + MFA bằng allow/deny smoke trước khi
   tạo ops DNS. Hiện ops không có public DNS.
4. Kiểm tra Managed WAF/Security Events trong dashboard và điền evidence
   template; không bật payload logging.
5. Đăng ký Windows startup task nếu muốn stack tự lên sau logon.

Rollback mapping được giữ lại: Vercel project cũ
`traffic-rag-frontend`, tunnel cũ
`a2218549-637a-4928-8109-4a532126272f`, FE CNAME cũ
`d6105c68684399b7.vercel-dns-017.com`. Hai hostname tạm có tiền tố `demo-`
đã được gỡ khỏi DNS/Vercel sau khi canonical-domain smoke pass.

Không dùng Cloudflare interstitial challenge trên JSON/SSE/CORS. Turnstile là
entry bot gate; Origin/CSRF/session/IP+cookie HMAC/rate/concurrency/provider
budget vẫn là lớp phòng thủ bắt buộc phía ứng dụng.
