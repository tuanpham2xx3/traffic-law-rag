# Traffic-RAG - Ke hoach pipeline OCR moi

Tai lieu nay la ke hoach nang cap pipeline OCR/ingestion cho corpus van ban phap luat giao thong. Muc tieu la them duong MinerU cho PDF scan, font loi va layout kho, nhung van giu contract hien tai cua repo:

```text
PDF
  -> Markdown trong data/laws/preprocessed/_pilot
  -> chunks/lookup/BM25 trong data/laws/chunks
  -> runtime corpus release
```

Nguyen tac chinh: khong thay toan bo pipeline bang MinerU ngay. MinerU la backend manh trong router extraction; Markdown van la artifact trung gian on dinh de chunking/retrieval hien tai khong bi vo.

---

## 1. Hien trang pipeline cu

Pipeline hien tai:

```text
PDF input
  -> pdfplumber extract text/table
  -> neu output toan bo rong:
       PyMuPDF render page thanh anh
       Pillow mo anh
       Tesseract OCR
  -> clean_text
  -> format_headings
  -> Markdown + YAML front matter
  -> chunking Dieu/Khoan/Diem
  -> lookup + BM25
```

Thanh phan chinh:

| File | Vai tro |
|---|---|
| `traffic_corpus/ingestion/extract.py` | pdfplumber extraction, table markdown, fallback OCR neu merged text rong |
| `traffic_corpus/ingestion/ocr.py` | PyMuPDF + Pillow + pytesseract OCR |
| `traffic_corpus/ingestion/cli.py` | CLI manifest/single PDF, clean va ghi Markdown |
| `traffic_corpus/chunking/splitter.py` | Parse Chuong/Muc/Dieu/Khoan/Diem tu Markdown |
| `traffic_corpus/chunking/__main__.py` | Build chunks, lookup, BM25, stats |
| `traffic_corpus/citation_quality.py` | Apply reviewed OCR corrections vao chunks |

Diem manh:

- Don gian, offline, deterministic.
- Nhanh voi PDF co text layer tot.
- Da co chunking theo Dieu/Khoan/Diem va `enriched_text`.
- Da co correction co review trong `data/laws/metadata/ocr_corrections.yaml`.

Diem yeu:

- Chi fallback OCR khi pdfplumber output rong. Neu text layer co chu nhung rac, font loi, mojibake hoac reading order sai thi van dung.
- Tesseract output la text thuan, khong co page/block/bbox metadata tot.
- Chua co quality gate de quyet dinh pdfplumber tot hay yeu.
- Chua co OCR report tieng Viet tu dong. Correction hien tai la co review thu cong.
- Citation theo page chua manh vi Markdown/chunks chua mang page_start/page_end day du.

---

## 2. Muc tieu pipeline moi

Pipeline moi de xuat:

```text
PDF input
  -> pdfplumber backend
  -> quality gate:
       neu text layer tot: dung pdfplumber
       neu text layer yeu / scan / font loi / layout kho: dung MinerU
       neu MinerU loi hoac timeout: fallback Tesseract
  -> normalize thanh ExtractedDocument/ExtractBlock noi bo
  -> render ve Markdown contract hien tai
  -> Vietnamese OCR checker tao report
  -> chunking Dieu/Khoan/Diem hien co
  -> lookup + BM25
  -> optional E5/vector rebuild
  -> runtime release neu deploy
```

Muc tieu bat buoc:

- Giu `pdfplumber` cho PDF selectable text sach.
- Them MinerU cho scan/layout/font loi, khong thay the tat ca.
- Giu Tesseract lam fallback cuoi.
- Moi backend phai chuan hoa ve schema noi bo co page/method/block_type.
- Markdown van la output chinh cua ingestion trong giai doan dau.
- OCR checker chi report/suggestion, khong auto sua text goc.
- Moi thay doi co metric truoc/sau de tranh lam xau retrieval.

Ngoai pham vi dot dau:

- Chua doi runtime sang Qdrant/pgvector production.
- Chua thay toan bo chunk schema runtime.
- Chua auto-correct van ban phap luat.
- Chua rewrite chunker tu dau.
- Chua thay production retriever mac dinh BM25 safe router.

---

## 3. Kien truc moi

### 3.1 Backend extraction interface

Them module de nghi:

```text
traffic_corpus/ingestion/schema.py
traffic_corpus/ingestion/backends/pdfplumber_backend.py
traffic_corpus/ingestion/backends/mineru_backend.py
traffic_corpus/ingestion/backends/tesseract_backend.py
traffic_corpus/ingestion/quality.py
traffic_corpus/ingestion/render.py
traffic_corpus/ingestion/vietnamese_ocr_checker.py
```

Schema noi bo:

```python
from dataclasses import dataclass, field
from typing import Any, Literal

ExtractMethod = Literal["pdfplumber", "mineru", "tesseract"]

@dataclass
class ExtractBlock:
    text: str
    page: int
    method: ExtractMethod
    block_type: str = "text"
    bbox: list[float] | None = None
    raw: dict[str, Any] = field(default_factory=dict)

@dataclass
class ExtractedDocument:
    source_file: str
    method: ExtractMethod
    blocks: list[ExtractBlock]
    markdown: str | None = None
    raw_path: str | None = None
    warnings: list[str] = field(default_factory=list)
    quality: dict[str, Any] = field(default_factory=dict)
```

Dieu kien quan trong: schema nay ban dau chi nam trong ingestion. Chua dua thang vao `traffic_corpus.chunking.schema.Chunk`.

### 3.2 Router extraction

API de nghi:

```python
def extract_document(pdf_path: str | Path, *, backend: str = "auto") -> ExtractedDocument:
    if backend == "pdfplumber":
        return extract_with_pdfplumber(pdf_path)
    if backend == "mineru":
        return extract_with_mineru_or_raise(pdf_path)
    if backend == "tesseract":
        return extract_with_tesseract(pdf_path)

    pdf_doc = extract_with_pdfplumber(pdf_path)
    if is_text_layer_good(pdf_doc):
        return pdf_doc

    try:
        return extract_with_mineru_or_raise(pdf_path)
    except Exception:
        return extract_with_tesseract(pdf_path)
```

CLI flag de nghi:

```powershell
py -3 -m traffic_corpus.ingestion --manifest data/laws/corpus_v1_manifest.yaml --pilot --ocr-backend auto
py -3 -m traffic_corpus.ingestion --only ND-168-2024 --pilot --ocr-backend mineru
py -3 -m traffic_corpus.ingestion --only ND-168-2024 --pilot --ocr-backend tesseract
```

Gia tri `--ocr-backend`:

- `auto`: pdfplumber -> quality gate -> MinerU -> Tesseract.
- `pdfplumber`: ep dung pdfplumber, khong fallback MinerU.
- `mineru`: ep dung MinerU, neu loi co the fallback Tesseract neu them `--allow-fallback`.
- `tesseract`: ep dung Tesseract hien tai.

### 3.3 MinerU dependency

MinerU phai la optional dependency hoac subprocess/container, khong dua vao dependency core ngay.

Lua chon uu tien:

```toml
[project.optional-dependencies]
mineru = [
    "mineru..."
]
```

Neu MinerU kho cai tren Windows/CI, bo sung adapter subprocess:

```text
python API / CLI wrapper
  -> goi mineru command voi timeout
  -> doc output Markdown/JSON
  -> convert sang ExtractedDocument
```

Bat buoc:

- Lazy import MinerU.
- Timeout theo PDF hoac page.
- Ghi `mineru_error:<type>` vao warnings neu loi.
- Fallback Tesseract trong mode `auto`.
- Khong de MinerU lam hong full manifest run.

---

## 4. Quality gate pdfplumber vs MinerU

`is_text_layer_good()` khong chi kiem tra output rong. Can tinh metric theo document va page.

### 4.1 Metric can tinh

| Metric | Y nghia |
|---|---|
| `page_count` | Tong so page |
| `empty_page_ratio` | Ti le page khong co text/words |
| `chars_total` | Tong ky tu extract duoc |
| `chars_per_page_median` | Trung vi ky tu/page |
| `bad_char_count` | So ky tu/marker loi |
| `bad_char_ratio` | Ti le ky tu loi tren tong text |
| `mojibake_count` | So pattern mojibake pho bien |
| `article_heading_count` | So heading Dieu detect duoc |
| `clause_marker_count` | So marker khoan detect duoc |
| `point_marker_count` | So marker diem detect duoc |
| `table_count` | So bang accept duoc |
| `line_order_warnings` | Dau hieu reading order bat thuong |

Bad markers:

```text
�
(cid:)
\x00
□
Ã
Â
â€”
Äi / mojibake variants
```

### 4.2 Dieu kien route sang MinerU

Route sang MinerU neu mot trong cac dieu kien sau dung:

- `empty_page_ratio >= 0.30`.
- `chars_per_page_median < 200` voi van ban nhieu page.
- `bad_char_ratio >= 0.01`.
- Co `(cid:)`, `�`, `\x00`, hoac nhieu ky tu o vuong.
- `article_heading_count == 0` voi van ban phap luat co nhieu page.
- Text co mojibake nang o heading `Dieu/Khoan/Diem`.
- `pdfplumber` co text nhung chunker dry-run du kien se ra nhieu `no_articles_found` hoac `preamble_without_article`.

Route giu pdfplumber neu:

- Text layer day du.
- So heading Dieu hop ly so voi document.
- Bad char ratio thap.
- Table extraction khong co warning bat thuong.

### 4.3 Report route decision

Moi PDF can co record trong report:

```json
{
  "source_pdf": "LAW-TTATGTDB-2024_bundle/ND-168-2024.pdf",
  "doc_id": "ND-168-2024",
  "selected_backend": "mineru",
  "fallback_chain": ["pdfplumber", "mineru"],
  "route_reason": ["bad_char_ratio_high", "article_heading_count_low"],
  "quality": {
    "page_count": 72,
    "empty_page_ratio": 0.0,
    "bad_char_ratio": 0.023,
    "article_heading_count": 52
  },
  "warnings": []
}
```

---

## 5. Vietnamese OCR checker

Checker nay khong sua text goc. No chi tao report va suggestion.

### 5.1 Dau vao

- `ExtractedDocument` sau extraction.
- Markdown sau render.
- Metadata manifest/doc_id.
- Optional chunk rows sau chunking de gan `chunk_id`.

### 5.2 Cac lop kiem tra

1. Unicode:
   - Normalize NFC.
   - Flag control chars, replacement chars, null bytes.

2. Legal pattern:
   - Loi `Dieu`, `Khoan`, `Diem`.
   - Marker khoan `1.` bi OCR thanh `I.`, `l.`, `|.`
   - Marker diem `a)` bi OCR thanh `a.`, `à)`, `ạ)`.
   - Marker `đ)` bi OCR thanh `d)`, `ð)`.

3. Common OCR legal errors:

```python
COMMON_OCR_LEGAL_ERRORS = {
    "Đỉều": "Điều",
    "Điêu": "Điều",
    "Diều": "Điều",
    "khỏan": "khoản",
    "khoàn": "khoản",
    "diem": "điểm",
    "điếm": "điểm",
    "phưong": "phương",
    "thòng": "thông",
}
```

4. Dictionary:
   - Custom legal terms.
   - Optional Hunspell/pyvi sau khi da co phase diagnostic.

### 5.3 Output report

File de nghi:

```text
data/laws/preprocessed/_runs/ocr_quality_report.json
data/laws/preprocessed/_runs/ocr_quality_report.md
```

Record:

```json
{
  "source_file": "ND-168-2024.pdf",
  "doc_id": "ND-168-2024",
  "page": 12,
  "chunk_id": "ND-168-2024::dieu_6::khoan_5::diem_b::0092",
  "type": "possible_ocr_error",
  "original": "Đỉều",
  "suggestion": "Điều",
  "severity": "warning",
  "accepted": false,
  "extract_method": "mineru"
}
```

### 5.4 Luong review correction

Khong ghi de Markdown/chunk tu suggestion. Luong dung:

```text
ocr_quality_report.json
  -> reviewer chap nhan/sua
  -> them reviewed correction vao data/laws/metadata/ocr_corrections.yaml
  -> chay lai chunking de apply correction
```

---

## 6. Page metadata va citation

Muc tieu dot dau la luu page/method o ingestion report va front matter phu tro, chua bat buoc thay runtime chunk schema.

### 6.1 Metadata nen co

Trong Markdown front matter, co the them:

```yaml
extract_method: mineru
extract_methods:
  - pdfplumber
  - mineru
page_count: 72
quality_report: _runs/ocr_quality_report.json
```

Trong tuong lai, khi chunker ho tro page:

```json
{
  "page_start": 12,
  "page_end": 13,
  "extract_method": "mineru"
}
```

### 6.2 Cach gan page cho chunk

Phase dau:

- Render Markdown co page marker an toan, vi du HTML comment:

```markdown
<!-- page: 12 method: mineru -->
```

- Chunker doc marker nay de gan `page_start/page_end`.
- Neu chua implement, marker van khong anh huong Markdown doc.

Can can than:

- Khong de page marker chen giua table block.
- Khong de page marker lam doi chunk text/hash neu chua muon.
- Neu page marker vao `text`, phai strip trong chunker.

---

## 7. Artifact moi

Artifact ingestion:

| Path | Vai tro |
|---|---|
| `data/laws/preprocessed/_runs/_last_ingest_stats.json` | Stats hien co, tiep tuc giu |
| `data/laws/preprocessed/_runs/ocr_route_report.json` | Backend selected, quality gate, fallback chain |
| `data/laws/preprocessed/_runs/ocr_quality_report.json` | OCR/Vietnamese issues structured |
| `data/laws/preprocessed/_runs/ocr_quality_report.md` | Ban doc nhanh cho reviewer |
| `data/laws/preprocessed/_runs/mineru_raw/` | Optional raw MinerU output, gitignored neu lon |

Artifact chunking/retrieval van giu:

| Path | Vai tro |
|---|---|
| `data/laws/chunks/corpus_v1_chunks.jsonl` | Chunk JSONL |
| `data/laws/chunks/corpus_v1_lookup.json` | Location lookup |
| `data/laws/chunks/corpus_v1_bm25.json` | BM25 index |
| `data/laws/chunks/corpus_v1_stats.json` | Chunk stats |

---

## 8. Ke hoach implement theo phase

Trang thai hien tai:

- [x] Them schema noi bo `ExtractedDocument` / `ExtractBlock`.
- [x] Boc pdfplumber va Tesseract vao extraction schema.
- [x] Them quality gate va router backend.
- [x] Them MinerU subprocess adapter optional.
- [x] Them OCR route report.
- [x] Them Vietnamese OCR checker/report ban dau.
- [x] Ghi doc-level extraction metadata vao Markdown front matter.
- [x] Dua `extract_method` xuong chunk rows ma khong doi content hash.
- [x] Chay MinerU that tren PDF kho sau khi co command/cai dat.
- [x] Gan `page_start/page_end` vao chunk rows.
- [x] Benchmark old/new smoke tren full corpus.

### Phase OCR-0 - Baseline va fixture

- [ ] Chay lai pipeline cu tren manifest hien tai.
- [ ] Luu `_last_ingest_stats.json` baseline.
- [ ] Luu `corpus_v1_stats.json` baseline.
- [ ] Chon danh sach PDF kho de so sanh: `ND-168-2024`, `TT-65-2024-BCA`, `TT-79-2024-BCA`, va it nhat mot PDF text layer tot.
- [ ] Tao checklist expected article count theo doc.
- [ ] Chay retrieval/location smoke baseline.

Commands:

```powershell
py -3 -m traffic_corpus.ingestion --manifest data/laws/corpus_v1_manifest.yaml --pilot
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_pilot --out-dir data/laws/chunks
py -3 -m pytest -q
```

Exit criteria:

- [ ] Baseline co so lieu de so sanh.
- [ ] Biet ro doc nao dang OCR xau va xau o dau.

### Phase OCR-1 - Schema va pdfplumber backend

- [x] Them `traffic_corpus/ingestion/schema.py`.
- [x] Tach pdfplumber extraction thanh backend tra `ExtractedDocument`.
- [x] Them renderer tu `ExtractedDocument` ve Markdown.
- [x] Giu `pdf_to_raw_markdown()` backward compatible.
- [x] Them unit test backend pdfplumber.
- [x] Dam bao Markdown output khong doi hoac doi co giai thich.

Exit criteria:

- [ ] CLI cu van chay.
- [ ] Chunk count khong regression lon.
- [ ] Test ingestion/chunking pass.

### Phase OCR-2 - Quality gate va route report

- [x] Them `traffic_corpus/ingestion/quality.py`.
- [x] Tinh metric page/text/bad-char/article heading.
- [x] Them `--ocr-backend auto|pdfplumber|mineru|tesseract`.
- [x] Ghi `ocr_route_report.json`.
- [x] Chua can MinerU that; co the stub route decision truoc.

Exit criteria:

- [ ] Moi PDF co route decision.
- [ ] PDF text tot duoc giu pdfplumber.
- [ ] PDF scan/font loi duoc flag can MinerU.

### Phase OCR-3 - MinerU adapter optional

- [x] Them optional dependency hoac subprocess wrapper cho MinerU.
- [x] Them timeout.
- [x] Convert MinerU Markdown output sang `ExtractedDocument`.
- [x] Luu raw MinerU output/log neu can audit.
- [x] Fallback Tesseract khi MinerU loi trong mode `auto`.
- [x] Them test adapter bang fixture nho hoac monkeypatch subprocess.
- [x] Chay MinerU that voi command thuc te tren it nhat 1 PDF kho.

Ket qua smoke 2026-07-05: `mineru -p {pdf} -o {out_dir} -b pipeline` da chay duoc tren `ND-168-2024` voi model source `modelscope`. Route report ghi `selected_backend: mineru`, `article_heading_count: 121`; chunking tao 1058 chunks, 51 articles, 874 point chunks. Luu y: OCR text van con nhieu warning dau tieng Viet trong `ocr_quality_report`, nen chua promote MinerU output len corpus chinh khi chua benchmark/review.

Ket qua batch 2026-07-05:

- `auto` MinerU-only candidate: 14 file ok, 4797 chunks, nhung retrieval Recall@10 chi 0.1875 do nhieu scan doc OCR mat dau.
- Sua Tesseract tessdata root de dung `vie.traineddata` thay vi fallback `eng_only`.
- `auto` OCR duel candidate (pdfplumber -> MinerU + Tesseract compare): 14 file ok, 4813 chunks, 170 OCR quality issues, Recall@10 = 0.625.
- Cac case `ND-168`, `TT-65`, `ND-165` quay lai pass sau khi Tesseract dung tieng Viet; fail con lai chu yeu la `TT-79` do `chunk_id` ordinal drift, trong khi matched text/location tuong duong voi baseline. Chua promote candidate nay len corpus chinh cho den khi co stable chunk ID/eval theo location.

### Phase OCR-3.5 - Safe post-OCR Vietnamese fixer

Muc tieu: giam loi tieng Viet lap lai sau OCR ma khong tu dong sua cac so dieu/khoan/diem mo ho. Fixer chay sau `clean_text`, truoc `format_headings`, va ghi audit vao ingest stats/front matter.

Tu dong sua neu pattern chac chan:

- `Điêu -> Điều`, `Điêm/điêm/điệm -> Điểm/điểm`.
- `phưong -> phương`, `thòng -> thông`.
- `bô/bỗ/bồ sung -> bổ sung`, `sửa đỗi -> sửa đổi`.
- `hô/hỗ/hề sơ -> hồ sơ`.
- `biên/biền số -> biển số`.
- `quôc -> quốc`, `câp -> cấp`, `thâm quyền -> thẩm quyền`, `tô chức -> tổ chức`.
- Cac cum co context: `giây khai/tờ/phép/hẹn/chứng -> giấy ...`.
- Point marker chac chan: dau dong `A)` -> `a)`, dau dong `a.`/`đ.` -> `a)`/`đ)`.

Khong tu dong sua, chi de report/review:

- `Điều §`, `khoản §`, `Điều Š`, `khoản I`, `điểm 8`.
- So tien, ngay thang, so dieu/khoan neu khong suy ra duoc tu context gan.
- Bang/phu luc vo layout hoac dong mat chu.

Implementation checklist:

- [x] Them `traffic_corpus/ingestion/safe_ocr_fixer.py`.
- [x] Tich hop vao CLI sau clean, truoc heading.
- [x] Ghi `ocr_safe_fix_count` vao front matter va `ocr_safe_fixes` vao `_last_ingest_stats.json`.
- [x] Chay OCR quality checker tren final body sau khi fix, de report phan anh text cuoi.
- [x] Chay lai batch candidate va so sanh `ocr_quality_report` truoc/sau.
- [ ] Chi promote neu retrieval threshold dat va issue con lai khong co error nghiem trong.

Ket qua post-fix tren candidate `ocr_auto_duel_vie_candidate`:

- Sinh artifact posthoc: `data/laws/preprocessed/_runs/ocr_auto_duel_vie_fixed_md`.
- Tong safe fixes: 1320.
- OCR quality issues giam tu 170 xuong 45.
- Cac `possible_ocr_error` giam tu 119 xuong 0.
- 45 issue con lai la `suspect_point_marker` / `suspect_clause_marker`, chu yeu `I.`, `A.`, `B.`, `C.` trong phu luc/muc hoac marker mo ho. Nhom nay khong auto-fix.
- Chunking sau fix: 4822 chunks / 14 files sau khi sua marker OCR ND-238-2026 va tach `ND-168-2024::dieu_32::khoan_1::diem_a/b`.
- Retrieval Recall@10 van 0.625; fail con lai chu yeu do `chunk_id` ordinal drift/eval theo chunk id cu, khong phai do cac loi tieng Viet da fix.

Exit criteria:

- [x] `--ocr-backend mineru --only <DOC_ID>` chay duoc cho it nhat 1 PDF.
- [x] `--ocr-backend auto` khong fail full manifest khi MinerU loi.
- [x] Report ghi ro selected backend va fallback.

### Phase OCR-4 - Vietnamese OCR checker

- [x] Them `vietnamese_ocr_checker.py`.
- [x] Them common OCR legal errors.
- [x] Them legal pattern checker.
- [x] Them `resources/dicts/legal_terms.txt`.
- [x] Ghi `ocr_quality_report.json` va `.md`.
- [x] Khong auto sua Markdown.
- [x] Them test report detection.

Exit criteria:

- [ ] Report co issue theo doc/page.
- [ ] False positive chap nhan duoc va co severity.
- [ ] Reviewer co the dua issue vao `ocr_corrections.yaml`.

### Phase OCR-5 - Page marker va chunk metadata

- [x] Them doc-level `extract_method` / `page_count` vao Markdown front matter.
- [x] Propagate `extract_method` vao chunk rows.
- [x] Thu nghiem page marker HTML comment trong Markdown.
- [x] Cap nhat chunk parser strip page marker.
- [x] Gan `page_start/page_end` vao chunk row neu khong pha runtime.
- [x] Cap nhat tests cho table/page marker.
- [x] Cap nhat lookup/citation display voi `page_start/page_end`.

Exit criteria:

- [x] Page marker khong lam vo chunking.
- [x] It nhat chunk co page_start/page_end dung.
- [x] Content hash policy duoc chot: khong tinh page marker vao text/hash.

### Phase OCR-6 - Benchmark va rollout

- [x] Chay old vs new OCR smoke tren full manifest vao `_runs/benchmark`.
- [x] So sanh article counts, chunk counts, warnings.
- [ ] Chay location gold set.
- [ ] Chay retrieval gold set.
- [ ] Rebuild E5 cache neu dung vector.
- [ ] Build runtime corpus release moi.
- [ ] Validate va switch current neu deploy.

Commands:

```powershell
py -3 -m traffic_corpus.ingestion --manifest data/laws/corpus_v1_manifest.yaml --out-dir data/laws/preprocessed/_runs/benchmark/baseline_md --runs-dir data/laws/preprocessed/_runs/benchmark/baseline_reports --ocr-backend pdfplumber
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_runs/benchmark/baseline_md --out-dir data/laws/preprocessed/_runs/benchmark/baseline_chunks --skip-citation-quality --skip-validity-metadata

py -3 -m traffic_corpus.ingestion --manifest data/laws/corpus_v1_manifest.yaml --out-dir data/laws/preprocessed/_runs/benchmark/candidate_md --runs-dir data/laws/preprocessed/_runs/benchmark/candidate_reports --ocr-backend auto --mineru-timeout-seconds 30 --tesseract-timeout-seconds 5 --tesseract-max-pages 3
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_runs/benchmark/candidate_md --out-dir data/laws/preprocessed/_runs/benchmark/candidate_chunks --skip-citation-quality --skip-validity-metadata

py -3 -m traffic_corpus.ingestion.benchmark `
  --baseline-chunks data/laws/preprocessed/_runs/benchmark/baseline_chunks/corpus_v1_chunks.jsonl `
  --candidate-chunks data/laws/preprocessed/_runs/benchmark/candidate_chunks/corpus_v1_chunks.jsonl `
  --baseline-stats data/laws/preprocessed/_runs/benchmark/baseline_chunks/corpus_v1_stats.json `
  --candidate-stats data/laws/preprocessed/_runs/benchmark/candidate_chunks/corpus_v1_stats.json `
  --baseline-route-report data/laws/preprocessed/_runs/benchmark/baseline_reports/ocr_route_report.json `
  --candidate-route-report data/laws/preprocessed/_runs/benchmark/candidate_reports/ocr_route_report.json `
  --baseline-quality-report data/laws/preprocessed/_runs/benchmark/baseline_reports/ocr_quality_report.json `
  --candidate-quality-report data/laws/preprocessed/_runs/benchmark/candidate_reports/ocr_quality_report.json `
  --out-json data/laws/preprocessed/_runs/benchmark/ocr_benchmark_report.json `
  --out-md data/laws/preprocessed/_runs/benchmark/ocr_benchmark_report.md

py -3 -m pytest -q
py -3 -m traffic_corpus.chunking.eval --fail-under-location-accuracy 1.0 --fail-under-recall-at-10 0.80
py -3 -m embedding.embed_index --device cpu --force-rebuild
```

Exit criteria:

- [ ] Location-first khong regression.
- [ ] Retrieval Recall@10 khong giam.
- [ ] OCR report giam loi nghiem trong hoac it nhat khoanh duoc loi.
- [ ] Runtime release validate pass.

Ket qua smoke gan nhat:

- Baseline `pdfplumber`: 2259 chunks, page coverage 1.0.
- Candidate `auto` voi Tesseract gioi han 3 page/PDF: 2433 chunks, page coverage 1.0.
- Candidate them 174 chunk IDs, khong mat chunk ID baseline.
- Candidate route: 6 file `pdfplumber`, 8 file `tesseract`.
- MinerU smoke 2026-07-05 tren `ND-168-2024`: ingest thanh cong, route `mineru`, 121 article headings, chunking thanh 1058 chunks. Van con nhieu OCR warning ve dau tieng Viet, can benchmark/review truoc khi thay corpus chinh.
- Batch `auto` OCR duel voi Tesseract `vie`: 4813 chunks, backend route 6 `pdfplumber`, 7 `tesseract`, 1 `mineru`; Recall@10 hien tai 0.625 va chua dat nguong promote.

### Phase OCR-7 - Migrate validity metadata tu corpus cu

Muc tieu: dua metadata thoi gian hieu luc phap ly tu corpus cu sang corpus OCR moi, nhung khong gan nham vao chunk moi khi `chunk_id` bi lech do OCR/chunking thay doi.

Nguon metadata hien tai:

| File | Vai tro |
|---|---|
| `data/laws/metadata/validity_overrides.yaml` | Metadata hieu luc da review cho corpus cu |
| `data/laws/chunks/corpus_v1_chunks.jsonl` | Corpus cu da co chunk IDs dung trong validity overrides |
| `data/laws/preprocessed/_runs/ocr_auto_duel_vie_fixed_chunks/corpus_v1_chunks.jsonl` | Corpus OCR moi da fix tieng Viet, chua apply validity |

So lieu kiem tra 2026-07-06:

- `validity_overrides.yaml` co 12 document overrides, 5 provision overrides, 26 chunk overrides.
- Corpus cu co 4075 chunk IDs; corpus OCR fixed moi co 4822 chunk IDs.
- Chunk IDs trung truc tiep: 2691. Phan con lai can map lai, khong duoc copy mu.
- Corpus OCR fixed hien chua co field `validity`, `effective_date`, `status_hint` vi build bang `--skip-validity-metadata`.

Quy tac tai su dung:

| Loai metadata | Cach migrate | Rui ro |
|---|---|---|
| Document-level | Reuse theo `doc_id` neu van co document trong corpus OCR moi | Thap |
| Provision-level | Reuse theo prefix `doc_id::dieu_x::...` neu prefix match chunk moi | Thap-vua |
| Chunk override | Phai map old chunk -> new chunk bang exact ID hoac stable location/text similarity | Cao |
| `source_chunk_ids` / `related_chunk_ids` | Phai rewrite sang chunk moi neu target chunk ID doi | Cao |
| Official source refs | Reuse nguyen trang, khong phu thuoc chunk ID | Thap |

Thiet ke mapping:

1. Tao index cho old chunks va OCR chunks theo cac key:
   - `chunk_id` exact.
   - `doc_id`.
   - provision prefix, vi du `ND-238-2026::dieu_7::khoan_1::diem_c`.
   - `article_path` gom dieu/khoan/diem neu co.
   - normalized text fingerprint: lower-case, strip dau cau thua, bo page marker, lay hash ngan.
2. Map theo thu tu uu tien:
   - Exact `chunk_id` match: confidence `exact`.
   - Same `doc_id` + same provision prefix + text similarity cao: confidence `high`.
   - Same `doc_id` + same article_path + gan nhat ve text/page: confidence `medium`.
   - Nhieu ung vien hoac khong co ung vien: confidence `ambiguous`/`unmatched`, khong auto-apply.
3. Rewrite metadata:
   - Giu `documents` va `provisions` neu validate duoc tren corpus OCR moi.
   - Tao section `chunks` moi voi key OCR chunk ID moi cho cac override high-confidence.
   - Rewrite tat ca `source_chunk_ids`, `related_chunk_ids`, va nested `source_chunk_id` neu old ID da map duoc.
   - Neu source/reference khong map duoc thi giu trong report, khong dua vao candidate authoritative.
4. Sinh report de review:
   - Tong so exact/high/medium/ambiguous/unmatched.
   - Danh sach old ID -> new ID, confidence, score, snippet old/new.
   - Danh sach document/provision khong con match.
   - Danh sach relation/source ref khong rewrite duoc.

Artifact du kien:

```text
data/laws/metadata/validity_overrides.ocr_migrated.yaml
data/laws/preprocessed/_runs/validity_migration/validity_migration_report.json
data/laws/preprocessed/_runs/validity_migration/validity_migration_report.md
data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks/
```

Command du kien:

```powershell
py -3 -m traffic_corpus.validity_migration `
  --old-chunks data/laws/chunks/corpus_v1_chunks.jsonl `
  --new-chunks data/laws/preprocessed/_runs/ocr_auto_duel_vie_fixed_chunks/corpus_v1_chunks.jsonl `
  --metadata data/laws/metadata/validity_overrides.yaml `
  --out-metadata data/laws/metadata/validity_overrides.ocr_migrated.yaml `
  --out-report-json data/laws/preprocessed/_runs/validity_migration/validity_migration_report.json `
  --out-report-md data/laws/preprocessed/_runs/validity_migration/validity_migration_report.md

py -3 -m traffic_corpus.chunking `
  --input data/laws/preprocessed/_runs/ocr_auto_duel_vie_fixed_md `
  --out-dir data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks `
  --skip-citation-quality `
  --validity-metadata data/laws/metadata/validity_overrides.ocr_migrated.yaml
```

Luu y: `--validity-metadata` la flag can them vao `traffic_corpus.chunking.__main__` trong phase nay; hien CLI chi load duong dan mac dinh `data/laws/metadata/validity_overrides.yaml`.

Checklist implementation:

- [x] Them migration tool `traffic_corpus/validity_migration.py`.
- [x] Them flag `--validity-metadata` cho chunking CLI de apply candidate metadata ma khong ghi de file review chinh.
- [x] Them text/location matching helper co score va confidence ro rang.
- [x] Validate document IDs trong metadata cu ton tai trong corpus OCR moi.
- [x] Validate provision prefixes co it nhat mot chunk OCR moi match.
- [x] Rewrite chunk override IDs chi khi confidence `exact` hoac `high`.
- [x] Rewrite `source_chunk_ids`, `related_chunk_ids`, nested `source_chunk_id`.
- [x] Sinh report Markdown de review cac match ambiguous/unmatched.
- [x] Chay apply validity vao OCR fixed chunks bang migrated metadata.
- [x] Chay `py -3 -m pytest tests/test_validity_metadata.py tests/test_validity_migration.py -q`.
- [ ] Chay retrieval/eval validity nho truoc khi promote runtime corpus.

Exit criteria:

- [x] 12/12 document-level validity overrides duoc reuse hoac co ly do fail ro.
- [x] 5/5 provision-level overrides match prefix trong corpus OCR moi.
- [x] 100% chunk overrides duoc phan loai exact/high/medium/ambiguous/unmatched trong report.
- [x] Khong auto-apply override nao co confidence ambiguous/unmatched.
- [x] Tat ca `source_chunk_ids` trong migrated metadata tro den chunk OCR moi hoac duoc dua vao report can review.
- [x] `validate_validity_metadata()` pass.
- [x] `validate_validity_references()` pass voi migrated corpus.
- [ ] Query co moc thoi gian hieu luc khong regression, dac biet cac van ban 2026 chua/toi ngay hieu luc.

Ket qua run 2026-07-06:

- Sinh candidate `data/laws/metadata/validity_overrides.ocr_migrated.yaml`.
- Sinh report local trong `data/laws/preprocessed/_runs/validity_migration/`.
- Reuse duoc 12/12 document overrides va 5/5 provision overrides.
- Migrated 26/26 chunk overrides.
- 3 mapping ND-238-2026 can manual map co review source chinh thuc:
  - `ND-238-2026::dieu_21::0108` -> `ND-238-2026::dieu_21::0107` cho evidence hieu luc 01/01/2028.
  - `ND-238-2026::dieu_7::khoan_1::diem_d::0017` -> `ND-238-2026::dieu_7::khoan_1::diem_dd::0017` cho noi dung diem n khoan 5 Dieu 20, hieu luc 01/01/2029.
  - `ND-238-2026::dieu_9::khoan_1::0032` -> `ND-238-2026::dieu_9::khoan_1::diem_l::0031` cho diem l khoan 7 Dieu 26, hieu luc 01/01/2029.
- `reference_issues: 0`, `validate_validity_references: pass`.
- Build OCR validity chunks thanh cong vao `data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks/`: 4822 chunks, 4822 unique IDs, 4822 verified chunks, 0 unverified chunks.
- Truong hop dac biet `ND-168-2024::dieu_32::khoan_1::diem_b::0583` la `verified conditional`: `effective_date: null`, `effective_date_verified: true`, `status_hint: conditional_effective_date`, co `conditional_validity.special_case: true` va lich rieng theo QD-13-2026-QD-TTG/TT-30-2026-TT-BXD.
- Test: `py -3 -m pytest tests/test_validity_metadata.py tests/test_validity_migration.py tests/test_ocr_pipeline_unit.py tests/test_ingestion_unit.py -q` -> pass.

Luu y phap ly/RAG:

- Fail closed: neu khong map duoc metadata hieu luc, chunk do khong duoc gan hieu luc suy doan.
- Ngay hien tai khi lap ke hoach la 2026-07-06; `ND-238-2026` co `effective_date: 2026-08-15`, nen van phai duoc xem la `future_effective` cho toi 2026-08-15.
- `status_hint` trong metadata chi la hint; runtime nen tinh trang thai theo ngay truy van khi co `effective_date`, `expiry_date`, amendment/repeal relation.
- Official source URL va note da review duoc giu nguyen, nhung chunk-level citation/source evidence phai tro ve chunk OCR moi.

---

## 9. Checklist kiem thu

### Unit tests

- [x] `test_pdfplumber_backend_returns_blocks`.
- [x] `test_quality_gate_accepts_clean_text_layer`.
- [x] `test_quality_gate_rejects_empty_or_bad_text_layer`.
- [x] `test_router_fallbacks_to_tesseract_when_mineru_fails`.
- [x] `test_renderer_keeps_tables_intact`.
- [x] `test_vietnamese_checker_flags_common_legal_ocr_errors`.
- [x] `test_vietnamese_checker_does_not_mutate_text`.
- [x] `test_page_markers_are_stripped_from_chunk_text`.

### Integration tests

- [x] Full manifest dry-run.
- [ ] Full manifest ingest with `--ocr-backend pdfplumber`.
- [x] One hard PDF with `--ocr-backend mineru`.
- [ ] One hard PDF with `--ocr-backend auto`.
- [x] Chunking after new ingestion.
- [ ] Lookup query by `Dieu/Khoan/Diem`.
- [ ] BM25 smoke query.
- [ ] Corpus release validate/warm.

### Manual QA

- [ ] Open Markdown cua PDF scan kho va kiem tra heading Dieu.
- [ ] Kiem tra bang khong bi tach caption.
- [ ] Kiem tra dau tieng Viet o cac cum phap ly pho bien.
- [ ] Kiem tra report co original/suggestion ro rang.
- [ ] Kiem tra docs co lenh rollback.

---

## 10. Metrics chap nhan

| Metric | Target ban dau |
|---|---:|
| Full ingest khong crash | 100% manifest |
| Location gold pass | 100% |
| Retrieval Recall@10 | Khong thap hon baseline |
| `no_articles_found` | 0 voi corpus chinh |
| `chunks_without_article` | Khong tang so voi baseline neu khong co ly do |
| OCR critical issues | Giam hoac co report ro |
| MinerU fallback success | Tesseract fallback duoc khi MinerU loi |
| Runtime release validate | Pass |

Khi metric conflict, uu tien:

1. Khong mat noi dung.
2. Citation/location dung.
3. Text tieng Viet sach.
4. Toc do.

---

## 11. Commands van hanh

### Cai dependency core

```powershell
py -3 -m pip install -e ".[dev]"
py -3 -m tools.ops.fetch_tesseract_vie_tessdata
```

### Cai MinerU optional

```powershell
py -3 -m pip install -e ".[dev,mineru]"
```

Neu cai tay tren Windows, cac dependency da can trong smoke 2026-07-05:

```powershell
py -3 -m pip install mineru "shapely>=2.0" "ftfy>=6.0" "pyclipper>=1.3"
py -3 -m pip install "transformers>=4.57,<5" "tokenizers>=0.22,<0.23"
py -3 -m pip uninstall -y torchao
$env:MINERU_MODEL_SOURCE="modelscope"
mineru-models-download --source modelscope --model_type pipeline
```

Command template CPU/local cho adapter:

```powershell
py -3 -m traffic_corpus.ingestion `
  --manifest data/laws/corpus_v1_manifest.yaml `
  --only ND-168-2024 `
  --out-dir data/laws/preprocessed/_runs/mineru_smoke_md `
  --runs-dir data/laws/preprocessed/_runs/mineru_smoke_reports `
  --ocr-backend mineru `
  --mineru-command "mineru -p {pdf} -o {out_dir} -b pipeline" `
  --mineru-timeout-seconds 900
```

### Chay pipeline moi

```powershell
py -3 -m traffic_corpus.ingestion --manifest data/laws/corpus_v1_manifest.yaml --pilot --ocr-backend auto
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_pilot --out-dir data/laws/chunks
py -3 -m pytest -q
py -3 -m traffic_corpus.chunking.eval --fail-under-location-accuracy 1.0 --fail-under-recall-at-10 0.80
```

### Rebuild embedding neu dung E5

```powershell
py -3 -m embedding.embed_index --device cpu --force-rebuild
```

### Build runtime release

```powershell
py -3 -m tools.ops.corpus_release build `
  --source-dir data/laws/chunks `
  --releases-dir data/laws/runtime/corpus/releases `
  --corpus-version corpus-v1-ocr-auto-YYYYMMDD `
  --source-manifest data/laws/corpus_v1_manifest.yaml

py -3 -m tools.ops.corpus_release validate data/laws/runtime/corpus/releases/corpus-v1-ocr-auto-YYYYMMDD
```

### Switch current

```powershell
py -3 -m tools.ops.corpus_release switch `
  --corpus-root data/laws/runtime/corpus `
  --corpus-version corpus-v1-ocr-auto-YYYYMMDD
```

### Rollback

```powershell
py -3 -m tools.ops.corpus_release rollback --corpus-root data/laws/runtime/corpus
```

---

## 12. Rui ro va cach giam

| Rui ro | Tac dong | Giam thieu |
|---|---|---|
| MinerU cai kho/chay cham | Block full ingest | Optional dependency, timeout, fallback Tesseract |
| MinerU Markdown khac format cu | Chunk count/ID doi manh | Render ve Markdown contract cu truoc, benchmark old/new |
| Quality gate route sai | Dung backend kem hon | Report route decision, cho phep override `--ocr-backend` |
| Auto-correction lam sai van ban luat | Mat audit/legal trust | Chi report suggestion, correction phai reviewed |
| Page marker lam vo chunk text/hash | Regression retrieval | HTML comment + strip trong chunker + test |
| Thay schema runtime qua som | Vo API/eval/release | Giu ExtractedDocument trong ingestion phase dau |
| Bang bi tach do page/block marker | Mat ngu canh RAG | Khong chen marker giua caption/table/facts |
| OCR moi doi chunk_id | Gold set/correction cu lech | Report migration, apply correction sau chunk, so sanh content_hash |

---

## 13. Definition of Done

Pipeline OCR moi duoc xem la san sang rollout khi:

- [ ] `--ocr-backend auto` chay duoc full manifest.
- [ ] Report route va quality duoc sinh trong `_runs`.
- [ ] MinerU loi khong lam fail full run neu co fallback.
- [ ] Vietnamese OCR checker co report, khong mutate text.
- [ ] Chunking sau OCR moi pass tests.
- [ ] Location lookup pass gold set.
- [ ] Retrieval Recall@10 khong regression.
- [ ] Runtime release build/validate/warm pass.
- [ ] Docs cap nhat lenh run, rollback, va ranh gioi pham vi.
