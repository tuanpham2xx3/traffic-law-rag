# Traffic-RAG - Kế hoạch next step sau kiểm tra Phase 1-3

Tài liệu này lập kế hoạch triển khai các bước tiếp theo sau báo cáo kiểm tra Phase 1-3. Mục tiêu là kiểm chứng neural embedding thật với `intfloat/multilingual-e5-base`, sau đó quyết định có cần Phase 4 reranker hoặc graph-guided retrieval hay không.

Phần cứng mục tiêu:

| Hạng mục | Cấu hình |
|---|---|
| CPU | Intel Core i5 thế hệ 11 |
| RAM | 32 GB |
| GPU | NVIDIA GTX 1650 |
| Corpus hiện tại | 4076 chunks, 7 `doc_id` |
| Baseline cần thắng | `bm25_safe_router` |

---

## 1. Mục tiêu

- Chạy neural embedding thật bằng `intfloat/multilingual-e5-base`.
- So sánh dense-only và hybrid RRF với `bm25_safe_router`.
- Không thay default retriever nếu E5-base không vượt gate.
- Bổ sung validity metadata cho nhóm hiệu lực/chuyển tiếp.
- Tăng coverage gold set cho `traffic_rules`, `road_infrastructure` và multi-hop.
- Nếu neural embedding không cải thiện multi-hop, chuyển có kiểm soát sang Phase 4 reranker hoặc graph-guided retrieval.

---

## 2. Quyết định kỹ thuật nền

| Quyết định | Chốt |
|---|---|
| Neural embedding đầu tiên | `intfloat/multilingual-e5-base` |
| Vector search đầu tiên | NumPy cosine, không cần vector DB service |
| Hybrid fusion | Reciprocal Rank Fusion giữa `bm25_safe_router` và dense |
| Default retriever trong lúc research | Giữ `bm25_safe_router` |
| Cài dependency | Optional research dependency, không ép vào runtime mặc định |
| GPU policy | Dùng CUDA nếu sẵn; fallback CPU nếu GTX 1650/CUDA không ổn định |

Lý do dùng E5-base: máy có RAM 32 GB đủ cho corpus nhỏ, GTX 1650 có thể hỗ trợ encode batch nhỏ, và E5-base là mức hợp lý để kiểm tra chất lượng cao hơn E5-small mà chưa nặng như các model lớn hơn.

---

## 3. Gate bắt buộc

Baseline hiện tại từ báo cáo kiểm tra Phase 1-3:

| Metric | `bm25_safe_router` |
|---|---:|
| All Recall@10 | 0.775 |
| Mean Chunk Recall@10 | 0.8167 |
| Supporting Doc Recall@10 | 0.950 |
| MRR@10 | 0.6536 |
| Empty result rate | 0.000 |

Candidate E5-base chỉ được đề xuất làm default khi đạt đủ:

| Gate | Điều kiện |
|---|---|
| All Recall@10 | > 0.775 |
| Mean Chunk Recall@10 | > 0.8167 |
| Supporting Doc Recall@10 | >= 0.950 |
| MRR@10 | >= 0.6536 |
| Empty result rate | = 0.000 |
| Multi-hop | Cải thiện rõ Mean Chunk Recall@10 hoặc Supporting Doc Recall@10 |
| Latency | Không tăng quá mạnh nếu metric chỉ tăng rất nhỏ |

Nếu hybrid E5-base chỉ hòa baseline giống TF-IDF/LSA, giữ `bm25_safe_router`.

---

## 4. Cấu hình chạy E5-base cho máy hiện tại

| Tham số | Giá trị đề xuất |
|---|---|
| Model | `intfloat/multilingual-e5-base` |
| Query prefix | `query: ` |
| Passage prefix | `passage: ` |
| Max sequence length | 512 |
| Embedding dtype lưu cache | `float32` trước, cân nhắc `float16` sau |
| Batch size GPU GTX 1650 | 8 trước, tăng 16 nếu ổn |
| Batch size CPU fallback | 4 hoặc 8 |
| Vector matrix | Normalize L2, cosine bằng dot product |
| Cache dir | `data/laws/vectors/e5_base/` |
| Report dir | `data/laws/eval/research/` |

Ghi chú tài nguyên:

- 4076 chunks là nhỏ; RAM 32 GB không phải nút thắt chính.
- Vector matrix 4076 x 768 dạng `float32` chỉ ở mức vài chục MB.
- Nút thắt chính là tải model và encode trên GTX 1650; cần batch nhỏ và cache để không encode lại mỗi lần.
- Nếu CUDA trên Windows không ổn định, CPU vẫn đủ để chạy research cho corpus hiện tại, chỉ chậm hơn.

---

## 5. Milestone triển khai

### M1 - Chuẩn bị dependency và kiểm tra thiết bị

Mục tiêu: biết chắc môi trường có chạy được `sentence-transformers` và PyTorch hay không.

Việc cần làm:

- Kiểm tra `numpy`, `scikit-learn`, `sentence-transformers`, `torch`.
- Kiểm tra `torch.cuda.is_available()`.
- Ghi rõ GPU name, VRAM nếu đọc được.
- Không sửa default retriever.

Lệnh dự kiến:

```powershell
py -3 -c "import torch; print(torch.__version__); print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu')"
```

Pass khi:

- Import được dependencies research.
- Nếu CUDA không khả dụng, ghi fallback CPU và vẫn cho phép chạy E5-base.

---

### M2 - Mở rộng script Phase 3 cho neural embedding

Mục tiêu: `traffic_eval/retrieval/embedding_vector_ablation.py` hỗ trợ thêm method neural.

Thay đổi đề xuất:

| Thành phần | Nội dung |
|---|---|
| Method mới | `e5_base` |
| Retriever mới | `SentenceTransformerVectorRetriever` |
| Cache key | model name + corpus hash + max length + prefix config |
| Cache artifact | embeddings `.npy` hoặc `.npz`, metadata `.json` |
| CLI | `py -3 -m traffic_eval.retrieval.embedding_vector_ablation --methods e5_base` |
| Variants | dense, dense filtered, dense safe router, hybrid RRF, hybrid safe router |

Quy tắc text:

- Passage: `passage: {searchable_vector_text(chunk)}`.
- Query: `query: {user_query}`.
- Normalize embeddings trước khi search.
- Không dùng ad hoc string manipulation để ghi cache metadata; dùng JSON.

Pass khi:

- Script chạy được với `--methods e5_base`.
- Cache vector được tái sử dụng ở lần chạy sau.
- Report JSON/MD/CSV sinh cùng schema hiện tại.

---

### M3 - Chạy benchmark E5-base trên 40 gold cases hiện tại

Mục tiêu: có kết quả so sánh trực tiếp với baseline Phase 1-3.

Lệnh dự kiến:

```powershell
py -3 -m traffic_eval.retrieval.embedding_vector_ablation --methods e5_base --top-k 10
```

Kết quả cần ghi:

| File | Nội dung |
|---|---|
| `data/laws/eval/research/phase3_embedding_vector_report.json` | Report chi tiết |
| `data/laws/eval/research/phase3_embedding_vector_summary.md` | Summary metric |
| `data/laws/eval/research/phase3_embedding_vector_failures.md` | Failure cases |
| `data/laws/eval/research/phase3_embedding_vector_cases.csv` | Per-case CSV |

Biến thể cần so sánh:

| Variant | Mục đích |
|---|---|
| `bm25_safe_router` | Baseline |
| `dense_e5_base` | Dense-only |
| `dense_e5_base_doc_topic_filter` | Dense có filter |
| `dense_e5_base_safe_router` | Dense có safe router |
| `hybrid_bm25_e5_base_rrf` | Hybrid full corpus |
| `hybrid_bm25_e5_base_safe_router` | Hybrid an toàn |

Pass khi:

- Report sinh thành công.
- Không missing chunk ID.
- Empty result rate bằng 0.
- Có bảng metric theo dataset/category.

---

### M4 - Bổ sung validity metadata

Mục tiêu: xử lý nhóm `validity_transition` và `validity_action_required` trước khi mở rộng graph/reranker.

Metadata đề xuất:

| Field | Ý nghĩa |
|---|---|
| `effective_date` | Ngày có hiệu lực nếu xác định được |
| `expiry_date` | Ngày hết hiệu lực nếu có |
| `transition_until` | Ngày cho phép áp dụng chuyển tiếp |
| `replaces` | Văn bản bị thay thế |
| `repeals` | Văn bản bị bãi bỏ |
| `amends` | Văn bản được sửa đổi/bổ sung |
| `validity_note` | Ghi chú ngắn cho trường hợp chưa cấu trúc hóa được |

Phạm vi đầu tiên:

- `TT-79-2024-BCA` nhóm biểu mẫu/phôi/đăng ký xe.
- `LAW-TTATGTDB-2024` và `TT-79-2024-BCA` cho câu cần nhiều căn cứ.
- Các chunk fail trong `phase3_embedding_vector_failures.md`.

Pass khi:

- Metadata đọc được từ artifact hoặc lookup.
- Gold validity không bị missing chunk.
- Retrieval không giảm metric baseline.

---

### M5 - Tăng coverage gold set

Mục tiêu: làm kết quả E5-base và Phase 4 có ý nghĩa hơn, tránh tối ưu trên 40 case quá nhỏ.

Ưu tiên mở rộng:

| Nhóm | Hiện trạng | Mục tiêu gần |
|---|---:|---:|
| `traffic_rules` | Fail nhiều ở định nghĩa/danh sách | +8 đến +12 case |
| `road_infrastructure` | Fail exact chunk | +6 đến +10 case |
| Multi-hop | Thiếu supporting chunks | +8 đến +12 case |
| Validity/action | Cần metadata hiệu lực | +4 đến +8 case |

Nguyên tắc:

- Mỗi answerable case phải có `relevant_chunk_ids` tồn tại.
- Multi-hop phải có đủ supporting docs/chunks.
- Không sửa gold set chỉ để metric đẹp hơn.
- Case mới phải chạy qua `tests/test_research_gold_sets.py`.

Pass khi:

- Không duplicate ID.
- Không missing chunk ID.
- Test gold set pass.
- Báo cáo ghi rõ số case mới.

---

### M6 - Chạy lại E5-base sau khi mở rộng gold/validity

Mục tiêu: xác nhận kết luận không phụ thuộc vào dataset cũ.

Lệnh dự kiến:

```powershell
py -3 -m pytest tests/test_research_gold_sets.py tests/test_embedding_vector_ablation.py -q
py -3 -m traffic_eval.retrieval.embedding_vector_ablation --methods e5_base --top-k 10
```

Pass khi:

- Test pass.
- Report mới có metric theo dataset/category.
- Gate default được đánh giá lại trên gold set mở rộng.

---

## 6. Nhánh quyết định sau E5-base

### Trường hợp A - E5-base thắng gate

Nếu `hybrid_bm25_e5_base_safe_router` vượt gate:

- Đề xuất hybrid làm candidate default.
- Chạy thêm latency p50/p95 nhiều vòng.
- Thêm regression test cho variant winner.
- Chưa bỏ `bm25_safe_router`; giữ fallback.

### Trường hợp B - E5-base hòa baseline

Nếu E5-base chỉ hòa `bm25_safe_router`:

- Không đổi default.
- Giữ E5-base làm optional research artifact.
- Chỉ tiếp tục nếu E5-base cải thiện rõ nhóm multi-hop hoặc validity.

### Trường hợp C - E5-base thua baseline

Nếu dense/hybrid E5-base thua:

- Dừng Phase 3 neural embedding ở mức hiện tại.
- Chuyển sang Phase 4 reranker hoặc graph-guided retrieval.
- Dùng failure report để chọn hướng ưu tiên.

---

## 7. Phase 4 nếu E5-base không cải thiện multi-hop

### Ưu tiên 1 - Reranker nhẹ

Mục tiêu: sửa sai exact chunk trong top 20/50 mà không thay toàn bộ retrieval.

Thiết kế:

- Candidate generation: `bm25_safe_router` top 50.
- Optional hybrid E5-base top 50 nếu E5-base kéo thêm supporting chunks.
- Rerank top 50 xuống top 10.
- Report cùng schema với Phase 3.

Gate:

| Metric | Điều kiện |
|---|---|
| All Recall@10 | > baseline |
| MRR@10 | tăng rõ |
| `traffic_rules` | cải thiện exact chunk |
| Latency | chấp nhận được trên máy local |

### Ưu tiên 2 - Graph-guided retrieval

Mục tiêu: xử lý multi-hop và quan hệ văn bản.

Graph tối thiểu:

| Node/edge | Nội dung |
|---|---|
| `Document` | Luật, nghị định, thông tư |
| `Article` | Điều |
| `Clause/Point` | Khoản/điểm |
| `IMPLEMENTS` | Văn bản hướng dẫn |
| `CITES` | Dẫn chiếu |
| `AMENDS/REPLACES/REPEALS` | Quan hệ hiệu lực |
| `EFFECTIVE_ON` | Ngày hiệu lực |

Gate:

- Multi-hop supporting doc recall tăng.
- Không giảm retrieval single-hop.
- Không đưa graph vào default nếu chỉ tăng complexity mà không tăng metric.

---

## 8. Thứ tự triển khai khuyến nghị

1. M1 - Kiểm tra dependency/GPU.
2. M2 - Thêm method `e5_base` vào script Phase 3.
3. M3 - Chạy E5-base trên 40 gold cases hiện tại.
4. M4 - Bổ sung validity metadata tối thiểu.
5. M5 - Mở rộng gold set cho nhóm đang yếu.
6. M6 - Chạy lại E5-base trên gold set mở rộng.
7. Quyết định Phase 4: reranker trước nếu fail chủ yếu là exact chunk; graph-guided retrieval trước nếu fail chủ yếu là supporting docs/multi-hop.

---

## 9. Artifact cần có sau khi hoàn thành

| Artifact | Bắt buộc |
|---|---|
| `traffic_eval/retrieval/embedding_vector_ablation.py` hỗ trợ `e5_base` | Có |
| Cache embedding trong `data/laws/vectors/e5_base/` | Có |
| Report JSON/MD/CSV mới | Có |
| Failure report E5-base | Có |
| Gold set mở rộng pass test | Có |
| Validity metadata tối thiểu | Có |
| Tài liệu kết luận cập nhật MD/HTML | Có |

---

## 10. Definition of Done

Next step này hoàn thành khi:

- E5-base đã được đo bằng script tái lập được.
- Có kết luận rõ: thắng, hòa hay thua `bm25_safe_router`.
- Gold set cho nhóm yếu được mở rộng và pass schema/chunk ID.
- Validity metadata tối thiểu đã có cho nhóm hiệu lực/chuyển tiếp.
- Nếu E5-base không cải thiện multi-hop, có quyết định Phase 4 cụ thể: reranker hoặc graph-guided retrieval.
- Default retriever được ghi rõ sau khi đánh giá, không thay đổi ngầm.
