# Traffic-RAG - Tổng kết, đánh giá và định hướng sau E5-base

Tài liệu này tổng kết kết quả triển khai `intfloat/multilingual-e5-base` chạy trực tiếp trong repo, đánh giá so với baseline `bm25_safe_router`, và chốt định hướng tiếp theo cho Phase 4. Ngày tổng kết: 2026-06-04.

---

## 1. Mục tiêu đợt triển khai

Mục tiêu của đợt này là kiểm chứng neural embedding thật, không dùng Docker, chạy được ngay trong repo hiện tại để phục vụ demo và research.

Phạm vi đã thực hiện:

- Thêm method `e5_base` vào script `research/embedding_vector_ablation.py`.
- Dùng model `intfloat/multilingual-e5-base`.
- Dùng prefix E5 đúng chuẩn: `query: ` cho query và `passage: ` cho passage.
- Lưu embedding matrix bằng NumPy compressed cache.
- Chạy benchmark dense-only và hybrid RRF so với `bm25_safe_router`.
- Tạo local HTTP server nhỏ để demo dense search.
- Không đổi default retriever của pipeline chính.

Phạm vi chưa thực hiện trong đợt này:

- Chưa bổ sung validity metadata.
- Chưa mở rộng gold set.
- Chưa triển khai reranker.
- Chưa triển khai graph-guided retrieval.
- Chưa đưa E5-base vào default retriever.

---

## 2. Artifact đã có

| Artifact | Trạng thái | Ghi chú |
|---|---|---|
| `research/embedding_vector_ablation.py` | Đã cập nhật | Hỗ trợ `e5_base`, cache, CLI flags CUDA/CPU/local-only |
| `embedding/embed_index.py` | Đã tạo | Precompute cache E5 trong repo |
| `embedding/e5_server.py` | Đã tạo | Local HTTP API với `/health` và `/search` |
| `embedding/requirements.txt` | Đã tạo | Pin dependency phù hợp với PyTorch hiện tại |
| `embedding/README.md` | Đã tạo | Hướng dẫn install, build cache, benchmark và server |
| `data/laws/vectors/e5_base/` | Đã sinh | Ignored by git, chưa commit vector cache |
| `.cache/huggingface/` | Đã sinh | Ignored by git, chưa commit model weights |
| `data/laws/eval/research/e5_base_demo/` | Đã sinh | Report demo E5-base riêng, không ghi đè baseline cũ |

Cache hiện tại:

| Hạng mục | Giá trị |
|---|---:|
| Chunk count | `4076` |
| Corpus hash | `ca95ef726e661952` |
| Vector dim | `768` |
| Embedding dtype | `float32` |
| Vector cache file | `e5_base_bac5effe5db29d36.npz` |
| Vector cache size | Khoảng `11.6 MB` |
| Metadata cache size | Khoảng `534 KB` |

---

## 3. Cấu hình và môi trường chạy

| Hạng mục | Giá trị |
|---|---|
| Model | `intfloat/multilingual-e5-base` |
| Device đã chạy | `cuda:0` |
| GPU | `NVIDIA GeForce GTX 1650` |
| PyTorch | `2.6.0+cu124` |
| sentence-transformers | `3.4.1` |
| transformers | `4.44.2` |
| Batch size dùng ổn định | `4` |
| Max sequence length | `512` |
| Model cache | `.cache/huggingface/` |
| Vector cache | `data/laws/vectors/e5_base/` |

Ghi chú dependency:

- Không dùng `sentence-transformers 5.x` trong môi trường hiện tại vì path import mới của `transformers 5.x` chạm vào `torchao`, trong khi `torchao` đang không tương thích với PyTorch `2.6.0+cu124`.
- Đã pin `sentence-transformers>=3.0,<4.0` và `transformers>=4.41,<4.45`.
- Pip có thể báo xung đột với các package khác trong môi trường global như `coqui-tts` hoặc `gptqmodel`; repo Traffic-RAG hiện tại không dùng các package đó cho E5.

---

## 4. Lệnh tái lập

Install dependency:

```powershell
py -3 -m pip install -e .
py -3 -m pip install -r embedding/requirements.txt
```

Build cache lần đầu:

```powershell
py -3 -m embedding.embed_index --device cuda --batch-size 4 --no-progress
```

Benchmark bằng cache offline sau khi model đã tải:

```powershell
py -3 -m research.embedding_vector_ablation `
  --methods e5_base `
  --top-k 10 `
  --e5-device cuda `
  --e5-batch-size 4 `
  --e5-no-progress `
  --e5-local-files-only `
  --out-dir data/laws/eval/research/e5_base_demo
```

Chạy server demo offline:

```powershell
py -3 -m embedding.e5_server --device cuda --batch-size 4 --no-progress --local-files-only
```

Smoke query:

```powershell
$body = @{ query = "Thông tư 79 đăng ký xe online"; top_k = 3 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/search -Body $body -ContentType "application/json"
```

---

## 5. Kết quả benchmark E5-base

Nguồn report:

- `data/laws/eval/research/e5_base_demo/phase3_embedding_vector_summary.md`
- `data/laws/eval/research/e5_base_demo/phase3_embedding_vector_report.json`
- `data/laws/eval/research/e5_base_demo/phase3_embedding_vector_failures.md`
- `data/laws/eval/research/e5_base_demo/phase3_embedding_vector_cases.csv`

Tổng quan:

| Hạng mục | Giá trị |
|---|---:|
| Gold cases | `40` |
| Chunk count | `4076` |
| Top-k | `10` |
| Best overall variant | `bm25_safe_router` |
| Best E5 candidate | `hybrid_bm25_e5_base_safe_router` |
| Phase gate passed | `False` |

Metric chính:

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 10.594 | 37.284 |
| `dense_e5_base` | 0.675 | 0.575 | 0.610 | 0.875 | 0.413 | 0.000 | 23.921 | 22.719 |
| `dense_e5_base_doc_topic_filter` | 0.800 | 0.675 | 0.719 | 0.875 | 0.469 | 0.000 | 14.763 | 16.403 |
| `dense_e5_base_safe_router` | 0.750 | 0.700 | 0.717 | 0.875 | 0.452 | 0.000 | 16.466 | 23.710 |
| `hybrid_bm25_e5_base_rrf` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 33.983 | 63.654 |
| `hybrid_bm25_e5_base_safe_router` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 27.615 | 58.336 |

Gate:

| Gate | Kết quả |
|---|---|
| All Recall@10 phải vượt baseline | Fail |
| Mean Chunk Recall@10 phải vượt baseline | Fail |
| Supporting Doc Recall@10 không được giảm | Pass |
| MRR@10 không được giảm | Pass |
| Empty result rate bằng 0 | Pass |
| Phase 3/E5 passed | `False` |

Kết quả smoke test server:

| Query | Top chunk | Score |
|---|---|---:|
| `Thông tư 79 đăng ký xe online` | `TT-79-2024-BCA::dieu_20::khoan_1::0138` | 0.8226 |

---

## 6. Đánh giá

### 6.1. E5-base dense-only chưa đủ tốt

Dense-only E5-base thua `bm25_safe_router` khá rõ:

- All Recall@10: `0.575` so với `0.775`.
- Mean Chunk Recall@10: `0.610` so với `0.817`.
- Supporting Doc Recall@10: `0.875` so với `0.950`.
- MRR@10: `0.413` so với `0.654`.

Điều này cho thấy embedding dense có thể tìm ngữ nghĩa gần đúng, nhưng chưa đủ tốt cho exact chunk retrieval trong corpus pháp lý có nhiều câu hỏi cần đúng điều/khoản/điểm.

### 6.2. Filter metadata giúp dense nhưng vẫn chưa qua gate

`dense_e5_base_doc_topic_filter` và `dense_e5_base_safe_router` tốt hơn dense full-corpus, nhưng vẫn thua baseline:

- Filter giúp giảm nhiều kết quả sai domain.
- Tuy vậy, dense vẫn bị thiếu exact chunk và supporting docs.
- Doc/topic filter không thể thay thế BM25 trong các câu hỏi có keyword pháp lý rõ ràng.

### 6.3. Hybrid E5 hòa baseline nhưng không đáng đổi default

Hybrid RRF giữa BM25 và E5 đạt metric ngang `bm25_safe_router`, nhưng không vượt gate:

- All Recall@10 không tăng.
- Mean Chunk Recall@10 không tăng.
- Supporting Doc Recall@10 không tăng.
- MRR@10 không tăng.
- Latency tăng từ khoảng `10.6 ms` lên khoảng `27.6 ms` với safe-router hybrid.

Vì không có lợi ích metric rõ ràng, không nên đổi default retriever sang hybrid E5 ở thời điểm này.

### 6.4. Giá trị thực tế của E5-base trong repo hiện tại

E5-base vẫn có giá trị cho research/demo:

- Đã chứng minh pipeline neural embedding chạy được trực tiếp trong repo.
- Đã có cache tái lập được theo corpus hash và config.
- Đã có local server để demo dense search.
- Đã có nền để thử reranker/hybrid candidate generation sau này.

Nhưng E5-base chưa phải thành phần mặc định của retrieval pipeline.

---

## 7. Quyết định hiện tại

| Quyết định | Trạng thái |
|---|---|
| Đổi default retriever sang dense E5 | Không |
| Đổi default retriever sang hybrid BM25 + E5 | Không |
| Giữ `bm25_safe_router` làm baseline/default | Có |
| Giữ E5-base làm optional research/demo artifact | Có |
| Tiếp tục Phase 4 reranker/graph-guided retrieval | Có |

Kết luận ngắn:

`bm25_safe_router` vẫn là retriever mặc định. `e5_base` được giữ làm optional neural retriever để benchmark, demo và làm nguồn candidate phụ cho các thử nghiệm reranker sau này.

---

## 8. Định hướng tiếp theo

### Ưu tiên 1 - Bổ sung validity metadata tối thiểu

Cần làm trước khi mở rộng graph/reranker, vì nhóm validity/action bị phụ thuộc vào hiệu lực, chuyển tiếp, thay thế và bãi bỏ.

Phạm vi ưu tiên:

- `TT-79-2024-BCA`.
- `LAW-TTATGTDB-2024`.
- Các case fail trong `phase3_embedding_vector_failures.md`.

Metadata tối thiểu:

| Field | Mục đích |
|---|---|
| `effective_date` | Ngày có hiệu lực |
| `expiry_date` | Ngày hết hiệu lực nếu có |
| `transition_until` | Hạn áp dụng chuyển tiếp |
| `replaces` | Văn bản bị thay thế |
| `repeals` | Văn bản bị bãi bỏ |
| `amends` | Văn bản được sửa đổi/bổ sung |
| `validity_note` | Ghi chú ngắn khi chưa cấu trúc hóa được |

### Ưu tiên 2 - Mở rộng gold set

Gold set 40 case vẫn còn nhỏ. Trước khi quyết định Phase 4, cần tăng coverage nhóm yếu:

| Nhóm | Hướng mở rộng |
|---|---|
| `traffic_rules` | Thêm case về định nghĩa, danh sách hành vi, quy tắc dừng/đỗ/ưu tiên |
| `road_infrastructure` | Thêm case exact chunk về công trình, bảo trì, an toàn hạ tầng |
| Multi-hop | Thêm case cần nhiều văn bản/điều khoản |
| Validity/action | Thêm case có hiệu lực, chuyển tiếp, bãi bỏ, thay thế |

Nguyên tắc:

- Mỗi case mới phải có `relevant_chunk_ids` tồn tại.
- Multi-hop phải có đủ supporting docs/chunks.
- Không sửa gold set chỉ để làm metric đẹp hơn.
- Chạy `tests/test_research_gold_sets.py` sau khi cập nhật.

### Ưu tiên 3 - Phase 4 reranker nhẹ

Nếu lỗi chính vẫn là sai exact chunk trong top candidate, reranker nên đi trước graph.

Thiết kế đề xuất:

- Candidate generation: `bm25_safe_router` top 50.
- Tùy chọn thêm E5 top 50 nếu E5 kéo được candidate khác BM25.
- Rerank top 50 xuống top 10.
- Báo cáo cùng schema với Phase 3.

Gate:

| Metric | Điều kiện |
|---|---|
| All Recall@10 | Phải vượt `bm25_safe_router` |
| Mean Chunk Recall@10 | Phải vượt `bm25_safe_router` |
| Supporting Doc Recall@10 | Không được giảm |
| MRR@10 | Phải tăng rõ hoặc ít nhất không giảm |
| Latency | Chấp nhận được cho demo local |

### Ưu tiên 4 - Graph-guided retrieval nếu multi-hop vẫn yếu

Nếu reranker không cải thiện supporting docs/multi-hop, cần thêm graph quan hệ văn bản:

| Node/edge | Mục đích |
|---|---|
| `Document` | Luật, nghị định, thông tư |
| `Article` | Điều |
| `Clause/Point` | Khoản/điểm |
| `CITES` | Dẫn chiếu |
| `IMPLEMENTS` | Hướng dẫn thi hành |
| `AMENDS/REPLACES/REPEALS` | Quan hệ hiệu lực |
| `EFFECTIVE_ON` | Ngày hiệu lực |

Graph chỉ nên đưa vào default nếu tăng multi-hop/supporting-doc recall mà không làm giảm single-hop.

---

## 9. Thứ tự triển khai khuyến nghị

1. Giữ `bm25_safe_router` là default.
2. Commit/giữ lại E5-base như optional research artifact.
3. Bổ sung validity metadata tối thiểu.
4. Mở rộng gold set cho các nhóm yếu.
5. Chạy lại `pytest` và benchmark E5 trên gold set mới.
6. Triển khai reranker nhẹ với candidate từ BM25 top 50.
7. Chỉ thêm graph-guided retrieval nếu reranker không giải quyết được multi-hop/supporting docs.

---

## 10. Definition of Done cho bước tiếp theo

Bước tiếp theo được coi là xong khi có đủ:

- Validity metadata tối thiểu cho nhóm ưu tiên.
- Gold set mở rộng và pass schema/chunk ID tests.
- Benchmark mới cho `bm25_safe_router`, `e5_base`, hybrid E5.
- Nếu làm reranker: có report JSON/MD/CSV cùng schema Phase 3.
- Có kết luận mới dựa trên gate, không dựa trên cảm giác demo.

