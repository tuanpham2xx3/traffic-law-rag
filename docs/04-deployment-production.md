# 04. Triển khai Cục bộ, Cấu hình Môi trường & Benchmark Vận hành

Tài liệu này mô tả cách khởi chạy Traffic-RAG trên máy cục bộ, bộ cờ cấu hình môi trường (Phase 2–4) và các chỉ số vận hành. **Hướng dẫn đóng gói & deploy Production v1.1 (Daytona VPS + Vercel + Rollback) xem tại [`deploy/DEPLOY_V1_1.md`](../deploy/DEPLOY_V1_1.md).**

## 1. Khởi chạy Demo Cục bộ (One-Command Local Launch)

Chuẩn bị file `.env` từ [`.env.example`](../.env.example) (bổ sung khóa LLM thực nếu chạy chế độ sinh câu trả lời live; không commit `.env` lên git):

```powershell
# Chạy kiểm tra + khởi động Backend (127.0.0.1:8000) & Frontend (127.0.0.1:5173)
powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -EnableReranker
```

Tham số hỗ trợ của [`scripts/verify_and_run_local.ps1`](../scripts/verify_and_run_local.ps1):
- `-VerifyOnly`: Chỉ xác minh môi trường, corpus và SHA-256 của 6 file ONNX trong `MANIFEST.json`, không bật server.
- `-EnableReranker`: Bật `TRAFFIC_RAG_RERANKER_ENABLED=true` với `models/legal-reranker-int8/model-int8.onnx`.
- `-SkipFrontend`: Chỉ khởi chạy FastAPI backend (`traffic_rag.api.local_main:app`, `1` worker).
- `-BackendPort` (mặc định `8000`), `-FrontendPort` (mặc định `5173`).
- Tự động sinh `TRAFFIC_RAG_SESSION_SECRET` tạm thời (48 bytes ngẫu nhiên) nếu chưa cấu hình, và cấu hình `TRAFFIC_RAG_ALLOWED_ORIGIN=http://127.0.0.1:5173`.

## 2. Các Biến Môi trường Quan trọng (Phase 2, 3, 4)

Từ [`.env.example`](../.env.example) và [`traffic_rag/runtime/retriever.py`](../traffic_rag/runtime/retriever.py):

| Biến môi trường | Mặc định | Ý nghĩa |
|---|---|---|
| `RETRIEVER_VARIANT` | `bm25_safe_router` | Biến thể bộ truy hồi BM25 có lọc phạm vi an toàn |
| `TRAFFIC_RAG_RF15_ENABLED` | `true` | Bật bộ lập kế hoạch & chính sách phạm vi RF15 |
| `TRAFFIC_RAG_PARSER_V2_MODE` | `serve` | Bật Parser V2 (`canary_percent=100`, `kill_switch=false`) |
| `TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE` | `serve` | Cho phép nhánh candidate evidence cho câu tham chiếu ngoài profile |
| `TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD` | `true` | Kiểm chứng con số theo vai trò và loại bỏ số thứ tự danh sách |
| `TRAFFIC_RAG_RERANKER_ENABLED` | `false` | Bật/tắt CPU ONNX INT8 reranker (`-EnableReranker` bật `true`) |
| `TRAFFIC_RAG_RERANKER_MODEL_PATH` | `models/legal-reranker-int8/model-int8.onnx` | Đường dẫn model ONNX INT8 chuẩn |
| `TRAFFIC_RAG_RERANKER_CANDIDATE_K` | `20` | Số ứng viên BM25 đưa vào reranker |
| `TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS` | `5000` | Ngân sách thời gian CPU tối đa (ms) trước khi fallback |
| `TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED` | `false` | **Opt-in P4:** Bật phân rã mệnh đề & hợp nhất bằng chứng |
| `TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED` | `false` | **Opt-in P4:** Kéo thêm khoản/điểm cùng Điều khi P4 chạy |
| `TRAFFIC_RAG_ARTICLE_CLAUSE_PULL_MAX` | `3` | Số khoản tối đa kéo thêm mỗi Điều (`1..10`) |
| `TRAFFIC_RAG_PDF_BASE_URL` | `""` | URL gốc phục vụ PDF công khai cho trình xem `/viewer?citation=...` |

> [!TIP]
> Trong `v1.1` (đã có batching & dedup ONNX P4), ngân sách mặc định `TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS=5000` đáp ứng `87/87` (`0` ca vượt 5s trên `Expanded90`). Để trình diễn phân tách đa mệnh đề ở `.env` cục bộ:
> `TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED=true`
> `TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED=true`
> `TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS=5000`

## 3. Kiểm chứng Tổng quát trên Unseen Vietnamese Slang & Multi-Claim (`v1.1`)

Nguồn: [`FINAL_E2E_REPORT.md`](../reports/v1.1/FINAL_E2E_REPORT.md), [`expanded90_v1_0_summary.json`](../reports/v1.1/expanded90_v1_0_summary.json) và [`expanded90_v1_1_summary.json`](../reports/v1.1/expanded90_v1_1_summary.json).

- **Quy mô tập mới hoàn toàn (disjoint với `validation70` và `Expanded90`):** **`16`** truy vấn (tiếng lóng tiếng Việt, đa mệnh đề, chuyển tiếp hiệu lực, và ngoài phạm vi).
- **Tổng đạt (`v1.1`):** **`16/16` (`100.00%`)** (nâng từ `14/16` / `87.50%` ở `v1.0` sau khi xử lý `slang_04_car_alcohol_low` và `multi_01_motorbike_speed_over20_fine_points`).
  - **Answerable completed:** **`12/12`** (bao gồm `"bằng cũ có cần đổi ngay ko?"`, `"vượt đèn đỏ xe máy mất mấy củ với bị trừ mấy điểm?"`, `"đi xe máy k đội mũ bảo hiểm bị phạt bn tiền z?"`, `"ngồi ghế phụ ô tô ko thắt dây an toàn có bị phạt k?"`, và `3/3` câu chuyển tiếp TT-79 / GPLX A1).
  - **Out-of-scope refusals preserved:** **`4/4`** (phí BOT 2026, luật Thái Lan, tra cứu điểm GPLX cá nhân, cấp lại bảo hiểm ô tô).
  - **P4 multi-claim triggered:** **`2/16`**.

## 4. Benchmark Tải Đồng thời 1 / 5 / 10 Workers (`v1.0 → v1.1`)

Chạy trên CPU 12 nhân (`cpu_count=12`) với `RuntimeRetriever` (`bm25_safe_router`) + ONNX INT8 + P4 (`claim_evidence_union_enabled=true`, `article_clause_expansion_enabled=true`, `reranker_max_latency_ms=30000.0`) theo [`expanded90_v1_1_summary.json`](../reports/v1.1/expanded90_v1_1_summary.json) (đối chiếu mốc `v1.0` tại [`expanded90_v1_0_summary.json`](../reports/v1.1/expanded90_v1_0_summary.json)):

| Workers | Requests | Errors | `v1.1` P50 / P95 (ms) | `v1.1` Throughput (req/s) | `v1.1` Peak RSS (MB) | `v1.0` P95 (ms) / Req/s |
|---:|---:|---:|---:|---:|---:|---:|
| `1` | `10` | `0` | `1653.62 / 2403.21` | **`0.6090`** | `742.61` | `3492.68 / 0.4878` |
| `5` | `15` | `0` | `3579.41 / 4715.44` | **`1.3898`** | `1144.82` | `7210.82 / 1.2262` |
| `10` | `20` | `0` | `4961.85 / 8234.63` | **`1.5016`** | `1721.41` | `12069.64 / 1.1671` |

- Toàn bộ `45/45` request trên cả 3 mức đồng thời hoàn tất với **`0` lỗi** và **`0` reranker fallback**.
- Khi nâng cấp `v1.1`, throughput tăng **`+13.3%` đến `+28.7%`** và `P95` giảm trên cả 3 mức tải; Peak RSS giữ ổn định ở `1721.41 MB` tại 10 workers (chi tiết giới hạn xem [05-limitations-and-next-work.md](./05-limitations-and-next-work.md)).
