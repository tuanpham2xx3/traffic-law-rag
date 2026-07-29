# Kế hoạch triển khai Public Demo không đăng nhập, lưu lịch sử theo IP

Ngày lập: 2026-07-28

Nhánh thực hiện: `demo/no-auth-ip-history`

Điểm tách nhánh: `main@79da83d`

Trạng thái: `public_demo_live_guarded`

Phạm vi tài liệu: thiết kế, implementation checklist và hồ sơ kích hoạt demo

## 0. Cập nhật thực thi 2026-07-29

Đã hoàn thành trong code và runtime cô lập:

- M0–M6: branch/worktree riêng, config fail-closed, anonymous identity, SQLite
  mã hóa, API không login, FE demo, quota/concurrency guard và WSL runbook.
- Runtime WSL đã có venv Python 3.12, Supervisor, corpus release đã verify hash,
  named Tunnel credential riêng và ba secret nội bộ độc lập.
- Vercel project `traffic-rag-public-demo` đã deploy production tại
  `https://hoidapgiaothong.pqt69.site`.
- FE DNS đã bật Cloudflare proxy trước Vercel. Khi chưa có technical session,
  FE chỉ render màn Turnstile toàn trang; app shell, sidebar, history và composer
  không tồn tại trong DOM.
- Production backend regression: `338 passed`.
- Frontend: lint sạch, `118 passed`, production build pass, route E2E `5 passed`,
  demo E2E `2 passed`.
- Graphify đã cập nhật: 13.520 node, 26.567 edge, 1.096 community.

Tám giá trị runtime đã được nhập từ lab mà không đưa secret vào Git. FE/API DNS
đã public, preflight/local/public smoke, Supervisor restart và app rollback đều
pass. Headless browser bị giữ sau Turnstile và không nhận technical session.
Ops DNS vẫn không public cho tới khi owner xác minh Access allow/deny + MFA.

Hồ sơ chi tiết: `traffic-rag-public-demo-release-record-2026-07-29.md`.

## 1. Kết luận triển khai

Public Demo sẽ được triển khai bằng một profile riêng, không thay thế hay xóa luồng
production có tài khoản hiện tại:

- FE chạy trên một Vercel project/domain demo riêng.
- BE chạy trực tiếp trong Ubuntu WSL2 bằng Python virtualenv, Uvicorn, Supervisor và
  Cloudflare Tunnel; không dùng Docker.
- Người dùng vào thẳng chat, không đăng nhập Google/Supabase và không thấy paywall.
- Trình duyệt vẫn có phiên kỹ thuật `HttpOnly` để bảo vệ CSRF, request polling và SSE.
- Lịch sử chat được lưu trong một SQLite DB demo riêng, mã hóa at-rest.
- Không lưu IP thô. Owner của lịch sử được suy ra từ IP tin cậy do Cloudflare chuyển
  vào và một cookie thiết bị ẩn, sau đó HMAC bằng secret phía server.
- Không áp quota theo tài khoản, gói Free hoặc tổng số câu theo ngày. Vẫn giữ giới hạn
  vận hành toàn hệ thống, hàng đợi, concurrency, provider budget và kill switch.
- Mặc định của code vẫn là production có Supabase Auth. Giá trị config lạ hoặc tổ hợp
  config không hợp lệ phải fail closed.

Đây là **public demo profile**, không phải bằng chứng rằng hệ thống đã vượt qua đầy đủ
production go-live gate.

## 2. Trạng thái hiện tại và các ràng buộc đã xác minh

### 2.1 Git/workspace

- Nhánh hiện tại đã được tạo: `demo/no-auth-ip-history`.
- Nhánh được tách từ `main@79da83d`.
- Tại thời điểm tách nhánh, workspace đã có khoảng 113 entry modified/untracked từ
  công việc trước đó. Không entry nào bị reset hoặc xóa.
- Branch chỉ tách lịch sử commit; các thay đổi chưa commit vẫn đi theo working tree.
  Vì vậy tuyệt đối không dùng `git add -A` cho chiến dịch này.

Quy tắc staging:

```powershell
git status --short
git diff -- docs/07-production/traffic-rag-public-demo-no-auth-ip-history-plan-2026-07-28.md
git add -- <danh-sach-file-demo-da-review>
git diff --cached --stat
git diff --cached
```

### 2.2 Frontend hiện tại

- `frontend/src/App.tsx` dùng Supabase session để quyết định `authenticated`.
- Người chưa đăng nhập bị chuyển khỏi `/chat` và `/history`.
- Việc load, mở sâu, đổi tên và xóa lịch sử hiện phụ thuộc trạng thái Supabase.
- `frontend/src/lib/api.ts` bắt buộc Bearer token cho history request.
- `VITE_DEV_AUTH_BYPASS` chỉ hoạt động trong Vite development và còn tạo bearer giả;
  không được dùng để chạy demo trên Vercel.
- FE đã dùng `credentials: "include"` cho session, ask, polling/SSE và nhiều API liên
  quan. Đây là nền tảng phù hợp cho anonymous technical session.
- `frontend/vercel.json` đã có SPA fallback.

### 2.3 Backend hiện tại

- `TRAFFIC_RAG_HISTORY_ENABLED=true` đang kéo theo Supabase JWT verifier, service-role
  client, Supabase repositories và chat encryption.
- Các bảng Supabase `profiles`, `conversations`, `messages`, `chat_idempotency` tham
  chiếu `auth.users(id)`. Không thể tạo UUID giả từ IP rồi dùng schema đó an toàn.
- `/v1/ask` và các route `/v1/conversations...` hiện yêu cầu Supabase principal khi
  history được bật.
- `trusted_cloudflare_client_ip()` đã có trust boundary đúng: chỉ nhận
  `CF-Connecting-IP` khi peer kết nối vào app là loopback.
- `SQLiteStore` hiện là operational state store và chủ ý cấm raw content/chat-history
  columns. Không nên nhét lịch sử demo vào DB này.
- `ContentCipher` đã có AES-GCM và có thể tái sử dụng cho nội dung chat demo.
- Quota hiện gồm nhiều lớp: plan/user, session, global, project và provider budget.
- Template env có khai báo `TRAFFIC_RAG_GLOBAL_RPM`, `TRAFFIC_RAG_SESSION_RPM`,
  `TRAFFIC_RAG_SESSION_DAILY_STOP`, nhưng loader hiện không map đầy đủ các giá trị
  RPM/session này. Không thể đạt yêu cầu chỉ bằng sửa env.

### 2.4 Runtime/deployment đã quan sát

Snapshot trước khi lập plan:

- FE public đã trả HTTP 200.
- API public từng trả Cloudflare 530 / error 1033, nghĩa là Tunnel không có origin
  đang kết nối.
- WSL layout production-like đã tồn tại nhưng Supervisor chưa hoạt động và port 8000
  chưa listen ở thời điểm kiểm tra.
- `TRAFFIC_RAG_HISTORY_ENABLED=false` trong env WSL hiện tại.
- Supervisor config hiện tham chiếu `/usr/local/bin/cloudflared`, trong khi binary đã
  thấy ở `/home/tuan/.local/bin/cloudflared`.

Demo profile sẽ dùng root, port, state DB, Supervisor program và Tunnel riêng để không
phụ thuộc hoặc phá stack cũ.

## 3. Phạm vi và ngoài phạm vi

### 3.1 Trong phạm vi

- Bỏ login/account gate khỏi FE demo.
- Vào chat trực tiếp và load lịch sử từ server.
- Lưu, list, mở, đổi tên và xóa hội thoại theo anonymous visitor identity.
- Giữ follow-up context sau refresh/restart BE.
- Bỏ quota theo tài khoản/session theo ngày và UI nâng cấp gói.
- Chạy FE bằng Vercel.
- Chạy BE local production-like, direct Python, debug-friendly.
- Có test, smoke, restart drill, rollback và runbook.

### 3.2 Ngoài phạm vi MVP

- Không xóa Supabase Auth, Supabase history hay luồng account production.
- Không sửa Supabase schema production để chứa IP identity.
- Không mở billing, checkout hoặc promotion cho demo.
- Không hứa high availability: máy local tắt, sleep hoặc mất mạng thì demo dừng.
- Không chạy nhiều Uvicorn worker; SQLite và in-memory queue hiện yêu cầu một worker.
- Không hỗ trợ Vercel preview domains cho real cookie/history smoke.
- Không bật durable memory compaction, Supabase analytics hoặc Supabase clarification
  state trong demo MVP.
- Không gọi public demo này là full production release.

## 4. Kiến trúc mục tiêu

```mermaid
flowchart LR
    U[Browser] -->|HTTPS custom domain| V[Vercel FE]
    U -->|credentials + exact Origin| CF[Cloudflare API hostname]
    CF --> T[Named Cloudflare Tunnel]
    T -->|127.0.0.1:8010| API[Uvicorn / FastAPI]
    API --> RAG[Traffic-RAG runtime]
    API --> OPS[(runtime.sqlite3)]
    API --> HIST[(demo-history.sqlite3)]
    API --> G[Gemini provider]
    S[Supervisor] --> API
    S --> T
```

Domain mặc định đề xuất:

| Vai trò | Giá trị đề xuất |
| --- | --- |
| FE demo | `hoidapgiaothong.pqt69.site` |
| API demo | `apihoidapgiaothong.pqt69.site` |
| Ops demo | `opshoidapgiaothong.pqt69.site` |
| BE origin | `127.0.0.1:8010` |
| WSL root | `/home/tuan/traffic-rag-demo` |

FE và API phải là custom sibling domains cùng registrable site. Không dùng raw
`*.vercel.app` cho smoke có cookie vì cookie hiện là `Secure`, `HttpOnly`,
`SameSite=Lax`, còn CORS chỉ cho phép một exact origin.

Không proxy `/api` qua Vercel: nếu proxy, Cloudflare/backend có thể chỉ nhìn thấy IP
egress của Vercel và nhiều người dùng sẽ bị gom vào cùng owner.

### 4.1 Trạng thái lớp phòng thủ

Tại thời điểm lập plan, các primitive bảo vệ đã có nhưng public demo profile chưa được
triển khai hoàn chỉnh:

| Lớp | Hiện có trong code/repo | Còn phải làm cho demo |
| --- | --- | --- |
| Turnstile FE | Full-page entry gate trong `frontend/src/App.tsx` | Không render workspace trước session hợp lệ |
| Siteverify BE | Check token, action, hostname, tuổi token | Wire demo session và test replay/expiry |
| Session/CSRF | Signed HttpOnly session + CSRF | Giữ nguyên trong no-login mode |
| Origin/Host/body | Exact CORS/Origin, host zones, body cap | Thêm regression cho demo hostnames |
| Queue/quota | Queue, concurrency, global/project/session layers | Bỏ daily-user, giữ network/global/provider fuse |
| Cloudflare Tunnel | Có template production/local | Tạo named demo Tunnel và ingress riêng |
| WAF/bot/rate rules | Chưa có evidence đã cấu hình cho demo | Cấu hình, ghi rule IDs và smoke |
| Ops Access | Có verifier phía app | Tạo Access application/policy thật |
| FE security headers | Chưa có profile demo đầy đủ | Thêm CSP và security headers ở Vercel |

Trạng thái hiện tại: lớp phòng thủ ở ứng dụng và Tunnel đã deploy; hostname FE
đã qua Cloudflare. Managed Challenge trước FE HTML chưa có evidence/rule ID vì
credential hiện tại không có quyền Rulesets.

### 4.2 Luồng kiểm tra bot khi mở FE

```mermaid
sequenceDiagram
    participant B as Browser
    participant CFE as Cloudflare FE Edge
    participant V as Vercel FE
    participant TS as Cloudflare Turnstile
    participant APIE as Cloudflare API Edge
    participant T as Cloudflare Tunnel
    participant A as FastAPI

    B->>CFE: GET /chat
    CFE->>V: Proxy request hợp lệ
    V-->>B: Static SPA + security headers
    B->>TS: Managed Turnstile, action=chat_session
    TS-->>B: Token hoặc yêu cầu tương tác
    B->>APIE: POST /v1/session + token
    APIE->>APIE: DDoS/WAF/rate checks
    APIE->>T: Forward request
    T->>A: 127.0.0.1:8010
    A->>TS: Siteverify server-side
    TS-->>A: success/action/hostname/challenge_ts
    A-->>B: Session cookie + CSRF + device cookie
    B->>APIE: Load history / ask
```

Hành vi cụ thể:

1. FE hostname đi qua Cloudflare trước Vercel. Nếu có hostname-scoped Managed
   Challenge rule, Cloudflare challenge trước khi forward FE HTML.
2. Sau khi SPA khởi động nhưng trước workspace, chỉ render một full-page Turnstile
   gate. App shell, sidebar, history và composer không được render.
3. Gate render Turnstile **Managed** với:
   - `action: "chat_session"`;
   - `execution: "render"`;
   - `appearance: "interaction-only"`;
   - hostname chỉ gồm custom demo FE domain.
   - pre-clearance/`cf_clearance`: tắt trong MVP (`no_clearance`).
4. Phần lớn người dùng hợp lệ không thấy challenge; người có tín hiệu đáng ngờ mới
   thấy checkbox/interaction.
5. Workspace, composer, history và mọi API có chi phí không được mở cho tới khi
   `POST /v1/session` thành công.
6. Backend bắt buộc gọi Siteverify và check:
   - `success=true`;
   - đúng `action`;
   - đúng exact hostname;
   - token tối đa 2048 ký tự;
   - challenge không quá 300 giây;
   - token chưa bị dùng/replay.
7. Fail/timeout/wrong action/wrong hostname/replay: không phát session, CSRF hoặc
   device cookie; FE reset widget và cho phép thử lại.
8. Sau mọi `/v1/session` failure, timeout hoặc mất kết nối, FE bỏ token cũ và reset
   widget trước retry; không reuse token vì Siteverify token là single-use.
9. Khi technical session hết hạn/revoke, FE tháo workspace, xóa state CSRF
   nhạy cảm và chạy Turnstile mới trước request protected tiếp theo.

Turnstile là bot gate của ứng dụng. Cloudflare Tunnel **không tự thay Turnstile**;
Tunnel chỉ tạo đường outbound-only an toàn từ Cloudflare tới BE local.

### 4.3 Defense-in-depth cho public demo

| Lớp | Kiểm soát bắt buộc | Chặn vấn đề |
| --- | --- | --- |
| FE/Vercel | HTTPS, CSP, anti-frame, no-sniff, referrer policy | XSS/frame injection/cấu hình sai |
| Turnstile | Managed widget + Siteverify | Bot/script trước khi có chat session |
| Cloudflare Edge | DDoS + WAF method/path rules + rate rules | Flood và request bất thường |
| Tunnel | Outbound-only, named Tunnel, no inbound port | Lộ origin/local port |
| FastAPI | Host, exact Origin, CORS, CSRF, body cap | Forged origin/host/request |
| Identity | Trusted CF IP + HMAC network/device | Spoof IP và lộ IP thô |
| Resource | Network RPM, queue, concurrency, provider budget | Cháy Gemini key/CPU/RAM |
| Data | Encrypted history, TTL, owner scope | Rò chat/history |
| Ops | Cloudflare Access owner-only | Lộ dashboard/vận hành |
| Kill switch | Stop Tunnel + Supervisor controls | Incident containment |

Không có lớp riêng lẻ nào được xem là đủ. Đặc biệt:

- Client-side Turnstile callback không phải bằng chứng; Siteverify mới là gate.
- Có `cf_clearance` cũng không thay app quota/session.
- Có Tunnel cũng không thay WAF/rate rules.
- Có WAF cũng không được bỏ queue/provider budget.

### 4.4 Cloudflare API edge profile

Baseline không phụ thuộc Cloudflare Bot Management trả phí.

Rules bắt buộc:

1. Rule được đánh giá theo thứ tự: hai exact path `/health/live` và `/health/ready`
   chỉ nhận `GET` và không Managed Challenge; `HEAD` bị block vì origin contract hiện
   không khai báo explicit HEAD handler.
2. Preflight `OPTIONS` được phép trên đúng API path/origin; phần API còn lại chỉ nhận
   `GET`, `POST`, `PATCH`, `DELETE`, `OPTIONS`; block `TRACE`, `CONNECT`, `PUT` và
   method ngoài contract.
3. `/v1/session` chỉ nhận `POST`/`OPTIONS`.
4. `/v1/ask` chỉ nhận `POST`/`OPTIONS`.
5. API hostname dùng allowlist path + method:
   - `POST /v1/session`, `DELETE /v1/session`;
   - `POST /v1/ask`;
   - `GET /v1/requests/{request_id}` và
     `GET /v1/requests/{request_id}/events`;
   - `GET /v1/conversations`,
     `GET /v1/conversations/{conversation_id}/messages`,
     `PATCH|DELETE /v1/conversations/{conversation_id}` và
     `DELETE /v1/conversations`;
   - `GET /v1/citations/{citation_id}` và `POST /v1/citations/resolve`;
   - `POST /v1/feedback` chỉ khi M4 chọn safe local feedback path.
6. API hostname default-block path ngoài demo contract, gồm legacy `/api/*`, `/ops/*`,
   `/v1/plans`, `/v1/account/*`, promotion, billing/webhook và commercial endpoints.
   Ops hostname chỉ nhận `/ops/*` sau Cloudflare Access và app Access verification.
7. Không áp interstitial Managed Challenge lên XHR/SSE API bình thường vì browser
   fetch có thể nhận HTML challenge thay vì JSON/SSE.
8. Rate-limit action ở API là block/throttle có response quan sát được; bot challenge
   nằm ở Turnstile trước khi tạo session.

Threshold khởi điểm, phải hiệu chỉnh bằng load test:

| Scope | Edge threshold khởi điểm | App threshold |
| --- | ---: | ---: |
| `POST /v1/session` | 30 request / 5 phút / IP | 30 attempt / 5 phút / HMAC network, đếm trước Siteverify |
| `POST /v1/ask` | 30 request / phút / IP nếu plan cho phép | 12 request / phút / owner HMAC + hard fuse 30 / phút / network HMAC |
| History mutations | 30 request / phút / IP nếu plan cho phép | 30/phút/owner + 60/phút/network, session + CSRF |
| History reads | 120 request / phút / IP nếu plan cho phép | 120/phút/owner + 240/phút/network, session |
| SSE endpoint | Exclude khỏi rule đếm request ngắn | 1/session + 8/network + 40/global concurrent, timeout |

Contract của limiter trong app:

- `POST /v1/session` phải increment atomically network bucket **trước** khi gọi
  Turnstile Siteverify; storage/counter lỗi thì fail closed và không gọi Siteverify.
- `POST /v1/ask` increment atomically owner soft bucket và network hard fuse ở admission,
  trước queue/provider. Xóa cookie chỉ reset owner soft bucket, không reset network fuse.
- History read/mutation không tiêu thụ ask bucket; chúng có owner/network bucket riêng
  và mutation tiếp tục bắt buộc CSRF.
- Polling không tiêu thụ ask bucket. SSE có per-session, network và global concurrent
  cap; slot luôn release ở disconnect/timeout/error và được reset an toàn sau process
  restart.
- Counter nằm trong operational SQLite bền qua restart; không dựa vào process memory.
- 12/phút là burst control, không phải daily/account quota. Network fuse 30/phút cao
  hơn để giảm false positive ở quán cà phê, lớp học và CGNAT.
- Khi chặn, app trả `429` JSON ổn định và `Retry-After`; FE giữ nguyên draft, hiển thị
  thời gian thử lại. Test riêng nhiều device chung IPv4 và nhiều IPv6 privacy address
  trong cùng `/64`.

Ma trận suy giảm theo Cloudflare plan:

| Cloudflare plan/khả năng thực tế | Cấu hình edge |
| --- | --- |
| Free | Một rate rule, expression chỉ có path/verified-bot theo tài liệu hiện tại. Nếu demo chung zone và chung `/v1/session` với production, **không** áp rule demo riêng vì không scope được hostname; dùng app limiter hoặc chuyển demo sang zone riêng. Chỉ dùng shared path rule khi owner chấp thuận và production smoke pass. |
| Pro | Có thể scope host + URI/path nhưng chưa có method field theo ma trận hiện tại; count có thể gồm `OPTIONS`, nên threshold và CORS smoke phải tính tới điều đó. |
| Business/plan có method field và đủ rules | Tách exact host + method + path cho session, ask và history theo bảng trên; app limiter vẫn bắt buộc. |
| Có Super Bot Fight/Bot Management | Chỉ thêm sau compatibility smoke; không làm dependency của demo. |

Không giả định quota/tính năng theo tên plan. Trước release phải kiểm tra dashboard/API
thực tế, ghi số rule/field khả dụng và điều chỉnh expression/period/action. Không tạo
rule chỉ match path trong shared zone mà không đánh giá production blast radius. Edge
counter là lớp giảm tải; limiter atomically trong app mới là safety authority cho chi
phí provider.

Cloudflare plan/features phải được inventory trước cấu hình:

- DDoS protection và Turnstile là baseline.
- Bot Fight Mode chỉ bật sau compatibility smoke. Ở Free plan nó áp toàn domain,
  không tùy biến/skip được và có thể challenge API traffic.
- Pro/Business có thể đánh giá Super Bot Fight Mode với skip rule có kiểm soát.
- Enterprise bot score là optional, không phải điều kiện để demo chạy.
- Không ghi rule dùng `cf.bot_management.score` nếu account không có field đó.

Managed WAF profile:

- Ở Free, xác minh và ghi evidence Free Managed Ruleset đã được Cloudflare deploy mặc
  định. Nếu plan không cho custom scope, không toggle/override zone-wide chỉ vì demo;
  phải smoke cả demo lẫn production sibling host.
- Nếu có paid managed ruleset và plan cho custom expression, scope exact API/ops
  hostname và rollout có kiểm soát.
- Giữ default-enabled rules/actions ban đầu; không bật hàng loạt mọi rule disabled.
- Tạo exception hẹp theo rule ID/path sau khi có false-positive evidence, không skip
  toàn bộ managed rules cho `/v1`.
- Tắt managed-rules payload logging; không gửi request body, prompt, Turnstile token,
  Access JWT, cookie hay secret header vào Security Events/Logpush.
- Ghi ruleset/version, overrides/exceptions và owner thay đổi vào release record.
- Smoke gồm request JSON hợp lệ phải đi qua và một harmless security test fixture phải
  tạo block/event mong đợi mà không gọi Gemini.

Edge error UX:

- FE coi `403`, `429`, Cloudflare `1015`, response HTML, opaque response hoặc CORS error
  ở session/ask là “security/throttle failure” chung; không cố parse HTML thành JSON.
- Giữ nguyên draft, không auto-loop retry; hiển thị nút thử lại và `Retry-After` nếu
  browser đọc được.
- Browser E2E phải test cả app JSON `429` và edge response không có CORS header.
- Negative smoke phải chứng minh method/path ngoài allowlist, `/ops/*` trên API host và
  demo path trên ops host bị chặn trước handler/provider.

Evidence bắt buộc:

- zone/account plan;
- Tunnel ID và connector health;
- WAF managed ruleset/version/overrides và rate rule ID, expression, threshold, action;
- Turnstile widget ID, allowed hostname và analytics;
- Cloudflare Access application/audience/policy;
- một controlled block event có `Ray ID`;
- bằng chứng port 8010 không truy cập được từ LAN/Internet.

### 4.5 Quyết định về FE Vercel và Cloudflare proxy

Kiến trúc đã chọn:

- FE custom domain bật Cloudflare proxy trước Vercel.
- Public smoke: FE response phải có cả `Cf-Ray` và `x-vercel-id`; API response
  phải có `Cf-Ray`.
- Turnstile nằm ở full-page entry gate trước workspace và vẫn phải được Siteverify
  tại BE.
- MVP chỉ dùng one-time Turnstile token + Siteverify, không phụ thuộc
  pre-clearance/`cf_clearance`.
- API hostname đi qua Cloudflare và named Tunnel.
- Managed Challenge trước FE HTML là lớp edge bổ sung, phải scope đúng
  `http.host eq "hoidapgiaothong.pqt69.site"` và không áp dụng cho API JSON/SSE.
- Nếu chưa có quyền Rulesets, full-page Turnstile gate vẫn fail closed trước UX;
  release chưa được đánh dấu có edge challenge cho tới khi lưu được rule ID/evidence.

### 4.6 FE security headers

Thêm header profile trong `frontend/vercel.json` và test trên custom domain:

```text
Content-Security-Policy:
  default-src 'self';
  script-src 'self' https://challenges.cloudflare.com;
  frame-src https://challenges.cloudflare.com;
  connect-src 'self' https://challenges.cloudflare.com
    https://apihoidapgiaothong.pqt69.site;
  img-src 'self' data:;
  style-src 'self' 'unsafe-inline';
  object-src 'none';
  base-uri 'self';
  frame-ancestors 'none';
  form-action 'self'

Strict-Transport-Security: max-age=31536000
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Không proxy/cache script Turnstile; load đúng
`https://challenges.cloudflare.com/turnstile/v0/api.js`.

### 4.7 Tài liệu chính thức dùng để triển khai

- [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/)
- [Cloudflare Turnstile server-side validation](https://developers.cloudflare.com/turnstile/get-started/server-side-validation/)
- [Cloudflare Turnstile widget configuration](https://developers.cloudflare.com/turnstile/get-started/client-side-rendering/widget-configurations/)
- [Cloudflare Turnstile CSP](https://developers.cloudflare.com/turnstile/reference/content-security-policy/)
- [Cloudflare WAF rate limiting](https://developers.cloudflare.com/waf/rate-limiting-rules/)
- [Cloudflare WAF get started/plan behavior](https://developers.cloudflare.com/waf/get-started/)
- [Cloudflare Managed Rules](https://developers.cloudflare.com/waf/managed-rules/)
- [Cloudflare Managed Rules deployment](https://developers.cloudflare.com/waf/managed-rules/reference/cloudflare-managed-ruleset/)
- [Cloudflare Security Events](https://developers.cloudflare.com/waf/analytics/security-events/)
- [Cloudflare Access JWT validation](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json/)
- [Cloudflare Bot Fight Mode considerations](https://developers.cloudflare.com/bots/get-started/bot-fight-mode/)
- [Vercel proxy-on-top considerations](https://vercel.com/kb/guide/can-i-use-a-proxy-on-top-of-my-vercel-deployment)

## 5. Cách ly demo và production

| Hạng mục | Account production | Public demo |
| --- | --- | --- |
| App mode | `production` | `demo_ip` |
| User auth | Supabase JWT | Không login |
| Technical session | Có | Có |
| CSRF/exact Origin | Có | Có |
| Turnstile | Có | Có ở MVP |
| History backend | Supabase | SQLite demo riêng |
| History owner | `auth.users.id` | HMAC(IP + device cookie) |
| Per-user daily plan quota | Có | Không |
| Global/provider fuses | Có | Có |
| Commercial UI | Có/chuẩn bị | Ẩn |
| Deploy root | Stack production | `/home/tuan/traffic-rag-demo` |
| Origin port | `8000` | `8010` |
| Tunnel | Production tunnel | Named demo tunnel riêng |
| Vercel | Production project/domain | Demo project/domain riêng |

Mode contract đề xuất:

```dotenv
TRAFFIC_RAG_ENV=production
TRAFFIC_RAG_APP_MODE=demo_ip
TRAFFIC_RAG_HISTORY_BACKEND=sqlite_demo
TRAFFIC_RAG_DEMO_IDENTITY_MODE=ip_plus_cookie
```

Frontend:

```dotenv
VITE_TRAFFIC_RAG_APP_MODE=demo_ip
```

Lý do vẫn dùng `TRAFFIC_RAG_ENV=production`: backend được public qua Internet nên mọi
host, cookie, TLS, secret và ops security validation vẫn phải chạy. `APP_MODE` chỉ
chọn product behavior, không hạ cấp environment security.

Tổ hợp hợp lệ:

| `APP_MODE` | `HISTORY_BACKEND` | Kết quả |
| --- | --- | --- |
| `production` | `supabase` | Luồng hiện tại |
| `production` | `disabled` | Anonymous stateless hiện tại nếu chủ động cấu hình |
| `demo_ip` | `sqlite_demo` | Luồng demo mục tiêu |
| `demo_ip` | `supabase` | Reject lúc startup |
| `production` | `sqlite_demo` | Reject lúc startup |
| Giá trị khác | Bất kỳ | Reject lúc build/startup |

Backward compatibility:

- Nếu biến mới chưa tồn tại, hành vi hiện tại không đổi.
- `TRAFFIC_RAG_HISTORY_ENABLED` cũ tiếp tục map sang `supabase/disabled` trong
  production mode.
- Demo phải khai báo rõ `APP_MODE=demo_ip` và `HISTORY_BACKEND=sqlite_demo`.
- Không dùng nhiều boolean rời rạc để tránh tổ hợp nửa demo, nửa production.

## 6. Anonymous identity và quyền riêng tư

### 6.1 Quyết định

| Phương án | Ưu điểm | Rủi ro | Quyết định |
| --- | --- | --- | --- |
| Chỉ IP | Rất đơn giản | Người chung NAT/Wi-Fi thấy lịch sử nhau | Không dùng mặc định |
| Chỉ cookie ngẫu nhiên | Không lộ chéo trong NAT | Không còn đúng yêu cầu “theo IP” | Không chọn |
| IP + cookie thiết bị | Vẫn gắn với mạng/IP, tách browser trong cùng NAT | Đổi mạng/xóa cookie làm mất mapping | **Chọn** |

Pure IP có thể được hỗ trợ sau bằng giá trị explicit `ip_only`, nhưng không được bật
mặc định và phải có owner chấp nhận rủi ro bằng văn bản.

### 6.2 Thuật toán đề xuất

1. Browser gọi `/v1/session` từ exact allowed origin.
2. Backend chỉ nhận `CF-Connecting-IP` khi `request.client.host` là loopback.
3. Chuẩn hóa bằng `ipaddress`:
   - IPv4-mapped IPv6 chuyển về IPv4.
   - IPv4 dùng địa chỉ chuẩn `/32`.
   - IPv6 dùng network prefix `/64` để giảm mất lịch sử do privacy address.
4. Nếu chưa có device cookie hợp lệ, phát 32 random bytes từ CSPRNG, mã hóa base64url
   không padding thành đúng 43 ký tự `[A-Za-z0-9_-]` trong cookie:
   `__Host-traffic_rag_demo_device`.
5. Tạo owner:

```text
owner_hash = HMAC-SHA256(
  TRAFFIC_RAG_DEMO_IDENTITY_SECRET,
  "traffic-rag-demo-owner:v1|" + normalized_network + "|" + device_id
)
```

6. Tạo abuse key độc lập với session/device cookie:

```text
abuse_key = HMAC-SHA256(
  TRAFFIC_RAG_DEMO_IDENTITY_SECRET,
  "traffic-rag-demo-abuse:v1|" + normalized_network
)
```

7. Short-window visitor fuse dùng `abuse_key`, không dùng `session_hash` hay
   `owner_hash`; xóa cookie/tạo session mới không reset được fuse.
8. DB, audit và log chỉ dùng domain-separated HMAC hoặc hash rút gọn của nó. Không ghi
   raw IP, network prefix, device ID hoặc HMAC input.

### 6.3 Cookie/session contract

- Session cookie hiện tại tiếp tục là host-only, `Secure`, `HttpOnly`,
  `SameSite=Lax`, `Path=/`.
- Device cookie cũng dùng các thuộc tính trên.
- Device cookie là opaque CSPRNG token, không cần chứa IP hay payload. Token sai
  charset/length, oversize hoặc không hợp lệ bị bỏ qua và thay bằng token mới.
- Session lifetime vẫn ngắn để bảo vệ request/SSE.
- Device cookie và history TTL mặc định 7 ngày.
- `/v1/session` tiếp tục yêu cầu exact Origin và Turnstile ở MVP.
- Trong demo, app không gửi tham số `remoteip` thô sang Turnstile Siteverify; production
  behavior hiện tại giữ nguyên. Cloudflare vẫn xử lý địa chỉ mạng ở edge/Tunnel và
  điều này phải được công bố trong privacy notice.
- “Xóa lịch sử demo” hard-delete owner data trước, sau đó rotate device cookie để
  phiên sử dụng tiếp theo có owner mới; abuse fuse theo network vẫn không bị reset.
- “Không login” nghĩa là không cần tài khoản/OAuth, không có nghĩa là bỏ bot/CSRF
  controls.
- Turnstile là gate bắt buộc của public demo. WAF/bot rule không phải lý do để bỏ
  Turnstile vì chúng bảo vệ các lớp khác nhau.

### 6.4 Tối thiểu hóa dữ liệu ở Cloudflare và Vercel

- Security Events và Turnstile analytics có thể hiển thị IP, user-agent, hostname,
  path và quyết định bảo mật. Privacy notice phải nói rõ Cloudflare xử lý metadata này.
- Vercel trực tiếp phục vụ FE nên cũng có thể xử lý request metadata ở CDN/deployment
  logs. Tắt Web Analytics/Speed Insights và Log Drains cho demo trừ khi có privacy
  review riêng; ghi trạng thái, retention và access owner thực tế vào release record.
- Chỉ owner/role vận hành tối thiểu được xem analytics; bật MFA cho tài khoản và ghi
  retention thực tế theo plan vào release record.
- Tắt WAF payload logging. Không bật Logpush cho demo nếu chưa có destination,
  retention, access owner và privacy review riêng.
- Không đưa prompt/chat, raw IP, device ID, owner/abuse HMAC, Turnstile token, `cData`,
  Access JWT, cookie, query-string nhạy cảm hoặc request/response body vào custom field,
  header debug, log hay evidence screenshot.
- Evidence chỉ lưu rule ID, expression, action, timestamp, Ray ID đã kiểm soát và kết
  quả smoke; redact visitor metadata không cần thiết.

### 6.5 Fail-closed rules

- Thiếu hoặc sai `CF-Connecting-IP` trên public demo: không cho truy cập history/ask.
- Peer không phải loopback: bỏ qua CF header và reject demo identity.
- Không bao giờ tin `X-Forwarded-For`.
- Uvicorn demo chạy với `--no-proxy-headers` để client peer không bị rewrite trước
  trust check.
- Local smoke chỉ được tự truyền `CF-Connecting-IP` khi gọi origin qua loopback.
- Không có fallback “lấy IP bất kỳ từ request header” trong production environment.
- Identity secret tối thiểu 32 bytes, nằm ngoài repo, permission `0600`.
- Rotate identity secret sẽ làm owner mapping cũ không truy cập được. Rotation cần
  được xem như xóa logical history hoặc phải có migration chủ động.

### 6.6 Nội dung cảnh báo trên FE

Hiển thị ngắn gọn, không dùng thuật ngữ kỹ thuật:

> Đây là bản demo công khai. Lịch sử được giữ tối đa 7 ngày theo mạng và trình duyệt
> hiện tại. Đổi Wi-Fi/4G, dùng VPN hoặc xóa cookie có thể làm lịch sử không còn hiển
> thị. Vercel và Cloudflare xử lý metadata mạng để phân phối và bảo vệ dịch vụ. Không
> nhập dữ liệu cá nhân hoặc thông tin nhạy cảm.

Phải có nút **Xóa lịch sử demo**.

## 7. Định nghĩa “không giới hạn chat”

Public demo không hiển thị hoặc áp:

- `questions_per_day` của gói Free;
- `user:questions_daily`;
- `session:daily`;
- giới hạn số câu do commercial entitlement;
- paywall/nâng cấp gói;
- quota tạo conversation theo account.

Vẫn giữ:

- một request đang chạy trên mỗi tab FE;
- body/context size cap;
- owner soft burst, network hard abuse fuse và pre-Siteverify session-attempt fuse;
- history owner/network buckets và SSE network/global concurrency;
- global RPM/daily cap;
- project RPM/daily cap;
- Gemini concurrency;
- queue capacity và queue timeout;
- provider daily budget, provider circuit breaker;
- request timeout, SSE limit;
- Cloudflare WAF/rate rule và emergency kill switch.

Nội dung UI/release note phải dùng câu:

> Không giới hạn số câu theo tài khoản hoặc theo ngày trong phạm vi demo; hệ thống có
> thể tạm giới hạn khi quá tải hoặc chạm ngân sách an toàn.

Không dùng chữ “vô hạn tuyệt đối”. Việc bỏ mọi global/provider limit có thể làm cháy
API key và khiến laptop local bị quá tải.

Mặc định đề xuất:

| Guardrail | Giá trị khởi điểm | Ghi chú |
| --- | ---: | --- |
| Owner ask burst | 12 request/phút | Key bằng HMAC(network + device), UX mềm |
| Network ask fuse | 30 request/phút | Key bằng HMAC(network), không reset bằng cookie |
| Session attempts | 30 request/5 phút/network | Increment trước Siteverify |
| History read/mutation | 120/30 request/phút/owner | Network fuse tương ứng 240/60 |
| SSE concurrency | 1/session, 8/network, 40/global | Slot release mọi terminal path |
| Uvicorn workers | 1 | Bắt buộc với state/queue hiện tại |
| Queue capacity | 40 | Giữ hiện trạng |
| Gemini concurrency | 8 | Giảm nếu laptop thiếu RAM/CPU |
| Provider daily request budget | 400 | Chỉnh sau khi đo chi phí |
| History TTL | 7 ngày | Có thể giảm còn 24–72 giờ |

`global/project/provider` phải được map từ env thật và có test; không chỉ tồn tại trong
template.

## 8. Thiết kế backend

### 8.1 Config model

Thêm vào `ProductionConfig` hoặc một nested typed profile:

```text
app_mode: production | demo_ip
history_backend: disabled | supabase | sqlite_demo
demo_identity_mode: ip_plus_cookie | ip_only
demo_history_path
demo_history_ttl_seconds
demo_device_cookie_name
demo_device_cookie_lifetime_seconds
demo_identity_secret_env
demo_ipv6_prefix_length
demo_owner_rpm
demo_network_rpm
demo_session_attempts_per_5m
demo_history_read_rpm
demo_history_mutation_rpm
demo_network_history_read_rpm
demo_network_history_mutation_rpm
demo_network_sse_concurrency
global_sse_concurrency
```

Validation:

- Default là `production`.
- `demo_ip` bắt buộc `sqlite_demo`.
- Demo history path phải khác `runtime.sqlite3`.
- Demo public vẫn bắt buộc exact HTTPS origin, ba hostname phân biệt, bind loopback,
  một worker, direct Python và HTTP2 Tunnel.
- Port/Supervisor validation là ma trận bắt buộc:

| App mode | Bind | Supervisor contract |
| --- | --- | --- |
| `production` | đúng `127.0.0.1:8000` | `supervisor_daytona_entrypoint` |
| `demo_ip` | đúng `127.0.0.1:8010` | `supervisor_demo_entrypoint` |

- Production không được dùng port/profile demo và demo không được dùng
  port/Supervisor production.
- Demo bắt buộc session secret, Turnstile secret, identity secret và chat encryption
  key.
- Ops route tiếp tục bắt buộc Cloudflare Access nếu được expose.
- Demo không bắt Supabase URL/JWKS/service-role.
- Production/Supabase validation hiện tại không bị nới.

File tác động:

- `traffic_rag/config.py`
- `traffic_rag/deploy_check.py`
- `config/env-templates/demo-local.env.template` mới
- tests config/deploy-check

### 8.2 Principal boundary

Không sửa `require_user_principal()` thành anonymous toàn cục vì account, promotion và
billing vẫn phải là Supabase-only.

Tạo hai boundary riêng:

- `require_account_principal()` → Supabase principal, chỉ dùng account/commercial.
- `require_history_principal(request, cookies)` → Supabase principal trong production
  hoặc demo visitor principal trong `demo_ip`.

Model trung lập đề xuất:

```text
HistoryPrincipal
  owner_id: str
  kind: supabase_user | demo_ip_cookie
```

Các route history và ask dùng `HistoryPrincipal`. Account/billing không bao giờ nhận
demo principal.

File tác động:

- `traffic_rag/api/app.py`
- `traffic_rag/auth/security.py`
- `traffic_rag/auth/demo_identity.py` mới

### 8.3 History repository port

Tách interface khỏi concrete Supabase repository:

```text
ChatHistoryPort
  list_conversations
  get_conversation
  list_messages
  begin_ask
  append_message
  rename_conversation
  delete_conversation
  purge_expired
```

Implementations:

- `SupabaseChatHistoryRepository`: hành vi hiện tại.
- `SQLiteDemoChatHistoryRepository`: demo-only.

Không sửa Supabase migration để chứa anonymous owner.

File tác động:

- `traffic_rag/repositories/chat_history.py`
- `traffic_rag/repositories/demo_chat_history.py` mới
- `traffic_rag/repositories/protocols.py` hoặc protocol colocated

### 8.4 SQLite demo DB

Đường dẫn:

```text
/home/tuan/traffic-rag-demo/state/demo-history.sqlite3
```

DB riêng giúp:

- không phá privacy invariant của operational `runtime.sqlite3`;
- xóa toàn bộ demo history dễ dàng;
- migration/backup/restore độc lập;
- rollback code không ghi đè DB cũ;
- tránh Supabase dependency.

Schema đề xuất:

```sql
demo_schema_migrations(
  version INTEGER PRIMARY KEY,
  applied_at TEXT NOT NULL
);

demo_conversations(
  conversation_id TEXT PRIMARY KEY,
  owner_hash TEXT NOT NULL,
  title_ciphertext TEXT NOT NULL,
  title_key_version INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  deleted_at TEXT,
  UNIQUE(owner_hash, conversation_id)
);

demo_messages(
  message_id TEXT PRIMARY KEY,
  owner_hash TEXT NOT NULL,
  conversation_id TEXT NOT NULL,
  request_id TEXT,
  role TEXT NOT NULL,
  content_ciphertext TEXT NOT NULL,
  content_key_version INTEGER NOT NULL,
  status TEXT NOT NULL,
  model_id TEXT,
  task_role TEXT,
  source_verdict TEXT,
  citation_ids_json TEXT NOT NULL,
  sequence_number INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  FOREIGN KEY(owner_hash, conversation_id)
    REFERENCES demo_conversations(owner_hash, conversation_id)
);

demo_chat_idempotency(
  owner_hash TEXT NOT NULL,
  idempotency_hash TEXT NOT NULL,
  conversation_id TEXT NOT NULL,
  message_id TEXT NOT NULL,
  request_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  PRIMARY KEY(owner_hash, idempotency_hash)
);
```

Indexes:

- conversations `(owner_hash, updated_at DESC)`;
- messages `(owner_hash, conversation_id, sequence_number)`;
- messages/conversations/idempotency `(expires_at)`.

Storage rules:

- SQLite WAL, foreign keys on, `busy_timeout`, transaction cho first-message và
  idempotency.
- File/parent directory permission `0600/0700`.
- Message content dùng `ContentCipher`.
- AAD message:
  `owner_hash:conversation_id:message_id:role`.
- Title cũng mã hóa; AAD:
  `owner_hash:conversation_id:title`.
- Idempotency key chỉ lưu hash, không lưu raw client key.
- Delete của người dùng hard-delete messages/idempotency/conversation trong một
  transaction.
- Cleanup hard-delete dữ liệu hết TTL.
- Không log content, ciphertext, raw IP, device ID hoặc full owner hash.
- Sai/mất encryption key phải fail closed, không trả ciphertext ra client.
- Repository async không được block event loop: dùng async SQLite driver hoặc
  `asyncio.to_thread` quanh transaction có lock/busy-timeout rõ ràng.

### 8.5 Endpoint behavior

#### `POST /v1/session`

- Production mode: giữ nguyên.
- Demo:
  - exact Origin;
  - Turnstile;
  - xác minh trusted Cloudflare IP;
  - phát technical session cookie + CSRF token;
  - phát/refresh device cookie;
  - không tạo tài khoản.

#### `POST /v1/ask`

- Demo bắt buộc valid session + CSRF + demo identity.
- Không nhận Bearer token.
- Không nhận client-built history context khi server history đang bật.
- Conversation mới/follow-up dùng SQLite demo repository.
- Idempotency bắt buộc.
- Recent context load từ encrypted local messages.
- Bỏ plan/user/session daily quota; giữ safety layers.

#### History GET

- `GET /v1/conversations`
- `GET /v1/conversations/{id}/messages`

Hai route dùng current demo identity và technical session. Owner khác nhận 404/empty,
không được phân biệt “ID có tồn tại nhưng không thuộc owner”.

#### History mutations

- `PATCH /v1/conversations/{id}`
- `DELETE /v1/conversations/{id}`
- `DELETE /v1/conversations` mới để phục vụ “Xóa lịch sử demo”.

Tất cả mutation bắt exact Origin, valid session và CSRF. Không chỉ dựa vào IP.

#### Account/commercial

- `/v1/account/*`, promotion, checkout vẫn Supabase-only.
- FE demo không gọi/render các route này.
- Không tạo free-plan record giả cho IP owner.

#### Feedback/analytics/memory/clarification

MVP:

- Citation giữ nguyên.
- Feedback chỉ dùng safe SQLite session/request path hoặc ẩn control không hỗ trợ.
- Không gửi demo owner vào Supabase analytics/retry.
- Durable memory compaction, Supabase clarification repository và long-term memory
  tắt trong demo.
- Recent context từ local history vẫn phải hoạt động.

### 8.6 Cleanup và observability

- Cleanup mỗi 5 phút hoặc theo loop hiện có.
- Metrics/counters:
  - active demo conversations;
  - DB size;
  - cleanup deleted rows;
  - history read/write failure;
  - anonymous asks allowed/rejected tách theo owner soft bucket, network hard fuse,
    global/project/provider gate;
  - session attempts rejected trước Siteverify;
  - history read/mutation rejects và SSE concurrent slots theo safe hashed scope;
  - queue depth;
  - provider budget remaining;
  - tunnel/API readiness.
- Owner ask counter dùng `owner_hash`; network ask/session/history/SSE counter dùng
  `abuse_key` HMAC(network), không dùng technical session. Metrics không xuất full hash.
- Audit chỉ ghi event code và hashed actor.
- Alert khi:
  - DB gần đầy;
  - cleanup liên tục lỗi;
  - encryption/decryption lỗi;
  - provider budget còn dưới ngưỡng;
  - API/tunnel down;
  - 429/5xx tăng bất thường.

## 9. Thiết kế frontend

### 9.1 Runtime mode

Tạo `frontend/src/lib/runtimeMode.ts`:

```text
VITE_TRAFFIC_RAG_APP_MODE=production | demo_ip
```

- Default `production`.
- Giá trị lạ fail build/startup.
- Không dùng `VITE_DEV_AUTH_BYPASS`.
- Không set Supabase bearer giả.

### 9.2 State model

Tách các khái niệm:

```text
authenticatedAccount
serverHistoryAvailable
commercialFeaturesEnabled
technicalSessionReady
```

Trong demo:

- `authenticatedAccount=false`;
- `serverHistoryAvailable=true` sau khi technical session sẵn sàng;
- `commercialFeaturesEnabled=false`;
- `technicalSessionReady` phụ thuộc `/v1/session`.

Không dùng `authenticated=true` giả vì sẽ vô tình bật account/upgrade/Supabase APIs.

### 9.3 Routing/UI

Trong demo:

- `/`, `/login`, `/history` chuyển sang `/chat` hoặc CTA “Bắt đầu demo”.
- `/chat` và `/chat/:id` không có auth gate.
- Không render Google login/logout.
- Sidebar luôn render lịch sử server.
- Không render account plan, upgrade dialog, pricing/promotion/checkout.
- Hiển thị badge “Public Demo”.
- Hiển thị privacy/retention notice.
- Có nút “Xóa lịch sử demo”.
- Deep link đến conversation owner khác trả UX 404 chung.

Production mode giữ nguyên routing/auth tests.

### 9.4 API client

Tạo history header policy theo mode:

- Production: thiếu Supabase token → `authentication_required`.
- Demo GET: `Accept` + `credentials: include`, không Authorization.
- Demo ask/PATCH/DELETE: cookie + CSRF, không Authorization.
- Polling/SSE giữ `credentials: include`.
- Không đổi response mapper nếu backend giữ contract hiện tại.

Startup demo:

1. Tạo/refresh technical session.
2. Chờ cookie + CSRF sẵn sàng.
3. Load conversations.
4. Nếu rỗng, tạo local placeholder thread.
5. First ask để backend tạo UUID conversation thật.

### 9.5 File tác động dự kiến

- `frontend/src/App.tsx`
- `frontend/src/lib/api.ts`
- `frontend/src/lib/auth.ts` hoặc chỉ không import ở demo path
- `frontend/src/lib/runtimeMode.ts` mới
- `frontend/src/components/AuthSurface.tsx`
- component sidebar/history/banner liên quan
- `frontend/src/App.routes.test.tsx`
- `frontend/src/App.contract.test.tsx`
- `frontend/src/lib/api.test.ts`
- `frontend/src/lib/runtimeMode.test.ts` mới
- E2E demo mới

## 10. Deployment profile local production-like

### 10.1 Layout WSL

```text
/home/tuan/traffic-rag-demo/
  app/
    releases/<release-id>/
    current -> releases/<release-id>
    previous -> releases/<previous-id>
  corpus/
    releases/<corpus-release-id>/
    current -> releases/<corpus-release-id>
  venv/
  secrets/demo.env
  state/runtime.sqlite3
  state/demo-history.sqlite3
  logs/
  supervisor/
  cloudflared/
  tmp/
```

Không tái sử dụng:

- `/home/tuan/traffic-rag-local`;
- production env;
- production runtime/history DB;
- production Tunnel credentials;
- production Supervisor socket/program names.

### 10.2 Deployment assets mới

Tạo:

```text
deploy/demo-local/
  README.md
  prepare-layout.sh
  bootstrap-runtime.sh
  preflight.sh
  start.sh
  smoke.sh
  test-supervisor-restart.sh
  rollback-app.sh
  run-api.sh
  supervisord.conf
  cloudflared-config.example.yml
  promote-current-workspace.ps1
```

Không sửa/xóa `deploy/daytona/` và `deploy/local-production-like/` ngoài thay đổi dùng
chung đã được review riêng.

Promotion flow bắt buộc:

1. Stage release mới vào `app/releases/<release-id>`.
2. Cài wheel/dependencies vào venv.
3. Chạy preflight trên target release trước khi đổi symlink.
4. Ghi `previous`.
5. Atomic switch `current`.
6. Restart API.
7. Local smoke.
8. Public smoke.
9. Nếu fail, tự chuyển về `previous`, restart và smoke lại.

### 10.3 Supervisor

Program names:

- `traffic-rag-demo-api`
- `traffic-rag-demo-tunnel`
- optional `traffic-rag-demo-cleanup`

Supervisor phải chạy đúng release qua symlink hiện hành:

```ini
[program:traffic-rag-demo-api]
directory=/home/tuan/traffic-rag-demo/app/current
command=/home/tuan/traffic-rag-demo/app/current/deploy/demo-local/run-api.sh
autostart=true
autorestart=true
```

`run-api.sh` phải:

1. export các biến khi source
   `/home/tuan/traffic-rag-demo/secrets/demo.env` mà không in secret;
2. ngừng auto-export sau khi source;
3. `exec` Uvicorn từ venv tuyệt đối với
   `traffic_rag.api.main:app --host 127.0.0.1 --port 8010 --workers 1
   --no-proxy-headers`.

Wrapper và secret file lần lượt dùng permission tối đa `0750` và `0600`.

Supervisor settings:

- `autostart=true`;
- `autorestart=true`;
- stop signal/timeout rõ ràng;
- stdout/stderr log rotation 10 MB × 3;
- environment đọc từ secret file, không nhét secret vào config committed;
- dùng binary cloudflared thực tế hoặc path được detect/config:
  `/home/tuan/.local/bin/cloudflared`.
- Sau khi cài hoặc đổi Supervisor config:

```bash
supervisorctl -c /home/tuan/traffic-rag-demo/supervisor/supervisord.conf reread
supervisorctl -c /home/tuan/traffic-rag-demo/supervisor/supervisord.conf update
```

- Sau atomic switch `app/current`, luôn restart
  `traffic-rag-demo-api`; process mới phải resolve lại working directory/symlink trước
  local và public smoke.

Debug:

- Public stable process luôn ở 8010 dưới Supervisor.
- Debug reload dùng port 8011, chỉ loopback:

```bash
uvicorn traffic_rag.api.main:app \
  --host 127.0.0.1 \
  --port 8011 \
  --reload \
  --no-proxy-headers
```

- Không chạy `--reload` trực tiếp trên public origin 8010.

### 10.4 Cloudflare Tunnel

- MVP chọn **locally-managed named tunnel** riêng cho demo; không trộn với
  remotely-managed token mode trong cùng runbook.
- Config cố định tại
  `/home/tuan/traffic-rag-demo/cloudflared/config.yml`.
- Chỉ dùng tunnel-scoped credential JSON; không đặt account-wide `cert.pem` trong
  runtime demo. Remote-managed tunnel là decision/migration riêng có API evidence riêng.
- Credentials/config nằm ngoài repo, permission `0600`; không in token trong
  Supervisor config/log/process command.
- Pin phiên bản `cloudflared`, ghi checksum và nguồn binary; upgrade là thay đổi release
  có smoke/rollback, không tự lấy `latest`.
- Protocol `http2`.
- Ingress:

```yaml
tunnel: <demo-tunnel-uuid>
credentials-file: /home/tuan/traffic-rag-demo/cloudflared/<demo-tunnel-uuid>.json
protocol: http2

ingress:
  - hostname: apihoidapgiaothong.pqt69.site
    service: http://127.0.0.1:8010
  - hostname: opshoidapgiaothong.pqt69.site
    service: http://127.0.0.1:8010
  - service: http_status:404
```

- Public Demo MVP bắt buộc cấu hình Cloudflare Access thật cho ops hostname trước khi
  bật ingress. Không có chế độ placeholder hoặc public ops trần.
- Trước restart connector, chạy:

```bash
cloudflared --config=/home/tuan/traffic-rag-demo/cloudflared/config.yml \
  tunnel ingress validate
cloudflared --config=/home/tuan/traffic-rag-demo/cloudflared/config.yml \
  tunnel ingress rule https://apihoidapgiaothong.pqt69.site/v1/session
cloudflared --config=/home/tuan/traffic-rag-demo/cloudflared/config.yml \
  tunnel ingress rule https://opshoidapgiaothong.pqt69.site/ops/health
cloudflared --config=/home/tuan/traffic-rag-demo/cloudflared/config.yml \
  tunnel ingress rule https://unknown.example.test/
```

- Hai hostname đầu phải match đúng service 8010; hostname lạ phải match catch-all 404.
- Tạo Access application/policy và xác minh deny trước, sau đó mới publish DNS/ingress
  ops. API hostname không được nhận `/ops/*`; ops hostname chỉ dùng `/ops/*` và exact
  health contract do app cho phép.
- Access policy: exact demo ops hostname, `Allow` đúng owner email, bắt buộc MFA qua
  IdP/Access, session tối đa 8 giờ, không có `Bypass`/`Everyone`. Nếu IdP hiện tại
  không enforce được MFA thì không public ops hostname.
- Origin vẫn xác minh `Cf-Access-Jwt-Assertion` thay vì chỉ tin Access cookie:
  `alg=RS256`, JWKS/kid, exact issuer, audience, `exp`, `nbf`, `iat` và owner email.
  Reject missing/wrong/expired/future token và reject ops token trên API hostname.
- Supervisor chạy `cloudflared --config=<exact-demo-config> tunnel run`; không dựa vào
  config mặc định trong `$HOME`.
- Ghi Tunnel ID, config source `local`, credential type, `cloudflared --version`,
  checksum, Access
  application/audience/policy ID, session duration, owner và ngày rotate vào release
  record.
- FE hostname trỏ Vercel, không route qua local Tunnel.
- Kill tunnel là thao tác cắt public exposure nhanh nhất.

### 10.5 WSL autostart

WSL/laptop không phải VPS thật:

- laptop sleep/off → demo down;
- Windows reboot → WSL/Supervisor/Tunnel có thể chưa tự chạy;
- đổi mạng → Tunnel reconnect;
- mất điện/mạng → Cloudflare 1033.

Tạo Windows Task Scheduler task “At logon” chạy hidden:

```text
wsl.exe -d <Ubuntu-distro> -- bash -lc \
  '/home/tuan/traffic-rag-demo/app/current/deploy/demo-local/start.sh'
```

Sau đó phải thực hiện reboot/logon drill. Nếu cần uptime thật, bước sau mới chuyển cùng
artifact/profile lên VPS Linux.

## 11. Environment contract

Backend demo env template tối thiểu:

```dotenv
TRAFFIC_RAG_ENV=production
TRAFFIC_RAG_APP_MODE=demo_ip
TRAFFIC_RAG_HISTORY_BACKEND=sqlite_demo
TRAFFIC_RAG_DEMO_IDENTITY_MODE=ip_plus_cookie

TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site
TRAFFIC_RAG_API_HOST=apihoidapgiaothong.pqt69.site
TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site
TRAFFIC_RAG_ALLOWED_ORIGIN=https://hoidapgiaothong.pqt69.site

TRAFFIC_RAG_ROOT=/home/tuan/traffic-rag-demo
TRAFFIC_RAG_CORPUS_DIR=/home/tuan/traffic-rag-demo/corpus/current
TRAFFIC_RAG_SQLITE_PATH=/home/tuan/traffic-rag-demo/state/runtime.sqlite3
TRAFFIC_RAG_DEMO_HISTORY_PATH=/home/tuan/traffic-rag-demo/state/demo-history.sqlite3

TRAFFIC_RAG_BIND_HOST=127.0.0.1
TRAFFIC_RAG_BIND_PORT=8010
TRAFFIC_RAG_UVICORN_WORKERS=1
TRAFFIC_RAG_DEPLOYMENT_RUNTIME=direct_python
TRAFFIC_RAG_PROCESS_SUPERVISOR=supervisor_demo_entrypoint
TRAFFIC_RAG_CLOUDFLARED_PROTOCOL=http2

TRAFFIC_RAG_DEMO_HISTORY_TTL_SECONDS=604800
TRAFFIC_RAG_DEMO_DEVICE_COOKIE_LIFETIME_SECONDS=604800
TRAFFIC_RAG_DEMO_OWNER_RPM=12
TRAFFIC_RAG_DEMO_NETWORK_RPM=30
TRAFFIC_RAG_DEMO_SESSION_ATTEMPTS_PER_5M=30
TRAFFIC_RAG_DEMO_HISTORY_READ_RPM=120
TRAFFIC_RAG_DEMO_HISTORY_MUTATION_RPM=30
TRAFFIC_RAG_DEMO_NETWORK_HISTORY_READ_RPM=240
TRAFFIC_RAG_DEMO_NETWORK_HISTORY_MUTATION_RPM=60
TRAFFIC_RAG_DEMO_NETWORK_SSE_CONCURRENCY=8
TRAFFIC_RAG_GLOBAL_SSE_CONCURRENCY=40
TRAFFIC_RAG_GLOBAL_RPM=60
TRAFFIC_RAG_GLOBAL_DAILY_LIMIT=4000
TRAFFIC_RAG_PER_PROJECT_RPM=45
TRAFFIC_RAG_PER_PROJECT_DAILY_LIMIT=400
TRAFFIC_RAG_PROVIDER_DAILY_REQUEST_BUDGET=400

TRAFFIC_RAG_SESSION_SECRET=<secret>
TRAFFIC_RAG_DEMO_IDENTITY_SECRET=<secret>
TRAFFIC_RAG_CHAT_ENCRYPTION_KEY=<base64-32-byte-key>
TRAFFIC_RAG_TURNSTILE_SECRET=<secret>
GEMINI_API_KEYS=<secret>

TRAFFIC_RAG_CF_ACCESS_ISSUER=<ops-access-issuer>
TRAFFIC_RAG_CF_ACCESS_AUDIENCE=<ops-access-audience>
TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL=<owner-email>
TRAFFIC_RAG_CF_ACCESS_JWKS_URL=<ops-access-jwks>
```

Các giá trị Cloudflare Access trên phải là credential/URL thật và pass preflight;
không được để placeholder khi `TRAFFIC_RAG_ENV=production`.

Threshold hierarchy khởi điểm là owner ask `12` < network ask `30` < project `45` <
global `60` RPM. Provider/project value cuối cùng không được vượt quota thật của Gemini.
Load test phải có ít nhất hai network giả lập hoạt động đồng thời và ghi toàn bộ
threshold/window algorithm vào release record; nếu quota provider thấp hơn thì hạ các
tầng phía trên theo cùng thứ tự.

Không cần trong demo:

- Supabase URL/JWKS/service-role;
- OAuth redirect config;
- billing provider credentials.

Frontend Vercel env:

```dotenv
VITE_TRAFFIC_RAG_APP_MODE=demo_ip
VITE_TRAFFIC_RAG_API_BASE=https://apihoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_MOCK=false
VITE_TURNSTILE_SITE_KEY=<public-site-key>
VITE_GA4_ENABLED=false
```

Không set cho demo build:

- `VITE_DEV_AUTH_BYPASS`;
- `VITE_SUPABASE_URL`;
- `VITE_SUPABASE_PUBLISHABLE_KEY`.

Mọi biến `VITE_*` đều public. Không đưa Gemini key, service-role, session secret,
identity secret, encryption key hoặc Turnstile secret lên Vercel.

## 12. Kế hoạch thực hiện theo phase

### M0 — Freeze và cách ly

- [ ] Ghi lại `git status --short`, current branch và base SHA.
- [ ] Xác nhận chỉ stage file thuộc chiến dịch demo.
- [ ] Nếu cần cách ly tuyệt đối, commit/chuyển WIP hiện tại theo owner quyết định rồi
      tạo clean worktree cho `demo/no-auth-ip-history`.
- [ ] Chốt ba demo hostnames.
- [ ] Chốt retention mặc định 7 ngày.
- [ ] Chốt identity mặc định `ip_plus_cookie`.
- [ ] Chốt port 8010 và WSL root riêng.
- [ ] Chốt global/provider budget.
- [ ] Cấu hình Cloudflare Access thật cho demo ops hostname; không dùng placeholder.
- [ ] Inventory Cloudflare plan và số managed/rate/bot rules thực dùng được; chọn đúng
      fallback trong ma trận mục 4.4.
- [ ] Chốt Cloudflare WAF/rate-rule threshold, analytics retention và owner chịu trách
      nhiệm.
- [ ] Ghi rollback SHA của FE/BE production hiện tại.

Exit gate: không còn placeholder ảnh hưởng kiến trúc; demo và production có tài
nguyên tách biệt.

### M1 — Typed demo profile và config validation

- [ ] Thêm enum app mode FE/BE, default production.
- [ ] Thêm history backend enum.
- [ ] Giữ compatibility cho `TRAFFIC_RAG_HISTORY_ENABLED`.
- [ ] Map đầy đủ RPM/daily/provider env.
- [ ] Enforce ma trận port/Supervisor: production `8000/daytona`, demo
      `8010/demo_entrypoint`; reject mọi cặp chéo.
- [ ] Tạo `demo-local.env.template`.
- [ ] Thêm demo-aware preflight/deploy-check.
- [ ] Test invalid/mixed config fail closed.
- [ ] Test production defaults không đổi.

Exit gate: demo config load được; production regression tests pass.

### M2 — Trusted IP + anonymous technical session

- [ ] Implement `DemoIpIdentityResolver`.
- [ ] Canonicalize IPv4, IPv4-mapped IPv6 và IPv6 `/64`.
- [ ] Chỉ trust CF header từ loopback.
- [ ] Tạo domain-separated owner HMAC và network-only abuse HMAC bằng secret tối thiểu
      32 bytes.
- [ ] Phát opaque 32-byte CSPRNG device cookie; validate chặt length/charset và thay
      token invalid/oversize.
- [ ] Giữ exact Origin, CSRF và Turnstile.
- [ ] Không gửi `remoteip` từ app sang Turnstile Siteverify trong demo; production giữ
      nguyên.
- [ ] Không log raw IP/device ID.
- [ ] Uvicorn command có `--no-proxy-headers`.

Exit gate: same IP+device ổn định; khác IP/device bị tách; spoofed header bị reject;
xóa cookie/tạo session mới không reset visitor burst fuse.

### M3 — Encrypted local history

- [ ] Tạo repository protocol.
- [ ] Giữ Supabase implementation tương thích.
- [ ] Tạo DB/repository SQLite demo riêng.
- [ ] Implement schema migration, index, WAL, FK, busy timeout.
- [ ] Mã hóa title và message.
- [ ] Implement atomic idempotent first ask.
- [ ] Implement append/list/get/rename/delete/clear-all.
- [ ] Implement TTL cleanup.
- [ ] Test restart persistence và wrong-key fail closed.

Exit gate: history đủ CRUD, không raw content/IP trong DB/log.

### M4 — Wire API và quota semantics

- [ ] Tách account principal khỏi history principal.
- [ ] Wire `/v1/ask` vào demo principal/repository.
- [ ] Wire list/messages/rename/delete/clear history.
- [ ] Load server recent context từ local history.
- [ ] Bỏ plan/user/session daily quota trong demo.
- [ ] Thêm atomic pre-Siteverify network limiter cho `/v1/session`.
- [ ] Thêm atomic owner soft bucket và network hard fuse ở ask admission trước
      queue/provider; counter bền qua restart và lỗi storage fail closed.
- [ ] History owner/network buckets và SSE session/network/global concurrency không
      tiêu thụ ask bucket; release slot trên mọi terminal path.
- [ ] Enforce hierarchy owner < network < project < global và load-test ít nhất hai
      network đồng thời theo provider quota thật.
- [ ] Trả stable JSON `429` + `Retry-After`; giữ toàn bộ system/provider fuses.
- [ ] Tắt/không wire Supabase analytics/memory/clarification repositories.
- [ ] Giữ citations.
- [ ] Chọn safe feedback path hoặc ẩn feedback control.

Exit gate: hơn 20 câu bằng provider stub không bị plan/daily 429; global/queue/provider
gate vẫn reject đúng.

### M5 — FE public demo mode

- [ ] Tạo `runtimeMode.ts`.
- [ ] Không probe Supabase trong demo.
- [ ] Không set bearer giả.
- [ ] Render Turnstile Managed ngay khi SPA demo khởi động với
      `execution=render`, `appearance=interaction-only`, action `chat_session`.
- [ ] Auto bootstrap technical session chỉ sau Turnstile token.
- [ ] Disable composer/history/API-cost controls trước khi session ready.
- [ ] Reset/retry widget khi token lỗi, timeout hoặc hết hạn; không fail open khi script
      hay sitekey thiếu.
- [ ] Sau mọi session failure/mất kết nối phải discard token; session expiry/revoke
      khóa protected UI và yêu cầu Turnstile token mới.
- [ ] Chuẩn hóa UX cho app/edge `403`/`429`/`1015`, HTML/opaque/CORS failure: giữ
      draft, không auto-loop, hiển thị retry an toàn và `Retry-After` nếu đọc được.
- [ ] Cho truy cập `/chat` và deep links khi không login.
- [ ] Load history không Authorization, vẫn dùng credentials.
- [ ] Rename/delete/ask gửi CSRF.
- [ ] Ẩn login/logout/account/upgrade/paywall.
- [ ] Hiển thị demo/privacy/retention banner.
- [ ] Thêm “Xóa lịch sử demo”.
- [ ] Thêm CSP, HSTS, no-sniff, referrer và permissions headers trong
      `frontend/vercel.json`.
- [ ] Giữ production auth behavior bằng regression tests.

Exit gate: browser profile mới chat được từ đầu đến cuối mà không thấy màn hình login.

### M6 — Deployment assets

- [ ] Tạo `deploy/demo-local/`.
- [ ] Tạo layout WSL riêng.
- [ ] Tạo venv và cài artifact reproducible.
- [ ] Copy/validate corpus release.
- [ ] Tạo secret env ngoài repo, mode `0600`.
- [ ] Tạo Supervisor config API/Tunnel riêng.
- [ ] Supervisor có exact `directory`, `run-api.sh` source env an toàn và
      `reread/update/restart` procedure.
- [ ] Dùng đúng cloudflared binary path.
- [ ] Tạo named demo Tunnel.
- [ ] Dùng locally-managed tunnel + tunnel-scoped JSON; không dùng remote token mode và
      không copy account `cert.pem` vào runtime.
- [ ] Pin `cloudflared` version/checksum và ghi procedure rotate/rollback.
- [ ] Tạo Access app/policy owner-only, MFA và deny smoke trước khi publish ops ingress.
- [ ] Mọi run/validate/rule-match truyền exact
      `/home/tuan/traffic-rag-demo/cloudflared/config.yml`; smoke API, ops và catch-all
      404.
- [ ] Xác minh Tunnel là outbound-only; Windows Firewall/LAN không expose port 8010.
- [ ] Tạo atomic promote + automatic rollback.
- [ ] Tạo local/public smoke scripts.
- [ ] Tạo Windows Task Scheduler startup.

Exit gate: kill/restart API và Tunnel đều được Supervisor khôi phục.

### M7 — Vercel demo

- [ ] Tạo Vercel project demo riêng hoặc project có production branch
      `demo/no-auth-ip-history`; ưu tiên project riêng.
- [ ] Root Directory `frontend`.
- [ ] Install `npm ci`.
- [ ] Build `npm run build`.
- [ ] Output `dist`.
- [ ] Set đúng demo public env.
- [ ] Không set Supabase/secret env.
- [ ] Push các commit đã review của nhánh demo lên remote; không đẩy WIP ngoài phạm vi.
- [ ] Cấu hình Turnstile allowed hostname cho custom demo domain.
- [ ] Cấu hình Cloudflare Access policy cho ops và lưu policy/audience evidence.
- [ ] Bật/scope managed ruleset theo exact hostname, giữ default rules, tắt payload
      logging và lưu version/override evidence.
- [ ] Cấu hình rate rule theo khả năng plan/field; Free shared zone không dùng
      path-only demo rule nếu có thể ảnh hưởng production, app limiter vẫn là safety
      authority.
- [ ] Lưu WAF/rate rule ID, expression, threshold và action trong release record.
- [ ] Cho phép `OPTIONS` CORS và public health checks; không trả interstitial challenge
      vào JSON/SSE endpoints.
- [ ] Inventory Cloudflare plan; chỉ bật Bot Fight/Super Bot Fight sau compatibility
      smoke, không phụ thuộc paid bot score.
- [ ] Chạy controlled rate-rule smoke bằng provider stub hoặc endpoint không tốn
      provider budget.
- [ ] Gắn custom demo domain.
- [x] FE DNS record bật Cloudflare proxy trước Vercel.
- [x] Xác minh SSL/DNS; FE có `x-vercel-id` và `Cf-Ray`, API có `Cf-Ray`.
- [ ] Tạo hostname-scoped Managed Challenge trước FE HTML và lưu rule ID; token
      DNS hiện tại không có quyền Rulesets nên cần Dashboard hoặc token phù hợp.
- [ ] Tắt hoặc ghi nhận rõ Vercel Analytics/Speed Insights/Log Drains; lưu retention và
      access owner.
- [ ] Chỉ dùng Vercel preview cho UI/build, không dùng làm cookie acceptance gate.

Exit gate: custom FE domain gọi thẳng custom API domain, không có CORS/cookie error.

### M8 — Test, deploy và rollback drill

- [ ] Chạy full targeted BE tests.
- [ ] Chạy FE lint/test/build.
- [ ] Chạy E2E browser public.
- [ ] Chạy privacy DB/log scan.
- [ ] Review Cloudflare Security Events/Turnstile analytics/Access và Vercel logging
      evidence: không prompt, token, JWT, cookie, body hay custom sensitive field.
- [ ] Chạy process restart drill.
- [ ] Chạy Windows reboot/logon drill.
- [ ] Chạy FE rollback drill.
- [ ] Chạy BE symlink rollback drill.
- [ ] Ghi release record.

Exit gate: tất cả acceptance criteria ở mục 14 pass.

## 13. Test matrix bắt buộc

### 13.1 Backend unit/integration

- [ ] Default app mode là production.
- [ ] Giá trị app/history mode lạ bị reject.
- [ ] Demo không cần Supabase nhưng cần identity/chat/session secrets.
- [ ] Production history vẫn cần Supabase config/JWT.
- [ ] CF IP chỉ được nhận từ loopback.
- [ ] Reject XFF, non-loopback peer, malformed/multiple IP.
- [ ] IPv4/IPv6 canonicalization deterministic.
- [ ] Không raw IP trong DB/log/audit.
- [ ] Demo Turnstile Siteverify payload không có `remoteip`; production regression vẫn
      giữ contract hiện tại.
- [ ] Turnstile reject missing/invalid/expired/replayed token.
- [ ] Turnstile reject wrong `action`, wrong hostname và stale `challenge_ts`.
- [ ] Demo không phát session/CSRF/device cookie trước khi Siteverify pass.
- [ ] Session network limiter increment trước Siteverify; limit/storage failure không
      gọi Siteverify và trả stable `429`/fail closed.
- [ ] Same IP + same device thấy cùng history.
- [ ] Same IP + khác device không thấy chéo history.
- [ ] Khác IP không thấy history.
- [ ] Xóa/thay device cookie hoặc tạo session mới không reset network abuse fuse.
- [ ] Ask increment owner/network counters atomically trước queue/provider; rejected
      admission không gọi Gemini.
- [ ] History read/mutation không tiêu thụ ask bucket; owner/network history thresholds
      reject atomically đúng window.
- [ ] Polling không tiêu thụ ask bucket; SSE enforce 1/session, 8/network, 40/global và
      release slot ở disconnect/timeout/error.
- [ ] Counter sống qua restart; counter storage failure fail closed.
- [ ] Nhiều device cùng NAT và nhiều IPv6 privacy address trong cùng `/64` đạt soft/hard
      threshold dự kiến, không lộ chéo history.
- [ ] Device cookie tamper, wrong length/charset và oversize đều bị thay an toàn.
- [ ] Owner khác đọc UUID có thật vẫn nhận 404.
- [ ] First ask + retry idempotent chỉ tạo một user message.
- [ ] Follow-up load đúng server context.
- [ ] Message order ổn định.
- [ ] Rename/delete/clear-all owner-scoped.
- [ ] TTL purge xóa đúng.
- [ ] Restart API vẫn còn history.
- [ ] Wrong encryption key fail closed.
- [ ] Evil Origin bị 403.
- [ ] Unknown Host bị 404.
- [ ] Session/CSRF mutations được enforce.
- [ ] Hơn 20 ask bằng provider stub không bị plan quota.
- [ ] Global/project/provider/queue guard vẫn hoạt động.
- [ ] Hai network đồng thời chứng minh hierarchy owner < network < project < global;
      không có shared project gate vô tình khóa toàn demo ở owner threshold.
- [ ] Production mode vẫn yêu cầu JWT/Turnstile/Supabase.

Test files mới đề xuất:

- `tests/production/test_demo_ip_identity.py`
- `tests/production/test_demo_ip_history_repository.py`
- `tests/production/test_demo_ip_api.py`

Test files cần cập nhật có chọn lọc:

- `tests/production/test_api_app.py`
- config/deploy-check tests
- storage/privacy tests
- rate-limit/feedback/citation tests

### 13.2 Frontend

- [ ] Runtime mode default production.
- [ ] `demo_ip` hợp lệ; invalid mode fail.
- [ ] Demo không gọi Supabase auth.
- [ ] Demo render Turnstile ở page entry và dùng `interaction-only`.
- [ ] Thiếu sitekey, script load error, failed/expired token đều giữ chat/history bị
      khóa và có retry UX.
- [ ] Session ready mới gọi `loadConversations`.
- [ ] Session expiry/revoke khóa composer/history; token cũ không được reuse và
      Turnstile mới phải pass trước khi tiếp tục.
- [ ] Demo unauth vào thẳng `/chat`.
- [ ] `/login` không render Google login trong demo.
- [ ] History load không Authorization nhưng có credentials.
- [ ] Production thiếu bearer vẫn fail auth.
- [ ] First ask bỏ local thread ID.
- [ ] Follow-up dùng server conversation ID.
- [ ] Rename/delete có CSRF.
- [ ] Deep link owner thread load đúng.
- [ ] Foreign/missing thread có UX 404 an toàn.
- [ ] App JSON `429`, edge `403/429/1015`, HTML, opaque/CORS và 5xx không làm mất
      draft, không tạo retry loop; dùng `Retry-After` khi có.
- [ ] Login/account/upgrade/paywall không xuất hiện.
- [ ] Production routing/auth tests vẫn pass.

### 13.3 Public browser E2E

- [ ] Fresh browser profile mở custom demo domain.
- [ ] Không có login/Google OAuth.
- [ ] Turnstile chạy khi SPA mở; phần lớn human flow không hiện interaction.
- [ ] Forced-failure Turnstile không thể tạo session/load history/ask.
- [ ] Turnstile/session success mới mở composer và history.
- [ ] Hết hạn/revoke session giữa phiên khóa UI; forced retry bằng token cũ fail và
      token mới khôi phục flow.
- [ ] Gửi câu hỏi, nhận progress/SSE và answer.
- [ ] Citation mở được.
- [ ] Refresh vẫn thấy conversation.
- [ ] Deep link conversation hoạt động.
- [ ] Rename hoạt động.
- [ ] Delete một conversation hoạt động.
- [ ] Clear all hoạt động.
- [ ] Browser khác cùng Wi-Fi không thấy chéo khi dùng `ip_plus_cookie`.
- [ ] Đổi Wi-Fi/4G thể hiện đúng behavior đã cảnh báo.
- [ ] Không CORS, cookie, CSP hoặc mixed-content error.
- [ ] Không request nào đi Supabase auth.
- [ ] Không request API bị proxy qua Vercel.
- [ ] FE response có `x-vercel-id`, không `Cf-Ray`; API response có `Cf-Ray`.
- [ ] CSP/security headers có trên custom FE domain và không chặn Turnstile.
- [ ] Controlled edge block/opaque-CORS response có generic retry UX và giữ draft.

### 13.4 Process/operations

- [ ] `GET /health/live` và `GET /health/ready` pass; `HEAD` và method khác bị chặn
      nhất quán ở edge/origin contract.
- [ ] Corpus fingerprint đúng release.
- [ ] Kill API → Supervisor restart.
- [ ] Kill cloudflared → Supervisor restart.
- [ ] API response qua edge có Cloudflare `Ray ID`; connector health ở trạng thái
      healthy.
- [ ] Port 8010 không truy cập được từ LAN hoặc public Internet.
- [ ] Supervisor `directory` trỏ `app/current`, env được nạp và restart chạy đúng
      release SHA sau symlink promotion.
- [ ] DB còn nguyên sau restart.
- [ ] Laptop reboot/logon → stack tự lên.
- [ ] Stop tunnel → public bị cắt.
- [ ] App rollback về `previous` trong tối đa 5 phút.
- [ ] Vercel rollback về known-good deployment.
- [ ] Cloudflare Access chặn ops khi không có owner principal.
- [ ] Access policy evidence chứng minh owner email + MFA, no-Bypass/no-Everyone; nếu
      thiếu MFA thì ops DNS/ingress chưa được publish.
- [ ] Access origin verification reject wrong alg/kid/JWKS/issuer/audience/email,
      expired/future `exp`/`nbf`/`iat`; API hostname reject ops token.
- [ ] `cloudflared` version/checksum đúng, ingress validate/rule-match pass và catch-all
      trả 404.
- [ ] Managed WAF benign JSON smoke pass; harmless security fixture và controlled
      rate-rule smoke trả đúng action, có Ray ID và không gọi Gemini.
- [ ] Negative edge smoke chặn method/path ngoài demo allowlist, `/ops/*` trên API host
      và demo `/v1/*` trên ops host trước handler/provider.
- [ ] Security Events/Vercel logs/evidence không chứa payload, prompt, Turnstile token,
      JWT, cookie hoặc secret/custom identity field.

## 14. Acceptance criteria

Chỉ đánh dấu demo `ready` khi:

1. Người dùng mới vào được chat mà không đăng nhập.
2. Turnstile Managed chạy ở page entry và không có session/history/ask trước
   Siteverify success.
3. Missing/invalid/expired/replayed/wrong-host Turnstile token đều fail closed.
4. Không có Supabase/OAuth request trong demo browser flow.
5. Ask, progress, answer và citations hoạt động.
6. History còn sau refresh và restart API.
7. Different visitor identity không đọc được history của nhau.
8. Không raw IP/plain chat xuất hiện trong SQLite operational DB, demo DB metadata,
   app/local logs, audit hoặc release artifacts. Metadata do Cloudflare/Vercel xử lý
   phải có retention/access policy riêng và được công bố.
9. Chat content/title trong demo DB được mã hóa.
10. Không còn free-plan/daily-account limit trong demo.
11. Global/provider/queue safety gates vẫn pass test.
12. Network visitor fuse không thể bị reset bằng cách xóa cookie/tạo session.
13. Exact Origin, Host, CSRF, Secure/HttpOnly cookies vẫn được enforce.
14. FE custom domain và API custom domain hoạt động không CORS/cookie error.
15. FE CSP/security headers pass và Turnstile vẫn hoạt động.
16. Cloudflare Access và exact host/path/method WAF/rate rules có evidence; positive và
    default-deny negative smoke pass.
17. API chỉ đi qua healthy Tunnel; port 8010 không public/LAN reachable.
18. API/Tunnel được Supervisor tự khởi động lại đúng release/env.
19. FE và BE rollback drill pass.
20. Production mode regression tests pass và default vẫn là production.
21. Demo disclaimer/retention/Vercel + Cloudflare processing/clear-history đã hiển thị.
22. Ask/history/session counters và SSE concurrency đúng scope/order, bền qua restart,
    trả `Retry-After`; multi-network/NAT `/64` tests pass và không có daily/account
    chat quota.
23. Cloudflare plan fallback, managed ruleset/version, payload-logging-off và edge error
    UX có evidence/test.
24. Ops Access là owner-only + MFA, không Bypass; deny smoke và
    RS256/JWKS/claim/host isolation tests pass.
25. Tunnel dùng credential scoped, binary pinned/checksummed và ingress rule validation
    pass trước khi public.
26. FE đi Cloudflare trước Vercel (`Cf-Ray` + `x-vercel-id`); API đi Cloudflare
    Tunnel (`Cf-Ray`); không challenge JSON/SSE/CORS.
27. Session expiry/revoke khóa protected UI; mọi session retry dùng Turnstile token
    mới và lifecycle E2E pass.

## 15. Rollback và incident response

### 15.1 Emergency cut-off

1. Stop `traffic-rag-demo-tunnel`.
2. Giữ nguyên DB để điều tra/khôi phục.
3. Xác nhận API không còn public.
4. Không tắt/xóa production stack.

### 15.2 Backend rollback

1. Ghi lỗi/release ID.
2. Chuyển `app/current` về `app/previous`.
3. Restart `traffic-rag-demo-api`.
4. Chạy local live/ready smoke.
5. Start tunnel.
6. Chạy public smoke.

Không rollback schema bằng cách copy DB cũ đè lên DB mới. Migration phải forward
compatible; snapshot/checkpoint trước migration chỉ dùng cho disaster recovery.

### 15.3 Frontend rollback

1. Mở Vercel Deployments của demo project.
2. Promote known-good deployment.
3. Smoke `/chat`, ask, SSE, citation, refresh history.
4. Nếu contract mismatch, rollback FE và BE theo cặp tương thích.

### 15.4 Secret/data incident

- Lộ identity secret: cắt Tunnel, rotate secret; chấp nhận mapping history cũ mất hoặc
  thực hiện migration có kiểm soát.
- Lộ encryption key: cắt Tunnel, rotate key, xóa/re-encrypt DB theo incident plan.
- Nghi data leak giữa visitors: cắt Tunnel trước, preserve evidence, xóa demo history
  sau khi xác minh scope.
- Disk đầy: cắt write traffic, backup encrypted DB, chạy cleanup, xác minh integrity.

## 16. Release record cần điền

| Field | Value |
| --- | --- |
| Branch | `demo/no-auth-ip-history` |
| Base SHA | `79da83d` |
| FE commit SHA | |
| BE commit SHA | |
| Corpus release/fingerprint | |
| Vercel deployment URL | |
| FE custom domain | |
| FE DNS target / proxy status | `Cloudflare proxied CNAME -> Vercel` |
| FE/API header identity smoke | |
| Vercel analytics / log drain / retention / owner | |
| API custom domain | |
| Tunnel ID | |
| Tunnel config source / credential type / rotation owner | `local / scoped JSON / ...` |
| `cloudflared` version / checksum | |
| Ingress validation result | |
| Cloudflare plan / rate-rule count / expression fields | |
| Cloudflare Access app / policy / audience / session | |
| Access auth method / MFA / no-Bypass / deny smoke | |
| Cloudflare managed ruleset / version / overrides | |
| Cloudflare rate rule ID / expression / action | |
| WAF payload logging | `off` |
| Security Events retention / access owner | |
| Turnstile widget / allowed hostname / action | |
| Turnstile mode / clearance / smoke time | `Managed / no_clearance / ...` |
| WSL distro/root | `/home/tuan/traffic-rag-demo` |
| History schema version | |
| Identity mode | `ip_plus_cookie` |
| Retention | `7 days` |
| App rate/concurrency thresholds + windows | |
| Global/project/provider budget | |
| Smoke result | |
| Restart drill | |
| Rollback drill | |
| Deployer/date | |

## 17. Thứ tự commit đề xuất

Không commit cùng lúc toàn bộ workspace. Chia nhỏ:

1. `docs: add public demo implementation plan`
2. `config: add fail-closed demo app profile`
3. `security: add trusted anonymous demo identity`
4. `history: add encrypted sqlite demo repository`
5. `api: wire anonymous demo history and safety quotas`
6. `frontend: add no-login demo mode`
7. `deploy: add isolated local demo runtime`
8. `test: add demo e2e and rollback gates`

Mỗi commit phải:

- chỉ chứa file đã review;
- chạy targeted tests tương ứng;
- không chứa env/DB/tunnel credential;
- không đổi production default;
- cập nhật Graphify sau code changes.

## 18. Các lưu ý phải giữ trong suốt chiến dịch

1. Branch mới không tự cách ly 113 thay đổi chưa commit đang có.
2. IP không phải danh tính xác thực.
3. Pure IP làm lộ chéo lịch sử trong NAT; mặc định phải là IP + device cookie.
4. Đổi mạng/VPN/IPv6 có thể làm lịch sử không còn hiển thị.
5. Không lưu raw IP; plain SHA của IP cũng không đủ an toàn vì không gian tìm kiếm nhỏ.
6. Không lưu plaintext chat/title.
7. Không dùng Supabase user tables với synthetic IP UUID.
8. Không dùng `VITE_DEV_AUTH_BYPASS` trên Vercel.
9. Không dùng `*.vercel.app` làm acceptance domain cho cookie/history.
10. Không proxy API qua Vercel nếu owner phụ thuộc client IP.
11. Không public ops nếu chưa có Cloudflare Access.
12. Không trust `X-Forwarded-For`.
13. Không chạy public Uvicorn với `--reload`.
14. Không mở port 8010 ra LAN/Internet; chỉ bind loopback.
15. Không bỏ global/provider safety fuse vì yêu cầu “không giới hạn”.
16. Không merge demo defaults vào `main` trước production regression và owner review.
17. Laptop local không có SLA của VPS; sleep/reboot/mất mạng sẽ gây downtime.
18. Demo state/secret/tunnel/domain phải tách khỏi production thật.
19. Tunnel không phải bot detector; Turnstile + Siteverify mới là bot gate trước
    technical session.
20. Full-page Turnstile gate được phép tải như static FE, nhưng workspace/history/
    composer không được render trước session hợp lệ.
21. Không bật WAF payload logging/Logpush hoặc lưu token/JWT/cookie/prompt để đổi lấy
    “evidence”.
22. Không giả định Cloudflare plan có đủ rule; app limiter luôn là safety authority.

## 19. Definition of Done

- [ ] M0–M8 đều đạt exit gate.
- [ ] Acceptance criteria pass đầy đủ.
- [ ] `git diff --cached` chỉ có intended demo files.
- [ ] Không secret/DB/credential trong Git artifact.
- [ ] FE/BE release record hoàn tất.
- [ ] Runbook start/stop/log/smoke/rollback có người khác follow được.
- [ ] Production mode regressions pass.
- [ ] Graphify index được cập nhật sau code implementation.
- [ ] Owner đã đọc và chấp nhận privacy wording, retention và budget.
