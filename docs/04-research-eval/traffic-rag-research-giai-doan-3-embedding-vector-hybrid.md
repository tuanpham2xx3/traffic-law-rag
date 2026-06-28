# Traffic-RAG - Kế hoạch triển khai research giai đoạn 3

Tài liệu này chuẩn bị triển khai Phase 3 sau khi đã có baseline local ở Phase 2.5. Mục tiêu của Phase 3 là kiểm chứng embedding, vector store và hybrid retrieval bằng số liệu, trước khi đưa bất kỳ dense/vector/reranker nào vào pipeline chính.

---

## 1. Bối cảnh hiện tại

Phase 2.5 đã có các đầu ra nền:

| Hạng mục | Trạng thái |
|---|---|
| Gold retrieval | `tests/fixtures/retrieval-gold-set.yaml`, 16 case |
| Gold answer | `tests/fixtures/rag-answer-gold-set.yaml`, 11 case |
| Gold validity | `tests/fixtures/validity-gold-set.yaml`, 8 case |
| Gold multi-hop | `tests/fixtures/multihop-gold-set.yaml`, 8 case |
| Research script | `research/retrieval_ablation.py` |
| Research notebooks | `notebooks/research/00_gold_set_status.ipynb`, `notebooks/research/01_retrieval_ablation.ipynb` |
| Research report | `data/laws/eval/research/corpus_v1_research_ablation_summary.md` |
| Baseline local tốt nhất | `bm25_safe_router` |

Kết quả Phase 2.5 mới nhất trên 40 case hợp nhất:

| Variant | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|
| `bm25_baseline` | 0.675 | 0.750 | 0.950 | 0.621 |
| `bm25_doc_topic_filter` | 0.725 | 0.808 | 0.925 | 0.652 |
| `bm25_safe_router` | 0.775 | 0.817 | 0.950 | 0.654 |

Kết luận nền: Phase 3 phải thắng `bm25_safe_router`, không chỉ thắng BM25 baseline cũ.

---

## 2. Mục tiêu Phase 3

- Chọn embedding model phù hợp cho tiếng Việt pháp lý.
- Chọn vector store prototype đủ tốt cho local research.
- Đo dense retrieval riêng, BM25 riêng và hybrid BM25 + dense.
- Kiểm tra dense/hybrid có cải thiện nhóm multi-hop, validity và traffic rules không.
- Ghi report tái lập được bằng script, notebook và JSON/MD/CSV.
- Không đưa vector DB vào pipeline chính nếu metric không vượt `bm25_safe_router`.

---

## 3. Câu hỏi research

| RQ | Câu hỏi | Quyết định cần chốt |
|---|---|---|
| RQ3.1 | Embedding nào tốt nhất trên corpus v1? | Chọn model dense retrieval ứng viên |
| RQ3.2 | Vector store local nào đủ cho prototype? | Chọn FAISS/Chroma/Qdrant cho research |
| RQ3.3 | Dense-only có thắng BM25 safe router không? | Có dùng dense retrieval độc lập không |
| RQ3.4 | Hybrid BM25 + dense bằng RRF có cải thiện không? | Có đưa hybrid vào default retriever không |
| RQ3.5 | Metadata filter có hoạt động tốt với vector search không? | Có cần payload/filter theo `doc_id`, `topics` không |
| RQ3.6 | Dense/hybrid có giúp multi-hop không? | Có cần graph/reranker ở Phase 4 không |

---

## 4. Phạm vi triển khai

### Trong phạm vi

- Script research có thể chạy bằng CLI.
- Notebook để mở trong IDE và đọc kết quả.
- Encode corpus v1 thành vector artifact.
- Search dense top-k.
- Fusion hybrid bằng Reciprocal Rank Fusion.
- So sánh với `bm25_safe_router`.
- Báo cáo latency, build time, disk size và metric retrieval.

### Ngoài phạm vi tạm thời

- Chưa làm production API.
- Chưa làm GraphRAG/LightRAG.
- Chưa dùng LLM judge cho answer.
- Chưa dùng HyDE/LLM rewrite mặc định.
- Chưa triển khai online source verification.
- Chưa cache answer.

---

## 5. Công cụ cần so sánh

### Embedding models

| Model | Vai trò | Ghi chú |
|---|---|---|
| `intfloat/multilingual-e5-small` | Baseline dense nhẹ | Ưu tiên chạy đầu tiên vì chi phí thấp |
| `intfloat/multilingual-e5-base` | Dense mạnh hơn | Chạy nếu small chưa đủ tốt |
| `BAAI/bge-m3` | Ứng viên mạnh đa ngôn ngữ | Cần kiểm tra RAM, latency và input length |

Nếu máy local không đủ tài nguyên, Phase 3 vẫn có thể hoàn thành bước đầu với `multilingual-e5-small`.

### Vector store

| Store | Vai trò | Quyết định |
|---|---|---|
| NumPy cosine search | Baseline zero-service | Dùng để kiểm tra embedding trước |
| FAISS | ANN local nhanh | Dùng nếu có dependency sẵn hoặc chấp nhận cài thêm |
| Chroma | Prototype local có metadata | Dùng khi cần collection/persist dễ |
| Qdrant | Ứng viên production | Chỉ chạy sau nếu cần filter payload và service |

Thứ tự thực tế nên làm: NumPy cosine -> FAISS hoặc Chroma -> Qdrant.

---

## 6. Artifact cần tạo

| File | Mục đích |
|---|---|
| `traffic_eval/retrieval/embedding_vector_ablation.py` | CLI chính cho Phase 3 |
| `notebooks/research/02_embedding_vector_ablation.ipynb` | Notebook chạy và đọc kết quả |
| `data/laws/eval/research/phase3_embedding_vector_summary.md` | Tóm tắt metric |
| `data/laws/eval/research/phase3_embedding_vector_report.json` | Report chi tiết từng case |
| `data/laws/eval/research/phase3_embedding_vector_failures.md` | Case fail của variant thắng |
| `data/laws/eval/research/phase3_embedding_vector_cases.csv` | CSV per case/per variant |
| `data/laws/vectors/` | Vector index/cache nếu cần |

---

## 7. Thiết kế script Phase 3

Script `traffic_eval/retrieval/embedding_vector_ablation.py` nên có các tham số:

```powershell
py -3 -m traffic_eval.retrieval.embedding_vector_ablation `
  --chunks data/laws/chunks/corpus_v1_chunks.jsonl `
  --gold tests/fixtures/retrieval-gold-set.yaml `
         tests/fixtures/rag-answer-gold-set.yaml `
         tests/fixtures/validity-gold-set.yaml `
         tests/fixtures/multihop-gold-set.yaml `
  --models intfloat/multilingual-e5-small `
  --out-dir data/laws/eval/research `
  --vector-dir data/laws/vectors `
  --top-k 10
```

Các variant tối thiểu:

| Variant | Mô tả |
|---|---|
| `bm25_safe_router` | Baseline Phase 2.5 |
| `dense_e5_small` | Dense-only |
| `dense_e5_small_doc_topic_filter` | Dense có filter metadata |
| `hybrid_bm25_dense_rrf` | BM25 safe router + dense bằng RRF |
| `hybrid_bm25_dense_rrf_filtered` | Hybrid có filter an toàn |

Nếu có thêm model:

| Variant | Mô tả |
|---|---|
| `dense_e5_base` | Dense-only E5 base |
| `hybrid_bm25_e5_base_rrf` | Hybrid với E5 base |
| `dense_bge_m3` | Dense-only BGE-M3 |
| `hybrid_bm25_bge_m3_rrf` | Hybrid với BGE-M3 |

---

## 8. Metric và gate

| Metric | Baseline hiện tại | Gate Phase 3 |
|---|---:|---:|
| Any Recall@10 | 0.875 | >= 0.875 |
| All Recall@10 | 0.775 | > 0.775 |
| Mean Chunk Recall@10 | 0.817 | > 0.817 |
| Supporting Doc Recall@10 | 0.950 | >= 0.950 |
| MRR@10 | 0.654 | >= 0.654 |
| Empty result rate | 0.000 | 0.000 |

Gate theo nhóm:

| Dataset | Gate |
|---|---|
| `retrieval-gold-set` | Không thấp hơn `bm25_safe_router` |
| `rag-answer-gold-set` | Không thấp hơn `bm25_safe_router` |
| `validity-gold-set` | Không thấp hơn `bm25_safe_router` |
| `multihop-gold-set` | Phải cải thiện rõ Mean Chunk Recall@10 |

Nếu hybrid tăng overall nhưng làm giảm `validity` hoặc `supporting_doc_recall`, không đưa vào default.

---

## 9. Thứ tự triển khai

### Bước 1 - Chuẩn bị dependency

- Kiểm tra Python version và dependency hiện tại.
- Thêm optional dependency nếu cần:
  - `sentence-transformers`
  - `numpy`
  - `faiss-cpu` hoặc `chromadb`
- Không ép dependency nặng vào install mặc định nếu chỉ phục vụ research.

### Bước 2 - Tạo encode/search utility

- Load chunks từ `corpus_v1_chunks.jsonl`.
- Tạo text embedding từ `enriched_text`.
- Cache vector theo model và corpus hash.
- Search cosine top-k.
- Trả về cùng schema với `research/retrieval_ablation.py`.

### Bước 3 - Chạy dense-only

- Chạy `multilingual-e5-small` trước.
- Đo build time, disk size, query latency.
- So sánh với `bm25_safe_router`.

### Bước 4 - Chạy hybrid

- Dùng RRF giữa BM25 safe router và dense.
- Thử `k=60` trước.
- Ghi rõ top-k từ mỗi retriever trước fusion.

### Bước 5 - Phân tích failure

- So sánh fail giữa BM25 safe router và hybrid.
- Xem hybrid có kéo đúng missing supporting chunks trong multi-hop không.
- Xem hybrid có làm sai exact chunk ở traffic rules không.

### Bước 6 - Cập nhật tài liệu

- Cập nhật `docs/04-research-eval/traffic-rag-ke-hoach-test-research.md`.
- Tạo/chỉnh `docs/04-research-eval/traffic-rag-research-giai-doan-3-embedding-vector-hybrid.md`.
- Build lại HTML bằng `py -3 -m tools.docs.build_docs_html`.

---

## 10. Rủi ro và cách xử lý

| Rủi ro | Tác động | Cách xử lý |
|---|---|---|
| Model tải chậm hoặc không có mạng | Không chạy được dense | Cho phép dùng cache/local model, ghi blocked rõ |
| RAM không đủ với BGE-M3 | Không chạy được model lớn | Chạy E5-small trước, BGE-M3 để sau |
| Dense kéo đúng doc nhưng sai exact chunk | RAG vẫn fail | Dùng exact chunk metric, không chỉ doc recall |
| Filter metadata làm mất multi-hop | Thiếu supporting docs | Dùng safe router và fallback full corpus |
| Hybrid tăng Recall nhưng giảm MRR | Context dài hơn, answer tệ hơn | Chỉ chọn nếu MRR không giảm dưới gate |
| Dependency làm repo nặng | Khó cài đặt | Để optional dependency cho research |

---

## 11. Checklist trước khi bắt đầu code

- [x] Chốt dùng `bm25_safe_router` làm baseline bắt buộc.
- [ ] Chốt model neural đầu tiên: `intfloat/multilingual-e5-small`.
- [x] Chốt vector baseline đầu tiên: `tfidf_char` và `lsa_char` bằng scikit-learn.
- [x] Tạo `traffic_eval/retrieval/embedding_vector_ablation.py`.
- [x] Tạo `notebooks/research/02_embedding_vector_ablation.ipynb`.
- [x] Thêm test tối thiểu cho fusion, metric và cache key.
- [x] Chạy Phase 3 local vector baseline trên 40 gold cases.
- [x] Tạo summary/report/failures/cases.
- [x] Cập nhật docs và build HTML.

---

## 12. Tiêu chí hoàn thành Phase 3

Phase 3 được coi là hoàn thành khi có đủ:

- Script CLI chạy được.
- Notebook mở được trong IDE.
- Report JSON/MD/CSV sinh ra từ cùng một script.
- Ít nhất một embedding model được đo.
- So sánh được dense-only và hybrid với `bm25_safe_router`.
- Có kết luận rõ:
  - đưa hybrid vào pipeline,
  - hoặc giữ BM25 safe router,
  - hoặc chuyển sang Phase 4 reranker/graph vì dense chưa đủ.

Kết luận phải dựa trên metric, không dựa trên cảm giác khi hỏi thử vài câu.

---

## 13. Kết quả triển khai Phase 3 local vector baseline

Đã triển khai Phase 3 bằng script `traffic_eval/retrieval/embedding_vector_ablation.py` và notebook `notebooks/research/02_embedding_vector_ablation.ipynb`. Do môi trường hiện tại chưa có `sentence-transformers`, lượt này chạy các vector baseline local:

- `tfidf_char`: TF-IDF char n-gram, cosine search.
- `lsa_char`: TF-IDF char n-gram + TruncatedSVD 256 chiều, cosine search.
- Hybrid: `bm25_safe_router` + vector bằng RRF.

Report được lưu tại:

| File | Nội dung |
|---|---|
| `data/laws/eval/research/phase3_embedding_vector_summary.md` | Tóm tắt kết quả Phase 3 |
| `data/laws/eval/research/phase3_embedding_vector_report.json` | Report chi tiết từng case/từng variant |
| `data/laws/eval/research/phase3_embedding_vector_failures.md` | Case fail của best overall |
| `data/laws/eval/research/phase3_embedding_vector_cases.csv` | CSV per case/per variant |

Kết quả mới nhất:

| Variant | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Avg latency |
|---|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.775 | 0.817 | 0.950 | 0.654 | 12.299 ms |
| `dense_tfidf_char` | 0.550 | 0.608 | 0.875 | 0.384 | 14.134 ms |
| `dense_tfidf_char_safe_router` | 0.625 | 0.696 | 0.912 | 0.550 | 11.819 ms |
| `dense_lsa_char` | 0.475 | 0.504 | 0.838 | 0.398 | 31.523 ms |
| `dense_lsa_char_safe_router` | 0.675 | 0.721 | 0.887 | 0.479 | 28.460 ms |
| `hybrid_bm25_tfidf_char_safe_router` | 0.775 | 0.817 | 0.950 | 0.654 | 24.432 ms |
| `hybrid_bm25_lsa_char_safe_router` | 0.775 | 0.817 | 0.950 | 0.654 | 42.034 ms |

Build stats:

| Method | Dim | Build time |
|---|---:|---:|
| `tfidf_char` | 49,742 | 4.328 s |
| `lsa_char` | 256 | 12.403 s |

Gate Phase 3:

| Gate | Kết quả |
|---|---|
| Best overall | `bm25_safe_router` |
| Best Phase 3 candidate | `hybrid_bm25_tfidf_char_safe_router` |
| All Recall@10 phải vượt baseline | Fail |
| Mean Chunk Recall@10 phải vượt baseline | Fail |
| Supporting Doc Recall@10 không được giảm | Pass |
| MRR@10 không được giảm | Pass |
| Phase 3 passed | `False` |

Kết luận:

- Vector baseline local chưa thắng `bm25_safe_router`.
- Hybrid với TF-IDF/LSA chỉ hòa metric của `bm25_safe_router` nhưng latency cao hơn, nên không đưa vào default retriever.
- Dense local yếu hơn đáng kể ở exact chunk retrieval, đặc biệt khi không có BM25 hỗ trợ.
- Phase 3 chưa đủ để thay đổi pipeline chính; giữ `bm25_safe_router` làm baseline/default.
- Bước tiếp theo nên là thử neural embedding thật (`intfloat/multilingual-e5-small`) hoặc chuyển sang Phase 4 reranker/graph-guided retrieval nếu neural embedding vẫn không cải thiện multi-hop.
