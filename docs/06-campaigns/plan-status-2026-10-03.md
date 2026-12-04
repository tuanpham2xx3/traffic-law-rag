# Trạng thái kế hoạch dự án — 2026-10-03

## Đã hoàn thành và có bằng chứng

- FE `https://pl.tuanpq.com` và BE `https://apipl.tuanpq.com` đang live trên Daytona v65.
- Health live/ready pass; warmed=true; worker 2/2; log gần nhất không có worker failure/restart.
- Refusal taxonomy v2: local gate pass; holdout live 35/35 pass sau adjudication taxonomy.
- Gold live qua Playwright: 15/15 case; fact recall 1.0; citation recall 1.0; citation precision 1.0; refusal 3/3.
- Functional Playwright: 2/2 pass, gồm reload/history, XSS, feedback và responsive flow.
- Light-load: baseline, 2 concurrent, 5 concurrent và recovery đều pass; health sau burst 200.
- Scope hardening và source-abstention fail-closed đã được triển khai, không nới kiểm chứng nguồn.
- FE/BE regression cục bộ và graphify đã được cập nhật ở các lượt thay đổi gần nhất.

## Còn phải làm trước khi gọi là nghiệm thu đồ án hoàn chỉnh

### P0 — cần làm tiếp

- Chạy security Playwright suite trên v65: **đã pass**, verification failures=0.
- Bộ Gold mở rộng **90 câu đã được đóng băng**; live run 90 câu còn phải chạy.
- Đo retrieval riêng: Candidate Recall@10/@20, MRR@10, nDCG@10, all-hit; hiện chưa có số liệu live v65 mới.
- Audit citation/PDF đầy đủ: đúng doc/điều/khoản/điểm, URL, `#page`, inline PDF và citation cho từng ý của câu đa ý.
- Chạy nhóm parser/RF15 tự nhiên còn thiếu: thiếu dữ kiện, tiếng lóng, đa ý, follow-up giữ context, xe điện/xe tải/xe buýt.
- Kiểm tra mobile/desktop/zoom, mất mạng–reconnect, timeout/5xx, session expiry và gửi liên tiếp nhiều câu bằng report riêng.

### P1 — nên làm sau P0

- Hoàn thiện benchmark 160 case theo ma trận trong `docs/plans/e2e-audit-and-demo-readiness.md`.
- Load API 1/5/10 đã chạy: 1/5 không lỗi; 10 có 6 accepted + 4 controlled 429, không có transport failure. CPU/RAM/token/chi phí vẫn cần ghi bổ sung.
- Ghi release manifest/hash, rollback procedure và kiểm tra restart không mất env/config.
- Kiểm tra dung lượng Daytona/R2 và ngưỡng cảnh báo.
- Hoàn thiện báo cáo đồ án: baseline, ablation, lựa chọn parser/reranker/LangGraph, metric trước–sau và failure analysis.

## Chủ động để sau, chưa phải blocker demo

- Bổ sung validity timeline: ngày hiệu lực, hết hiệu lực, sửa đổi/bãi bỏ theo mốc thời gian.
- Mở rộng corpus văn bản còn thiếu (bảo hiểm, phí BOT, đổi GPLX quốc tế và nhóm phụ lục chưa được index).
- Fine-tune reranker/embedding trên Colab; chỉ làm sau khi có Gold holdout đủ lớn.
- BM25 parameter grid search và nghiên cứu reranker khác.
- JWT/login đầy đủ; demo hiện dùng guest session/tab/IP theo phạm vi đã chốt.
- Shared checkpoint/Redis/Supabase backup và multi-worker durable memory.
- Admin/HITL console, analytics nâng cao và real-time corpus hot reload.

## Kết luận

Demo hiện **đạt mức DEMO_READY có điều kiện**. Blocker thực sự còn lại là security suite v65, retrieval/citation audit mở rộng và bộ benchmark Gold lớn hơn; các mục timeline, auth đầy đủ, fine-tune và mở rộng corpus không cần chặn demo hiện tại.
