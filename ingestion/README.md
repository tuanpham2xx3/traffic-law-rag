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

Lệnh trên đọc [pyproject.toml](../pyproject.toml) và kéo về `pdfplumber`, `PyYAML`, `pytest`.

---

## 2. Folder layout

```
ingestion/
├── README.md            <- file này
├── __init__.py          <- version + docstring package
├── __main__.py          <- cho phép chạy `py -3 -m ingestion ...`
├── cli.py               <- argparse + orchestration (manifest, --pilot, --dry-run, ...)
├── extract.py           <- pdfplumber: word → line, validate + render bảng → Markdown
├── tables.py            <- hàm thuần: validate bảng, flatten header 2 tầng, sinh facts
├── bbox.py              <- helper bbox bảng (loại word nằm trong bảng đã accept)
├── clean.py             <- NFC, regex nhiễu, merge dòng, format heading ATX
└── frontmatter.py       <- ghép YAML front-matter + body
```

Phụ thuộc bên ngoài package (không chỉnh tại đây):

- [data/laws/raw/](../data/laws/raw/) — PDF gốc.
- [data/laws/corpus_v1_manifest.yaml](../data/laws/corpus_v1_manifest.yaml) — danh sách 15 file PDF v1 + metadata.
- [data/laws/preprocessed/](../data/laws/preprocessed/) — output `.md` (tạo bởi pipeline).
- [tests/test_ingestion_unit.py](../tests/test_ingestion_unit.py) — pytest cho hàm thuần.

---

## 3. Chức năng từng file

| File | Hàm chính | Vai trò |
|------|-----------|---------|
| `cli.py` | `main`, `process_one_pdf`, `load_manifest` | Đầu vào CLI; đọc manifest hoặc `--pdf`; orchestration đọc PDF → clean → ghi `.md` + `_last_ingest_stats.json`. |
| `__main__.py` | gọi `main()` | Cho phép `py -3 -m ingestion`. |
| `extract.py` | `pdf_to_raw_markdown`, `extract_page_markdown`, `table_to_markdown`, `_accepted_tables` | Mở PDF bằng `pdfplumber` với `TABLE_SETTINGS` chặt; validate từng bảng bằng `is_likely_real_table`, render bảng đã accept (kèm caption `**Bảng N**` + diễn giải), reclaim word của bảng bị reject về luồng văn bản, đẩy `rejected_table:<reason>` vào `warnings`. |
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

---

## 7. Luồng xử lý nội bộ (cho mỗi PDF)

```
manifest entry / --pdf
        │
        ▼
extract.pdf_to_raw_markdown                 (pdfplumber per page)
   │
   ▼
extract.extract_page_markdown(page)
   ├── extract._accepted_tables(page)
   │     ├── page.find_tables(TABLE_SETTINGS)         (lines strategy, stricter tol)
   │     ├── pdfplumber Table.extract() → raw rows
   │     └── tables.is_likely_real_table(rows)        (lọc bảng giả)
   │            ├── accept → giữ (y, rows, bbox)
   │            └── reject → warnings.append("rejected_table:<reason>")
   │
   ├── extract._words_outside_tables(page, accepted_bboxes)
   │     └── reclaim word của bảng bị reject về luồng văn bản
   │
   ├── interleave text + table events theo y
   │     └── caption (Bảng N / Phụ lục N / ...) ngay trên bảng được gắn vào bảng đó
   │
   └── extract.table_to_markdown(rows, caption)
         ├── _forward_fill_rows                       (merge cell dọc)
         ├── tables.flatten_hierarchical_header       (header 2 tầng → "Top — Sub")
         ├── render `**caption**` + `|...|` + `| --- |`
         └── tables.table_to_facts                    (> Diễn giải Bảng N: ...)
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

---

## 8. Mở rộng

- **Thêm văn bản mới** (v2): thêm entry vào [data/laws/corpus_v1_manifest.yaml](../data/laws/corpus_v1_manifest.yaml) (hoặc một file `corpus_v2_manifest.yaml` riêng) và chạy lại lệnh full.
- **Tinh chỉnh regex clean** khi gặp pattern noise mới: sửa [clean.py](clean.py), thêm test ở [tests/test_ingestion_unit.py](../tests/test_ingestion_unit.py).
- **Tinh chỉnh ngưỡng validator** (`is_likely_real_table` trong [tables.py](tables.py)) nếu corpus mới làm bảng thật bị reject hoặc bảng giả lọt qua: chỉnh `boundary_ratio`, `empty_ratio`, `fragment_ratio`, `sparse_ratio`. Mỗi reason đều xuất hiện trong `warnings` để tracking.
- **Tinh chỉnh `TABLE_SETTINGS`** trong [extract.py](extract.py) nếu PDF mới không có ruling lines: relax sang `{"vertical_strategy": "lines", "horizontal_strategy": "text"}` hoặc `"lines_strict"` tuỳ trường hợp.
- **Tuỳ biến diễn giải bảng**: chỉnh `max_rows` / `max_label_len` của `table_to_facts` nếu bảng dài hoặc cột 1 quá dài; hoặc tắt facts cho một số loại bảng bằng cách thêm cờ.
- **Strategy theo loại văn bản** (TT vs NĐ vs Luật): thêm tham số `strategy` vào `clean_text` / `format_headings` nếu cần xử lý khác nhau (ví dụ phụ lục dùng `Mục` / `Bảng` thay vì `Điều`).
