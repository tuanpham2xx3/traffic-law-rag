# Traffic-RAG - Danh sách giai đoạn triển khai

Tài liệu này là mục lục trạng thái các giai đoạn của dự án Traffic-RAG. Mục đích là nhìn nhanh dự án đang ở phase nào, phase nào đã có artifact, phase nào còn đang chờ triển khai.

---

## 1. Tổng quan phase

| Phase | Tên | Mục tiêu research | Research đã thực hiện | Trạng thái |
|---|---|---|---|---|
| Phase 1 | Mục tiêu và corpus lõi v1 | Xác định phạm vi, corpus lõi, nguồn nào dùng/không dùng | Phân loại nguồn pháp luật, chốt corpus v1 và nguyên tắc refusal | Hoàn thành nền |
| Phase 2 | Chunking, lookup, BM25 baseline | Tìm cách chunk/index đủ ổn cho văn bản pháp luật | Chunk theo Điều/Khoản/Điểm, lookup location-first, BM25 zero-dependency | Hoàn thành nền |
| Phase 2.5 | Quality gate và research baseline | Biến retrieval thành bài toán đo được bằng gold set và report | Gold retrieval/RAG/validity/multi-hop, ablation BM25/filter/query expansion/safe router | Hoàn thành nền |
| Phase 3 | Embedding, vector, hybrid retrieval | Kiểm tra dense/vector/hybrid có thắng `bm25_safe_router` không | TF-IDF/LSA vector baseline và hybrid RRF; chưa chạy neural E5/BGE | Đã chạy local baseline |
| Phase 4 | Reranker và hybrid tuning | Kiểm tra reranker có sửa lỗi exact chunk/rank không | Chưa thực hiện | Chưa triển khai |
| Phase 5 | Graph, validity, multi-hop retrieval | Kiểm tra graph/validity layer có kéo đủ supporting docs không | Đã có gold set validity/multi-hop; chưa có graph layer | Chưa triển khai production |
| Phase 6 | Answer generation, citation, refusal | Đo câu trả lời có đủ fact, đúng citation và không bịa không | Đã có RAG answer gold; chưa chạy generator eval | Chưa triển khai |
| Phase 7 | Source verification và cache | Đo khả năng kiểm tra nguồn chính thống và cache an toàn | Chưa thực hiện | Chưa triển khai |
| Phase 8 | Router/agent/tracing production | Kiểm tra agent/router có lợi hơn pipeline thường không | Chưa thực hiện | Chưa triển khai |

---

## 2. Chi tiết từng phase

### Phase 1 - Mục tiêu và corpus lõi v1

| Hạng mục | Nội dung |
|---|---|
| File chính | `docs/03-corpus-data/traffic-rag-giai-doan-1-muc-tieu-corpus-v1.md` |
| Mục tiêu | Chốt phạm vi dự án, corpus lõi và nguyên tắc trả lời |
| Mục tiêu research | Xác định nguồn pháp luật nào đủ tin cậy để đưa vào corpus v1; xác định câu hỏi nào phải refuse vì ngoài phạm vi |
| Research đã thực hiện | Phân loại văn bản lõi, xác định in-scope/out-of-scope, ghi nguyên tắc không bịa căn cứ ngoài corpus |
| Trạng thái | Hoàn thành nền |
| Artifact | Danh sách văn bản pháp luật và phạm vi in/out-of-scope |

### Phase 2 - Chunking, lookup, BM25 baseline

| Hạng mục | Nội dung |
|---|---|
| File chính | `docs/03-corpus-data/traffic-rag-giai-doan-2-ke-hoach-chunking-indexing.md` |
| Tổng kết | `docs/03-corpus-data/traffic-rag-giai-doan-2-tong-ket-trien-khai.md` |
| Mục tiêu | Tạo chunk pháp lý, lookup theo Điều/Khoản/Điểm và BM25 baseline |
| Mục tiêu research | Kiểm tra cách chunk theo cấu trúc pháp lý có đủ ổn cho lookup và retrieval keyword không |
| Research đã thực hiện | Chạy chunking hierarchical theo Điều/Khoản/Điểm; tạo lookup index; tạo BM25 index; smoke test parser, lookup và search |
| Trạng thái | Hoàn thành nền |
| Artifact | `data/laws/chunks/corpus_v1_chunks.jsonl`, `corpus_v1_lookup.json`, `corpus_v1_bm25.json` |

### Phase 2.5 - Quality gate và research baseline

| Hạng mục | Nội dung |
|---|---|
| File chính | `docs/03-corpus-data/traffic-rag-giai-doan-2-5-ke-hoach-chat-luong-retrieval.md` |
| Research plan | `docs/04-research-eval/traffic-rag-ke-hoach-test-research.md` |
| Mục tiêu | Tạo gold set, evaluator, report lỗi và baseline có metric |
| Mục tiêu research | Đo được retrieval theo exact chunk, không chỉ đúng document; tìm baseline local tốt nhất trước khi thêm vector DB/model |
| Research đã thực hiện | Tạo 4 gold set; chạy ablation `bm25_baseline`, doc/topic filter, query expansion, RRF và `bm25_safe_router` trên 40 case |
| Trạng thái | Hoàn thành nền |
| Artifact | `tests/fixtures/*.yaml`, `research/retrieval_ablation.py`, `data/laws/eval/research/corpus_v1_research_ablation_summary.md` |
| Kết luận | `bm25_safe_router` là baseline local tốt nhất hiện tại |

### Phase 3 - Embedding, vector, hybrid retrieval

| Hạng mục | Nội dung |
|---|---|
| File chính | `docs/04-research-eval/traffic-rag-research-giai-doan-3-embedding-vector-hybrid.md` |
| Script | `traffic_eval/retrieval/embedding_vector_ablation.py` |
| Notebook | `notebooks/research/02_embedding_vector_ablation.ipynb` |
| Mục tiêu | So sánh dense/vector/hybrid với `bm25_safe_router` |
| Mục tiêu research | Kiểm tra vector search và hybrid RRF có cải thiện exact chunk, supporting-doc recall và multi-hop không |
| Research đã thực hiện | Chạy `tfidf_char`, `lsa_char`, dense-only, dense filter, dense safe router và hybrid RRF trên 40 case |
| Trạng thái | Đã chạy local vector baseline |
| Artifact | `data/laws/eval/research/phase3_embedding_vector_summary.md` |
| Kết luận hiện tại | TF-IDF/LSA hybrid chỉ hòa baseline và chậm hơn; chưa thay default retriever |
| Việc còn lại | Cài và đo neural embedding thật như `intfloat/multilingual-e5-small` |

### Phase 4 - Reranker và hybrid tuning

| Hạng mục | Nội dung |
|---|---|
| Mục tiêu | Kiểm tra reranker có cải thiện exact chunk và multi-hop không |
| Mục tiêu research | Đo reranker có đẩy đúng chunk lên top cao hơn sau BM25/vector candidate retrieval không |
| Research cần làm | So sánh none, BGE reranker, multilingual cross-encoder và LLM rerank trên cùng gold set |
| Trạng thái | Chưa triển khai |
| Ứng viên | BGE reranker, multilingual cross-encoder, LLM rerank |
| Gate | Phải tăng All Recall@10/MRR@10 hoặc giảm fail multi-hop mà latency vẫn chấp nhận được |

### Phase 5 - Graph, validity và multi-hop retrieval

| Hạng mục | Nội dung |
|---|---|
| Mục tiêu | Xử lý quan hệ văn bản, hiệu lực, thay thế/bãi bỏ và câu hỏi nhiều căn cứ |
| Mục tiêu research | Kiểm tra graph hoặc cross-ref có kéo đủ văn bản liên quan và tránh citation sai hiệu lực không |
| Research đã thực hiện | Tạo `validity-gold-set.yaml` và `multihop-gold-set.yaml`; đo baseline hiện còn yếu ở multi-hop |
| Research cần làm | So sánh cross-ref regex, lightweight KG, GraphRAG/LightRAG và validity metadata filter |
| Trạng thái | Chưa triển khai production |
| Nền đã có | `tests/fixtures/validity-gold-set.yaml`, `tests/fixtures/multihop-gold-set.yaml` |
| Ứng viên | Cross-ref regex, lightweight KG, GraphRAG/LightRAG |
| Gate | Cải thiện supporting-doc recall và valid-source accuracy |

### Phase 6 - Answer generation, citation, refusal

| Hạng mục | Nội dung |
|---|---|
| Mục tiêu | Sinh câu trả lời có căn cứ, citation đúng, refuse khi thiếu nguồn |
| Mục tiêu research | Đo answer có đủ required facts, không có forbidden claims, citation đúng và refuse đúng khi ngoài corpus |
| Research đã thực hiện | Tạo `rag-answer-gold-set.yaml` với answerable/unanswerable cases |
| Research cần làm | So sánh prompt ngắn, prompt rule đầy đủ, structured output JSON và citation sanitation |
| Trạng thái | Chưa triển khai |
| Nền đã có | `tests/fixtures/rag-answer-gold-set.yaml` |
| Gate | Required facts coverage cao, forbidden claims = 0 với nhóm pháp lý/số liệu |

### Phase 7 - Source verification và cache

| Hạng mục | Nội dung |
|---|---|
| Mục tiêu | Đối chiếu nguồn chính thống, phát hiện stale source và cache an toàn |
| Mục tiêu research | Đo source match, stale-cache rate, invalidation correctness và update detection |
| Research cần làm | So sánh local corpus only, official source checker, content hash diff, query/result/answer cache |
| Trạng thái | Chưa triển khai |
| Gate | Stale-cache rate = 0; source match rate đủ cao |

### Phase 8 - Router/agent/tracing production

| Hạng mục | Nội dung |
|---|---|
| Mục tiêu | Chỉ thêm agent khi routing/multi-step thật sự cải thiện chất lượng |
| Mục tiêu research | Đo route accuracy, wrong-route rate, cost/latency và tác động tới Recall/Citation |
| Research cần làm | So sánh no-router, rule router, LLM classifier, LangGraph agent và tracing |
| Trạng thái | Chưa triển khai |
| Ứng viên | Rule router, LLM classifier, LangGraph agent, tracing |
| Gate | Tăng chất lượng rõ ràng so với pipeline không agent và không làm latency/cost vượt ngưỡng |

---

## 3. Thứ tự tiếp theo đề xuất

| Ưu tiên | Việc cần làm | Lý do |
|---|---|---|
| 1 | Chạy neural embedding `intfloat/multilingual-e5-small` trong Phase 3 | Local vector baseline chưa đủ đại diện cho dense retrieval thật |
| 2 | Nếu neural embedding không thắng, triển khai Phase 4 reranker | Các fail còn lại chủ yếu là sai exact chunk/rank |
| 3 | Triển khai Phase 5 graph/validity cho multi-hop | Gold set multi-hop còn thấp, cần kéo đủ supporting docs |
| 4 | Sau retrieval ổn, làm Phase 6 answer/citation | Tránh tối ưu prompt khi retrieval còn yếu |

---

## 4. Quality gate chung

| Gate | Mục tiêu |
|---|---|
| Test suite | `py -3 -m pytest -q` phải pass |
| Retrieval baseline | Không thấp hơn `bm25_safe_router` nếu thay default retriever |
| Exact chunk | Không pass chỉ vì đúng document |
| Multi-hop | Phải đo supporting-doc recall, không chỉ any hit |
| Validity | Không dùng văn bản sai hiệu lực/thay thế/bãi bỏ |
| Docs | Sau mỗi phase phải cập nhật MD và build HTML |

---

## 5. File HTML tương ứng

Sau khi build docs, file HTML của tài liệu này là:

`docs/generated/html/traffic-rag-giai-doan-danh-sach.html`
