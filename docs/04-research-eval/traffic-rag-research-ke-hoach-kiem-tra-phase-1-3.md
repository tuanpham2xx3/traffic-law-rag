# Traffic-RAG - Kế hoạch kiểm tra và chốt Phase 1-3

Tài liệu này dùng để kiểm tra, đối soát và chốt trạng thái sau khi đã triển khai Phase 1, Phase 2, Phase 2.5 và Phase 3. Mục tiêu là dừng mở rộng tính năng mới, xác minh toàn bộ artifact hiện có, kiểm tra metric và ghi kết luận baseline trước khi quyết định có sang Phase 4 hay không.

---

## 1. Mục tiêu kiểm tra

- Xác nhận Phase 1-3 đã có đủ tài liệu, dữ liệu, script, notebook và report.
- Xác nhận test suite pass và không có lỗi schema/gold set/chunk ID.
- Xác nhận chỉ số retrieval baseline hiện tại đúng với report đã ghi.
- Xác nhận Phase 3 local vector/hybrid không được đưa vào default retriever vì chưa thắng `bm25_safe_router`.
- Chốt baseline chính thức để các phase sau không so sánh nhầm với baseline cũ.
- Tạo danh sách issue còn lại, phân loại issue nào cần Phase 4/5 xử lý.

---

## 2. Phạm vi kiểm tra

### Trong phạm vi

| Nhóm | Nội dung |
|---|---|
| Phase 1 | Mục tiêu, corpus lõi v1, phạm vi câu hỏi |
| Phase 2 | Chunking, lookup, BM25 index, artifact corpus |
| Phase 2.5 | Gold set, evaluator, BM25/safe-router research ablation |
| Phase 3 | Vector baseline local, hybrid RRF, report so với `bm25_safe_router` |
| Tài liệu | MD và HTML trong `docs/` |
| Notebook | Các notebook trong `research/` |
| Test | Unit/integration tests hiện có |
| Report | JSON/MD/CSV trong `data/laws/eval/` và `data/laws/eval/research/` |

### Ngoài phạm vi

- Không triển khai Phase 4 trong vòng kiểm tra này.
- Không cài thêm model neural như `sentence-transformers`.
- Không thay đổi default retriever.
- Không sửa gold set để làm metric đẹp hơn nếu không có lý do pháp lý/kỹ thuật rõ ràng.
- Không cập nhật corpus mới ngoài `corpus_v1` hiện tại.

---

## 3. Nguyên tắc kiểm tra

- Mọi chỉ số phải lấy từ lệnh chạy lại, không chỉ đọc report cũ.
- Retrieval pass phải dựa trên exact `relevant_chunk_ids`, không chỉ đúng `doc_id`.
- Nếu một thay đổi làm tăng overall nhưng giảm `validity`, `multi-hop` hoặc `supporting_doc_recall`, không được coi là pass.
- Nếu Phase 3 không vượt `bm25_safe_router`, giữ `bm25_safe_router` là default.
- Nếu test hoặc evaluator fail, không sang phase mới.
- Mọi kết luận phải ghi rõ ngày chạy, lệnh chạy, file report và metric.

---

## 4. Checklist tổng thể

| Mã | Hạng mục | Kết quả mong muốn |
|---|---|---|
| C0 | Kiểm tra môi trường Python | Python chạy được, dependencies hiện có rõ ràng |
| C1 | Kiểm tra tài liệu Phase 1-3 | MD/HTML tồn tại và cập nhật |
| C2 | Kiểm tra corpus/chunk/index | Artifact tồn tại, đọc được, số lượng khớp |
| C3 | Kiểm tra gold sets | Không trùng ID, không missing chunk ID |
| C4 | Chạy full test suite | Toàn bộ test pass |
| C5 | Chạy retrieval evaluator gốc | Recall@10 đạt ngưỡng hiện tại |
| C6 | Chạy research Phase 2.5 | `bm25_safe_router` vẫn là local winner |
| C7 | Chạy research Phase 3 | Local vector/hybrid không thay default nếu không vượt gate |
| C8 | Kiểm tra notebook JSON | Notebook hợp lệ |
| C9 | Build docs HTML | HTML build thành công |
| C10 | Chốt sign-off | Có kết luận baseline và next step |

---

## 5. Kiểm tra Phase 1 - Mục tiêu và corpus lõi v1

### Mục tiêu

Xác nhận Phase 1 đã chốt đúng phạm vi dự án, corpus lõi và nguyên tắc nguồn pháp lý. Đây là cơ sở để đánh giá mọi câu trả lời sau này.

### File cần kiểm tra

| File | Kiểm tra |
|---|---|
| `docs/00-overview/traffic-rag-muc-tieu-va-pham-vi.md` | Mục tiêu dự án, phạm vi in/out-of-scope |
| `docs/03-corpus-data/traffic-rag-giai-doan-1-muc-tieu-corpus-v1.md` | Corpus lõi v1 và nguyên tắc trả lời |
| `docs/03-corpus-data/corpus_v1_docs.md` | Danh sách văn bản trong corpus |
| `data/laws/corpus_v1_manifest.yaml` | Manifest corpus |

### Checklist

| Mã | Kiểm tra | Pass khi |
|---|---|---|
| P1.1 | Corpus v1 được mô tả rõ | Có danh sách văn bản và vai trò |
| P1.2 | Phạm vi câu hỏi rõ | Có in-scope/out-of-scope |
| P1.3 | Nguyên tắc không bịa nguồn | Tài liệu nêu rõ chỉ dùng nguồn indexed |
| P1.4 | Manifest đọc được | YAML không lỗi và khớp corpus hiện có |

### Kết luận cần ghi

- Phase 1 có đủ cơ sở để giữ `corpus_v1` làm baseline kiểm thử không.
- Có văn bản nào thiếu hoặc sai vai trò cần bổ sung vào phase sau không.

---

## 6. Kiểm tra Phase 2 - Chunking, lookup, BM25 baseline

### Mục tiêu

Xác nhận pipeline chunking/indexing hiện tại ổn định, artifact tồn tại, lookup và BM25 baseline chạy được.

### Artifact cần kiểm tra

| File | Mục đích |
|---|---|
| `data/laws/chunks/corpus_v1_chunks.jsonl` | Chunk corpus v1 |
| `data/laws/chunks/corpus_v1_lookup.json` | Location lookup |
| `data/laws/chunks/corpus_v1_bm25.json` | BM25 index |
| `data/laws/chunks/corpus_v1_stats.json` | Thống kê chunk |

### Lệnh kiểm tra

```powershell
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_pilot --out-dir data/laws/chunks
py -3 -m pytest tests/test_chunking_unit.py tests/test_ingestion_unit.py -q
```

Nếu không muốn rebuild artifact trong vòng kiểm tra nhanh, chỉ đọc và xác minh artifact:

```powershell
py -3 -c "import json; from pathlib import Path; print(sum(1 for l in Path('data/laws/chunks/corpus_v1_chunks.jsonl').open(encoding='utf-8') if l.strip()))"
```

### Metric/kỳ vọng

| Mã | Kiểm tra | Giá trị/kỳ vọng |
|---|---|---|
| P2.1 | Số chunk | Khoảng `4076` với corpus hiện tại |
| P2.2 | Số `doc_id` | 7 `doc_id` chính trong artifact hiện tại |
| P2.3 | Lookup index | File tồn tại, đọc JSON được |
| P2.4 | BM25 index | File tồn tại, search không rỗng với query answerable |
| P2.5 | Unit tests chunking/ingestion | Pass |

### Kết luận cần ghi

- Chunk/index hiện tại có đủ ổn để dùng cho Phase 2.5/3 không.
- Có cảnh báo OCR/chunking nào cần đưa sang backlog không.

---

## 7. Kiểm tra Phase 2.5 - Gold set và research baseline

### Mục tiêu

Xác nhận gold set đúng schema, evaluator chạy được và `bm25_safe_router` vẫn là baseline local tốt nhất.

### File cần kiểm tra

| File | Mục đích |
|---|---|
| `tests/fixtures/retrieval-gold-set.yaml` | Retrieval gold |
| `tests/fixtures/rag-answer-gold-set.yaml` | RAG answer gold |
| `tests/fixtures/validity-gold-set.yaml` | Validity gold |
| `tests/fixtures/multihop-gold-set.yaml` | Multi-hop gold |
| `research/retrieval_ablation.py` | Research ablation Phase 2.5 |
| `data/laws/eval/research/corpus_v1_research_ablation_summary.md` | Report tổng hợp |

### Lệnh kiểm tra

```powershell
py -3 -m pytest tests/test_research_gold_sets.py tests/test_research_ablation.py -q

py -3 -m traffic_corpus.chunking.eval `
  --gold tests/fixtures/retrieval-gold-set.yaml `
  --out-dir data/laws/eval `
  --fail-under-recall-at-10 0.80

py -3 -m traffic_eval.retrieval.ablation
```

### Metric/kỳ vọng

| Metric | Kỳ vọng |
|---|---:|
| Retrieval evaluator Recall@10 | >= 0.80 |
| Gold set duplicate ID | 0 |
| Missing chunk ID | 0 |
| `bm25_safe_router` All Recall@10 | 0.775 theo report hiện tại |
| `bm25_safe_router` Mean Chunk Recall@10 | 0.817 theo report hiện tại |
| `bm25_safe_router` Supporting Doc Recall@10 | 0.950 theo report hiện tại |
| `bm25_safe_router` MRR@10 | 0.654 theo report hiện tại |

### Checklist

| Mã | Kiểm tra | Pass khi |
|---|---|---|
| P25.1 | Gold set schema | Test pass |
| P25.2 | Evaluator gốc | Không fail threshold |
| P25.3 | Research ablation | Sinh report JSON/MD/CSV |
| P25.4 | Baseline local | `bm25_safe_router` vẫn là winner |
| P25.5 | Failure report | Các fail còn lại được ghi rõ |

### Kết luận cần ghi

- Default baseline chính thức sau Phase 2.5 là gì.
- Nhóm fail nào cần Phase 4/5 xử lý.

---

## 8. Kiểm tra Phase 3 - Embedding/vector/hybrid local baseline

### Mục tiêu

Xác nhận Phase 3 đã chạy đúng trên 40 gold cases, local vector/hybrid được đo đầy đủ và không bị đưa vào default khi chưa vượt gate.

### File cần kiểm tra

| File | Mục đích |
|---|---|
| `traffic_eval/retrieval/embedding_vector_ablation.py` | Script Phase 3 |
| `notebooks/research/02_embedding_vector_ablation.ipynb` | Notebook Phase 3 |
| `tests/test_embedding_vector_ablation.py` | Unit tests Phase 3 |
| `data/laws/eval/research/phase3_embedding_vector_summary.md` | Summary Phase 3 |
| `data/laws/eval/research/phase3_embedding_vector_report.json` | Report chi tiết |
| `data/laws/eval/research/phase3_embedding_vector_failures.md` | Failure report |
| `data/laws/eval/research/phase3_embedding_vector_cases.csv` | Per-case CSV |

### Lệnh kiểm tra

```powershell
py -3 -m pytest tests/test_embedding_vector_ablation.py -q
py -3 -m traffic_eval.retrieval.embedding_vector_ablation --methods tfidf_char lsa_char
```

### Metric/kỳ vọng

| Variant | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Kết luận |
|---|---:|---:|---:|---:|---|
| `bm25_safe_router` | 0.775 | 0.817 | 0.950 | 0.654 | Baseline/default |
| `hybrid_bm25_tfidf_char_safe_router` | 0.775 | 0.817 | 0.950 | 0.654 | Hòa baseline nhưng chậm hơn |
| `dense_tfidf_char` | 0.550 | 0.608 | 0.875 | 0.384 | Không đạt |
| `dense_lsa_char` | 0.475 | 0.504 | 0.838 | 0.398 | Không đạt |

### Gate Phase 3

| Gate | Pass khi |
|---|---|
| All Recall@10 | Candidate Phase 3 phải > `bm25_safe_router` |
| Mean Chunk Recall@10 | Candidate Phase 3 phải > `bm25_safe_router` |
| Supporting Doc Recall@10 | Không thấp hơn `bm25_safe_router` |
| MRR@10 | Không thấp hơn `bm25_safe_router` |
| Latency | Không tăng quá mạnh nếu metric chỉ hòa |

### Kết luận cần ghi

- Phase 3 local vector/hybrid có pass gate không.
- Có thay default retriever không.
- Có cần chạy neural embedding thật trước Phase 4 không.

---

## 9. Kiểm tra notebook

### Mục tiêu

Xác nhận notebook research là JSON hợp lệ và có thể mở trong IDE.

### Notebook cần kiểm tra

| Notebook | Mục đích |
|---|---|
| `notebooks/research/00_gold_set_status.ipynb` | Kiểm tra coverage gold set |
| `notebooks/research/01_retrieval_ablation.ipynb` | Chạy Phase 2.5 research ablation |
| `notebooks/research/02_embedding_vector_ablation.ipynb` | Chạy Phase 3 vector/hybrid ablation |

### Lệnh kiểm tra

```powershell
py -3 -c "import json; from pathlib import Path; [json.loads(p.read_text(encoding='utf-8')) for p in Path('research').glob('*.ipynb')]; print('notebooks ok')"
```

### Pass khi

- Lệnh trên in `notebooks ok`.
- Không có notebook JSON lỗi.
- Notebook có markdown mô tả mục tiêu và cell chạy lại script/report.

---

## 10. Kiểm tra tài liệu và HTML

### Mục tiêu

Xác nhận toàn bộ tài liệu Phase 1-3 có bản MD và HTML tương ứng.

### File quan trọng

| MD | HTML |
|---|---|
| `docs/00-overview/traffic-rag-giai-doan-danh-sach.md` | `docs/generated/html/traffic-rag-giai-doan-danh-sach.html` |
| `docs/04-research-eval/traffic-rag-ke-hoach-test-research.md` | `docs/generated/html/traffic-rag-ke-hoach-test-research.html` |
| `docs/04-research-eval/traffic-rag-research-giai-doan-3-embedding-vector-hybrid.md` | `docs/generated/html/traffic-rag-research-giai-doan-3-embedding-vector-hybrid.html` |

### Lệnh kiểm tra

```powershell
py -3 -m tools.docs.build_docs_html
```

### Pass khi

- Không có lỗi khi build.
- HTML mới tồn tại trong `docs/generated/html/`.
- Sidebar có link tới tài liệu Phase/research chính.

---

## 11. Kiểm tra toàn bộ test suite

### Lệnh chuẩn

```powershell
py -3 -m pytest -q
```

### Pass khi

- Toàn bộ test pass.
- Không có failure/flaky test.
- Nếu số lượng test thay đổi, ghi lại số mới trong biên bản kiểm tra.

Kỳ vọng gần nhất: `47 passed`.

---

## 12. Kiểm tra git/diff

### Mục tiêu

Xác nhận thay đổi hiện tại là thay đổi mong muốn, không có lỗi whitespace nghiêm trọng và không lẫn file ngoài phạm vi.

### Lệnh kiểm tra

```powershell
git status --short
git diff --check
git diff --stat
```

### Pass khi

- Chỉ có file liên quan tới docs, research, tests và eval reports.
- `git diff --check` không có whitespace error.
- Cảnh báo CRLF/LF ở HTML generated có thể ghi chú riêng, không coi là fail nếu không có lỗi nội dung.

---

## 13. Mẫu biên bản chốt kiểm tra

Sau khi chạy kiểm tra, tạo hoặc cập nhật một section trong tài liệu tổng kết với mẫu sau:

```markdown
## Biên bản kiểm tra Phase 1-3

- Ngày chạy:
- Người chạy:
- Commit/working tree:
- Python:
- Corpus hash:
- Số chunk:
- Số gold cases:
- Test suite:
- Retrieval evaluator:
- Phase 2.5 winner:
- Phase 3 best candidate:
- Phase 3 gate:
- Default retriever sau kiểm tra:
- Các nhóm fail còn lại:
- Quyết định:
- Next step:
```

---

## 14. Tiêu chí chốt Phase 1-3

Phase 1-3 được chốt khi đạt đủ:

| Điều kiện | Bắt buộc |
|---|---|
| Tài liệu Phase 1-3 đầy đủ MD/HTML | Có |
| Corpus/chunk/index đọc được | Có |
| Gold set không lỗi schema/chunk ID | Có |
| Full test suite pass | Có |
| Retrieval evaluator pass threshold | Có |
| Research Phase 2.5 report sinh lại được | Có |
| Research Phase 3 report sinh lại được | Có |
| Default retriever được chốt rõ | Có |
| Nhóm fail còn lại được ghi vào backlog | Có |

---

## 15. Kết luận dự kiến nếu các gate đều pass

- Phase 1, Phase 2, Phase 2.5 và Phase 3 local baseline được chốt.
- Default retriever hiện tại: `bm25_safe_router`.
- Không đưa TF-IDF/LSA vector hybrid vào default vì chỉ hòa metric và tăng latency.
- Không triển khai Phase 4 trước khi đã ghi biên bản kiểm tra.
- Bước tiếp theo hợp lý: chạy neural embedding thật trong Phase 3 mở rộng hoặc chuyển sang Phase 4 reranker nếu neural embedding vẫn không cải thiện.

---

## 16. Biên bản kiểm tra Phase 1-3 - 2026-06-04

- Ngày chạy: 2026-06-04.
- Người chạy: Codex.
- Commit/working tree: `c614ab9`; working tree có report research được tái sinh và biên bản này.
- Python: `Python 3.12.10`.
- Corpus hash: `data/laws/chunks/corpus_v1_chunks.jsonl` SHA-256 `27df439013abb60497f98e4e0ff50113800ebcc85427f1814cde33ace7ba9342`.
- Số chunk: `4076`; số `doc_id`: `7`; manifest có `8` entry nguồn.
- Tài liệu Phase 1-3: các file MD/HTML chính tồn tại đủ; `py -3 -m tools.docs.build_docs_html` chạy thành công.
- Notebook research: `notebooks/research/*.ipynb` là JSON hợp lệ; lệnh kiểm tra in `notebooks ok`.
- Gold cases: retrieval evaluator gốc `16` case; research ablation hợp nhất `40` case.
- Test suite: `py -3 -m pytest -q` pass với `47 passed in 0.85s`.
- Retrieval evaluator: `py -3 -m traffic_corpus.chunking.eval --gold tests/fixtures/retrieval-gold-set.yaml --out-dir data/laws/eval --fail-under-recall-at-10 0.80` pass; Recall@10 `0.8125`, MRR@10 `0.625`, empty result rate `0.0`.
- Phase 2.5 winner: `bm25_safe_router`; All Recall@10 `0.775`, Mean Chunk Recall@10 `0.8167`, Supporting Doc Recall@10 `0.950`, MRR@10 `0.6536`.
- Phase 3 best candidate: `hybrid_bm25_tfidf_char_safe_router`; All Recall@10 `0.775`, Mean Chunk Recall@10 `0.8167`, Supporting Doc Recall@10 `0.950`, MRR@10 `0.6536`, avg latency `23.396 ms`.
- Phase 3 gate: fail để thay default vì candidate chỉ hòa `bm25_safe_router` trên All Recall@10 và Mean Chunk Recall@10, trong khi latency cao hơn baseline `11.984 ms`.
- Default retriever sau kiểm tra: giữ `bm25_safe_router`.
- `git diff --check`: không có whitespace error; chỉ có cảnh báo CRLF/LF ở report/docs generated.
- Các nhóm fail còn lại: `traffic_rules` sai exact chunk với câu định nghĩa/danh sách; `road_infrastructure` còn fail ở evaluator gốc; `validity_transition` và `validity_action_required` cần metadata hiệu lực/chuyển tiếp tốt hơn; `multi-hop` còn thiếu supporting chunks ở nhóm đăng ký xe, khôi phục điểm GPLX và kiểm định khí thải.
- Quyết định: chốt Phase 1, Phase 2, Phase 2.5 và Phase 3 local baseline làm baseline kiểm thử hiện tại; không đưa TF-IDF/LSA vector hybrid vào default.
- Next step: nếu tiếp tục Phase 3 thì đo neural embedding thật như `intfloat/multilingual-e5-small`; nếu neural embedding vẫn không cải thiện nhóm multi-hop thì chuyển sang Phase 4 reranker hoặc graph-guided retrieval.
