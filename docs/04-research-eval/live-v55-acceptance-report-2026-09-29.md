# Báo cáo nghiệm thu live v55 — 2026-09-29

## Phạm vi

- FE: `https://pl.tuanpq.com/chat`
- BE: `https://apipl.tuanpq.com`
- Release: `rag-v55-fast-legal-routing`
- Rollback: `rag-v54-soft-conversation-routing`

## Thay đổi chính

v54 dùng intake AI cho cả một số câu pháp lý đã rõ, làm tăng thêm một lượt gọi model
không cần thiết. v55 chia lại tuyến:

- Câu pháp lý giao thông đã rõ (luật, thông tư, hiệu lực, GPLX, phí đường bộ,
  bảo hiểm, đăng ký/biển số) đi thẳng vào RAG.
- Câu mơ hồ, ngoài phạm vi và prompt injection vẫn qua intake AI.
- Prompt injection có chèn thêm từ khóa pháp luật không được phép lợi dụng tuyến nhanh.

## Kết quả Gold 15 câu

| Chỉ số | v54 | v55 |
| --- | ---: | ---: |
| Terminal | 15/15 | 15/15 |
| Required fact recall | 100% | 100% |
| Citation recall | 100% | 100% |
| Citation precision | 100% | 100% |
| Refusal đúng | 3/3 | 3/3 |
| P50 | 4.875 giây | 2.814 giây |
| P95 | 15.909 giây | 9.102 giây |
| Hard failure | 0 | 0 |

So với v54, P50 giảm khoảng 42,3% và P95 giảm khoảng 42,8%, trong khi toàn bộ
chỉ số chất lượng được giữ nguyên.

## Các gate nghiệm thu

- Natural-language và multi-turn smoke: 12/12 pass, 0 false-refusal.
- Security pentest: pass; CSP, HSTS, frame-ancestors và nosniff đều có hiệu lực;
  CSRF, hostile origin, oversized request và cross-session access đều bị chặn.
- Functional UI: pass; gửi câu hỏi, citation panel, feedback, XSS escaping và mobile
  layout đều đạt.
- Light load: pass ở baseline, 2 guest và 5 guest đồng thời; recovery pass; health
  sau burst trả 200.
- Python regression liên quan: 47/47 pass.
- Frontend: 126/126 test pass; lint pass; production build pass.
- Guest history: pass live; câu hỏi và câu trả lời vẫn được khôi phục sau khi reload cùng tab.
- Source parity: logic guest-history từ release live đã được merge chọn lọc về package chính;
  backend regression 1548/1548 pass, gồm integration test lưu và khôi phục hội thoại guest.
- Source-parity canary: không promote; full local overlay bị false `out_of_scope` ở câu
  “bốc đầu xe máy phạt mấy” trong khi v55 trả lời đúng. Chi tiết tại
  `docs/04-research-eval/source-parity-canary-2026-09-29.md`.

## Tài nguyên live

- Một Uvicorn worker đang chạy trên port 8000.
- RSS tại thời điểm nghiệm thu: khoảng 1,49 GiB.
- Disk sandbox: 6,3/10 GiB, còn khoảng 3,8 GiB.
- Health ready: HTTP 200.

## Artifact

- Gold: `data/laws/eval/live_playwright_gold/20260929-v55-gold/`
- Natural smoke: `data/laws/eval/live_playwright_gold/20260929-v55-natural-smoke/`
- Security: `data/laws/eval/live_playwright_gold/20260929-v55-security/`
- Functional: `data/laws/eval/live_playwright_gold/20260929-v55-functional/`
- Guest history reload: `data/laws/eval/live_playwright_gold/20260929-v55-guest-history-r6/`
- Load: `data/laws/eval/live_playwright_gold/20260929-v55-load/`

## Kết luận

v55 đạt gate demo hiện tại và đã được promote. v54 được giữ nguyên làm rollback.
Lịch sử guest đã hoạt động theo device cookie + tab trình duyệt, có TTL và khôi phục được
sau reload. Không dùng IP làm định danh chính để tránh gộp nhầm nhiều người dùng chung mạng.
## Full live Gold rerun after FE harness stabilization (2026-09-29)

The complete 15-case Gold suite was rerun sequentially through the deployed FE
and v55 API after adding a 1.5-second bootstrap settling window and optional
case filtering to the Playwright harness.

- Terminal cases: **15/15**
- Required fact recall: **1.000**
- Citation recall: **1.000**
- Citation precision: **1.000**
- Refusal correctness: **3/3**
- Successful answer/refusal rate: **1.000**
- Hard failures: **0**
- P50 latency: **4.192 s**
- P95 latency: **6.038 s**

Raw results: `data/laws/eval/live_playwright_gold/20260929-v55-full-fixed-harness/gold-results.jsonl`

Scored report: `data/laws/eval/live_playwright_gold/20260929-v55-full-fixed-harness/scored/`

