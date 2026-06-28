# Traffic-RAG - Tổng kết, đánh giá và định hướng sau E5-base

Tài liệu này tổng kết kết quả triển khai `intfloat/multilingual-e5-base` chạy trực tiếp trong repo, đánh giá so với baseline `bm25_safe_router`, và chốt định hướng tiếp theo cho Phase 4. Ngày tổng kết: 2026-06-04.

---

## 1. Mục tiêu đợt triển khai

Mục tiêu của đợt này là kiểm chứng neural embedding thật, không dùng Docker, chạy được ngay trong repo hiện tại để phục vụ demo và research.

Phạm vi đã thực hiện:

- Thêm method `e5_base` vào script `traffic_eval/retrieval/embedding_vector_ablation.py`.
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
| `traffic_eval/retrieval/embedding_vector_ablation.py` | Đã cập nhật | Hỗ trợ `e5_base`, cache, CLI flags CUDA/CPU/local-only |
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
py -3 -m traffic_eval.retrieval.embedding_vector_ablation `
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
| Tiếp tục Phase 4 reranker/graph-guided retrieval | Đã triển khai thử nghiệm, chưa đổi default |

Kết luận ngắn:

`bm25_safe_router` vẫn là retriever mặc định. `e5_base` được giữ làm optional neural retriever để benchmark, demo và làm nguồn candidate phụ cho các thử nghiệm reranker sau này.

Sau triển khai Phase 4, đã có candidate vượt gate trên 40 case hiện tại. Tuy nhiên default retriever vẫn chưa đổi vì cần thêm regression test và gold set mở rộng trước khi đưa vào pipeline chính.

---

## 8. Định hướng tiếp theo

Phần này chuyển từ danh sách ưu tiên sang kế hoạch triển khai. Tạm thời không thực hiện mục mở rộng gold set; phần đó để người dùng nghiên cứu và bổ sung sau cùng, sau khi metadata, reranker và graph candidate đã có kết quả ổn định trên bộ 40 case hiện tại.

Nguyên tắc triển khai:

- Giữ `bm25_safe_router` là default trong toàn bộ quá trình.
- Mọi nhánh mới phải sinh report JSON/MD/CSV riêng, không ghi đè baseline cũ nếu chưa chốt.
- Không tối ưu theo cảm giác demo; chỉ chốt bằng gate metric.
- E5-base chỉ là optional candidate source, không tự động trở thành retriever chính.

### Milestone 1 - Bổ sung validity metadata tối thiểu

Mục tiêu: làm rõ các quan hệ hiệu lực, chuyển tiếp, thay thế, bãi bỏ cho nhóm câu hỏi validity/action trước khi đưa reranker hoặc graph vào pipeline.

Phạm vi ưu tiên:

- `TT-79-2024-BCA`.
- `LAW-TTATGTDB-2024`.
- Các chunk/case liên quan trong `data/laws/eval/research/e5_base_demo/phase3_embedding_vector_failures.md`.

Thiết kế đề xuất:

| Thành phần | Nội dung |
|---|---|
| Metadata source | Tạo artifact cấu trúc, ví dụ `data/laws/metadata/validity_overrides.yaml` |
| Lookup merge | Khi load chunk/lookup, merge metadata theo `doc_id` hoặc `chunk_id` |
| Schema tối thiểu | `effective_date`, `expiry_date`, `transition_until`, `replaces`, `repeals`, `amends`, `validity_note` |
| Test | Thêm unit test cho parse/merge metadata và không làm mất chunk ID |
| Report | Chạy lại retrieval benchmark trên 40 case hiện tại |

Các bước triển khai:

1. Rà các chunk validity/action đang fail hoặc có nguy cơ thiếu bối cảnh.
2. Tạo metadata override tối thiểu cho `TT-79-2024-BCA` và `LAW-TTATGTDB-2024`.
3. Thêm helper load/merge metadata vào pipeline chunk lookup hoặc research loader.
4. Bổ sung test schema và test không missing chunk ID.
5. Chạy lại benchmark `bm25_safe_router`, `e5_base`, hybrid E5.

Gate hoàn thành:

| Điều kiện | Kỳ vọng |
|---|---|
| Test metadata | Pass |
| Existing retrieval tests | Không giảm |
| Empty result rate | Vẫn `0.000` |
| Validity/action failures | Có phân tích rõ giảm, giữ nguyên hay tăng |
| Default retriever | Chưa đổi |

### Milestone 2 - Phase 4 reranker nhẹ

Mục tiêu: sửa lỗi sai exact chunk trong top candidate, ưu tiên reranker trước graph vì chi phí thấp hơn và dễ đo hơn.

Thiết kế mặc định:

| Thành phần | Cấu hình đề xuất |
|---|---|
| Candidate source chính | `bm25_safe_router` top 50 |
| Candidate source phụ | Optional `e5_base` top 50 nếu có cache |
| Fusion trước rerank | Deduplicate theo `chunk_id`, giữ score/source/rank gốc |
| Rerank output | Top 10 |
| Report dir | `data/laws/eval/research/phase4_reranker_demo/` |

Biến thể cần đo:

| Variant | Mục đích |
|---|---|
| `bm25_safe_router` | Baseline |
| `bm25_top50_rerank` | Kiểm tra reranker trên candidate BM25 |
| `bm25_e5_top50_rrf_rerank` | Kiểm tra E5 có thêm candidate hữu ích không |
| `bm25_top50_rerank_safe_router` | Candidate generation có router/filter an toàn |

Các bước triển khai:

1. Tạo module/script research Phase 4, ưu tiên tái dùng schema evaluate/report của Phase 3.
2. Tạo candidate generator top 50 từ `bm25_safe_router`.
3. Nối optional E5 candidate source bằng cache local-only.
4. Chọn reranker nhẹ và chạy batch nhỏ trên GTX 1650 hoặc CPU fallback.
5. Sinh report JSON/MD/CSV cùng schema metric hiện có.
6. So sánh failure report với E5-base và baseline.

Gate hoàn thành:

| Metric | Điều kiện |
|---|---|
| All Recall@10 | Phải vượt `bm25_safe_router` |
| Mean Chunk Recall@10 | Phải vượt `bm25_safe_router` |
| Supporting Doc Recall@10 | Không được giảm |
| MRR@10 | Phải tăng rõ hoặc ít nhất không giảm |
| Empty result rate | Bằng `0.000` |
| Latency | Chấp nhận được cho demo local, ghi rõ p50/p95 |

Quyết định sau milestone:

- Nếu reranker vượt gate: giữ làm candidate default nhưng vẫn cần regression test.
- Nếu reranker chỉ hòa baseline: không đổi default, dùng failure report để chọn graph hoặc metadata tiếp.
- Nếu reranker giảm metric: dừng nhánh reranker hiện tại, không đưa vào pipeline chính.

### Milestone 3 - Graph-guided retrieval nếu multi-hop vẫn yếu

Mục tiêu: cải thiện supporting docs và các câu hỏi nhiều căn cứ nếu reranker không giải quyết đủ multi-hop.

Graph tối thiểu:

| Node/edge | Mục đích |
|---|---|
| `Document` | Luật, nghị định, thông tư |
| `Article` | Điều |
| `Clause/Point` | Khoản/điểm |
| `CITES` | Dẫn chiếu |
| `IMPLEMENTS` | Hướng dẫn thi hành |
| `AMENDS/REPLACES/REPEALS` | Quan hệ hiệu lực |
| `EFFECTIVE_ON` | Ngày hiệu lực |

Thiết kế triển khai thử nghiệm:

| Thành phần | Cấu hình đề xuất |
|---|---|
| Graph artifact | JSON/JSONL local trong `data/laws/graph/` |
| Source | Chunk metadata, article path, validity metadata, citation patterns |
| Retrieval flow | BM25/E5 lấy seed chunk, graph mở rộng neighbor, rerank/fusion về top 10 |
| Report dir | `data/laws/eval/research/phase4_graph_demo/` |

Các bước triển khai:

1. Tạo graph builder tối thiểu từ corpus chunks và validity metadata.
2. Tạo graph expansion từ seed chunks: cùng văn bản, cùng điều, quan hệ dẫn chiếu/hiệu lực.
3. Tạo variant `bm25_safe_router_graph_expand`.
4. Tạo variant optional `bm25_e5_graph_expand`.
5. Đo riêng nhóm multi-hop và validity/action.
6. Chỉ giữ graph nếu không làm giảm single-hop retrieval.

Gate hoàn thành:

| Metric | Điều kiện |
|---|---|
| Multi-hop supporting doc recall | Phải tăng |
| Multi-hop mean chunk recall | Phải tăng hoặc không giảm nếu doc recall tăng rõ |
| Overall All Recall@10 | Không được giảm |
| Single-hop retrieval | Không được giảm rõ |
| Empty result rate | Bằng `0.000` |

### Milestone 4 - Chạy lại benchmark tổng hợp trên 40 case hiện tại

Mục tiêu: chốt quyết định kỹ thuật trước khi mở rộng gold set.

Lệnh kiểm tra bắt buộc:

```powershell
py -3 -m pytest -q
py -3 -m traffic_eval.retrieval.embedding_vector_ablation --methods e5_base --top-k 10 --e5-device cuda --e5-batch-size 4 --e5-no-progress --e5-local-files-only --out-dir data/laws/eval/research/e5_base_demo
```

Nếu đã có reranker/graph script, chạy thêm report riêng của từng nhánh.

Kết luận cần ghi:

- Variant nào tốt nhất trên 40 case hiện tại.
- Có vượt gate so với `bm25_safe_router` không.
- Có nên đổi default retriever không.
- Nếu chưa đổi default, lý do là metric, latency hay rủi ro implementation.

### Milestone cuối - Mở rộng gold set do người dùng nghiên cứu sau cùng

Mục này tạm thời chưa triển khai trong nhánh kỹ thuật hiện tại. Sau khi metadata, reranker và graph candidate đã ổn định trên 40 case hiện có, người dùng sẽ nghiên cứu và bổ sung gold set sau cùng.

Phạm vi nghiên cứu sau cùng:

| Nhóm | Hướng mở rộng |
|---|---|
| `traffic_rules` | Thêm case về định nghĩa, danh sách hành vi, quy tắc dừng/đỗ/ưu tiên |
| `road_infrastructure` | Thêm case exact chunk về công trình, bảo trì, an toàn hạ tầng |
| Multi-hop | Thêm case cần nhiều văn bản/điều khoản |
| Validity/action | Thêm case có hiệu lực, chuyển tiếp, bãi bỏ, thay thế |

Nguyên tắc giữ lại cho giai đoạn sau:

- Mỗi case mới phải có `relevant_chunk_ids` tồn tại.
- Multi-hop phải có đủ supporting docs/chunks.
- Không sửa gold set chỉ để làm metric đẹp hơn.
- Chạy `tests/test_research_gold_sets.py` sau khi cập nhật.

---

## 9. Thứ tự triển khai khuyến nghị

| Bước | Việc cần làm | Ghi chú |
|---:|---|---|
| 1 | Giữ `bm25_safe_router` là default | Không đổi default khi chưa vượt gate |
| 2 | Commit/giữ lại E5-base như optional research artifact | Dùng cho demo, benchmark và candidate source |
| 3 | Bổ sung validity metadata tối thiểu | Ưu tiên `TT-79-2024-BCA`, `LAW-TTATGTDB-2024` |
| 4 | Chạy lại `pytest` và benchmark E5 trên 40 case hiện tại | Chưa mở rộng gold set ở bước này |
| 5 | Triển khai reranker nhẹ | Candidate từ BM25 top 50, optional E5 top 50 |
| 6 | Chỉ thêm graph-guided retrieval nếu reranker chưa xử lý được multi-hop/supporting docs | Tránh tăng complexity quá sớm |
| 7 | Chạy benchmark tổng hợp | So sánh baseline, E5, reranker và graph candidate nếu có |
| 8 | Mở rộng gold set sau cùng | Do người dùng nghiên cứu và thực hiện riêng |

---

## 10. Definition of Done cho bước tiếp theo

Bước kỹ thuật Milestone 1-4 được coi là xong khi có đủ:

- Validity metadata tối thiểu cho nhóm ưu tiên.
- Benchmark mới cho `bm25_safe_router`, `e5_base`, hybrid E5 trên 40 case hiện tại.
- Nếu làm reranker: có report JSON/MD/CSV cùng schema Phase 3/Phase 4.
- Nếu làm graph: có graph artifact local và report so sánh riêng.
- Có kết luận mới dựa trên gate, không dựa trên cảm giác demo.
- Gold set mở rộng không nằm trong Definition of Done của bước kỹ thuật hiện tại; đây là bước sau cùng do người dùng nghiên cứu và bổ sung.

Trạng thái sau triển khai: các mục kỹ thuật trên đã có artifact và report trong repo. Gold set mở rộng vẫn để nghiên cứu sau cùng.

---

## 11. Kết quả triển khai Milestone 1-4

Các hạng mục đã triển khai:

| Hạng mục | Artifact |
|---|---|
| Validity metadata tối thiểu | `data/laws/metadata/validity_overrides.yaml` |
| Helper load/merge metadata | `research/validity_metadata.py` |
| Phase 4 reranker/graph retrieval | `research/phase4_retrieval.py` |
| Unit test metadata và Phase 4 | `tests/test_validity_metadata.py`, `tests/test_phase4_retrieval.py` |
| Report benchmark | `data/laws/eval/research/phase4_reranker_demo/` |

Benchmark Phase 4 đã chạy trên 40 case hiện tại với `top_k=10`, `candidate_k=50`, `graph_seed_k=20`, có bật optional E5 local cache.

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.900 | 0.775 | 0.825 | 0.950 | 0.673 | 0.000 | 12.855 | 41.824 |
| `rerank_bm25_safe_top50` | 0.925 | 0.800 | 0.850 | 0.950 | 0.678 | 0.000 | 44.880 | 100.074 |
| `rerank_bm25_safe_full_top50` | 0.925 | 0.800 | 0.850 | 0.950 | 0.677 | 0.000 | 87.495 | 134.687 |
| `graph_bm25_safe_full_top20` | 0.900 | 0.775 | 0.825 | 0.950 | 0.673 | 0.000 | 97.548 | 157.407 |
| `rerank_bm25_e5_safe_full_top50` | 0.925 | 0.800 | 0.850 | 0.950 | 0.682 | 0.000 | 164.289 | 246.797 |
| `graph_bm25_e5_safe_full_top20` | 0.950 | 0.825 | 0.875 | 0.950 | 0.684 | 0.000 | 138.638 | 208.368 |

Kết luận từ benchmark:

- Best overall variant: `graph_bm25_e5_safe_full_top20`.
- Best Phase 4 candidate: `graph_bm25_e5_safe_full_top20`.
- Phase 4 gate: pass.
- Candidate chi phí thấp đáng giữ lại: `rerank_bm25_safe_top50`, vì tăng metric so với baseline nhưng latency thấp hơn graph + E5.
- Candidate metric tốt nhất: `graph_bm25_e5_safe_full_top20`, nhưng latency cao hơn và phụ thuộc E5 cache.
- Default retriever chưa đổi; `bm25_safe_router` vẫn là baseline/default cho tới khi có regression rộng hơn và gold set mở rộng.

Lệnh tái lập benchmark Phase 4:

```powershell
py -3 -m traffic_eval.retrieval.phase4_retrieval --top-k 10 --include-e5 --e5-device cuda --e5-batch-size 4 --e5-no-progress --e5-local-files-only --out-dir data/laws/eval/research/phase4_reranker_demo
```
