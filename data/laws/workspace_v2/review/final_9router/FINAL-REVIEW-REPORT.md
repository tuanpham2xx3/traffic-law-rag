# Final OCR review — Gemini 3.1 Pro via 9Router

## Kết quả

- Phạm vi: 21 file Markdown, 718 trang có marker.
- Model: `ag/gemini-3.1-pro-low` qua `http://127.0.0.1:20128/v1`.
- Kết quả: 446 trang `clean`, 271 trang `issues_found`, 1 trang `uncertain`, 0 lỗi sau khi retry.
- 108 đề xuất đạt toàn bộ guard an toàn và đã được áp dụng vào bản reviewed.
- 536 đề xuất còn lại không tự áp dụng; giữ nguyên text nguồn và đưa vào `review_queue.jsonl`.
- Usage ghi nhận qua 9Router: 3.686.508 prompt tokens + 102.118 completion tokens = 3.788.626 tokens.

## Cách review

- Bản đã rà theo từng văn bản: `documents/normative/` và `documents/forms_raw/`.
- Bản gom một file: `reviewed_corpus.md`.
- Danh sách từng trang và verdict: `page_reviews.jsonl`.
- Ledger sửa đổi, gồm trạng thái và lý do block: `correction_ledger.jsonl`.
- Chỉ mục cần xem thủ công: `review_queue.jsonl`.
- Candidate chunk/embedding input sau review: `build/candidate/corpus_v1_chunks.jsonl`.

## Chính sách an toàn

Không tự sửa các đề xuất chạm số điều, khoản, điểm, số hiệu văn bản, ngày,
đơn vị hoặc giá trị số nếu không đạt đủ điều kiện định vị và độ tin cậy. Các
đề xuất `layout_loss`, `word_break`, `strange_character` còn lại cũng phải
đối chiếu PDF trước khi chấp nhận. 8 file phụ lục/mẫu vẫn nằm ngoài normative
index; 192 table facts pending cũng không được đưa vào candidate.

## Lệnh dựng lại candidate

```powershell
cd C:\PROJECT\GP-corpus-clean-v2
py -3 -m scripts.build_corpus_v2_candidate `
  --documents-root data/laws/workspace_v2/review/final_9router/documents `
  --out-root data/laws/workspace_v2/review/final_9router/build
```

Candidate hiện có 4.690 chunk luật + 395 table-fact chunk = 5.085 chunk,
không trùng ID. Chưa promotion vào `data/laws/chunks` production.
