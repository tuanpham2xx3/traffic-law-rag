# Traffic-RAG - Plan OCR Paddle + Gemini 3.1 review toàn corpus

Ngày chốt: 2026-09-06  
Branch lập plan: `wip/pre-demo-no-auth-ip-history`  
Trạng thái: **P0-P3 đã có implementation và pilot thật; P4 full corpus/promotion chưa chạy**

## 1. Mục tiêu

Xây lại corpus từ PDF theo đúng loại tài liệu, sau đó dùng Gemini 3.1 Pro qua
9Router để rà **mọi trang**, phát hiện từ vô nghĩa, ký tự lạ và lỗi OCR còn sót.
Kết quả mới chỉ được promote nếu không làm sai Điều/Khoản/Điểm, số tiền, ngày
tháng, đơn vị, biển số và không làm giảm chất lượng retrieval/RAG.

Plan này không dùng Codex để đọc và sửa từng trang. Codex chỉ triển khai pipeline,
test và tổng hợp report; chi phí rà nội dung đi qua API Gemini của 9Router tại
`C:\PROJECT\9Rounter`.

## 2. Quyết định đã chốt

1. Không OCR đồng loạt mọi PDF.
2. PDF có text layer tốt: giữ text từ `pdfplumber`/PyMuPDF, không rasterize.
3. PDF scan ảnh: PaddleOCR PP-OCRv5 multilingual là candidate chính.
4. Tesseract `vie+eng` giữ làm fallback và đối chứng.
5. Trang có bảng, nhiều cột hoặc layout khó: chạy PP-StructureV3; MinerU được giữ
   làm candidate phụ cho đến khi benchmark chứng minh tốt hơn.
6. Có thể dùng OCRmyPDF để xoay, deskew và clean ảnh đầu vào; không dùng `force`
   cho PDF born-digital.
7. Gemini 3.1 Pro rà 100% trang sau extraction/OCR, kể cả trang không bị rule
   deterministic báo lỗi.
8. Gemini chỉ trả structured findings và patch đề xuất. Không cho model tự ghi đè
   corpus, tự tóm tắt hay viết lại câu luật.
9. Bản PDF gốc và output OCR thô là immutable. Mọi sửa đổi phải có audit trail.
10. Chỉ rebuild BM25/chunk/index sau khi candidate qua đủ quality gate.

## 3. Luồng xử lý cuối cùng

```text
PDF gốc (immutable)
  -> phân loại từng trang
     -> text layer tốt: pdfplumber/PyMuPDF
     -> scan sạch: PaddleOCR PP-OCRv5
     -> scan lệch/mờ: preprocess -> PaddleOCR
     -> bảng/layout khó: PP-StructureV3
     -> backend lỗi hoặc chất lượng kém: Tesseract vie+eng
  -> chuẩn hóa Unicode/NFC và safe fixer deterministic
  -> rule scanner tìm ký tự lạ, mojibake, token vô nghĩa, cấu trúc luật bất thường
  -> Gemini 3.1 Pro qua 9Router rà từng trang
  -> validate structured response + đối chiếu invariant pháp lý
  -> apply tự động patch an toàn / đưa patch mơ hồ vào hàng chờ review
  -> tạo Markdown candidate
  -> chunk + BM25 candidate
  -> OCR/retrieval/RAG regression gates
  -> promotion hoặc rollback
```

## 4. Phân loại PDF và chọn backend

Phân loại ở mức **page**, không chỉ mức file, vì một PDF có thể vừa có trang text
vừa có trang scan.

| Nhóm trang | Dấu hiệu | Backend mặc định |
|---|---|---|
| `native_good` | Text đủ dài, Unicode tốt, thứ tự đọc hợp lý | pdfplumber/PyMuPDF |
| `native_broken` | Có text layer nhưng mojibake, thiếu dòng hoặc thứ tự sai | render + PaddleOCR; giữ text layer làm đối chứng |
| `scan_clean` | Gần như không có text layer, ảnh rõ | PaddleOCR PP-OCRv5 multilingual |
| `scan_degraded` | Xoay, lệch, nền bẩn, tương phản thấp | preprocess rồi PaddleOCR |
| `complex_layout` | Bảng, nhiều cột, biểu mẫu, phụ lục | PP-StructureV3; so với MinerU nếu cần |

Candidate score được tính theo trang dựa trên: ký tự lỗi, tỷ lệ từ tiếng Việt hợp
lệ, số heading Điều/Khoản/Điểm, độ đầy đủ dòng, layout/table preservation và các
invariant pháp lý. Không chọn backend chỉ vì output dài hơn.

## 5. Gemini 3.1 qua 9Router

### 5.1 Kết nối

- Base URL mặc định: `http://localhost:20128/v1`.
- Endpoint: `POST /v1/chat/completions` theo OpenAI-compatible contract.
- URL, API key và model ID lấy từ biến môi trường; không commit secret.
- Model yêu cầu: Gemini 3.1 Pro. Trước khi chạy phải gọi `/v1/models` và ghi model
  ID thực tế vào run manifest.
- Không hard-code theo tài liệu cũ của 9Router. Không chạy nếu model 3.1 Pro không
  có trong danh sách hiện tại.
- Không dùng combo fallback sang model khác cho bước audit. Response phải xác nhận
  đúng model/provider đã pin; lệch model thì request bị đánh fail và retry.

Biến môi trường dự kiến:

```text
OCR_REVIEW_BASE_URL=http://localhost:20128/v1
OCR_REVIEW_API_KEY=<secret>
OCR_REVIEW_MODEL=<model-id tra từ /v1/models>
OCR_REVIEW_TIMEOUT_SECONDS=180
OCR_REVIEW_CONCURRENCY=2
```

### 5.2 Đơn vị request

- Một request tương ứng một trang; trang quá dài chia thành đoạn có overlap nhưng
  vẫn giữ `doc_id`, `page`, `segment_index`.
- Input gồm text candidate, backend đã dùng, deterministic findings, và ảnh render
  của trang khi 9Router/provider xác nhận hỗ trợ image input.
- Nếu preflight image không hoạt động, audit text vẫn chạy nhưng trạng thái là
  `text_only`; trang scan không được auto-apply correction dựa riêng vào text.
- Dùng cache theo SHA-256 của ảnh trang + text + prompt version + model ID để resume
  mà không gọi lại trang đã hoàn thành.

### 5.3 Contract output bắt buộc

Gemini chỉ được trả JSON theo schema, không trả Markdown tự do:

```json
{
  "doc_id": "ND-168-2024",
  "page": 12,
  "verdict": "clean|issues_found|uncertain",
  "issues": [
    {
      "type": "garbage_token|strange_character|mojibake|word_break|legal_marker|number_or_unit|layout_loss",
      "original": "...",
      "suggestion": "...",
      "left_context": "...",
      "right_context": "...",
      "confidence": 0.0,
      "reason": "...",
      "source_support": "page_image|nearby_text|language_rule|none"
    }
  ]
}
```

Mỗi occurrence phải có context đủ để định vị duy nhất. JSON lỗi schema, thiếu
trang, duplicate hoặc quote không khớp text candidate đều bị reject.

### 5.4 Những gì Gemini phải tìm

- Unicode replacement/control/private-use characters, ký tự hộp, ký tự lạ.
- Mojibake và dấu tiếng Việt bị vỡ.
- Từ vô nghĩa do OCR ghép/tách sai; âm tiết đơn lẻ không hợp ngữ cảnh.
- Nhầm `0/O`, `1/l/I`, `5/S`, `8/B`; đặc biệt trong số điều, tiền và biển số.
- Heading Điều/Khoản/Điểm sai, thiếu hoặc nhảy số bất thường.
- Dòng lặp, header/footer lọt vào nội dung, hyphenation và mất khoảng trắng.
- Mất dòng, đảo thứ tự cột, bảng bị dẹt thành đoạn vô nghĩa.
- Không đánh dấu tên riêng, thuật ngữ chuyên ngành hoặc chữ viết tắt là rác nếu
  không có bằng chứng từ ảnh/ngữ cảnh.

## 6. Chính sách áp dụng correction

### Auto-apply

Chỉ áp dụng khi tất cả điều kiện cùng đúng:

- confidence đạt ngưỡng đã hiệu chỉnh trên gold set;
- `original` xuất hiện đúng một lần trong phạm vi định vị;
- patch không thay đổi chữ số, ký hiệu tiền, ngày, đơn vị hoặc identifier pháp lý;
- ảnh trang hoặc rule deterministic hỗ trợ correction;
- text sau sửa qua Unicode, structure và legal-invariant validators.

### Bắt buộc review hoặc giữ nguyên

- Mọi thay đổi liên quan Điều/Khoản/Điểm, số văn bản, số tiền, tỷ lệ, ngày tháng,
  đơn vị, biển số, mức phạt và thời hạn.
- Gemini không chắc chắn, không có ảnh đối chứng hoặc hai backend OCR bất đồng.
- Patch làm thay đổi quá nhiều ký tự hay viết lại cả câu.

Các trạng thái patch: `proposed`, `auto_accepted`, `human_accepted`,
`human_rejected`, `blocked_invariant`. Không xóa lịch sử patch.

## 7. Artifact và khả năng resume

```text
data/laws/preprocessed/_runs/ocr_v2/<run_id>/
  run_manifest.json
  page_routes.jsonl
  raw_candidates/<doc_id>/<page>.json
  deterministic_findings.jsonl
  gemini_reviews.jsonl
  rejected_responses.jsonl
  correction_ledger.jsonl
  review_queue.jsonl
  quality_summary.json
  quality_summary.md
```

`run_manifest.json` phải ghi: source hashes, code commit, Paddle/Tesseract version,
model ID thực tế, 9Router base URL không chứa secret, prompt version, concurrency,
token usage, số retry, thời gian và trạng thái từng trang.

## 8. Kế hoạch triển khai

### P0 - Preflight và baseline

- Freeze hash PDF gốc và snapshot corpus/BM25 hiện tại.
- Chọn gold 30 trang: 10 native, 10 scan sạch, 10 scan khó/bảng.
- Gán ground truth thủ công cho các trường pháp lý quan trọng.
- Khởi động 9Router; kiểm tra `/v1/models`, auth, model Gemini 3.1 Pro, JSON output,
  image input, timeout, usage và response model identity.
- Chạy baseline Tesseract/MinerU hiện tại và lưu report.

Exit: nguồn không đổi, gold có thật, 9Router preflight pass.

### P1 - Page classifier và Paddle adapters

- Thêm dependency PaddleOCR theo profile phù hợp GTX 1650 4GB.
- Implement PP-OCRv5 adapter, batch nhỏ mặc định `1-4`, có CPU fallback.
- Implement PP-StructureV3 adapter cho trang được route, không chạy toàn corpus.
- Giữ Tesseract adapter và contract `ExtractedDocument` hiện tại.
- Chuyển router từ document-level sang page-level, ghi lý do chọn backend.

Exit: unit test route và adapter pass; PDF native tốt không bị OCR; lỗi một trang
không làm mất cả tài liệu.

### P2 - Gemini reviewer qua 9Router

- Implement OpenAI-compatible client riêng cho offline ingestion.
- Structured schema validation, response-model pinning, retry/backoff, concurrency
  limit, token accounting, page cache và resume.
- Prompt bắt buộc preserve nguyên văn, chỉ liệt kê issue/patch.
- Chạy Gemini review cho **100% trang**, không chỉ trang rule scanner flag.
- Ghi clean verdict để chứng minh trang nào đã được rà.

Exit: số `reviewed_pages == total_pages`; không có trang âm thầm bị skip; restart
tiếp tục từ cache; secret không xuất hiện trong log.

### P3 - Correction engine và audit

- Merge deterministic findings với Gemini findings, deduplicate theo location.
- Thêm validators cho legal numbers, amounts, dates, units và structure.
- Apply bản vá an toàn vào candidate, tạo review queue cho phần còn lại.
- Re-run checker sau sửa; mọi patch có before/after, lý do và source support.

Exit: zero silent overwrite; rollback được về raw OCR hoặc PDF-extracted text cho
từng trang.

### P4 - Full run, rebuild và promotion

- Chạy toàn manifest theo run directory mới, không ghi đè corpus production.
- Rebuild chunks, lookup và BM25 candidate.
- Chạy retrieval gold, answer gold, citation/location và live demo smoke.
- So sánh baseline/candidate; chỉ promote bằng thao tác corpus release có backup.

Exit: tất cả promotion gates pass và có report trước/sau.

## 9. Test plan và cách chấm điểm

### Unit tests

- Page classifier cho native/scan/mixed/broken text layer.
- Paddle/PP-Structure adapter mapping sang `ExtractedDocument`.
- Gemini schema parser, malformed JSON, wrong model, retry, timeout và cache.
- Garbage/strange-character detector với tiếng Việt hợp lệ và tên riêng.
- Patch locator, duplicate text, legal invariant và rollback.

### Integration tests

- PDF mixed 5 trang đi đúng backend từng trang.
- 9Router mock: success, 429, 5xx, timeout, model fallback sai và resume.
- OCR -> Gemini -> patch -> Markdown vẫn giữ page metadata/table boundaries.
- Không có API key trong request log, report hay exception.

### Gold benchmark

Chấm theo trang và theo nhóm PDF, không chỉ trung bình toàn corpus:

- CER và WER trên text ground truth.
- Exact match cho Điều/Khoản/Điểm.
- Exact match cho số tiền, ngày tháng, phần trăm, đơn vị và biển số.
- Garbage precision/recall/F1.
- Correction precision; đặc biệt đo false correction.
- Article/page/table coverage.
- Retrieval Recall@10, MRR, location accuracy.
- RAG answer correctness và citation correctness.

### Promotion gate bắt buộc

- 100% trang có Gemini review verdict hoặc run bị fail.
- Zero replacement/null/control character chưa được giải trình.
- Zero auto-correction làm đổi trường pháp lý được bảo vệ.
- Correction precision trên gold >= 99%; protected-field exact match = 100%.
- Article/page coverage không giảm so với baseline.
- Retrieval và answer/citation gold không regression so với corpus đang chạy.
- Full unit/integration suite và demo smoke pass.

Không dùng “ít issue hơn” làm điều kiện promote duy nhất; model có thể xóa nhầm
nội dung để làm report trông sạch hơn.

## 10. Tài nguyên và chi phí

- GTX 1650 4GB: Paddle mobile model, batch `1-4`; OOM thì giảm batch hoặc CPU.
- RAM 32GB đủ cho render/cache nhưng xử lý theo trang, không giữ cả corpus ảnh
  trong RAM.
- Gemini concurrency mặc định 2 để tránh 429 và dễ resume; tăng sau benchmark.
- Ghi input/output token theo trang và tổng run từ response của 9Router.
- Dry-run 30 trang trước để ước tính chi phí toàn corpus.
- Cache content-addressed giúp rerun code/report không tốn lại token Gemini.

## 11. Stop conditions và rollback

Dừng full run nếu có một trong các điều kiện:

- 9Router không xác nhận đúng Gemini 3.1 Pro hoặc tự fallback model khác;
- error/invalid response vượt 2% sau retry;
- phát hiện auto-patch đổi protected field;
- Paddle OOM lặp lại hoặc output mất trang/layout;
- gold benchmark giảm retrieval/citation đáng kể.

Rollback không sửa PDF gốc. Candidate nằm trong run directory riêng; production
corpus, chunks và BM25 chỉ đổi ở bước promotion. Nếu hậu kiểm demo fail, trỏ lại
artifact baseline đã snapshot.

## 12. Definition of Done

- Mọi trang được route, extract/OCR và Gemini 3.1 Pro review có bằng chứng.
- Từ rác/ký tự lạ được thống kê và correction có audit đầy đủ.
- Không có correction mơ hồ được tự động đưa vào corpus.
- Candidate thắng hoặc ít nhất không thua baseline ở legal exactness,
  retrieval và RAG answer/citation.
- Có lệnh tái tạo, resume, report, promotion và rollback rõ ràng.
- Corpus production chỉ được thay sau khi P4 ghi quyết định `PROMOTE`.

## 13. Checkpoint triển khai 2026-09-06

Đã làm:

- Page classifier và page-level extraction tại `page_classifier.py` và
  `page_pipeline.py`.
- PaddleOCR PP-OCRv5 mobile/Latin + PP-StructureV3 lazy adapters tại
  `paddle_ocr.py`.
- Workaround Windows Paddle 3.3.1: `enable_mkldnn=false`; nếu bật oneDNN,
  PP-OCRv5 lỗi `ConvertPirAttribute2RuntimeAttribute`.
- Paddle/Tesseract duel theo trang, có quality score và adaptive lock: sau hai
  chiến thắng Tesseract liên tiếp, bỏ Paddle ở các trang còn lại của cùng PDF.
- Gemini reviewer qua 9Router tại `gemini_ocr_review.py`: model discovery, live
  preflight, exact model pin, structured validation, retry, cache và usage.
- Correction guard + ledger tại `ocr_corrections.py`.
- Candidate-only CLI tại `python -m traffic_corpus.ingestion.ocr_v2`.
- CER/WER/protected-field scorer tại
  `python -m traffic_corpus.ingestion.ocr_gold_score`.
- Virtualenv local `.venv-ocr`; Paddle 3.3.1/PaddleOCR 3.7.0 chạy CPU ổn định.

Kết quả pilot thật `ND-168-2024`, trang 1:

- 9Router reachable và pin request `ag/gemini-3.1-pro-low`; response identity là
  `gemini-3.1-pro-low` và được validator chấp nhận.
- Paddle chạy thành công nhưng thua Tesseract: quality penalty `270` so với `0`;
  router chọn Tesseract.
- Gemini review ảnh + text đạt coverage `1/1`, tìm 22 issue, dùng 11.099 token.
- Với correction policy hiện tại: 9 patch ngắn có thể auto-accept, 4 patch cần
  review và 9 patch bị protected-field guard chặn.
- Targeted OCR/ingestion/chunking suite: `60 passed`.

Artifacts pilot:

```text
data/laws/preprocessed/_runs/ocr_v2/pilot-full-nd168-p1/
data/laws/preprocessed/_runs/ocr_v2/pilot-duel-nd168-p1/
data/laws/preprocessed/_runs/ocr_v2/pilot-final-nd168-p1/
```

Việc bắt buộc tiếp theo trước P4 promotion:

1. Tạo và xác minh thủ công gold OCR 30 trang đại diện.
2. Chạy `ocr_gold_score` cho Tesseract, Paddle và candidate đã Gemini sửa.
3. Chỉ chạy full manifest khi protected exact rate = 100% và correction precision
   đạt gate; full run vẫn ghi vào candidate directory, không ghi đè production.
