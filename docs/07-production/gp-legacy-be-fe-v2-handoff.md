# GP legacy BE/FE handoff cho corpus v2

Ngày cập nhật: 2026-09-19
Nhánh: `corpus/clean-v2`

Tài liệu này ghi lại phần ổn định đã lấy từ dự án cũ `C:\PROJECT\GP` để dùng
cho demo corpus v2. Đây là lớp tích hợp chạy demo, không thay đổi các file
corpus/eval đã đóng băng.

## Những gì đã port

### FE

- Guest session tự tạo lại trong nền khi lỗi mạng/backend; retry exponential
  backoff từ 1 giây đến tối đa 10 giây, đồng thời thử lại khi browser online
  hoặc được focus lại.
- Không còn hiện banner gây treo UX `Không kết nối được máy chủ...` hay nút
  `Xác minh lại phiên`; trạng thái lỗi được ẩn và chat tự hồi phục.
- Guest gửi feedback theo `request_id`; user đã đăng nhập gửi theo
  `message_id` + CSRF. Không gửi comment guest vào nhánh authenticated.
- Payload clarification được coi là terminal ngay cả khi backend chưa gửi
  object clarification đầy đủ, tránh polling vô hạn.

### BE

- Thêm `traffic_rag.api.local_main`: entrypoint Uvicorn local giống GP cũ,
  loại secret-shaped environment variables khỏi public config và chặn chạy
  nhầm với `TRAFFIC_RAG_ENV=production`.
- `traffic_rag.api.main` vẫn là entrypoint production; không dùng `local_main`
  trên VPS/public host.

## Chạy demo local không Docker

Mở PowerShell tại root repo:

```powershell
$env:TRAFFIC_RAG_ENV = "local"
$env:TRAFFIC_RAG_SESSION_SECRET = "local-demo-secret-change-me-32-chars-min"
$env:TRAFFIC_RAG_API_HOST = "127.0.0.1"
$env:TRAFFIC_RAG_PUBLIC_HOST = "localhost"
$env:TRAFFIC_RAG_ALLOWED_ORIGIN = "https://localhost"
$env:TRAFFIC_RAG_CHUNKS_PATH = "C:\PROJECT\GP-corpus-clean-v2\data\laws\workspace_v2\build\gold_audit_20260916\candidate\corpus_v1_chunks.jsonl"
$env:TRAFFIC_RAG_DEFAULT_RETRIEVER = "bm25_safe_router"
$env:TRAFFIC_RAG_BIND_HOST = "127.0.0.1"
$env:TRAFFIC_RAG_BIND_PORT = "8000"
python -m uvicorn traffic_rag.api.local_main:app --host 127.0.0.1 --port 8000 --workers 1
```

FE chạy terminal khác (chỉ UI/mock khi mở trực tiếp bằng HTTP):

```powershell
cd frontend
$env:VITE_TRAFFIC_RAG_API_BASE = "http://127.0.0.1:8000"
$env:VITE_TRAFFIC_RAG_MOCK = "true"
npm run dev -- --host 127.0.0.1 --port 5173
```

Để chạy FE thật với BE local hoặc FE Vercel, phải dùng tunnel HTTPS
(Cloudflare Tunnel/ngrok) trỏ vào port 8000, rồi đặt
`VITE_TRAFFIC_RAG_API_BASE` thành URL API tunnel và đặt
`TRAFFIC_RAG_ALLOWED_ORIGIN` thành đúng HTTPS origin của FE tunnel/Vercel.
Browser của user không thể gọi trực tiếp `localhost:8000` trên máy dev.

## Phạm vi retriever hiện tại

Runtime production/local hiện dùng `bm25_safe_router` làm route an toàn và
rollback. Bản E5 + RRF đạt benchmark sealed holdout v3f đang là adapter/eval
đóng băng, chưa được tự động bật vào `RuntimeRetriever`; không đặt biến môi
trường giả để tuyên bố runtime đang chạy E5. Khi port E5 vào runtime phải có
canary riêng và giữ BM25 làm rollback.

## Kiểm tra trước khi demo

```powershell
cd frontend
npm run build
npm run test
```

BE tối thiểu:

```powershell
python -m py_compile traffic_rag/api/local_main.py
python -c "from traffic_rag.config import load_production_config; print(load_production_config({'TRAFFIC_RAG_ENV':'local','TRAFFIC_RAG_CHUNKS_PATH':'data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl'}).chunks_path)"
```

## Nguồn tham khảo

- FE ổn định và local entrypoint: dự án cũ `C:\PROJECT\GP`, các commit quanh
  `4e79de6` (renew anonymous session) và `0c217b9` (clarification completion).
- Corpus candidate đang dùng: `data/laws/workspace_v2/build/gold_audit_20260916/candidate/`.
- Kết quả benchmark sealed holdout: `data/laws/workspace_v2/eval/sealed_holdout_v3f/`.
