# Corpus v2 tooling

Workspace này chỉ giữ luồng tạo corpus và embedding. FE, BE, auth, deploy và
runtime production không thuộc phạm vi chuyển giao.

## Nguồn được phép đưa vào candidate

- `documents/normative/`: văn bản quy phạm đã duyệt.
- `documents/tables_semantic/approved_table_facts.jsonl`: dữ kiện bảng đã duyệt.

Hai nguồn sau bị loại mặc định:

- `documents/forms_raw/`: phụ lục/biểu mẫu thô, chỉ dùng để đối chiếu.
- `review/pending/table_facts_pending.jsonl`: dữ kiện bảng chưa duyệt.

## Lệnh build

Rà lần cuối toàn bộ Markdown qua Gemini 3.1 Pro/9Router (có cache và không ghi
đè nguồn):

```powershell
py -3 -m scripts.review_clean_corpus_9router --workers 32 --model ag/gemini-3.1-pro-low
```

Kết quả gom tại `data/laws/workspace_v2/review/final_9router/`, gồm bản từng
file, `reviewed_corpus.md`, page reviews, correction ledger và review queue.

```powershell
py -3 -m scripts.build_corpus_v2_candidate
```

Kết quả nằm trong `data/laws/workspace_v2/build/`; lệnh không ghi vào
`data/laws/chunks` và không thay đổi corpus production.

Khi máy đã cài dependency trong `embedding/requirements.txt`, có thể tạo E5:

```powershell
py -3 -m scripts.build_corpus_v2_candidate --embed --device cuda
```

Lần chạy E5 đầu tiên cần Internet để tải weight
`intfloat/multilingual-e5-base`. Sau khi model đã nằm trong cache, thêm
`--local-files-only` để chạy hoàn toàn offline.

Embedding dùng `enriched_text` cho table facts (có văn bản, chú thích và trang),
còn chunk luật dùng `text`. File `candidate_manifest.json` ghi rõ số lượng đầu
vào, phần bị loại và checksum của chunks để truy vết đúng phiên bản.

## Thành phần lõi đã giữ

- OCR v2 theo trang, Tesseract/PaddleOCR và review Gemini qua 9Router.
- Kiểm tra lỗi OCR tiếng Việt, provenance theo trang và quality scoring.
- Phân biệt bảng thật/bảng giả, chuyển bảng thành semantic row facts.
- Chunk luật, BM25, lookup và table-fact chunks.
- Local multilingual-E5 và bộ retrieval evaluation hiện có của dự án.

Các script sửa tay cho từng tài liệu và artifact chạy thử cũ không được mang
sang, vì chúng không phải pipeline tái sử dụng.
