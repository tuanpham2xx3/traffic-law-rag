---
name: Data ingestion §2
overview: "Thiết lập pipeline offline idempotent: PDF trong `data/laws/raw/` (corpus v1) → Markdown sạch + metadata JSON, bám kiến trúc 5 bước và output `.md` cho chunker như báo cáo tham khảo §2 — chưa embed/chunk."
todos:
  - id: pilot-small-pdf
    content: "Pilot: CLI --pdf/--only một file ngắn + output vào preprocessed/_pilot/ + pytest smoke (bbox/table); chỉ mở rộng full manifest khi diff .md ổn"
    status: completed
  - id: manifest-v1
    content: Thêm corpus_v1_manifest (YAML/JSON) liệt kê mọi PDF corpus v1 + doc_id + official_symbol/title/issuer tối thiểu
    status: completed
  - id: pyproject-ingest
    content: Thêm pyproject.toml hoặc requirements.txt + package ingestion (CLI idempotent)
    status: completed
  - id: extract-tables
    content: Implement pdfplumber per-page + bbox loại text trùng bảng + render Markdown table
    status: completed
  - id: clean-format
    content: Implement clean_text (NFC, noise, merge dòng) + format heading Chương/Điều cho chunker
    status: completed
  - id: write-md-meta
    content: Ghi .md + front-matter metadata + logging + _processing_stats.json + skip an toàn
    status: completed
  - id: gate-v1-run
    content: Chạy full v1, rà soát md rỗng/cảnh báo; cập nhật tick §2 trong traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md
    status: completed
isProject: false
---

# Kế hoạch: §2 Data ingestion (PDF → Markdown/JSON)

## Bối cảnh

- Checklist: [docs/00-overview/traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md](docs/00-overview/traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md) mục **§2** (offline, idempotent, `pdfplumber`, bảng không duplicate, NFC, header/footer, metadata `official_symbol`/`title`/`issuer`/`status`, skip an toàn).
- **Đích tầng 2 không phải PDF sạch** mà là **file Markdown** làm đầu vào §3 chunker; báo cáo nhấn mạnh format heading cho `RE_DIEU` / `RE_KHOAN` / `RE_DIEM` — xem [docs/08-reference/bao_cao_he_thong_tham_khao.md](docs/08-reference/bao_cao_he_thong_tham_khao.md) §2.1–2.2, §2.6.
- Corpus v1: bảng 10 `doc_id` + đường dẫn PDF trong [docs/03-corpus-data/traffic-rag-giai-doan-1-muc-tieu-corpus-v1.md](docs/03-corpus-data/traffic-rag-giai-doan-1-muc-tieu-corpus-v1.md) (mục 4); quy ước `doc_id` / `official_symbol` trong [docs/03-corpus-data/rag_phân_loại_văn_bản_gt_7158f40a.plan.md](docs/03-corpus-data/rag_phân_loại_văn_bản_gt_7158f40a.plan.md) mục 0.
- Repo **GP hiện chưa có mã Python** — cần thêm package nhỏ + manifest nguồn sự thật.

## Luồng xử lý (end-to-end §2)

Luồng cụ thể từng file PDF (đồng nhất pilot và full v1):

1. **Đọc manifest** (hoặc đối sánh `--pdf` đường dẫn đơn lẻ) → lấy `doc_id`, `relative_path`, metadata tối thiểu.
2. **Mở PDF** (`pdfplumber.open`) → lặp **theo trang**.
3. **Mỗi trang:** `find_tables()` → bbox; extract words/chars → **loại** phần trong bbox bảng; ghép text ngoài bảng theo thứ tự đọc.
4. **Bảng:** `extract_table()` (hoặc ma trận ô) → chuỗi Markdown table (flatten merged cells, escape `|`).
5. **Nối trang** → một chuỗi thô → **`clean_text`** (NFC, regex nhiễu, merge dòng có điều kiện, placeholder biểu mẫu).
6. **`format_headings`** → `# Chương` / `## Điều` / giữ dạng khoản–điểm cho chunker.
7. **Ghi** `data/laws/preprocessed/.../*.md` với **YAML front-matter** + nội dung; append vào `_processing_stats.json` + log dòng.

Pilot chỉ khác bước 7: ghi vào `preprocessed/_pilot/` (hoặc tên tương đương) để không đè bản full run.

## Công cụ & thư viện (chốt cho triển khai)

| Thành phần | Lựa chọn | Ghi chú |
|------------|----------|---------|
| Ngôn ngữ / runtime | **Python 3.11+** | Khớp stack trong báo cáo tham khảo. |
| Đọc PDF + bảng | **`pdfplumber`** | Extract text theo object + `find_tables` / bbox; không OCR mặc định. |
| Manifest | **`PyYAML`** (nếu dùng `.yaml`) hoặc chỉ **`json`** stdlib | Một file nguồn sự thật corpus v1. |
| CLI | **`argparse`** (stdlib) hoặc **Typer** (tuỳ gọn) | Cờ: `--pdf`, `--only doc_id`, `--dry-run`, `--out-dir`. |
| Unicode | **`unicodedata`** (stdlib) | NFC bắt buộc trước regex. |
| Kiểm thử | **`pytest`** | Smoke: bbox không crash; snapshot 1–2 dòng heading sau `format_headings` (tuỳ). |
| (Tuỳ) định dạng | **`ruff`** lint | Không bắt buộc ngày đầu. |

**Chưa có** trong repo GP: toàn bộ package trên và mã `ingestion/` — đây là phạm vi triển khai sau khi chốt plan.

## Pilot: thử với PDF nhỏ trước (bắt buộc trước full v1)

Mục đích: kiểm tra **luồng 1→7**, bbox/bảng, và regex clean trên dữ liệu thật mà **thời gian/lỗi có thể kiểm soát**.

- **Chọn file pilot:** ưu tiên một PDF **ít trang** trong corpus v1 (có thể đo nhanh bằng script một dòng `len(pdf.pages)` trên các ứng viên trong bundle, hoặc chỉ định thủ công một TT/đoạn phụ lục ngắn). Tránh ND-168 làm pilot đầu tiên (bảng dày, khó debug).
- **Cách chạy:** `python -m traffic_corpus.ingestion --pdf data/laws/raw/.../file_ngắn.pdf` (metadata `doc_id`/`official_symbol` có thể truyền bằng cờ CLI lần đầu trước khi có manifest đầy đủ) **hoặc** manifest phụ `corpus_pilot_manifest.yaml` chỉ 1 dòng.
- **Output pilot:** thư mục tách biệt (`preprocessed/_pilot/`) để so sánh tay `.md` với PDF gốc vài trang.
- **Tiêu chí “đủ để mở rộng”:** không duplicate rõ ràng giữa dòng chữ và bảng cùng mức phạt; ít nhất một `## Điều …` (hoặc cấu trúc TT tương đương) xuất hiện đúng; không crash trên toàn bộ trang pilot.
- **Sau pilot:** mới chạy full manifest v1 (Lô F) và tinh chỉnh regex theo log.

```mermaid
flowchart LR
  manifest[corpus_v1_manifest]
  raw[data_laws_raw_pdf]
  extract[pdfplumber_per_page]
  tables[bbox_exclude_plus_md_tables]
  clean[clean_text_NFC_regex]
  mdOut[data_laws_preprocessed_md]
  meta[sidecar_or_frontmatter_JSON]
  raw --> extract --> tables --> clean --> mdOut
  manifest --> extract
  clean --> meta
```

## Quyết định thiết kế (nên chốt trong plan này)

1. **Một PDF → một `.md`** (giữ ranh giới file để debug và tái chạy từng phần). Cùng `doc_id` nhiều file (ví dụ `LAW-TTATGTDB-2024__phan1` / `phan2`) vẫn tách hai `.md`; metadata mỗi file có `doc_id`, `source_pdf`, `part_index` (tuỳ) để §3 gộp logic theo `doc_id`.
2. **Metadata**: mỗi output có **YAML front-matter** ở đầu `.md` *hoặc* file `.meta.json` cạnh tên — ưu tiên **front-matter** để một artifact duy nhất cho con người đọc; các trường tối thiểu khớp corpus v1 mục 3: `doc_id`, `official_symbol`, `title`, `issuer`, `status`, `effective_date`, `version_date`, `effective_date_verified` (boolean), `warnings[]`. Giá trị chưa tra được để `null` + `verified: false` như đã chốt.
3. **Manifest**: một file version-controlled (ví dụ `data/laws/corpus_v1_manifest.yaml`) liệt kê **toàn bộ** đường dẫn tương đối từ bảng corpus v1 + cột `doc_id` + `official_symbol` (điền thủ công lần đầu theo plan mục 0; có thể copy từ bảng trong `rag_phân_loại...`).

## Cấu trúc thư mục đề xuất

- Giữ nguyên raw: [data/laws/raw/](data/laws/raw/).
- Thêm output: `data/laws/preprocessed/` (hoặc tên `cleaned/` cho gần báo cáo) với cây con theo `doc_id` hoặc flat + tên file ổn định dạng `{doc_id}__{stem}.md`.
- Logs + stats: `data/laws/preprocessed/_runs/` hoặc `logs/ingest/` + `_processing_stats.json` theo tinh thần §2.7 báo cáo.

## Triển khai theo lô (khớp 5 ô checklist)

**Lô A — Khung & manifest**

- Thêm `pyproject.toml` (hoặc `requirements.txt`) với `pdfplumber`, Python ≥3.11.
- Tạo `data/laws/corpus_v1_manifest.yaml` (hoặc `.json`) trùng 100% file trong bảng corpus v1 (kể `__kem`, `__bieu_mau`).
- CLI entry: `python -m traffic_corpus.ingestion` hoặc script `scripts/ingest_v1.py` với cờ `--dry-run`, `--only doc_id`, idempotent (ghi đè output deterministic).

**Lô B — Extract + bảng (trái tim kỹ thuật)**

- Module `page_to_text`: lấy bbox từ `page.find_tables()`, lọc text objects không nằm trong bbox (tolerance như báo cáo).
- `tables_to_markdown`: render bảng Markdown; flatten merged cells; escape `|`.
- **pytest** chỉ cần test thuần hàm (bbox, escape pipe) trên dữ liệu tối thiểu trong code; **so sánh chất lượng thật** dùng **pilot PDF nhỏ** (mục *Pilot* ở trên), không bắt buộc commit binary PDF vào repo trừ khi team chấp nhận dung lượng.

**Lô C — `clean_text`**

- NFC; regex header/footer/page (lấy pattern từ báo cáo §2.2 làm baseline, điều chỉnh khi gặp PDF GP in khác).
- Merge dòng gãy có điều kiện (AND như báo cáo mô tả).
- Placeholder biểu mẫu (chấm chấm, checkbox) cho TT-72 biểu mẫu.

**Lô D — Format Markdown hierarchy**

- Post-process theo loại văn bản: tối thiểu map `Chương`/`Điều` → `#` / `##` theo bảng §2.6 báo cáo; chiến lược `strategy` per `doc_role` hoặc per file suffix (`__kem` có thể nhiều Mục/Bảng hơn Điều).
- Mục tiêu: output đủ tốt để regex chunker §3 **không cần sửa PDF** nữa.

**Lô E — Metadata + robustness**

- Điền front-matter từ manifest; `warnings` khi: file rỗng sau clean, skip (PDF corrupt), hoặc prepend cảnh báo hết hiệu lực nếu sau này có `strategy` (tùy, không bắt buộc v1).
- **Skip an toàn**: không crash pipeline; log file lỗi; checklist ghi chú “file rơi rớt”.

**Lô F — Gate hoàn thành §2**

- Chạy full manifest v1; báo cáo: số PDF đầu vào, số `.md` tạo ra, số rỗng/skipped, tổng ký tự/trang.
- Cập nhật checklist trong [docs/00-overview/traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md](docs/00-overview/traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md): đánh dấu `[x]` các mục §2 khi đạt.

## Phạm vi không làm trong §2 (tránh tràn)

- **Không** chunking, embedding, Qdrant (thuộc §3+).
- **Không** bắt buộc OCR trừ khi sau này phát hiện PDF scan (báo cáo giả định PDF text).

## Rủi ro & giảm thiểu

- PDF khác nguồn in (header khác) → bắt đầu từ pattern báo cáo, mở rộng regex theo log thực tế GP.
- Luật tách 2 phần: đảm bảo heading `Điều` không trùng số giữa hai file nếu văn bản đánh số liên tục — nếu trùng logic, gắn `part: 1|2` trong metadata và có thể prefix tiêu đề cấp cao `# Phần I` theo nội dung PDF.
