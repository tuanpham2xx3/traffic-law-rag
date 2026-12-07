# Tài liệu Kỹ thuật & Báo cáo Nghiệm thu — Traffic-RAG (`v1.1` / `v1.2.0`)

Thư mục này tổng hợp kiến trúc hệ thống, quá trình thực nghiệm, báo cáo đánh giá End-to-End (`v1.0 → v1.1`), quy trình triển khai production và kịch bản demo bảo vệ cho **Traffic-RAG**.

> [!NOTE]
> Toàn bộ lịch sử nghiên cứu gốc (`17.419` file gồm pipeline OCR 37 nguồn luật, `bundle-v5`, log Colab `TRAIN431` và các phiên bản đánh giá trung gian) được bảo toàn nguyên vẹn trên nhánh `archive/research-full`.

---

## Mục lục Tài liệu

| Tài liệu | Nội dung chính | Liên kết |
|---|---|---|
| **01. Tổng quan Hệ thống** | Kiến trúc pipeline RAG, corpus runtime (`12` văn bản / `4.825` chunks), ONNX INT8 reranker (`112,76 MB`), P4 Claim-Wise Evidence Union và 6 cổng xác minh | [01-system-overview.md](01-system-overview.md) |
| **02. Hành trình Nghiên cứu** | Quá trình từ baseline `BM25` → `P4` → `TRAIN431` → `anchoring-v1` → vòng lặp Colab Pro+ P5 & kỷ luật Locked Test | [02-research-journey.md](02-research-journey.md) |
| **03. Báo cáo Đánh giá E2E** | Đối chiếu toàn diện `v1.0 → v1.1`: `Expanded90` P4 (`-50.3%` P95), Live Gemini `90/90`, Locked Test 100 câu (`RESEARCH_ONLY`), benchmark VPS P6 & Load Test | [03-e2e-evaluation-report.md](03-e2e-evaluation-report.md) |
| **04. Vận hành & Demo Cục bộ** | Cấu hình cờ runtime, kiểm chứng `Unseen Slang`, Load Test `1/5/10` workers và chạy demo cục bộ | [04-deployment-production.md](04-deployment-production.md) |
| **05. Giới hạn & Hướng phát triển** | Các giới hạn đã xử lý ở `v1.1`, giới hạn phương pháp/tọa độ trang PDF và lộ trình tiếp theo | [05-limitations-and-next-work.md](05-limitations-and-next-work.md) |
| **06. Kịch bản Demo Bảo vệ** | 6 truy vấn demo chuẩn hóa (đa mệnh đề, mức phạt định lượng, hiệu lực chuyển tiếp, ngoài phạm vi OOS, mở PDF) | [06-defense-demo-script.md](06-defense-demo-script.md) |

## Tài liệu Đóng gói & Biên nhận Số liệu Gốc

- **Hướng dẫn Deploy Production (VPS Daytona + Cloudflare Tunnel + Vercel + Tarball):** [DEPLOY_V1_1.md](../deploy/DEPLOY_V1_1.md)
- **Báo cáo Tổng kết E2E `v1.1.0` gốc & Biên nhận JSON (`reports/v1.1/`):** [FINAL_E2E_REPORT.md](../reports/v1.1/FINAL_E2E_REPORT.md) · [live_gemini_report.md](../reports/v1.1/live_gemini_report.md)
