# Plan triển khai demo VPS 2-2-40

Ngày lập: 2026-09-19
Phạm vi: demo public của corpus v2, 2 vCPU / 2 GB RAM / 40 GB disk
Mục tiêu: FE Vercel gọi BE chạy trên VPS qua HTTPS, guest chat được, trả lời
có citation mở đúng PDF/trang, có rollback.

## 1. Quyết định kiến trúc

```text
Browser
  -> FE React/Vite trên Vercel
  -> Cloudflare DNS/WAF/Turnstile
  -> Cloudflare Tunnel (HTTP/2)
  -> FastAPI/Uvicorn 127.0.0.1:8000 trên VPS
       -> BM25 index + chunks + lookup đọc local
       -> Gemini API qua HTTPS
       -> SQLite WAL cho session/quota/cache an toàn
```

Chỉ có hai tiến trình chạy lâu dài trên VPS: FastAPI và `cloudflared`, được
Supervisor quản lý. FE là static build trên Vercel, không chạy Node server trên
VPS.

### Những thứ không chạy trên VPS

- E5/SentenceTransformer, HuggingFace cache hoặc GPU model.
- Docker/Compose, Qdrant, PostgreSQL/pgvector, Redis, Prometheus/Grafana.
- OCR, parser, embedding, build BM25, benchmark và file PDF raw.
- `npm install` hoặc Vite dev server.

Lý do: các phần này làm tăng RAM/disk/latency nhưng không cần cho demo đã
được chứng nhận. Runtime demo dùng `bm25_safe_router`; Gemini là dịch vụ ngoài.

## 2. Dependency matrix

### Bắt buộc trên VPS

| Nhóm | Thành phần | Vai trò |
|---|---|---|
| OS | Debian 12/13 hoặc Ubuntu LTS 64-bit | môi trường chạy |
| Python | Python 3.11, `venv`, pip | FastAPI runtime |
| Process | Supervisor | restart API và tunnel |
| Network | `cloudflared` | HTTPS ingress, HTTP/2 |
| Tools | curl, ca-certificates, git, build-essential | bootstrap/smoke |
| State | SQLite WAL | session, quota, cache metadata |

### Dịch vụ ngoài

| Dịch vụ | Mức cần cho demo | Ghi chú |
|---|---|---|
| Cloudflare DNS/Tunnel | bắt buộc | FE/API hostname, TLS, WAF |
| Gemini API | bắt buộc | key pool server-side, không đưa vào FE |
| Vercel | bắt buộc nếu giữ FE hiện tại | chỉ nhận `VITE_*` public vars |
| R2/object storage PDF | nên có | mở PDF nguồn đúng trang |
| Turnstile | nên bật trước public | session guest chống abuse |
| Supabase history | tạm hoãn cho guest demo | bật sau khi auth/history cần |
| Telegram alert | tùy chọn giai đoạn đầu | chỉ alert outbound |

## 3. Phân bổ tài nguyên 2-2-40

### RAM 2 GB

| Thành phần | Ngân sách mục tiêu |
|---|---:|
| OS + SSH + Cloudflare tunnel + Supervisor | 250–400 MB |
| Python/Uvicorn/FastAPI + corpus đã warm | 400–700 MB |
| SQLite, queue, runtime overhead | 100–250 MB |
| Gemini request buffers/logging | 100–250 MB |
| Dự phòng peak | tối thiểu 500 MB |

Thiết lập ban đầu: 1 Uvicorn worker, tối đa 2–4 Gemini calls đồng thời trên
VPS 2 GB (không dùng mức 8 nếu đo RSS chưa đạt), queue 10–20 request, timeout
provider 10 giây, end-to-end 30 giây. Swap tối đa 512 MB chỉ để chống OOM,
không coi swap là RAM phục vụ tải.

### Disk 40 GB

| Khu vực | Giới hạn |
|---|---:|
| OS/package/venv | 5–8 GB |
| app hiện tại + rollback | 1–2 GB |
| corpus runtime + legal index | dưới 500 MB |
| SQLite + log rotation + temp | dưới 2 GB |
| dự phòng nâng cấp/rollback | trên 25 GB |

Giữ tối đa một release hiện tại và một release rollback. Raw PDF, OCR cache,
eval artifacts và E5 vectors không được chép lên VPS.

## 4. Chuẩn bị release trên máy local

1. Chốt commit backend/FE trên branch `corpus/clean-v2`.
2. Chạy `npm run test`, `npm run lint`, `npm run build`.
3. Chạy backend targeted tests và smoke với `traffic_rag.api.local_main`.
4. Tạo frontend `dist/`; VPS chỉ nhận dist, không nhận `node_modules`.
5. Đóng gói backend Python, `frontend/dist`, config template, deploy scripts.
6. Tạo corpus runtime release riêng, gồm tối thiểu:

   - `corpus_v1_chunks.jsonl`;
   - `corpus_v1_bm25.json`;
   - `corpus_v1_lookup.json`;
   - legal index/provenance manifest và checksum.

   Không lấy trực tiếp thư mục eval/research làm runtime. Candidate corpus v2
   phải được chuyển thành bundle runtime có lookup/provenance trước khi upload.
7. Sinh `release-manifest.json` ghi commit, corpus fingerprint, schema version,
   model id, file size và SHA-256.
8. Scan cấm: `.env`, Gemini key, Supabase service key, tunnel token, PDF raw,
   `.venv`, `node_modules`, `.git`, model cache.

## 5. Chuẩn bị VPS

Thư mục chuẩn:

```text
/opt/traffic-rag/
  app/releases/<git-sha>/
  app/current -> releases/<git-sha>/
  corpus/releases/<corpus-version>/
  corpus/current -> releases/<corpus-version>/
  state/runtime.sqlite3
  secrets/production.env       # chmod 600
  supervisor/
  logs/
```

Các bước:

1. Tạo user deploy riêng, SSH key, firewall chỉ mở SSH cần thiết; không mở
   port 8000 ra Internet.
2. Cài Python 3.11, `venv`, Supervisor, curl, ca-certificates và
   cloudflared.
3. Tạo virtualenv `/opt/traffic-rag/venv` và cài dependencies từ lock/requirements
   đã chốt; không cài E5 hoặc package OCR.
4. Upload app release và corpus release vào thư mục tạm.
5. Chạy checksum, schema/provenance validation và warm-up retrieval.
6. Chỉ sau khi pass mới đổi symlink `app/current` và `corpus/current` atomically.

Có thể tái sử dụng template trong `deploy/daytona/`, nhưng đổi mọi đường dẫn
`/home/daytona/traffic-rag` thành `/opt/traffic-rag` và dùng `traffic_rag.api.main`
cho production.

## 6. Environment và secret

### Public/runtime config

```text
TRAFFIC_RAG_ENV=production
TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site
TRAFFIC_RAG_API_HOST=apihoidapgiaothong.pqt69.site
TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site
TRAFFIC_RAG_ALLOWED_ORIGIN=https://hoidapgiaothong.pqt69.site
TRAFFIC_RAG_BIND_HOST=127.0.0.1
TRAFFIC_RAG_BIND_PORT=8000
TRAFFIC_RAG_UVICORN_WORKERS=1
TRAFFIC_RAG_CORPUS_DIR=/opt/traffic-rag/corpus/current
TRAFFIC_RAG_SQLITE_PATH=/opt/traffic-rag/state/runtime.sqlite3
TRAFFIC_RAG_DEFAULT_RETRIEVER=bm25_safe_router
TRAFFIC_RAG_ROLLBACK_RETRIEVER=bm25_safe_router
TRAFFIC_RAG_CANDIDATE_RETRIEVER=routed_intent_rerank
TRAFFIC_RAG_CLOUDFLARED_PROTOCOL=http2
```

### Secret bắt buộc cho guest demo

- `TRAFFIC_RAG_SESSION_SECRET` tối thiểu 32 bytes;
- `GEMINI_API_KEYS` hoặc key pool đã được kiểm tra quota;
- Cloudflare Tunnel token/credentials ngoài repo;
- Turnstile secret nếu bật challenge.

### Có thể tắt ở vòng demo guest đầu

Đặt `TRAFFIC_RAG_HISTORY_ENABLED=false` nếu chưa chuẩn bị đủ Supabase URL,
JWKS, service-role key và encryption key. Guest chat vẫn chạy với IndexedDB/
session ngắn hạn; bật history/auth là một rollout riêng.

Không ghi secret vào command line, Git, Vercel env frontend, log hoặc
`release-manifest.json`.

## 7. Domain và Cloudflare Tunnel

Tạo ba hostname:

- `hoidapgiaothong.pqt69.site` → frontend static/API frontend;
- `apihoidapgiaothong.pqt69.site` → `http://127.0.0.1:8000`;
- `opshoidapgiaothong.pqt69.site` → cùng origin nhưng Cloudflare Access.

Tunnel bắt buộc dùng `http2`, không dùng QUIC/UDP. Ingress phải có catch-all
404 cuối cùng. WAF/rate limit đặt trước API; health endpoint chỉ dùng cho
monitoring, không làm lộ ops data.

PDF nguồn nên đặt trên R2/custom public domain hoặc static origin riêng. API
chỉ trả `source_pdf_url` + `source_page`; không tải PDF từ R2 trong mỗi câu hỏi.

## 8. FE Vercel

Build-time env:

```text
VITE_TRAFFIC_RAG_API_BASE=https://apihoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_MOCK=false
VITE_TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site
```

Redeploy Vercel sau khi đổi env. Kiểm tra bundle không chứa `GEMINI_API_KEYS`,
Supabase service key hoặc tunnel token. FE Vercel không được trỏ tới
`localhost`/IP private.

## 9. Thứ tự triển khai và nghiệm thu

### Gate A — local release

- FE 119/119 test, lint/build pass.
- BE targeted tests pass.
- local Uvicorn `/health/live` và `/health/ready` trả 200.
- corpus fingerprint khớp release manifest.

### Gate B — VPS origin chưa public

- Supervisor khởi động API, API bind đúng `127.0.0.1:8000`.
- warm-up không vượt RAM; đo RSS sau 10 phút idle và sau 20 request.
- `GET /health/live`, `GET /health/ready` pass bằng Host API.
- guest `POST /v1/session` → `POST /v1/ask` → SSE completed/refused.
- không có Gemini key/prompt raw trong log.

### Gate C — tunnel/domain

- FE hostname và API hostname HTTPS pass.
- CORS/origin/CSRF/Turnstile pass.
- Host sai bị 404; ops hostname yêu cầu Access.
- Cloudflare Tunnel tự restart sau Supervisor restart.

### Gate D — product smoke

Chạy tối thiểu:

1. 10 câu gold đại diện: luật, mức phạt, hiệu lực, sửa đổi/bãi bỏ, bảng.
2. 5 câu thiếu context: hệ thống hỏi/khước từ có kiểm soát, không bịa.
3. 20 request tuần tự và burst 5 request.
4. Refresh browser guest: session tự reconnect, không hiện thông báo treo.
5. Click citation: đúng văn bản, đúng PDF, đúng trang.
6. Reload/stop-start Supervisor: API và tunnel tự hồi phục.

### Gate E — rollback

- đổi `app/current` về release trước và restart Supervisor;
- đổi `corpus/current` về bundle trước và warm-up;
- xác nhận fingerprint/health/citation quay lại bản cũ;
- ghi lại thời gian rollback và log an toàn.

## 10. Ngưỡng vận hành ban đầu

- 1 worker Uvicorn;
- 2–4 Gemini calls đồng thời;
- queue tối đa 10–20;
- Cloudflare rate limit 20–30 request/phút/client;
- cảnh báo disk 70%, dừng promotion 80%, xử lý khẩn cấp 90%;
- log rotation 10 MB, giữ 3 bản;
- p95 answer mục tiêu dưới 30 giây, provider timeout 10 giây;
- nếu queue > 15 trong 10 phút, RSS > 1.5 GB hoặc admission reject > 1%:
  dừng mở tải và điều tra trước khi tăng concurrency.

## 11. Những phần phụ thuộc cần chốt trước ngày deploy

- [ ] Quyền SSH/root và OS VPS.
- [ ] Ba DNS hostname trên Cloudflare.
- [ ] Tunnel token/credentials và protocol HTTP/2.
- [ ] Gemini key pool, quota và ngân sách.
- [ ] Turnstile site/secret key.
- [ ] Nơi host PDF và URL mở đúng trang.
- [ ] Quyết định bật/tắt Supabase history cho demo.
- [ ] Telegram alert hoặc uptime monitor (có thể để phase 2).
- [ ] Corpus runtime bundle v2 có lookup + manifest + checksum.
- [ ] Người duyệt cuối cho smoke/rollback.

## 12. Tiêu chí hoàn thành demo

Demo được coi là đạt khi FE Vercel gọi được API VPS qua HTTPS, guest hỏi đáp
liên tục, citation mở đúng PDF/trang, không lộ secret, server sống ổn sau
restart, RAM/disk nằm trong ngưỡng, và rollback app/corpus đã được chạy thử.

Không coi việc `health` trả 200 đơn lẻ là hoàn thành; phải pass cả citation,
SSE, quota/rate limit, reconnect guest và rollback.
