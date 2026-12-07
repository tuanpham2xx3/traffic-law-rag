# Hướng dẫn Triển khai Production — Traffic-RAG v1.1 (`v1.1.1`)

Tài liệu này mô tả đầy đủ quy trình đóng gói và triển khai **Traffic-RAG v1.1** lên VPS (Daytona + Supervisor + Cloudflare Tunnel HTTP/2), Frontend trên Vercel (tách riêng FE/BE), hoặc chạy demo cục bộ một lệnh.

> [!IMPORTANT]
> **Bản chốt sản phẩm `v1.1`:**
> - **Reranker production:** [`models/legal-reranker-int8/model-int8.onnx`](../models/legal-reranker-int8/model-int8.onnx) (`118.235.028` bytes ≈ `112,76 MB`, `sha256=6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`) — giữ nguyên từ v1.0; ứng viên P5 `Case2A` (`388,14 MB`) giữ trạng thái `RESEARCH_ONLY` sau locked-test 100 câu (`RESEARCH_ONLY` — không thay thế model production).
> - **Runtime v1.1:** Batched & deduplicated CPU ONNX P4 (`Expanded90` P95 `2827,30 ms`, `0/87` vượt 5s), xử lý 4 ca biên (`87/87` `Expanded90`, `16/16` `Unseen Slang`), và 3 bản vá runtime Gemini live (`90/90` E2E với `gemini-3.1-flash-lite`, `0` trích dẫn bịa, `0` lỗi provider).
> - **Corpus runtime:** `corpus-v1-validity-candidate-20260704-v8` (`12` `doc_id`, `14` file, `4.825` chunks) tại [`data/laws/runtime/corpus/current/`](../data/laws/runtime/corpus/current/).

---

## 1. Tự động Đóng gói Bundle Sạch (Không Bí mật / Không Dữ liệu Rác)

Trước khi build tarball, đảm bảo đã build xong frontend (`frontend/dist/`):

```powershell
# Trên Windows PowerShell 5.1 (hoặc chạy npm run build trong frontend/)
$env:PATH = "C:\Users\phamt\AppData\Local\nvm\v22.17.0;$env:PATH"
Set-Location frontend; npm.cmd run build; Set-Location ..

# Đóng gói bản deploy gọn vào output/deploy-v1.1/
py -3.12 -B -m tools.deploy.build_v1_1_release_bundle --output-dir output/deploy-v1.1 --release-version v1.1.1
```

Script [`tools/deploy/build_v1_1_release_bundle.py`](../tools/deploy/build_v1_1_release_bundle.py) tự động:
1. Kiểm tra tính toàn vẹn corpus (`traffic_rag.corpus_release.validate_release`) và **SHA-256 + byte size** cho cả 6 file trong [`models/legal-reranker-int8/MANIFEST.json`](../models/legal-reranker-int8/MANIFEST.json).
2. Chỉ gom nhóm runtime thiết yếu: `traffic_rag/`, `traffic_corpus/`, các script ops/transition runtime thuộc `tools/`, `config/` allowlist (không chứa `*.keys.env` hay `*.test.env`), `deploy/`, `supabase/migrations/`, `data/laws/runtime/corpus/current/`, `models/legal-reranker-int8/`, và `frontend/dist/`.
3. Chặn tuyệt đối (fail-closed) mọi file nhạy cảm hoặc dư thừa (`.env`, `*.keys.env`, `*.test.env`, `production.env`, `*.pem`, `*.key`, `*.sqlite3`, `.git`, `.wrangler`, `node_modules`, `locked-test*`).
4. Xuất gói **`output/deploy-v1.1/traffic-rag-v1.1-deploy.tar.gz`** kèm **`output/deploy-v1.1/RELEASE_MANIFEST.json`** ghi nhận `tarball_sha256`, `tarball_bytes`, `staged_file_count`, fingerprint corpus và SHA-256 model ONNX.

---

## 2. Phương án 1 (Chính thức) — Deploy Backend lên VPS / Daytona + Cloudflare Tunnel

Cấu trúc chuẩn trên VPS (Daytona / Debian, user `daytona`, thư mục gốc `/home/daytona/traffic-rag`, API bind `127.0.0.1:8000` qua `cloudflared --protocol http2`):

### Bước 2.1. Tải & giải nén bản phát hành trên VPS

```bash
export ROOT=/home/daytona/traffic-rag
export RELEASE_ID=v1.1.1
mkdir -p "$ROOT/app/releases/$RELEASE_ID"

# Sao chép traffic-rag-v1.1-deploy.tar.gz lên VPS (scp / rclone / R2) rồi kiểm tra SHA-256 khớp RELEASE_MANIFEST.json
sha256sum traffic-rag-v1.1-deploy.tar.gz
tar -xzf traffic-rag-v1.1-deploy.tar.gz -C "$ROOT/app/releases/$RELEASE_ID"
```

### Bước 2.2. Chạy bootstrap & đồng bộ Corpus + ONNX Model

```bash
TRAFFIC_RAG_ROOT="$ROOT" \
TRAFFIC_RAG_REPO="$ROOT/app/releases/$RELEASE_ID" \
"$ROOT/app/releases/$RELEASE_ID/deploy/daytona/bootstrap.sh"

# Đặt corpus runtime & model ONNX INT8 chuẩn vào vị trí ngoài release app
mkdir -p "$ROOT/corpus/releases/v1.1.1" "$ROOT/models/legal-reranker-int8"
cp -a "$ROOT/app/releases/$RELEASE_ID/data/laws/runtime/corpus/current/." "$ROOT/corpus/releases/v1.1.1/"
ln -sfn "$ROOT/corpus/releases/v1.1.1" "$ROOT/corpus/current"
cp -a "$ROOT/app/releases/$RELEASE_ID/models/legal-reranker-int8/." "$ROOT/models/legal-reranker-int8/"
```

### Bước 2.3. Cấu hình Secrets & Biến môi trường `v1.1`

Sao chép [`deploy/daytona/production.env.example`](daytona/production.env.example) sang `/home/daytona/traffic-rag/secrets/production.env`, đặt quyền `chmod 600`, và điền các giá trị thực (không dùng placeholder `<...>`):

| Nhóm | Biến bắt buộc / v1.1 | Giá trị / Ghi chú |
|---|---|---|
| **Bắt buộc (`deploy_check.py`)** | `GEMINI_API_KEYS`, `TRAFFIC_RAG_SESSION_SECRET`, `TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL`, `TRAFFIC_RAG_CF_ACCESS_ISSUER`, `TRAFFIC_RAG_CF_ACCESS_AUDIENCE`, `TRAFFIC_RAG_CF_ACCESS_JWKS_URL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALERT_CHAT_ID` | Khóa thực trên VPS, `TRAFFIC_RAG_CF_ACCESS_JWKS_URL` khớp HTTPS issuer |
| **Nếu bật History (`true`)** | `TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY`, `TRAFFIC_RAG_CHAT_ENCRYPTION_KEY` | Base64 đúng 32 bytes ngẫu nhiên; chạy thêm `supabase/migrations/*.sql` qua `apply-be11-supabase.sh` |
| **Truy hồi & v1.1 Parser** | `RETRIEVER_VARIANT=bm25_safe_router`, `TRAFFIC_RAG_RF15_ENABLED=true`, `TRAFFIC_RAG_PARSER_V2_MODE=serve`, `TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD=true` | Đảm bảo giữ nguyên `bm25_safe_router` làm rollback retriever |
| **ONNX Reranker + P4 (`v1.1`)** | `TRAFFIC_RAG_RERANKER_ENABLED=true`, `TRAFFIC_RAG_RERANKER_MODEL_PATH=/home/daytona/traffic-rag/models/legal-reranker-int8/model-int8.onnx`, `TRAFFIC_RAG_RERANKER_CANDIDATE_K=20`, `TRAFFIC_RAG_RERANKER_BATCH_SIZE=4`, `TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS=5000`, `TRAFFIC_RAG_RERANKER_THREADS=2` | Khuyến nghị `THREADS=2` trên VPS 4 vCPU để giữ headroom đồng thời; P4 bật bằng `TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED=true`, `TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED=true`, `TRAFFIC_RAG_ARTICLE_CLAUSE_PULL_MAX=3` |
| **PDF Viewer** | `TRAFFIC_RAG_PDF_BASE_URL=https://pdf.tuanpq.com/laws/pdfs` | Domain R2 phục vụ PDF công khai (tùy chọn nếu có dùng `/viewer`) |

Đặt tunnel config thực tế tại `/home/daytona/traffic-rag/supervisor/cloudflared-config.yml` (route `https://apihoidapgiaothong.pqt69.site` → `http://127.0.0.1:8000`) và siết quyền:

```bash
chmod 600 "$ROOT/secrets/production.env"
```

### Bước 2.4. Preflight, Cài đặt Release & Khởi động Supervisor

```bash
# Kiểm tra preflight (deploy_check + corpus_release + ONNX MANIFEST SHA-256) và kích hoạt release
"$ROOT/app/releases/$RELEASE_ID/deploy/daytona/install-release.sh" "$ROOT/app/releases/$RELEASE_ID"

# Hoặc nếu khởi chạy lần đầu qua Daytona entrypoint (chạy preflight + supervisord foreground):
# "$ROOT/app/current/deploy/daytona/entrypoint.sh"
```

> [!NOTE]
> `install-release.sh` cài editable package với extra `[production]` (`pyproject.toml` đã bổ sung sẵn `numpy`, `onnxruntime`, `tokenizers`), trỏ symlink `app/previous` → bản cũ, `app/current` → `$RELEASE_ID`, chạy [`deploy/daytona/preflight.sh`](daytona/preflight.sh), restart `traffic-rag-api`, và gọi [`deploy/daytona/smoke.sh`](daytona/smoke.sh).

---

## 3. Phương án 2 — Deploy Frontend lên Vercel (Tách riêng FE/BE)

1. Kết nối repo tới Vercel với **Root Directory** = `frontend`.
2. Cấu hình Build & Output:
   - **Install Command:** `npm ci`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Khai báo các biến môi trường `VITE_*` theo mẫu [`frontend/.env.example`](../frontend/.env.example):
   - `VITE_TRAFFIC_RAG_API_BASE=https://apihoidapgiaothong.pqt69.site`
   - `VITE_TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site`
   - `VITE_TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site`
   - `VITE_TRAFFIC_RAG_OPS_BASE=https://opshoidapgiaothong.pqt69.site`
   - `VITE_TRAFFIC_RAG_MOCK=false`, `VITE_DEV_AUTH_BYPASS=false`
   - Nếu bật Supabase history: `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`
4. **Kiểm tra CSP tại [`frontend/vercel.json`](../frontend/vercel.json):** Đảm bảo `connect-src` cho phép đúng domain Backend API (`apihoidapgiaothong.pqt69.site` hoặc domain hiện tại) và `frame-src` khớp domain PDF (`pdf.tuanpq.com` nếu dùng).

---

## 4. Phương án 3 — Chạy Demo 1 Lệnh Cục bộ (Windows PowerShell)

```powershell
Copy-Item .env.example .env
# Điền GEMINI_API_KEYS nếu cần gọi LLM live; bật thêm các cờ P4 trong .env nếu demo đa mệnh đề:
# TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED=true
# TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED=true
# TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS=15000
powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -EnableReranker
```

Backend mặc định chạy tại `http://127.0.0.1:8000` và Frontend Vite tại `http://127.0.0.1:5173`.

---

## 5. Checklist Smoke Test & Quy trình Rollback Tức thì

### Checklist sau deploy
- [ ] `deploy/daytona/preflight.sh` thoát mã `0` (`deploy_check` + corpus + ONNX SHA-256 `6e40bc00...` đạt).
- [ ] `GET http://127.0.0.1:8000/health/live` và `GET /health/ready` trả `200 OK`.
- [ ] `GET https://apihoidapgiaothong.pqt69.site/health/live` qua Cloudflare Tunnel trả `200 OK` (chạy `deploy/daytona/smoke.sh`).
- [ ] Gửi 1 truy vấn đa mệnh đề + 1 truy vấn ngoài phạm vi trên UI public; xác minh có citation chuẩn xác và từ chối ngoài phạm vi đúng.
- [ ] Kiểm tra log Supervisor không có lỗi `ONNX` hoặc `ModuleNotFoundError`.

### Rollback nhanh khi có sự cố
1. **Rollback toàn bộ bản phát hành ứng dụng (chỉ mất vài giây):**
   ```bash
   /home/daytona/traffic-rag/app/current/deploy/daytona/rollback-app.sh
   ```
2. **Rollback corpus về bản trước:**
   ```bash
   /home/daytona/traffic-rag/app/current/deploy/daytona/rollback-corpus.sh
   ```
3. **Tắt nóng reranker / P4 không cần đổi code:** Sửa `TRAFFIC_RAG_RERANKER_ENABLED=false` (và/hoặc `TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED=false`) trong `/home/daytona/traffic-rag/secrets/production.env` rồi `supervisorctl -c /home/daytona/traffic-rag/supervisor/supervisord.conf restart traffic-rag-api` để lùi ngay về `bm25_safe_router`.

---

## 6. Đẩy Mã nguồn & Release Tag lên GitHub (Thủ công)

Repo có remote chính thuộc tài khoản `tuanpham2xx3` (`https://github.com/tuanpham2xx3/GP_TRAFFIC_RAG_PHAMQUANGTUAN.git`). Chuyển account GitHub CLI rồi push các nhánh và tag phát hành:

```powershell
gh auth switch --user tuanpham2xx3
git push origin develop main --tags
```
