# Biên bản triển khai và nghiệm thu public demo

Ngày nghiệm thu: 2026-09-21 (Asia/Bangkok)
Phạm vi: FE Vercel kết hợp BE Tencent Lighthouse cho bản corpus/RAG v2
Trạng thái: **đã triển khai, smoke test đạt**

## 1. Kiến trúc đang chạy

```text
Trình duyệt
  -> https://pl.tuanpq.com (React/Vite trên Vercel)
  -> https://apipl.tuanpq.com (Cloudflare Tunnel)
  -> FastAPI/Uvicorn tại 127.0.0.1:8000 trên VPS
  -> BM25/corpus cục bộ + Gemini provider bên ngoài
  -> SQLite WAL cho runtime state và lịch sử guest mã hóa
```

FE và BE được tách riêng. VPS không chạy Node/Vite, OCR, parser, embedding, Docker,
Qdrant, PostgreSQL, Redis hay model GPU.

## 2. Phiên bản đã triển khai

| Thành phần | Giá trị |
|---|---|
| FE production | `https://pl.tuanpq.com` |
| FE framework | React 19 + Vite 8, static deployment trên Vercel |
| Vercel deployment ID | `dpl_8YmuVTmjdYthwsQ6HWkrzZ9LXh6Z` |
| FE asset xác minh sau deploy | `assets/index-CFGc_De4.js` |
| Bundle Supabase cũ | Không còn xuất hiện trong HTML production |
| BE public origin | `https://apipl.tuanpq.com` |
| BE release hiện hành | `demo-guest-20260921-0240-r5` |
| BE process | Supervisor, một Uvicorn worker |
| BE bind | `127.0.0.1:8000` |
| Rollback gần nhất | `demo-guest-20260921-0210-r4` |
| Chế độ ứng dụng | `demo_ip` |
| History backend | `sqlite_demo` |

## 3. Cấu hình guest chat

| Thuộc tính | Giá trị/ý nghĩa |
|---|---|
| Đăng nhập/JWT | Không dùng trong public demo |
| URL hội thoại | `/chat/<conversation-uuid>` |
| Phạm vi lịch sử | Thiết bị + tab trình duyệt + mạng đã băm/HMAC |
| Cookie phiên | `__Host-traffic_rag_session`, HttpOnly, Secure |
| Cookie thiết bị | `__Host-traffic_rag_device`, HttpOnly, Secure |
| Tab ID | UUID lưu phía trình duyệt và gửi bằng `X-Tab-ID` |
| TTL lịch sử | 604.800 giây (7 ngày) |
| Nội dung lưu trữ | Mã hóa trong SQLite; không lưu IP hoặc device token dạng thô |
| Context | BE tự tải các lượt gần nhất; FE không được tự gửi context tùy ý |
| CORS origin | Chỉ chấp nhận `https://pl.tuanpq.com` |

Secret phiên, secret nhận diện và khóa mã hóa chỉ nằm trong
`/opt/traffic-rag/secrets/runtime.env`, quyền file `0600`; không ghi giá trị vào tài
liệu hoặc Git.

## 4. Kết quả kiểm thử

### Kiểm thử trước triển khai

| Bộ kiểm thử | Kết quả |
|---|---:|
| Backend guest/history/config ban đầu | 18/18 pass |
| Backend regression sau sửa context | 58/58 pass |
| Frontend Vitest | 89/89 pass |
| Frontend lint | Pass |
| Frontend production build | Pass |

### Kiểm thử trực tiếp trên production

| Hạng mục | Kết quả |
|---|---|
| Route guest `/` và `/chat` | Pass |
| Không mở lại màn hình login cũ | Pass |
| Public `/ops` không lộ giao diện quản trị | Pass |
| Tạo session và hai cookie bảo mật | Pass |
| Gửi câu hỏi qua FE -> BE -> SSE | Pass |
| URL đổi sang `/chat/<uuid>` | Pass |
| Reload khôi phục câu hỏi và câu trả lời | Pass |
| Cách ly lịch sử theo tab | Pass |
| Context hai lượt: “xe máy” -> “còn ô tô thì sao?” | Pass |
| Production E2E tổng hợp cuối | 7/7 pass, khoảng 6,7 giây |
| Context E2E riêng | Pass, khoảng 8,1 giây |

Bài kiểm thử dùng để tái lập:

- `frontend-v2/e2e/route-smoke.spec.ts`
- `frontend-v2/e2e/deployed-integration.spec.ts`
- `frontend-v2/e2e/deployed-context.spec.ts`
- `tests/production/test_demo_guest_api.py`
- `tests/production/test_demo_history_repository.py`
- `tests/production/test_demo_identity_config.py`

## 5. Thông số HTTP quan sát ở lượt E2E cuối

Các số dưới đây là một mẫu smoke production, không phải percentile benchmark tải lớn:

| Request | HTTP | Thời gian quan sát |
|---|---:|---:|
| `POST /v1/session` | 200 | khoảng 241 ms |
| `GET /v1/conversations` | 200 | khoảng 107 ms |
| `POST /v1/ask` | 202 | khoảng 1.099 ms |
| Mở SSE `/v1/requests/<id>/events` | 200 | khoảng 59 ms |
| Khôi phục messages sau reload | 200 | khoảng 63 ms |
| Toàn bộ test một lượt gồm trả lời + reload | Pass trong khoảng 6-8 giây khi cache/provider ổn định |

`GET messages = 404` có thể xuất hiện một lần cho UUID hội thoại mới được tạo ở
trình duyệt nhưng chưa có trên server. FE coi đây là trạng thái hội thoại mới, không
hiển thị lỗi cho người dùng. Sau câu hỏi đầu tiên, cùng endpoint trả `200`.

## 6. Tài nguyên VPS tại thời điểm nghiệm thu

| Tài nguyên | Số đo |
|---|---:|
| CPU/RAM/Disk VPS | 2 vCPU / 2 GB / 40 GB |
| RAM vật lý | 1.967 MB |
| RAM đang dùng | khoảng 1.263 MB |
| RAM available | khoảng 704 MB |
| Disk đã dùng | 9,6 GB / 40 GB (26%) |
| Swap | 1,9 GB đã cấu hình; không coi là RAM phục vụ tải thường xuyên |
| Uvicorn workers | 1 |

Kết luận tài nguyên: cấu hình 2-2-40 đủ cho demo hiện tại với một worker và giới hạn
đồng thời. Chưa có bằng chứng để tăng worker hoặc mở tải lớn; cần benchmark tải và
theo dõi RSS, swap, provider rate limit trước khi thay đổi.

## 7. Lỗi phát hiện và cách xử lý

1. **Vercel vẫn build FE cũ:** project có Root Directory `frontend`; đã đóng gói
   `frontend-v2` vào đúng cấu trúc project trước khi production deploy. Xác minh bằng
   package name, asset hash và việc không còn module Supabase.
2. **CORS chặn `X-Tab-ID`:** preflight cho history/ask trả 400. Đã thêm
   `X-Tab-ID` vào allowlist và thêm regression test.
3. **Context nối tiếp bị từ chối:** assistant history có citations nhưng không lưu
   `source_verdict`; query rewrite an toàn không sử dụng lượt trước. Đã migration
   SQLite thêm trường này, ghi verdict khi hoàn thành và kiểm thử lại hai lượt.
4. **Reload test bị treo `networkidle`:** SSE/background request làm `networkidle`
   không phù hợp. Test được chuyển sang `domcontentloaded` rồi chờ trực tiếp nội dung
   lịch sử.
5. **Runtime SQLite cũ lỗi khóa ngoại khi retention cleanup:** database gốc đã được
   sao lưu; runtime demo chuyển sang file state mới. Không xóa database cũ.
6. **Script deploy mất executable bit khi đóng gói từ Windows:** quy trình promotion
   hiện ép quyền `0755` cho `run-api.sh` trước khi kích hoạt release.

## 8. Rollback và dữ liệu

- Mỗi lần deploy tạo thư mục release bất biến trong
  `/opt/traffic-rag/app/releases/`.
- Symlink `/opt/traffic-rag/app/current` chỉ đổi sau khi import/preflight đạt.
- Script activation tự phục hồi symlink, file môi trường và restart release cũ nếu
  session/cookie smoke thất bại.
- File SQLite runtime cũ được giữ bản sao trước khi chuyển sang state database mới.
- Các file secret trước release được giữ với quyền `0600` để phục vụ rollback.

## 9. Giới hạn và việc cần theo dõi

- Thời gian/model output còn phụ thuộc Gemini và quota; đã từng quan sát một lượt
  khoảng 90 giây rồi từ chối trong release cũ. Release cuối đạt smoke nhưng chưa thay
  thế benchmark p50/p95/p99 dài hạn.
- Câu trả lời sinh có thể khác cách diễn đạt giữa các lượt; cần tiếp tục chấm bằng Gold
  thay vì chỉ dựa vào HTTP pass.
- Theo dõi `429`, timeout, tỷ lệ refusal, RAM available, swap và dung lượng log.
- Trước demo chính thức nên chạy lại E2E, kiểm tra citation/PDF và giữ sẵn release r4
  để rollback.

## 10. Lệnh nghiệm thu tái lập

```powershell
py -3 -m pytest tests/production/test_demo_guest_api.py `
  tests/production/test_demo_history_repository.py `
  tests/production/test_demo_identity_config.py `
  tests/test_traffic_rag_runtime_api.py -q

cd frontend-v2
npm test -- --run
npm run lint
npm run build
$env:E2E_BASE_URL='https://pl.tuanpq.com'
npx playwright test e2e/route-smoke.spec.ts `
  e2e/deployed-integration.spec.ts `
  e2e/deployed-context.spec.ts --reporter=line
```

Các số liệu trong tài liệu này là snapshot ngày 2026-09-21. Khi dùng trong luận văn,
cần kèm commit/release ID, corpus fingerprint, model ID và thời điểm chạy benchmark.

## 11. Nghiệm thu verified answer reveal

- Vercel project Root Directory đã được sửa từ `frontend` sang `frontend-v2`; lỗi deploy nhầm FE đăng nhập cũ đã được phát hiện và thay thế ngay.
- Production deployment: `dpl_EAxfuARhWFFygcyesNVoZ7eMFQzD`.
- Domain: `https://pl.tuanpq.com`.
- FE phát trạng thái xử lý từ SSE hiện có, chỉ reveal nội dung sau khi backend trả kết quả đã xác minh.
- Bộ tách từ dùng `Intl.Segmenter('vi')`, có fallback, tăng tốc khi backlog dài và tôn trọng `prefers-reduced-motion`.
- Không ghi lịch sử theo từng token, không tăng tải SQLite, không phát raw token hoặc chain-of-thought.

Kết quả cuối:

- Vitest: `94/94` pass.
- Backend regression: `58/58` pass.
- TypeScript build và oxlint: pass.
- Production reveal E2E: pass trong `8.1s`.
- Production context + restore E2E: pass trong `7.8s`.
- Production integration + reload E2E: pass trong `5.5s`.

## 12. Provider stream và verified SSE delta

- BE release: `verified-stream-20260921-r6`.
- Rollback BE: `demo-guest-20260921-0240-r5`.
- FE deployment: `dpl_DbGiUV9niP6xxZuwPzUcPt7R9biF`.
- Gemini `streamGenerateContent` được buffer trong backend; metrics gồm first chunk, duration và chunk count.
- Thought parts bị loại tại provider boundary. Structured JSON chỉ được chuyển sang runtime verifier sau khi stream hoàn tất.
- SSE chỉ phát `answer_delta` khi request `completed`, `ok=true` và `source_verdict=passed`.
- Delta có `seq` tăng đơn điệu; FE loại delta trùng khi reconnect và dùng event `completed` làm bản chuẩn cuối.
- Test trực tiếp production ghi nhận `3` delta liên tiếp (`seq=1..3`) rồi mới tới terminal completed event.
- FE unit `95/95`, backend/runtime regression `87/87`; streaming E2E và integration/reload pass.
- Context E2E chạy song song từng gặp một provider refusal fail-closed; chạy lại tuần tự pass `6.7s`. Đây là biến động provider, không phải lỗi mất context hoặc giao thức stream.
