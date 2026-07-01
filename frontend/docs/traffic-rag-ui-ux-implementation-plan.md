# Traffic RAG UI/UX Implementation Plan

Muc tieu: dua frontend Traffic RAG thanh ban production-ready, trust-first, dung backend contract, xem nguon tot tren desktop/mobile, va verify bang browser truoc khi ban giao.

Design read: product UI cho hoi dap phap luat giao thong, audience la nguoi dung can cau tra loi dang tin va co nguon. Huong thiet ke la public-service + operational chat: ro trang thai, ro nguon, mobile dung duoc, it trang tri.

## 0. Backend Questions To Confirm

- [ ] `/v1/feedback` co can header `X-CSRF-Token` khong?
- [ ] Feedback payload dung `requestId` hay `request_id`?
- [ ] `event_url` tu `/v1/ask` luon la relative path hay co the la absolute URL?
- [ ] Khi SSE disconnect, polling `/v1/requests/{request_id}` nen dung interval/backoff nao?
- [ ] `Retry-After` tra ve seconds hay HTTP-date?
- [ ] SSE terminal payload `refused`/`failed` co luon co `answer` hoac `error.message` khong?
- [ ] Khi session het han, frontend co duoc tao session moi ngay trong retry flow khong?
- [ ] Turnstile widget co can reset sau session expiry/401 khong?

## 1. BE Integration P0

- [x] Luu `request_id` tu `/v1/ask` vao assistant message.
- [x] Dung `safe_trace_id || request_id` cho feedback/support trace.
- [x] Them polling fallback `GET /v1/requests/{request_id}` khi SSE loi hoac disconnect.
- [x] Poll den `completed`, `refused`, hoac `failed`.
- [x] Them timeout/backoff cho polling de tranh loop vo han.
- [x] Xu ly `401` bang recreate session va giu nguyen conversation/composer.
- [x] Kiem tra `expiresAt` truoc khi send de tranh gui bang session da het han.
- [x] Hien thi CTA tao lai phien khi Turnstile/session can user action.
- [x] Khong mat noi dung cau hoi khi session loi.
- [x] Render `refused` co copy ro rang neu payload khong co `answer`.
- [x] Render `failed` co copy fail-closed ro rang neu payload khong co `answer`.
- [x] Retry dung user message gan voi assistant message bi loi, khong dung bien `query` global.

## 2. Feedback Contract And UX

- [ ] Xac nhan CSRF cho `/v1/feedback`.
- [ ] Xac nhan field naming `requestId`/`request_id`.
- [x] Neu BE chua co endpoint, UI degrade gracefully.
- [x] Them feedback status: idle, sending, accepted, failed.
- [x] Khong lam user tuong report da duoc nhan neu backend fail.
- [x] Bounded optional comment neu them comment UI. Not applicable hien tai vi chua them comment UI.
- [x] Feedback failure khong xoa answer.

## 3. Source UX P0

- [x] Tao source drawer hoac bottom sheet cho mobile/tablet duoi `1050px`.
- [x] Nut source tren mobile mo duoc drawer, khong bi no-op.
- [x] Bam citation `[1]`, `[2]` tren mobile mo source drawer va select dung citation.
- [x] Focus vao source detail sau khi mo drawer tu citation.
- [x] Them `Dialog.Title` va `Dialog.Description` an bang `.sr-only` cho mobile drawer.
- [x] Source drawer co close button accessible.
- [x] Source drawer trap focus dung.
- [x] Source list/detail scroll duoc khi noi dung dai.
- [x] Desktop source panel van hien inspectable khi source open.
- [x] Dong source panel desktop khong gay horizontal overflow 1px.
- [x] Khi source closed, panel border/width khong lam viewport overflow.

## 4. Mobile Scale

- [x] Verify khong horizontal overflow o `390px`.
- [x] Verify khong horizontal overflow o `430px`.
- [x] Verify khong horizontal overflow o `768px`.
- [x] Topbar mobile khong an qua nhieu chieu cao man hinh.
- [x] Rut gon mobile H1, vi du `Hoi dap giao thong`.
- [x] An hoac di chuyen mode chip tren mobile.
- [x] Composer mobile compact hon, target nut send/stop `44px`.
- [x] Composer khong cao bat thuong o `390px`.
- [x] Text trong send/stop button khong wrap xau.
- [x] Sample questions xep 1 cot tren mobile.
- [x] Citation chips wrap sach va cham duoc bang ngon tay.
- [x] Message actions khong che noi dung tren mobile.
- [x] Mobile drawer width phu hop `min(88vw, 330px)` hoac tot hon.

## 5. Visual And Copy Polish

- [x] Thay `Light theme P10.14` bang copy san pham.
- [x] Thay `@assistant-ui/react installed, Cloud off` bang copy mode-aware: mock local, ephemeral session, hoac authenticated server-backed history.
- [x] Thay `Verified-answer reveal` bang ngon ngu nguoi dung.
- [x] Empty state tap trung vao loi ich: hoi, doi xac minh, xem nguon.
- [x] Source panel dung label gan voi san pham: `Nguon chinh thuc`, `Dieu khoan`, `Ngay hieu luc`, `Trang thai xac minh`.
- [x] Giam text noi bo/handoff/debug trong UI public.
- [x] Giu light theme trust-first.
- [x] Giu mot icon family va mot stroke weight.
- [x] Khong them decorative icon spam.
- [x] Button contrast dat WCAG AA.
- [x] Shape/radius nhat quan.
- [x] Message actions completed de thay hon tren desktop.

## 6. Accessibility

- [x] Them `:focus-visible` cho button chung.
- [x] Them `:focus-visible` cho icon button.
- [x] Them `:focus-visible` cho thread row/select.
- [x] Them `:focus-visible` cho search input.
- [x] Them `:focus-visible` cho composer textarea.
- [x] Them `:focus-visible` cho citation buttons.
- [x] Them `:focus-visible` cho source list buttons.
- [x] Khong co nested interactive controls.
- [x] Rename input Enter commit, Escape cancel.
- [x] Session/progress/error update co live-region hop ly.
- [x] Reduced motion van hien du thong tin trang thai.
- [x] Tooltip/icon-only button co accessible label.

## 7. Tests

- [x] Test `createSession` mock mode.
- [x] Test `createSession` real mode missing Turnstile site key/token.
- [x] Test `ask` gui dung body va headers.
- [x] Test error mapping `401`.
- [x] Test error mapping `403`.
- [x] Test error mapping `429` voi `Retry-After`.
- [x] Test error mapping `503`.
- [x] Test `normalizeCitations` voi object snake_case.
- [x] Test refused fallback copy.
- [x] Test failed fallback copy.
- [x] Test polling fallback terminal `completed`.
- [x] Test polling fallback terminal `refused`.
- [x] Test polling fallback terminal `failed`.
- [x] Test feedback failure khong xoa answer.

## 8. Browser Verification

- [x] `npm run lint` pass.
- [x] `npm run test` pass.
- [x] `npm run build` pass.
- [x] Playwright smoke desktop: app opens directly to chat.
- [x] Playwright smoke desktop: mock question completes.
- [x] Playwright smoke desktop: citations visible.
- [x] Playwright smoke desktop: source panel inspectable.
- [x] Playwright smoke desktop: source close/open khong overflow.
- [x] Playwright smoke mobile `390px`: no horizontal overflow.
- [x] Playwright smoke mobile `390px`: sidebar drawer works.
- [x] Playwright smoke mobile `390px`: source drawer opens from citation.
- [x] Playwright smoke mobile `430px`: composer usable.
- [x] Playwright smoke tablet `768px`: source drawer works.
- [x] Screenshot desktop saved for review.
- [x] Screenshot mobile saved for review.

## Recommended PR Order

- [x] PR 1: BE resilience: `request_id`, polling fallback, 401/session expiry, refused/failed fallback, retry correctness.
- [x] PR 2: Mobile/tablet source drawer, citation-to-source flow, desktop source overflow fix.
- [x] PR 3: Mobile scale: topbar, composer, sample questions, source scroll.
- [x] PR 4: Copy polish, trust-first labels, focus-visible, accessibility cleanup.
- [x] PR 5: Test expansion and Playwright verification.

## Current Audit Notes

- Existing implementation has mock/real session, Turnstile action `chat_session`, CSRF in memory, minimal ask contract without browser-built context, SSE/polling support, server-backed authenticated history, legacy IndexedDB delete-only cleanup, citation normalization, BE-15-compatible clarification handling, and basic error mapping.
- Resolved BE risks: polling fallback, session expiry/401 recovery prompt, `request_id` storage, refused/failed fallback copy, retry-from-source-message.
- Resolved UI risks: mobile source drawer, citation-to-source flow, desktop source close overflow, internal/debug copy, focus-visible coverage.
- Remaining external risk: backend still needs to confirm feedback CSRF/field naming, SSE URL shape, retry/polling policy, and exact terminal payload guarantees.
