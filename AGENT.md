# Agent Operating Notes

File này lưu quy ước làm việc cho các agent khi thao tác trong repo này. Mục tiêu là sau mỗi đợt triển khai, agent tự cập nhật báo cáo, kết quả kiểm thử và định hướng tiếp theo mà không cần người dùng nhắc lại.

## Quy tắc sau mỗi đợt triển khai

Khi hoàn thành một thay đổi có liên quan đến code, dữ liệu, research, benchmark hoặc tài liệu:

1. Cập nhật hoặc tạo báo cáo tổng kết trong `docs/`.
2. Báo cáo phải có tối thiểu: phạm vi đã làm, artifact đã tạo/sửa, lệnh đã chạy, kết quả test/benchmark, đánh giá, rủi ro còn lại và hướng tiếp theo.
3. Nếu có Markdown trong `docs/`, chạy lại:

```powershell
py -3 -m tools.docs.build_docs_html
```

4. Nếu có thay đổi code hoặc test, chạy test phù hợp. Với thay đổi research/retrieval hiện tại, ưu tiên:

```powershell
py -3 -m pytest -q
```

5. Nếu có benchmark/research mới, sinh report JSON/MD/CSV riêng trong `data/laws/eval/research/`, không ghi đè report cũ nếu chưa có lý do rõ ràng.
6. Ghi rõ quyết định kỹ thuật: đổi default hay chưa đổi default, và lý do.
7. Chỉ coi công việc là xong khi đã có kết luận dựa trên test/metric, không chỉ dựa trên cảm giác demo.

## Quy tắc tài liệu tiếng Việt

- Viết báo cáo bằng tiếng Việt có dấu, lưu UTF-8.
- Tránh để terminal mojibake làm hỏng nội dung file; khi đọc bằng PowerShell nên dùng `Get-Content -Encoding UTF8`.
- Tên file báo cáo nên rõ pha/phạm vi, ví dụ `docs/05-phase-plans/traffic-rag-giai-doan-4-bao-cao-tong-ket-danh-gia.md`.
- Nếu tạo báo cáo Markdown mới trong `docs/`, build lại HTML để có bản đọc trong `docs/generated/html/`.

## Trạng thái kỹ thuật hiện tại

Tính đến 2026-06-24:

- Production/default retriever lịch sử vẫn là `bm25_safe_router`, nhưng Gold v2 cho thấy `bm25_baseline` có retrieval metric tốt hơn; cần change riêng nếu chuyển default.
- E5-base đã chạy được trực tiếp trong repo và có cache local, nhưng dense/hybrid E5 chưa đủ để đổi default.
- Phase 4 reranker/graph đã có script research tại `research/phase4_retrieval.py`.
- Phase 4 từng pass gate trên 40 case; trên Gold v2, best candidate `graph_bm25_e5_safe_full_top20` không vượt true baseline `bm25_baseline`.
- Candidate thực dụng hơn về latency là `rerank_bm25_safe_top50`.
- Gold v2 đã có 120 intent source-verified (70 Dev / 20 Validation / 30 Test), còn chờ Human Approval để thành bản final.

## Lệnh tham chiếu nhanh

Chạy full test:

```powershell
py -3 -m pytest -q
```

Build docs HTML:

```powershell
py -3 -m tools.docs.build_docs_html
```

Chạy Phase 4 benchmark có E5 cache:

```powershell
py -3 -m traffic_eval.retrieval.phase4_retrieval --top-k 10 --include-e5 --e5-device cuda --e5-batch-size 4 --e5-no-progress --e5-local-files-only --out-dir data/laws/eval/research/phase4_reranker_demo
```

Đọc báo cáo tổng kết Phase 4:

```text
docs/05-phase-plans/traffic-rag-giai-doan-4-bao-cao-tong-ket-danh-gia.md
docs/generated/html/traffic-rag-giai-doan-4-bao-cao-tong-ket-danh-gia.html
```
