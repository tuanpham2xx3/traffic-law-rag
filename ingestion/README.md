# `ingestion/` — PDF → Markdown pipeline (Traffic-RAG §2)

Package Python triển khai mục **§2** của checklist [docs/traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md](../docs/traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md): đọc PDF pháp luật trong `data/laws/raw/`, **làm sạch** và **chuẩn hoá cấu trúc** (Chương / Điều / Khoản / Điểm), ghi ra Markdown + YAML front-matter để chunker §3 đọc lại.

> Đây là tầng **offline + idempotent**: không embed, không chunk, không gọi LLM.

---

## 1. Yêu cầu

- **Python 3.11+** (Windows: dùng launcher `py -3`).
- Đã cài package ở chế độ editable từ thư mục gốc repo (`c:\PROJECT\GP`):

```bash
py -3 -m pip install -e ".[dev]"
```

Lệnh trên đọc [pyproject.toml](../pyproject.toml) và kéo về `pdfplumber`, `PyYAML`, `pymupdf`, `pytesseract`, `pillow`, cùng `pytest` (optional `[dev]`).

**OCR (Tesseract):** pipeline OCR dùng [Tesseract](https://github.com/tesseract-ocr/tesseract) đã cài trên máy (Windows: thường `C:\Program Files\Tesseract-OCR`). Ngôn ngữ **`vie`** được ưu tiên khi có file traineddata trong repo (cách lấy file: §4.7; chi tiết triển khai: §8.2).

---

## 2. Folder layout

```
ingestion/
├── README.md            <- file này
├── __init__.py          <- version + docstring package
├── __main__.py          <- cho phép chạy `py -3 -m ingestion ...`
├── cli.py               <- argparse + orchestration (manifest, --pilot, --dry-run, ...)
├── extract.py           <- pdfplumber: word → line, validate + render bảng → Markdown; fallback OCR nếu toàn bộ trang rỗng
├── ocr.py               <- PyMuPDF render trang → Tesseract (ưu tiên `vie` + tessdata trong repo)
├── tables.py            <- hàm thuần: validate bảng, flatten header 2 tầng, sinh facts
├── bbox.py              <- helper bbox bảng (loại word nằm trong bảng đã accept)
├── clean.py             <- NFC, regex nhiễu, merge dòng, format heading ATX
└── frontmatter.py       <- ghép YAML front-matter + body
```

Script hỗ trợ (thư mục [scripts/](../scripts/)):

- `fetch_tesseract_vie_tessdata.py` — tải `vie.traineddata` (tessdata_fast) và sao chép `eng`/`osd` từ bản cài hệ thống vào `data/tesseract-tessdata/tessdata/`.
- `ingest_pilot_image_only_manifest.py` — ingest lại **chỉ** các PDF trong manifest **không có lớp text** (scan), ghi vào `_pilot/`.

Phụ thuộc bên ngoài package (không chỉnh tại đây):

- [data/laws/raw/](../data/laws/raw/) — PDF gốc.
- [data/laws/corpus_v1_manifest.yaml](../data/laws/corpus_v1_manifest.yaml) — danh sách 15 file PDF v1 + metadata.
- [data/laws/preprocessed/](../data/laws/preprocessed/) — output `.md` (tạo bởi pipeline).
- `data/tesseract-tessdata/tessdata/*.traineddata` — gói ngôn ngữ Tesseract dùng cho OCR tiếng Việt (tạo bởi `scripts/fetch_tesseract_vie_tessdata.py`; mặc định **gitignore** để không commit file lớn).
- [tests/test_ingestion_unit.py](../tests/test_ingestion_unit.py) — pytest cho hàm thuần.

---

## 3. Chức năng từng file

| File | Hàm chính | Vai trò |
|------|-----------|---------|
| `cli.py` | `main`, `process_one_pdf`, `load_manifest` | Đầu vào CLI; đọc manifest hoặc `--pdf`; orchestration đọc PDF → clean → ghi `.md` + `_last_ingest_stats.json`. Nếu body sau clean rỗng thì thêm `empty_after_clean` vào `warnings`. |
| `__main__.py` | gọi `main()` | Cho phép `py -3 -m ingestion`. |
| `extract.py` | `pdf_to_raw_markdown`, `extract_page_markdown`, `table_to_markdown`, `_accepted_tables` | Mở PDF bằng `pdfplumber` với `TABLE_SETTINGS` chặt; validate từng bảng bằng `is_likely_real_table`, render bảng đã accept (kèm caption `**Bảng N**` + diễn giải), reclaim word của bảng bị reject về luồng văn bản, đẩy `rejected_table:<reason>` vào `warnings`. Nếu ghép toàn tài liệu vẫn rỗng (PDF scan không text layer) thì gọi `ocr.ocr_pdf_to_text` và thêm `ocr_fallback_used` (hoặc cảnh báo lỗi OCR) vào `warnings`. |
| `ocr.py` | `ocr_pdf_to_text`, `_use_repo_tessdata_if_ready` | Render từng trang (PyMuPDF, DPI mặc định 300) → ảnh PNG → `pytesseract.image_to_string`. Đặt `TESSDATA_PREFIX` trỏ thẳng vào thư mục chứa `*.traineddata` trong repo khi đủ `vie` + `eng` (§4.7, §8.2). |
| `tables.py` | `is_likely_real_table`, `flatten_hierarchical_header`, `table_to_facts`, `RE_TABLE_CAPTION` | Hàm thuần (không phụ thuộc `pdfplumber`): lọc bảng giả bằng heuristic (cột rỗng, fragment đầu/cuối cell), gộp header 2 tầng kiểu `Top — Sub`, sinh blockquote `> Diễn giải Bảng N: ...` cho RAG embedding. |
| `bbox.py` | `get_table_bboxes`, `word_center_inside_any_table`, `point_inside_bbox` | Tính / kiểm tra hộp giới hạn của bảng. Dùng để không duplicate text giữa phần chữ và bảng đã accept. |
| `clean.py` | `clean_text`, `merge_lines`, `format_headings` | NFC, bỏ header/footer/page number, ghép dòng gãy có điều kiện (giữ nguyên dòng bắt đầu bằng `|`, `>`, `**` để bảo toàn bảng/caption/blockquote), nâng `Chương` / `Phần` / `Điều N.` / `Mục N` thành `#` / `##` / `###`. |
| `frontmatter.py` | `build_markdown_file`, `dump_front_matter` | Đóng gói metadata (doc_id, official_symbol, …) thành YAML front-matter trước body. |
| `__init__.py` | `__version__` | Đánh dấu package, hằng version. |

---

## 4. Cách chạy

> Chạy từ **thư mục gốc repo** (`c:\PROJECT\GP`).

### 4.1 Một lần — cài package

```bash
py -3 -m pip install -e ".[dev]"
```

### 4.2 Dry-run toàn bộ manifest (kiểm tra trước khi xử lý thật)

```bash
py -3 -m ingestion --manifest data/laws/corpus_v1_manifest.yaml --dry-run
```

Không đọc PDF, không sinh `.md`; chỉ log từng cặp `pdf -> md` để xác minh manifest + đường dẫn.

### 4.3 Pilot — chỉ một `doc_id`, ghi vào nhánh `_pilot/`

```bash
py -3 -m ingestion --pilot --only TT-38-2024-BGTVT \
  --manifest data/laws/corpus_v1_manifest.yaml
```

Sinh `data/laws/preprocessed/_pilot/TT-38-2024-BGTVT/...md`; không đè bản full run.

### 4.4 Full corpus v1 (production)

```bash
py -3 -m ingestion --manifest data/laws/corpus_v1_manifest.yaml
```

Sinh `data/laws/preprocessed/<doc_id>/<stem>.md` cho cả 15 entry trong manifest + `data/laws/preprocessed/_runs/_last_ingest_stats.json`.

### 4.5 Một PDF rời (không cần manifest)

```bash
py -3 -m ingestion --pdf data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-38-2024-BGTVT.pdf \
  --doc-id TT-38-2024-BGTVT \
  --official-symbol 38/2024/TT-BGTVT \
  --issuer "Bộ GTVT" \
  --title "TT38 tốc độ và khoảng cách an toàn"
```

### 4.6 Test

```bash
py -3 -m pytest -q
```

### 4.7 Tessdata tiếng Việt (một lần trên máy mới / sau clone)

```bash
py -3 scripts/fetch_tesseract_vie_tessdata.py
```

Tải `vie.traineddata` (từ [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast)) và sao chép `eng`/`osd` từ bản Tesseract hệ thống vào `data/tesseract-tessdata/tessdata/`. Biến môi trường `TESSDATA_PREFIX` phải trỏ tới **thư mục chứa trực tiếp** các file `*.traineddata` (code trong `ocr.py` đã xử lý đúng để `pytesseract.get_languages()` nhận `vie`).

### 4.8 Pilot — chỉ ingest lại các PDF scan (không có text layer)

```bash
py -3 scripts/ingest_pilot_image_only_manifest.py
```

Đọc manifest, lọc PDF mà trang 1 không có `extract_words` / `extract_text`, ghi ra `data/laws/preprocessed/_pilot/<doc_id>/<stem>.md` với metadata đúng entry manifest. Hữu ích sau khi cập nhật tessdata hoặc chỉnh OCR.

---

## 5. Cờ CLI (tóm tắt)

| Cờ | Ý nghĩa | Mặc định |
|----|---------|----------|
| `--manifest <path>` | YAML manifest (đường dẫn PDF + metadata) | `data/laws/corpus_v1_manifest.yaml` |
| `--repo-root <path>` | Gốc repo để giải đường dẫn `data/laws/raw/...` | Tự suy từ manifest, fallback cwd |
| `--pdf <path>` | Một PDF (bỏ qua manifest) | — |
| `--doc-id`, `--official-symbol`, `--title`, `--issuer` | Metadata khi dùng `--pdf` | — |
| `--only <DOC_ID>` | Lọc manifest theo `doc_id` | tất cả |
| `--pilot` | Output vào `data/laws/preprocessed/_pilot/...` | tắt |
| `--out-dir <path>` | Ghi đè thư mục output | `data/laws/preprocessed` |
| `--dry-run` | Chỉ log, không sinh `.md` | tắt |
| `-v`, `--verbose` | Log DEBUG | INFO |

---

## 6. Output `.md` mẫu

Front-matter + body điển hình:

```markdown
---
doc_id: TT-38-2024-BGTVT
official_symbol: 38/2024/TT-BGTVT
title: Circular 38 speed and safe distance
issuer: Ministry of Transport
status: active
effective_date: null
version_date: null
effective_date_verified: false
source_pdf: LAW-TTATGTDB-2024_bundle/TT-38-2024-BGTVT.pdf
warnings:
  - "page_7:rejected_table:boundary_fragments"
---

# Chương I QUY ĐỊNH CHUNG
## Điều 1. Phạm vi điều chỉnh
Thông tư này quy định về tốc độ thiết kế ...
```

Bảng có caption + (nếu có) header 2 tầng + diễn giải. Mỗi bảng tự thành một block, chunker §3 không xé được:

```markdown
**Bảng 3**
| Tốc độ lưu hành (V km/h) | Khoảng cách an toàn (m) |
| --- | --- |
| V = 60 | 35 |
| 60 < V ≤ 80 | 55 |
| 80 < V ≤ 100 | 70 |
| 100 < V ≤ 120 | 100 |

> Diễn giải Bảng 3: V = 60: Khoảng cách an toàn (m)=35. 60 < V ≤ 80: Khoảng cách an toàn (m)=55. 80 < V ≤ 100: Khoảng cách an toàn (m)=70. 100 < V ≤ 120: Khoảng cách an toàn (m)=100.
```

Với bảng header 2 tầng (Bảng 1 / 2 của TT-38) header được gộp thành dạng `Top — Sub`, ví dụ `Tốc độ khai thác tối đa (km/h) — Đường đôi; đường một chiều có từ hai làn xe cơ giới trở lên`.

Stats run: [data/laws/preprocessed/_runs/_last_ingest_stats.json](../data/laws/preprocessed/_runs/_last_ingest_stats.json). Trường `warnings[]` ghi nhận từng bảng bị reject với `reason` để audit.

Văn bản **chỉ có ảnh scan** (không text layer): sau bước `pdfplumber`, nếu chuỗi ghép rỗng thì dùng OCR; front-matter thường có:

```yaml
warnings:
  - ocr_fallback_used
```

(không còn `empty_after_clean` khi OCR thành công).

---

## 7. Luồng xử lý nội bộ (cho mỗi PDF)

```
manifest entry / --pdf
        │
        ▼
extract.pdf_to_raw_markdown
   │
   ├── Vòng lặp từng trang: extract.extract_page_markdown(page)   (pdfplumber)
   │     ├── extract._accepted_tables(page)
   │     │     ├── page.find_tables(TABLE_SETTINGS)
   │     │     ├── pdfplumber Table.extract() → raw rows
   │     │     └── tables.is_likely_real_table(rows)
   │     │            ├── accept → giữ (y, rows, bbox)
   │     │            └── reject → warnings.append("rejected_table:<reason>")
   │     ├── extract._words_outside_tables(page, accepted_bboxes)
   │     ├── interleave text + table theo y; caption → table_to_markdown
   │     └── …
   │
   ├── Ghép các trang → raw_md
   │
   ├── (nếu raw_md rỗng sau ghép — PDF scan, không text layer)
   │        ▼
   │   ocr.ocr_pdf_to_text                         (PyMuPDF + Tesseract, ưu tiên vie)
   │        └── warnings: ocr_fallback_used, …
   │
   ▼
clean.clean_text                            (NFC, regex, merge dòng có điều kiện)
        │
        ▼
clean.format_headings                       (# Chương / ## Điều / ### Mục)
        │
        ▼
frontmatter.build_markdown_file             (YAML + body)
        │
        ▼
data/laws/preprocessed/<doc_id>/<stem>.md
```

Điểm nhấn:

- **`TABLE_SETTINGS`** ép `vertical_strategy="lines"` + dung sai chặt hơn để giảm bảng giả từ paragraph.
- **`is_likely_real_table`** là lớp phòng thủ thứ hai: heuristic content-based (cell rỗng, tiny, fragment đầu/cuối, sparse-space) bắt false-positive mà `find_tables` vẫn lọt.
- **Reclaim words**: khi reject một bảng, `_words_outside_tables` không loại words trong bbox đó nữa → khôi phục được nội dung paragraph thật (ví dụ Điều 12 của TT-38).
- **Caption + facts trong cùng block**: bảo đảm chunker §3 không tách `Bảng N` khỏi bảng và luôn có "diễn giải" cho embedding RAG.
- **OCR**: chỉ chạy khi `pdfplumber` không lấy được chữ; chậm hơn nhiều so với PDF có text (tỉ lệ cỡ vài giây mỗi trang ở DPI 300, phụ thuộc CPU).

---

## 8. Đã thực thi trên corpus v1 và đánh giá pipeline

### 8.1 Phân loại PDF trong manifest v1 (heuristic trang 1)

Kiểm tra `extract_words()` và `extract_text()` trên trang đầu:

| Nhóm | Số file | Ghi chú |
|------|---------|---------|
| Có lớp text (pdfplumber dùng được) | 9 | Hai phần Luật TTATGTĐB, Luật Đường bộ, TT-35 (+ kem), TT-38, TT-47, TT-51 (+ kem QCVN). |
| Scan, không text layer | 6 | `ND-168-2024`, `TT-79-2024-BCA`, `TT-73-2024-BCA`, `TT-72-2024-BCA`, `TT-72-2024-BCA__bieu_mau_a3`, `TT-72-2024-BCA__bieu_mau_a4_1`. |

Trước khi có OCR, 6 file scan tạo `.md` gần như rỗng; `cli.py` gắn `empty_after_clean` vì `clean_text` sau chuỗi rỗng vẫn rỗng.

### 8.2 Đã triển khai thêm

- **Fallback OCR** trong `extract.pdf_to_raw_markdown`: khi ghép markdown từ `pdfplumber` rỗng → `ocr.ocr_pdf_to_text`.
- **`ingestion/ocr.py`**: render PyMuPDF (DPI mặc định 300) → Pillow → Tesseract; ưu tiên ngôn ngữ **`vie`** khi có traineddata trong repo; `TESSDATA_PREFIX` trỏ vào `data/tesseract-tessdata/tessdata` (cần đủ `vie.traineddata` + `eng.traineddata` vì khi set prefix Tesseract chỉ đọc một cây thư mục).
- **Script** `scripts/fetch_tesseract_vie_tessdata.py` và `scripts/ingest_pilot_image_only_manifest.py` (chạy lại ingest pilot cho đúng các PDF scan).
- **Phụ thuộc** trong [pyproject.toml](../pyproject.toml): `pymupdf`, `pytesseract`, `pillow` (cùng `pdfplumber`, `PyYAML`).

### 8.3 Kết quả pilot sau OCR tiếng Việt (6 PDF scan)

Đã chạy `ingest_pilot_image_only_manifest.py` trên máy dev: cả 6 file **status ok**, có body dài (thứ tự manifest: ND-168 → TT-79 → TT-73 → TT-72 + 2 phụ lục); tổng thời gian cỡ **mười mấy phút** (OCR chiếm chủ yếu).

**Chất lượng:**

- **Luồng pdfplumber** (9 file có text): cấu trúc Chương / Điều và bảng markdown ổn; `warnings` thường có `page_*:rejected_table:*` khi bảng bị từ chối nhưng chữ vẫn được reclaim về đoạn văn khi hợp lý.
- **Luồng OCR + `vie`**: tiếng Việt đọc được, dấu tốt hơn hẳn so với chỉ `eng`; vẫn có lỗi kiểu nhầm ký tự số/chữ (`11` vs `l1`), vài từ ghép sai — chấp nhận được cho RAG nếu có bước post-check hoặc trích dẫn nguồn PDF.
- **TT-38 (text)**: đôi khi dòng “Số / ngày” trên trang bìa parse thiếu trong body; metadata `official_symbol` trong YAML vẫn đúng.
- **TT-51 (text)**: một số bản PDF chỉ là phần ban hành QCVN ngắn; nội dung QCVN đầy đủ có thể nằm file `__kem` riêng trong manifest.

### 8.4 Gợi ý tiếp theo (không bắt buộc)

- Giảm DPI OCR (ví dụ 200) nếu cần tăng tốc, đổi lại chất lượng.
- Post-process OCR: chuẩn hoá “Điều / Chương” khi OCR trả về không có dấu chấm sau số điều (tuỳ corpus).
- Thêm `vie` vào máy build CI nếu chạy ingest trong pipeline (hoặc cache `data/tesseract-tessdata`).

---

## 9. Mở rộng

- **Thêm văn bản mới** (v2): thêm entry vào [data/laws/corpus_v1_manifest.yaml](../data/laws/corpus_v1_manifest.yaml) (hoặc một file `corpus_v2_manifest.yaml` riêng) và chạy lại lệnh full.
- **Tinh chỉnh regex clean** khi gặp pattern noise mới: sửa [clean.py](clean.py), thêm test ở [tests/test_ingestion_unit.py](../tests/test_ingestion_unit.py).
- **Tinh chỉnh ngưỡng validator** (`is_likely_real_table` trong [tables.py](tables.py)) nếu corpus mới làm bảng thật bị reject hoặc bảng giả lọt qua: chỉnh `boundary_ratio`, `empty_ratio`, `fragment_ratio`, `sparse_ratio`. Mỗi reason đều xuất hiện trong `warnings` để tracking.
- **Tinh chỉnh `TABLE_SETTINGS`** trong [extract.py](extract.py) nếu PDF mới không có ruling lines: relax sang `{"vertical_strategy": "lines", "horizontal_strategy": "text"}` hoặc `"lines_strict"` tuỳ trường hợp.
- **Tuỳ biến diễn giải bảng**: chỉnh `max_rows` / `max_label_len` của `table_to_facts` nếu bảng dài hoặc cột 1 quá dài; hoặc tắt facts cho một số loại bảng bằng cách thêm cờ.
- **Strategy theo loại văn bản** (TT vs NĐ vs Luật): thêm tham số `strategy` vào `clean_text` / `format_headings` nếu cần xử lý khác nhau (ví dụ phụ lục dùng `Mục` / `Bảng` thay vì `Điều`).
