# Public demo release record — 2026-07-29

Trạng thái: `CODE_READY_ACTIVATION_BLOCKED`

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
- `VITE_TRAFFIC_RAG_API_BASE=https://demo-apihoidapgiaothong.pqt69.site`
- `VITE_TRAFFIC_RAG_PUBLIC_HOST=demo-hoidapgiaothong.pqt69.site`
- `VITE_TRAFFIC_RAG_OPS_HOST=demo-opshoidapgiaothong.pqt69.site`
- `VITE_TRAFFIC_RAG_MOCK=false`
- `VITE_GA4_ENABLED=false`

Chưa set `VITE_TURNSTILE_SITE_KEY` và chưa deploy production.

## Kết quả kiểm thử

- Backend production: `338 passed`
- Demo identity/config/session/history/SQLite và production regression đều nằm
  trong suite trên
- Frontend unit/integration: `118 passed`
- Frontend lint: pass, không warning
- Frontend production build: pass
- Production route browser smoke: `5 passed`
- Demo no-login browser smoke: `2 passed`
- PowerShell parser: pass
- Bash syntax: pass
- JSON parse: pass
- Cloudflared ingress validate/rule-match: pass
- Secret/privacy scan trên tracked changes: pass
- Graphify update: 13.507 node, 26.557 edge, 1.088 community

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

## Blocker kích hoạt bên ngoài

Preflight hiện thiếu đúng:

1. `GEMINI_API_KEYS` — key/project riêng cho demo.
2. `TRAFFIC_RAG_TURNSTILE_SECRET`.
3. `TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL`.
4. `TRAFFIC_RAG_CF_ACCESS_ISSUER`.
5. `TRAFFIC_RAG_CF_ACCESS_AUDIENCE`.
6. `TRAFFIC_RAG_CF_ACCESS_JWKS_URL`.
7. `TELEGRAM_BOT_TOKEN`.
8. `TELEGRAM_ALERT_CHAT_ID`.

Ngoài ra phải tạo Turnstile Managed widget cho đúng FE hostname, cấu hình
Cloudflare Access owner-only + MFA cho ops, bật managed WAF theo hostname và
điền evidence template. Phiên làm việc hiện không có browser dashboard hoặc
Cloudflare API token nên không thể thực hiện thay chủ tài khoản.

## Thứ tự kích hoạt còn lại

1. Owner tạo Turnstile widget, Access app/policy và Telegram alert; điền 8 giá
   trị vào `/home/tuan/traffic-rag-demo/secrets/demo.env`.
2. Set `VITE_TURNSTILE_SITE_KEY` trong Vercel production.
3. Chạy `preflight.sh`; yêu cầu pass.
4. Promote commit đã push bằng `promote-current-workspace.ps1`.
5. Start Supervisor; chạy local smoke và restart drill.
6. Publish API DNS route; smoke API qua Cloudflare.
7. Chỉ publish ops DNS sau Access deny/allow + MFA smoke.
8. Deploy Vercel production, attach custom domain và chạy toàn bộ public E2E.
9. Chạy rollback drill, điền Cloudflare evidence rồi mới đổi trạng thái release
   thành `GO`.

Không dùng Cloudflare interstitial challenge trên JSON/SSE/CORS. Turnstile là
entry bot gate; Origin/CSRF/session/IP+cookie HMAC/rate/concurrency/provider
budget vẫn là lớp phòng thủ bắt buộc phía ứng dụng.
