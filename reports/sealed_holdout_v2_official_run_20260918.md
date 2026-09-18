# Sealed holdout v2 — official run

Run này đã thực thi đủ 60/60 case một lần, dùng đúng frozen manifest/protocol, biến thể `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf`, E5-base cache đã khóa và model `ag/gemini-3-flash` qua 9Router. Không có API error; reservation đã được tạo nên lượt này không được chạy lại hay sửa số liệu.

## Kết quả

| Metric | Kết quả | Ngưỡng | Đánh giá |
|---|---:|---:|---|
| any recall@10 | 0.9833 | 0.95 | đạt |
| mean relevant chunk recall@10 | 0.8693 | 0.85 | đạt |
| supporting document recall@10 | 1.0000 | 0.95 | đạt |
| per-group any recall@10 | 0.8333 | 0.80 | đạt |
| citation faithfulness | 1.0000 | 0.98 | đạt |
| expected citation hit rate | 0.9333 | 0.95 | chưa đạt |
| required-fact coverage | 0.9678 | 0.90 | đạt |
| insufficient-context acknowledgement | 0.8333 | 0.90 | chưa đạt |
| unsupported decisive claims | 4 | 0 | chưa đạt |
| retrieval p95 | 380.68 ms | 500 ms | đạt |
| answer p95 | 11626.60 ms | 20000 ms | đạt |
| API error rate | 0.0000 | 0.05 | đạt |

**Decision:** `FAIL_QUALITY`, không phải lỗi hạ tầng và chưa đủ điều kiện gọi là demo candidate theo protocol.

## Diễn giải

Retriever đã qua gate: bắt đúng tài liệu gần như toàn bộ, không vượt ngân sách latency. Phần còn thiếu nằm ở answer policy/evaluation: một số câu trả lời không trích đúng citation kỳ vọng, 1/6 câu thiếu context không nêu rõ dữ kiện còn thiếu, và 4 câu có khẳng định quyết định nhưng không có citation được giữ lại.

## Việc cần làm ở vòng kế tiếp

1. Giữ nguyên corpus, frozen holdout và E5 cache; không điều chỉnh dữ liệu để nâng điểm hồi cứu.
2. Sửa answer adapter/prompt: bắt buộc mọi mệnh đề quyết định phải có citation trong context; với nhóm `insufficient_context`, phải nêu rõ trường thông tin còn thiếu và các nhánh có thể xảy ra.
3. Bổ sung lưu per-case report để truy nguyên từng lỗi citation/unsupported claim trước khi freeze vòng mới.
4. Chạy dev replay trên cùng 60 case bằng một reservation mới, kiểm tra đủ các lỗi trên; chỉ sau khi đạt mới tạo frozen bundle/manifest mới và chạy official run kế tiếp.

Artifacts: `data/laws/workspace_v2/eval/sealed_holdout_v2/official-run/decision.json` và `receipt.json`.
