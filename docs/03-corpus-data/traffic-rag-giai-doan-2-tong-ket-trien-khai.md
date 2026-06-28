# Traffic-RAG - Tong ket trien khai giai doan 2

Tai lieu nay tong ket ket qua da trien khai cho giai doan 2: chunking, location-first lookup va BM25 baseline tren corpus v1 hien hanh.

## 1. Ket luan nhanh

Giai doan 2 da co pipeline offline chay duoc tu Markdown da ingest sang cac artifact phuc vu retrieval nen:

```text
data/laws/preprocessed/_pilot/
  -> data/laws/chunks/corpus_v1_chunks.jsonl
  -> data/laws/chunks/corpus_v1_lookup.json
  -> data/laws/chunks/corpus_v1_bm25.json
  -> data/laws/chunks/corpus_v1_stats.json
```

Pham vi da giu dung ranh gioi cua giai doan 2: chua chatbot, chua LLM, chua vector DB production. BM25 hien la baseline local, zero-dependency rieng cho retrieval keyword.

## 2. Dau vao

Dau vao chinh la thu muc:

```text
data/laws/preprocessed/_pilot/
```

`_pilot` la ten lich su cua pipeline ingest. Noi dung ben trong hien duoc xem la corpus v1 chinh thuc gom 8 file Markdown tu 8 PDF da luoc bot theo quyet dinh hien tai cua du an.

## 3. Phan da trien khai

### Package `chunking/`

Da them package `chunking/` voi cac thanh phan chinh:

| Thanh phan | Vai tro |
|---|---|
| `chunking/parser.py` | Doc Markdown, parse front matter YAML, gom block Markdown va giu bang/caption/facts cung nhau |
| `chunking/splitter.py` | Nhan dien Chuong/Phan/Muc/Dieu/Khoan/Diem va sinh chunk |
| `chunking/schema.py` | Dinh nghia schema chunk, catalog van ban va metadata |
| `chunking/lookup.py` | Tao location index va CLI tra cuu theo Dieu/Khoan/Diem |
| `chunking/bm25.py` | BM25 nho bang standard library |
| `chunking/search.py` | CLI search top-k tren `enriched_text` |
| `chunking/__main__.py` | CLI build toan bo artifact |

### CLI build

Lenh build chinh:

```powershell
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_pilot --out-dir data/laws/chunks
```

### CLI lookup

Vi du:

```powershell
py -3 -m traffic_corpus.chunking.lookup --query "Dieu 6 Nghi dinh 168"
py -3 -m traffic_corpus.chunking.lookup --query "diem d khoan 1 Dieu 6 Nghi dinh 168"
```

Lookup uu tien location-first. Neu query thieu goi y van ban va nhieu van ban cung co Dieu tuong ung, he thong tra trang thai `ambiguous` thay vi doan.

### CLI search

Vi du:

```powershell
py -3 -m traffic_corpus.chunking.search --query "cap chung nhan dang ky xe" --top-k 10
```

Search hien dung BM25 tren `enriched_text`, co ho tro filter theo `doc_id`, `topics`, `doc_role` trong index.

## 4. Artifact dau ra

| Artifact | Vai tro |
|---|---|
| `data/laws/chunks/corpus_v1_chunks.jsonl` | Danh sach chunk chuan hoa, moi dong la mot JSON object |
| `data/laws/chunks/corpus_v1_lookup.json` | Index tra cuu theo vi tri phap ly va alias van ban |
| `data/laws/chunks/corpus_v1_bm25.json` | BM25 index offline |
| `data/laws/chunks/corpus_v1_stats.json` | Thong ke build, canh bao parser/chunker |

## 5. Ket qua build hien tai

Ket qua tu `corpus_v1_stats.json` sau lan build gan nhat:

| Chi so | Gia tri |
|---|---:|
| So file dau vao | 8 |
| Tong so chunk | 4076 |
| Chunk level `article` | 20 |
| Chunk level `clause` | 1246 |
| Chunk level `point` | 2432 |
| Chunk level `section_or_paragraph` | 378 |
| Chunk khong thuoc Dieu | 8 |
| Warning | 8 |

Phan bo chunk theo van ban:

| `doc_id` | So chunk |
|---|---:|
| `LAW-DUONGBO-2024` | 754 |
| `LAW-TTATGTDB-2024` | 880 |
| `ND-165-2024` | 647 |
| `ND-168-2024` | 986 |
| `TT-47-2024-BGTVT` | 368 |
| `TT-65-2024-BCA` | 55 |
| `TT-79-2024-BCA` | 386 |

So Dieu parse duoc theo van ban:

| `doc_id` | So Dieu |
|---|---:|
| `LAW-DUONGBO-2024` | 86 |
| `LAW-TTATGTDB-2024` | 89 |
| `ND-165-2024` | 69 |
| `ND-168-2024` | 52 |
| `TT-47-2024-BGTVT` | 35 |
| `TT-65-2024-BCA` | 11 |
| `TT-79-2024-BCA` | 42 |

Ghi chu: 8 warning hien tai la `preamble_without_article`, tuc moi file co phan mo dau/meta khong nam trong Dieu. Day la warning chap nhan duoc, khong phai loi mat noi dung.

## 6. Schema chunk da chot

Moi chunk JSONL co cac truong bat buoc:

```text
chunk_id
doc_id
official_symbol
title
source_md
article_path
level
heading_chain
topics
implements_laws
text
enriched_text
content_hash
```

`article_path` la object chuan hoa gom cac cap vi tri phap ly co the co: `article`, `clause`, `point`, `section`. `chunk_id` la ASCII on dinh, sinh tu `doc_id + article_path + ordinal`.

## 7. Ket qua kiem chung

Da chay unit test:

```powershell
py -3 -m pytest -q
```

Ket qua:

```text
25 passed in 0.10s
```

Da smoke test lookup:

```powershell
py -3 -m traffic_corpus.chunking.lookup --query "diem d khoan 1 Dieu 6 Nghi dinh 168"
```

Ket qua tra `status=ok`, key `ND-168-2024|6|1|d`, chunk thuoc `ND-168-2024`.

Da smoke test BM25:

```powershell
py -3 -m traffic_corpus.chunking.search --query "cap chung nhan dang ky xe" --top-k 3
```

Ket qua tra top-k khong rong va co diem BM25 deterministic tren cung input. Khi can ep pham vi theo thu tuc dang ky xe, dung them filter `doc_id=TT-79-2024-BCA`.

## 8. Test coverage hien co

Da co test cho:

- Parse Dieu/Khoan/Diem.
- Parse diem `d)`.
- Giu bang, caption va facts cung chunk.
- Sinh `chunk_id` on dinh khi chay lai.
- Chunk fallback khi khong co Dieu va co warning.
- Lookup `Dieu 6 Nghi dinh 168`.
- Lookup `khoan 2 Dieu 6 Nghi dinh 168`.
- Lookup `diem a khoan 2 Dieu 6 Nghi dinh 168`.
- Query `Dieu 6` bi ambiguous khi nhieu van ban cung co Dieu 6.
- BM25 tra top-k khong rong.
- Filter BM25 theo `doc_id`.
- Ket qua BM25 deterministic.

Da tach fixture danh gia phase 2.5 thanh 3 dataset rieng:

```text
tests/fixtures/location-parser-tests.yaml
tests/fixtures/retrieval-gold-set.yaml
tests/fixtures/rag-answer-gold-set.yaml
```

`location-parser-tests.yaml` chi dung cho alias va Dieu/Khoan/Diem. `retrieval-gold-set.yaml` moi la retrieval quality gate va yeu cau exact `relevant_chunk_ids`, khong pass bang doc-level matching. `rag-answer-gold-set.yaml` dung de danh gia answer sau nay, gom ca case answerable va unanswerable.

## 9. Debug checklist

Neu chunk count qua thap:

- Kiem tra heading `## Dieu`.
- Kiem tra OCR co lam hong dau so Dieu/Khoan/Diem khong.
- Kiem tra warning trong `corpus_v1_stats.json`.

Neu lookup sai:

- Kiem tra alias van ban trong `chunking/schema.py`.
- Kiem tra key trong `corpus_v1_lookup.json`.
- Kiem tra query co thieu doc hint khong; neu thieu, trang thai dung la `ambiguous`.

Neu BM25 nhieu ket qua nhieu:

- Kiem tra `enriched_text`.
- Kiem tra tokenizer co giu dung so hieu van ban va tu viet tat phap ly khong.
- Kiem tra filter `doc_id`, `topics`, `doc_role`.

Neu OCR lam hong khoan/diem:

- Them regex cleaning hoac parser rule bang code.
- Them unit test tai `tests/test_chunking_unit.py`.
- Khong sua tay Markdown da ingest.

Neu bang bi roi caption:

- Kiem tra logic gom block trong `chunking/parser.py`.
- Them fixture bang co caption `**Bang N**` va blockquote dien giai.

## 10. Viec con lai de hoan thien giai doan 2

1. Mo rong them case kho cho `tests/fixtures/retrieval-gold-set.yaml` va `tests/fixtures/rag-answer-gold-set.yaml`.
2. Quyet dinh co commit generated artifacts trong `data/laws/chunks/` hay dua vao `.gitignore`.
3. Them README ngan cho cach rebuild chunk index.
4. Chay lai end-to-end sau moi lan corpus v1 thay doi.

## 11. Lenh tai tao nhanh

```powershell
py -3 -m pytest -q
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_pilot --out-dir data/laws/chunks
py -3 -m traffic_corpus.chunking.lookup --query "Dieu 6 Nghi dinh 168"
py -3 -m traffic_corpus.chunking.search --query "cap chung nhan dang ky xe" --top-k 10
py -3 -m tools.docs.build_docs_html
```
