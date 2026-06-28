# Traffic-RAG - Kế hoạch test và research

Tài liệu này chốt kế hoạch test/research cho dự án Traffic-RAG hiện tại. Mục tiêu là biến mọi quyết định kỹ thuật về chunking, retrieval, embedding, vector DB, rerank và generation thành kết quả đo được, có baseline và có regression gate.

---

## 1. Mục đích

- Chứng minh bằng số liệu thay vì chọn công cụ theo cảm tính.
- Giữ chất lượng retrieval ổn định khi sửa chunker, tokenizer, alias, BM25 hoặc thêm dense/vector search.
- Giảm rủi ro trả lời sai trong miền pháp luật, đặc biệt là các câu có số liệu như mức phạt, điểm trừ, thời hạn tước GPLX.
- Tạo nền tảng để so sánh các phiên bản sau: BM25, dense retrieval, hybrid retrieval, reranker, prompt và agent/router.
- Có báo cáo lỗi rõ ràng để biết fail do parser, OCR/chunking, tokenizer, sai document, sai exact chunk, hay do gold set chưa rõ.

Kết quả mong muốn không chỉ là "chatbot chạy được", mà là hệ thống có thể trả lời: phần nào đang tốt, phần nào đang yếu, và thay đổi nào thật sự cải thiện.

---

## 2. Trạng thái hiện tại của dự án

| Hạng mục | Trạng thái |
|---|---|
| Corpus v1 | 8 file PDF, 7 `doc_id` duy nhất vì `LAW-TTATGTDB-2024` tách 2 phần |
| Chunk artifact | `data/laws/chunks/corpus_v1_chunks.jsonl` |
| Tổng chunk | 4076 |
| Lookup index | `data/laws/chunks/corpus_v1_lookup.json` |
| Sparse baseline | BM25 zero-dependency trong `chunking/bm25.py` |
| Gold retrieval | `tests/fixtures/retrieval-gold-set.yaml`, 16 realistic cases |
| Gold answer | `tests/fixtures/rag-answer-gold-set.yaml`, 11 cases gồm cả answerable và unanswerable |
| Gold validity | `tests/fixtures/validity-gold-set.yaml`, 8 case hiệu lực/chuyển tiếp/bãi bỏ/thay thế |
| Gold multi-hop | `tests/fixtures/multihop-gold-set.yaml`, 8 case cần nhiều căn cứ |
| Eval report | `data/laws/eval/corpus_v1_retrieval_report.json` |
| Baseline gần nhất | BM25 Recall@10 = 0.812, MRR@10 = 0.625 |
| Nhóm fail hiện tại | `traffic_rules`, `road_infrastructure`, sai exact chunk |
| Research ablation mới nhất | `data/laws/eval/research/corpus_v1_research_ablation_summary.md`, 40 case hợp nhất |
| Phase 3 vector/hybrid | `data/laws/eval/research/phase3_embedding_vector_summary.md`, local vector baseline chưa thắng `bm25_safe_router` |

Kết luận: nên ưu tiên research phần retrieval/chunking trước khi làm agent, UI hoặc prompt phức tạp.

---

## 3. Phạm vi test/research

### Trong phạm vi

- Mở rộng và chuẩn hóa gold set.
- So sánh chiến lược chunking cho văn bản pháp luật.
- Cải thiện location-first lookup và BM25 baseline.
- Thử dense embedding và vector DB.
- Thử hybrid retrieval và reranker.
- Thử metadata pre-filtering, query rewriting và HyDE.
- Thử GraphRAG/LightRAG hoặc knowledge graph nhẹ cho quan hệ giữa văn bản pháp luật.
- Thử cơ chế quản lý hiệu lực, sửa đổi, bổ sung và thay thế văn bản.
- Đánh giá answer generation, citation, refusal sau khi retrieval ổn.
- Đánh giá rule-based calculator cho mức phạt/điểm trừ/tước GPLX.
- Đánh giá multi-hop retrieval cho câu hỏi cần tổng hợp nhiều văn bản hoặc so sánh theo thời gian.
- Đánh giá cơ chế đối chiếu nguồn pháp luật chính thống và caching.
- Ghi báo cáo metric và failure report sau mỗi lần chạy.

### Ngoài phạm vi tạm thời

- Không ưu tiên UI/chatbot nếu retrieval chưa ổn.
- Không đưa web search vào câu trả lời pháp lý v1.
- Không dùng nguồn web làm căn cứ pháp lý nếu chưa có cơ chế xác minh nguồn và trạng thái hiệu lực.
- Không chạy agentic workflow đầy đủ khi chưa có dense/hybrid baseline.
- Không làm GraphRAG/LightRAG production trước khi có baseline chunking/retrieval rõ ràng.
- Không đánh giá bằng cảm nhận thủ công nếu đã có gold set phù hợp.

---

## 4. Nguyên tắc test

- Retrieval answerable phải đúng exact `relevant_chunk_ids`, không pass chỉ vì đúng `doc_id`.
- Location lookup phải đạt 100% với query có Điều/Khoản/Điểm và doc hint rõ.
- Mỗi thay đổi chunking/tokenizer/retrieval phải chạy lại evaluator và lưu report.
- Mỗi kết quả "accuracy 100%" phải ghi rõ là accuracy của tác vụ nào: parser, routing, retrieval hay answer.
- Metric phải chia theo category để thấy nhóm nào đang yếu.
- Failure phải có taxonomy: `parse_failed`, `alias_missing`, `wrong_doc`, `wrong_article`, `low_rank`, `no_match`, `ocr_noise`, `tokenizer_gap`, `gold_unclear`.
- Nếu câu trả lời dùng văn bản đã hết hiệu lực/sai phiên bản, tính là fail ngay cả khi nội dung nghe hợp lý.
- Không sửa tay Markdown ingest để làm pass test; nếu cần fix thì sửa pipeline/regex và thêm unit test.

---

## 5. Dataset cần dùng

| Dataset | File | Mục đích | Yêu cầu |
|---|---|---|---|
| Location parser | `tests/fixtures/location-parser-tests.yaml` | Test alias, Điều/Khoản/Điểm, ambiguous handling | 100% pass |
| Retrieval gold | `tests/fixtures/retrieval-gold-set.yaml` | Đo Recall/MRR theo exact chunk | Mở rộng lên 40-60 cases |
| RAG answer gold | `tests/fixtures/rag-answer-gold-set.yaml` | Đo facts, forbidden claims, refusal | Mở rộng case penalty và unanswerable |
| Validity gold | `tests/fixtures/validity-gold-set.yaml` | Đo văn bản còn hiệu lực, sửa đổi, thay thế | Đã có 8 case nền |
| Multi-hop gold | `tests/fixtures/multihop-gold-set.yaml` | Đo câu hỏi cần nhiều văn bản/nhiều bước | Đã có 8 case nền |
| Eval report | `data/laws/eval/*.json`, `*.md` | Lưu metric và failure | Tạo sau mỗi baseline |
| Research results | `data/laws/eval/research/` | Lưu so sánh các RQ | Đã có ablation local zero-dependency |

Gold set tối thiểu cần bổ sung:

| Category | Số case hiện có | Mục tiêu v1.1 | Ghi chú |
|---|---:|---:|---|
| `sanctions` | 3 | 10-12 | Thêm case có tiền phạt, điểm trừ, tước GPLX |
| `traffic_rules` | 3 | 8-10 | Đang fail nhiều, cần mở rộng |
| `road_infrastructure` | 3 | 8-10 | Đang fail exact chunk |
| `vehicle_registration` | 3 | 6-8 | Hiện ổn nhưng cần thêm query tự nhiên |
| `inspection` | 1 | 5-6 | Thêm kiểm định, khí thải, thủ tục |
| `license_points_recovery` | 3 | 5-6 | Hiện ổn, cần regression |
| Unanswerable | 3 trong RAG answer | 8-10 | Chia theo ngoài corpus, thiếu số liệu, tư vấn cá nhân |
| Validity/amendment | 8 | 8-12 | Đã đạt mức nền, cần mở rộng khi thêm văn bản lịch sử |
| Multi-hop/time comparison | 8 | 8-12 | Đã đạt mức nền, cần mở rộng thêm case so sánh thời điểm |

---

## 6. Research questions ưu tiên

### RQ0 - Gold set có đủ đại diện chưa?

Mục đích: tạo tập test đủ lớn để các so sánh sau có ý nghĩa.

Cần làm:

- Mở rộng retrieval gold lên 40-60 case.
- Mỗi case answerable phải có `relevant_chunk_ids` tồn tại trong chunk index.
- Mỗi case RAG answer phải có `required_facts` và `forbidden_claims`.
- Thêm query không dấu, viết tắt, câu hỏi dài, câu hỏi đa ý.

Metric:

- Duplicate id = 0.
- Relevant chunk missing = 0.
- Category coverage đạt mục tiêu trong bảng trên.

### RQ1 - Chunking nào phù hợp nhất với văn bản pháp luật?

Mục đích: xác định cách cắt đoạn giúp retrieval đúng exact chunk, nhất là với Điều/Khoản/Điểm dài.

Biến thể cần so sánh:

| Biến thể | Mô tả | Lý do test |
|---|---|---|
| Current hierarchical | Điều/Khoản/Điểm hiện tại | Baseline đang có |
| Article-only | Mỗi Điều là một chunk | Kiểm tra nếu chunk quá nhỏ làm mất ngữ cảnh |
| Fixed-size 512 | Cắt theo kích thước | Baseline phổ biến trong RAG |
| Adaptive clause/point | Khoản dài thì tách điểm, khoản ngắn giữ nguyên | Hợp miền luật |
| Table/caption atomic | Giữ bảng, caption, diễn giải cùng chunk | Cần cho TT/QCVN và phụ lục |

Metric:

- Recall@5, Recall@10.
- MRR@10.
- Exact chunk hit rate.
- Chunk count, median/max token estimate.
- Số chunk bị truncate nếu dùng embedding 512 token.

### RQ2 - BM25 baseline cần cải thiện ở đâu?

Mục đích: làm sparse retrieval thành baseline mạnh trước khi thêm vector DB.

Công cụ/biến thể cần so sánh:

| Ứng viên | Vai trò |
|---|---|
| Current BM25 zero-dependency | Baseline hiện tại |
| BM25 without accent folding | Đo tác động query không dấu |
| BM25 with metadata weighting | Tăng title, heading, article_path, topics |
| BM25 with legal synonyms | Thêm từ đồng nghĩa nhỏ: GPLX, giấy phép lái xe, đăng ký xe, biển số |
| `rank-bm25` | Thư viện nhẹ nếu chấp nhận dependency |
| Elasticsearch/OpenSearch | Chỉ cần test nếu muốn search production sau này |

Metric:

- Recall@10 không được thấp hơn 0.812 baseline hiện tại.
- MRR@10 tăng trên nhóm `traffic_rules` và `road_infrastructure`.
- Empty result rate = 0 với answerable cases.
- Latency/search on corpus v1.

### RQ3 - Embedding nào tốt cho tiếng Việt pháp lý?

Mục đích: chọn dense retriever để so sánh với BM25 và hybrid.

Ứng viên nên test:

| Model | Lý do |
|---|---|
| `intfloat/multilingual-e5-small` | Nhẹ, phù hợp baseline, 384 dim |
| `intfloat/multilingual-e5-base` | Mạnh hơn small, chi phí encode cao hơn |
| `BAAI/bge-m3` | Đa ngôn ngữ, hỗ trợ dense/sparse/multi-vector, input dài |
| Vietnamese SBERT/PhoBERT variant | Chỉ test nếu có model retrieval phù hợp, không ưu tiên trước |

Metric:

- Recall@1, Recall@5, Recall@10.
- MRR@10.
- Encode corpus time.
- Query latency.
- RAM/disk.
- Kết quả theo category.

### RQ4 - Vector DB nào phù hợp?

Mục đích: chọn nơi lưu vector có filter metadata tốt cho corpus pháp luật.

Công cụ cần so sánh:

| Công cụ | Điểm mạnh | Rủi ro/ghi chú |
|---|---|---|
| Qdrant | Payload filter/index tốt, hợp production RAG | Cần Docker/service |
| Chroma | Dễ prototype local | Metadata/filter tốt cho dev, production cần cân nhắc |
| FAISS | ANN rất nhanh | Không phải DB metadata-first, filter phải tự quản lý |
| Milvus | Scale lớn, có scalar filter | Nặng hơn cần thiết cho v1 |

Metric:

- Search latency.
- Filtered search latency theo `doc_id`, `topics`, `doc_role`.
- Upsert/index build time.
- Disk/RAM.
- Metadata filter correctness.
- Độ phức tạp vận hành.

### RQ5 - Hybrid retrieval và rerank có cải thiện thật không?

Mục đích: kết hợp sparse và dense nhưng phải chứng minh có lợi.

Biến thể cần so sánh:

- Location-first only.
- BM25 only.
- Dense only.
- BM25 + dense bằng RRF.
- BM25 + dense + sibling enrichment.
- BM25 + dense + reranker.

Reranker ứng viên:

| Reranker | Khi nào test |
|---|---|
| None | Baseline latency thấp |
| BGE reranker | Khi dense/hybrid đã có top 20 khá tốt |
| Cross-encoder multilingual | Khi cần rerank chất lượng cao |
| LLM rerank | Chỉ test sau cùng vì tốn chi phí/token |

Metric:

- Recall@5/10.
- MRR@10.
- nDCG@10.
- Latency p50/p95.
- Số chunk đưa vào context.

### RQ6 - Rule-based calculator cho penalty có cần thiết không?

Mục đích: giảm bịa số liệu trong câu hỏi mức phạt, điểm trừ, tước GPLX.

So sánh:

| Pipeline | Mô tả |
|---|---|
| Prompt-only | LLM đọc context và tự tổng hợp |
| Retrieval + prompt rules | Có citation rules nhưng số liệu vẫn do LLM ghép |
| Rule calculator + LLM presenter | Extract/rule ghép `fine_range`, points, suspension; LLM chỉ diễn giải |

Metric:

- Fine amount exactness.
- Points deducted exactness.
- License suspension exactness.
- Forbidden numeric claims = 0 trên penalty set.
- Citation precision/recall.

### RQ7 - Prompt/generation nào an toàn?

Mục đích: đo chất lượng câu trả lời sau khi retrieval ổn.

Biến thể:

- Prompt ngắn.
- Prompt có role legal assistant.
- Prompt có rules: chỉ dùng context, mọi số liệu phải có citation, thiếu context phải refuse.
- Structured output JSON.
- Citation sanitation.

Metric:

- Required facts coverage.
- Forbidden claims rate.
- Citation precision.
- Citation recall.
- Refusal correctness.
- Latency và token cost.

### RQ8 - Router/agent có cần ở v1 không?

Mục đích: chỉ thêm agent khi lợi ích rõ hơn chi phí phức tạp.

So sánh:

| Biến thể | Mục đích |
|---|---|
| No router | Một retriever chung |
| Rule-based router | Phân nhóm theo từ khóa/doc topics |
| LLM classifier router | Phân intent tự nhiên hơn |
| LangGraph agent | Dùng khi cần multi-step, cross-ref, HITL |

Metric:

- Route accuracy.
- Wrong-route rate.
- Latency.
- Cost/query.
- Tác động đến Recall/Citation.

### RQ9 - Metadata pre-filtering có tăng retrieval không?

Mục đích: tận dụng metadata sẵn có để thu hẹp tập chunk trước khi search, giảm sai văn bản và giảm chi phí.

Thông tin cần trích từ query:

- Doc hint: `Nghị định 168`, `Thông tư 79`, `Luật Đường bộ`.
- Loại văn bản: Luật, Nghị định, Thông tư.
- Năm ban hành.
- Topic: penalty, registration, inspection, road infrastructure, license points.
- Đối tượng: ô tô, xe máy, GPLX, biển số, đăng kiểm.

Biến thể cần so sánh:

| Biến thể | Mô tả |
|---|---|
| No filter | Search trên toàn bộ corpus |
| Rule-based filter | Regex/alias doc hint, topic mapping |
| Small classifier filter | Model nhỏ hoặc LLM nhỏ sinh filter structured |
| Filter + fallback | Filter trước, nếu kết quả yếu thì search lại toàn corpus |

Metric:

- Recall@10 và MRR@10.
- Wrong-doc rate.
- Candidate chunk count trước rerank.
- Latency và token/context cost.
- Tỷ lệ query filter sai làm mất relevant chunk.

### RQ10 - Query rewrite và HyDE có nên dùng không?

Mục đích: kiểm tra việc viết lại câu hỏi và HyDE có thật sự giúp retrieval trên văn bản pháp luật hay chỉ làm lệch ý.

Biến thể cần so sánh:

| Biến thể | Mô tả | Ghi chú |
|---|---|---|
| Query gốc | Search trực tiếp câu user | Baseline bắt buộc |
| Rewrite only with history | Chỉ rewrite câu phụ thuộc chat history | Phù hợp ví dụ "Ô tô thì sao?" |
| Rewrite every query | Luôn viết lại câu hỏi | Cần test vì có thể làm hại |
| HyDE | LLM sinh đoạn văn bản giả định rồi embed/search | Có thể hợp dense retrieval |
| Query expansion deterministic | Thêm alias/synonym pháp lý | Rẻ hơn LLM rewrite |

Metric:

- Recall@5/10, MRR@10.
- Drift rate: query rewrite làm mất doc/topic đúng.
- Latency và cost/query.
- Kết quả riêng cho query ngắn, query không dấu, query có history và query đa ý.

### RQ11 - GraphRAG/LightRAG có cần cho miền pháp luật không?

Mục đích: đo lợi ích của graph khi câu hỏi cần quan hệ giữa Luật, Nghị định, Thông tư, Điều/Khoản/Điểm, văn bản hướng dẫn, văn bản sửa đổi/bổ sung.

Thực thể và cạnh tối thiểu:

| Node/edge | Ví dụ |
|---|---|
| `Document` | `ND-168-2024`, `LAW-TTATGTDB-2024` |
| `Article/Clause/Point` | Điều 6, khoản 11, điểm a |
| `IMPLEMENTS` | Nghị định hướng dẫn Luật |
| `CITES` | Điều này dẫn chiếu Điều khác |
| `AMENDS` | Văn bản sửa đổi văn bản khác |
| `REPLACES/REPEALS` | Văn bản thay thế/bãi bỏ |
| `EFFECTIVE_ON` | Ngày có hiệu lực |

Biến thể cần so sánh:

| Biến thể | Mô tả |
|---|---|
| RAG không graph | BM25/dense/hybrid hiện tại |
| Cross-ref regex | Scan chunk để kéo điều khoản được dẫn chiếu |
| Lightweight KG | Graph từ metadata + regex citation |
| LightRAG/GraphRAG | Kết hợp vector search và graph search |

Metric:

- Multi-hop Recall@K.
- Supporting-document recall.
- Citation completeness.
- Tỷ lệ trả lời đúng văn bản có hiệu lực.
- Build time và chi phí cập nhật graph.

### RQ12 - Hiệu lực, sửa đổi và thay thế văn bản được xử lý đúng không?

Mục đích: tránh trả lời bằng điều khoản đã bị sửa đổi, thay thế hoặc bãi bỏ.

Metadata cần bổ sung/test:

- `issued_date`.
- `effective_date`.
- `expiry_date` nếu có.
- `status`: active, amended, repealed, replaced, unknown.
- `amends`, `amended_by`.
- `replaces`, `replaced_by`.
- `source_url`, `source_verified_at`.

Biến thể cần so sánh:

| Biến thể | Mô tả |
|---|---|
| No validity filter | Retrieval như hiện tại |
| Metadata validity filter | Chỉ search chunk active/valid tại thời điểm hỏi |
| Temporal query filter | Nhận diện "năm 2024", "năm 2025", "hiện nay" |
| Online verification agent | Đối chiếu nguồn chính thống trước khi trả lời nhạy cảm |

Metric:

- Valid-source accuracy.
- Stale-citation rate.
- Temporal answer accuracy.
- Tỷ lệ status unknown.
- Latency/cost của bước verification.

### RQ13 - Multi-hop retrieval và so sánh theo thời gian có chính xác không?

Mục đích: xử lý câu hỏi cần nhiều nguồn, nhiều bước, hoặc so sánh giữa các thời điểm.

Ví dụ cần đưa vào gold:

- "Mức phạt vượt đèn đỏ năm 2024 so với năm 2025 khác nhau thế nào?"
- "Quy định trong Luật và Nghị định hướng dẫn áp dụng cùng nhau như thế nào?"
- "Điều khoản này được thông tư nào hướng dẫn cụ thể?"

Biến thể cần so sánh:

| Biến thể | Mô tả |
|---|---|
| Single retrieval | Một lần search top-k |
| Iterative retrieval | Tách subquestion, search từng phần |
| Graph-guided retrieval | Dùng graph để kéo văn bản liên quan |
| Agentic multi-hop | Planner -> retrieve -> verify -> answer |

Metric:

- Subquestion coverage.
- Supporting-doc recall.
- Citation per sub-answer.
- Contradiction/staleness rate.
- Latency và số lần gọi model.

### RQ14 - Đối chiếu nguồn chính thống và cập nhật corpus có khả thi không?

Mục đích: kiểm tra khả năng đối chiếu nội dung trong database với nguồn pháp luật đang công bố, phát hiện văn bản mới hoặc trạng thái hiệu lực thay đổi.

Công cụ/nguồn cần nghiên cứu:

| Ứng viên | Vai trò |
|---|---|
| Cổng thông tin văn bản pháp luật chính thống | Nguồn ưu tiên khi xác minh |
| Thư viện pháp luật | Nguồn tham khảo, cần cân nhắc policy/bản quyền |
| Agent crawler/checker | Kiểm tra văn bản mới, trạng thái hiệu lực, nội dung trích dẫn |
| Hash/content diff | Phát hiện nội dung thay đổi so với corpus |

Metric:

- Source match rate.
- Update detection recall.
- False update alert rate.
- Time-to-refresh corpus.
- Số câu hỏi bị refuse vì source unknown/expired.

### RQ15 - Caching có giảm chi phí mà vẫn an toàn không?

Mục đích: giảm gọi LLM/retrieval lặp lại cho câu hỏi phổ biến nhưng không trả lời bằng cache cũ khi corpus thay đổi.

Loại cache cần test:

| Cache | Nội dung | Invalid khi |
|---|---|---|
| Query/result cache | Top chunks cho query đã chuẩn hóa | Chunk index hash đổi |
| Metadata parse cache | Doc hint/topic/entity extracted | Alias/topic mapping đổi |
| Answer cache | Câu trả lời kèm citation | Corpus version/status đổi |
| Embedding cache | Query embedding/HyDE embedding | Model hoặc prompt HyDE đổi |

Metric:

- Cache hit rate.
- Latency reduction.
- Cost reduction.
- Stale-cache rate.
- Invalidation correctness khi corpus/index đổi.

---

## 7. Công cụ cần so sánh

| Lớp | Công cụ chính | Công cụ so sánh | Quyết định cần đưa ra |
|---|---|---|---|
| Chunking | Current hierarchical | fixed-size, article-only, adaptive | Cắt theo cấp nào cho Recall/MRR tốt nhất |
| Sparse retrieval | Current BM25 | `rank-bm25`, metadata weighting, synonyms | BM25 baseline cần mạnh đến đâu |
| Embedding | E5-small | E5-base, BGE-M3 | Model nào đáng tiền latency/chất lượng |
| Vector DB | Qdrant | Chroma, FAISS, Milvus | Nơi lưu vector nào hợp v1/v2 |
| Fusion | RRF | weighted sum, dense-only, sparse-only | Hybrid có thắng baseline không |
| Rerank | None | BGE reranker, cross-encoder, LLM rerank | Có đáng đổi latency/cost không |
| Query planning | Rule-based filter | small classifier, LLM structured filter | Metadata pre-filter có làm mất relevant chunk không |
| Query rewrite | Query gốc | rewrite with history, rewrite all, HyDE, query expansion | Rewrite/HyDE có tăng Recall hay làm drift |
| Graph retrieval | Cross-ref regex | lightweight KG, GraphRAG, LightRAG | Graph có giúp multi-hop và quan hệ văn bản không |
| Validity handling | Metadata filter | temporal filter, online verification agent | Có tránh được văn bản hết hiệu lực/sai phiên bản không |
| Source verification | Local corpus only | official source checker, content diff | Khi nào cần đối chiếu nguồn online |
| Cache | None | query cache, answer cache, embedding cache | Giảm chi phí nhưng không trả lời bằng cache cũ |
| Answer eval | Custom gold checks | RAGAS-lite | Khi nào cần judge-based eval |
| Tracing | Local report | LangSmith | Chỉ dùng khi có generator/agent |

---

## 8. Metric bắt buộc

### Retrieval metrics

| Metric | Mục đích | Gate đề xuất |
|---|---|---:|
| Location accuracy | Query có Điều/Khoản/Điểm phải trả đúng | 1.000 |
| Recall@10 | Đúng chunk nằm trong top 10 | >= 0.812 hiện tại, mục tiêu >= 0.850 |
| MRR@10 | Đúng chunk càng cao càng tốt | Theo dõi, mục tiêu >= 0.700 |
| Empty result rate | Không được rỗng với answerable case | 0.000 |
| Accuracy by tag | Tìm nhóm yếu | Không nhóm core nào < 0.700 |

### Answer metrics

| Metric | Mục đích |
|---|---|
| Required facts coverage | Trả lời đủ ý chính |
| Forbidden claims rate | Phát hiện bịa/nhầm số liệu |
| Citation precision | Citation đưa ra phải nằm trong context |
| Citation recall | Mỗi fact quan trọng phải có citation |
| Refusal correctness | Câu ngoài corpus không được bịa |

### Cost/latency metrics

| Metric | Mục đích |
|---|---|
| Build/index time | Đo chi phí offline |
| Query latency p50/p95 | Đo trải nghiệm online |
| RAM/disk | Đo khả năng mở rộng |
| Token/query | Đo chi phí LLM |
| Cost/query | So sánh prompt/rerank/agent |

### Validity, graph và source metrics

| Metric | Mục đích |
|---|---|
| Valid-source accuracy | Câu trả lời dùng văn bản còn hiệu lực tại thời điểm hỏi |
| Stale-citation rate | Tỷ lệ citation vào văn bản đã bị thay thế/bãi bỏ/sửa đổi |
| Amendment-link recall | Có kéo được văn bản sửa đổi/bổ sung liên quan không |
| Multi-hop supporting-doc recall | Câu hỏi nhiều bước có lấy đủ văn bản cần thiết không |
| Citation completeness | Mỗi kết luận quan trọng có nguồn riêng không |
| Source match rate | Nội dung local có khớp nguồn chính thống khi đối chiếu không |

### Cache metrics

| Metric | Mục đích |
|---|---|
| Cache hit rate | Đo mức độ lặp lại của truy vấn/câu trả lời |
| Latency reduction | Cache giảm thời gian phản hồi bao nhiêu |
| Cost reduction | Cache giảm gọi LLM/embedding bao nhiêu |
| Stale-cache rate | Cache có trả lại kết quả cũ sau khi corpus đổi không |
| Invalidation correctness | Khi chunk/model/prompt đổi thì cache có bị hủy đúng không |

---

## 9. Milestones

| Milestone | Mục tiêu | Kết quả đầu ra |
|---|---|---|
| M0 - Chốt kế hoạch | Tạo file plan MD/HTML, thống nhất RQ | Tài liệu này |
| M1 - Gold set v1.1 | Mở rộng retrieval gold lên 40-60 case | YAML pass schema, không missing chunk |
| M2 - Chunking + BM25 ablation | Chạy RQ1/RQ2 | Bảng metric và failure report |
| M3 - Dense/vector DB | Chạy RQ3/RQ4 | Chọn embedding và vector store ứng viên |
| M4 - Hybrid/rerank | Chạy RQ5 | Hybrid có/không vượt BM25 baseline |
| M5 - Metadata/query planning | Chạy RQ9/RQ10 | Quyết định filter, rewrite, HyDE |
| M6 - Answer/prompt/calculator | Chạy RQ6/RQ7 | Giảm forbidden claims, citation ổn |
| M7 - Graph/validity/multi-hop | Chạy RQ11/RQ12/RQ13 | Quyết định có cần GraphRAG/LightRAG và validity layer |
| M8 - Source verification/cache | Chạy RQ14/RQ15 | Quyết định cơ chế đối chiếu online và caching |
| M9 - Router/agent/tracing | Chạy RQ8 khi cần | Quyết định có dùng LangGraph/agent hay không |

Thứ tự thực tế nên làm: M1 -> M2 -> M5 -> M3 -> M4 -> M6 -> M7 -> M8 -> M9.

---

## 10. Lệnh quality gate

Chạy baseline hiện tại:

```powershell
py -3 -m pytest -q
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_pilot --out-dir data/laws/chunks
py -3 -m traffic_corpus.chunking.eval --gold tests/fixtures/retrieval-gold-set.yaml --out-dir data/laws/eval --fail-under-recall-at-10 0.80
py -3 -m tools.docs.build_docs_html
```

Sau khi mở rộng gold set:

```powershell
py -3 -m traffic_corpus.chunking.eval `
  --gold tests/fixtures/retrieval-gold-set.yaml `
  --out-dir data/laws/eval `
  --fail-under-location-accuracy 1.00 `
  --fail-under-recall-at-10 0.85
```

Khi có dataset validity/multi-hop:

```powershell
py -3 -m traffic_corpus.chunking.eval `
  --gold tests/fixtures/retrieval-gold-set.yaml `
  --out-dir data/laws/eval `
  --fail-under-location-accuracy 1.00 `
  --fail-under-recall-at-10 0.85

py -3 -m traffic_eval.retrieval.ablation `
  --gold tests/fixtures/retrieval-gold-set.yaml `
         tests/fixtures/rag-answer-gold-set.yaml `
         tests/fixtures/validity-gold-set.yaml `
         tests/fixtures/multihop-gold-set.yaml `
  --out-dir data/laws/eval/research
```

Quy tắc đọc kết quả:

- Nếu Recall@10 tăng nhưng MRR giảm mạnh, cần xem lại top rank vì RAG sẽ tốn context hơn.
- Nếu overall pass nhưng một category fail dưới 0.700, không coi là ổn.
- Nếu hybrid/rerank không vượt BM25 baseline, giữ BM25 cho v1 và ghi lý do.
- Nếu answer có forbidden numeric claim, fail bất kể retrieval metric tốt.
- Nếu dùng citation hết hiệu lực hoặc sai phiên bản, fail bất kể answer nghe hợp lý.
- Nếu rewrite/HyDE tăng Recall nhưng drift topic/doc cao, không đưa vào default pipeline.
- Nếu cache có stale-cache rate > 0 trên case legal, chỉ được cache retrieval/embedding, chưa cache answer.

---

## 11. Báo cáo sau mỗi RQ

Mỗi RQ nên có tối thiểu:

| File | Nội dung |
|---|---|
| `*_report.json` | Metric chi tiết, config, result từng case |
| `*_summary.md` | Bảng so sánh ngắn gọn |
| `*_failures.md` | Case fail, top chunks, failure taxonomy |
| `*_config.json` | Tham số chunking/search/model |
| `*_sources.md` | Nguồn official/online đã đối chiếu nếu RQ dùng verification |

Mẫu kết luận cần có:

- Winner là gì.
- Thắng baseline bao nhiêu điểm.
- Category nào cải thiện, category nào tệ đi.
- Chi phí/latency đổi lại là bao nhiêu.
- Có làm giảm stale citation, wrong-doc hoặc drift không.
- Có nên đưa vào production pipeline hay chỉ giữ để tham khảo.

---

## 12. Quyết định gần nhất cần làm

- Bắt đầu bằng M1: mở rộng gold set, ưu tiên `traffic_rules` và `road_infrastructure` vì baseline đang fail.
- Bổ sung thêm nhóm gold cho `validity/amendment` và `multi-hop/time comparison` để phản hồi đúng các góp ý về hiệu lực văn bản.
- Sau đó chạy RQ1/RQ2 và RQ9/RQ10 trước khi thêm embedding/vector DB.
- Nếu RQ9 metadata pre-filtering giảm wrong-doc nhưng không làm mất relevant chunk, đưa vào retrieval default.
- Chỉ chạy GraphRAG/LightRAG sau khi có baseline hybrid và multi-hop gold set.
- Chỉ chạy RQ7/RQ8 khi retrieval đã có baseline mạnh và report ổn định.

---

## 13. Các góp ý đã đưa vào research plan

| Góp ý | Đã đưa vào đâu |
|---|---|
| GraphRAG/LightRAG để biểu diễn quan hệ giữa văn bản | RQ11, M7 |
| Hiệu lực, sửa đổi, bổ sung, thay thế văn bản | RQ12, validity metrics |
| Chunk theo cấu trúc pháp lý và metadata | RQ1, RQ9 |
| Query rewriting và HyDE | RQ10 |
| Metadata filtering trước retrieval | RQ9 |
| Multi-hop và so sánh pháp luật theo thời gian | RQ13 |
| Giới hạn LLM chỉ dùng nguồn truy xuất | RQ7, answer metrics |
| Đối chiếu nguồn pháp luật trực tuyến | RQ14 |
| Làm rõ "accuracy 100%" là tác vụ nào | Nguyên tắc test, metric bắt buộc |
| Caching để giảm chi phí | RQ15 |

Tóm lại, các góp ý nên được đưa vào research theo 5 cụm ưu tiên: graph/quan hệ văn bản, hiệu lực pháp lý, metadata/query planning, multi-hop reasoning, và source verification/caching. Trong đó nên làm metadata/query planning và validity gold trước GraphRAG production, vì đây là nền cần để biết graph có thật sự cải thiện hay không.

---

## 14. Kết quả triển khai research hiện tại

Đã triển khai evaluator research cục bộ trong `research/retrieval_ablation.py`. Script này chạy trên 40 case hợp nhất từ retrieval gold, RAG answer gold, validity gold và multi-hop gold. Kết quả được lưu tại:

| File | Nội dung |
|---|---|
| `data/laws/eval/research/corpus_v1_research_ablation_report.json` | Kết quả chi tiết từng case/từng biến thể |
| `data/laws/eval/research/corpus_v1_research_ablation_summary.md` | Bảng metric tổng hợp |
| `data/laws/eval/research/corpus_v1_research_ablation_failures.md` | Case fail của biến thể thắng |
| `data/laws/eval/research/corpus_v1_research_ablation_cases.csv` | CSV để phân tích thêm |

Kết quả mới nhất:

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Avg latency |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.825 | 0.675 | 0.750 | 0.950 | 0.621 | 26.939 ms |
| `bm25_doc_topic_filter` | 0.900 | 0.725 | 0.808 | 0.925 | 0.652 | 5.665 ms |
| `bm25_query_expansion` | 0.800 | 0.700 | 0.742 | 0.950 | 0.574 | 33.056 ms |
| `bm25_safe_router` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 13.422 ms |

Kết luận hiện tại:

- `bm25_safe_router` là baseline local tốt nhất: tăng All Recall@10 từ 0.675 lên 0.775 và tăng MRR@10 từ 0.621 lên 0.654 so với BM25 baseline.
- Metadata filter đơn thuần giúp query single-hop nhưng làm mất supporting document ở multi-hop; vì vậy không nên bật filter cứng cho mọi query.
- Query expansion deterministic có ích hơn trên multi-hop, nhưng làm giảm retrieval gold single-hop; vì vậy chỉ nên dùng sau bước router.
- RRF giữa query gốc và query mở rộng không thắng baseline trong corpus hiện tại.
- Dense retrieval, vector DB, neural reranker, HyDE/LLM rewrite và GraphRAG/LightRAG chưa được kết luận production-ready trong lượt này vì cần thí nghiệm model/service riêng.

Các nhóm fail còn lại:

- `traffic_rules`: query định nghĩa/danh sách hay bị đẩy sang chunk cùng điều nhưng sai khoản.
- `validity_transition`: query về biểu mẫu/phôi còn tồn cần metadata hiệu lực/chuyển tiếp tốt hơn.
- `multi-hop`: câu hỏi cần cả Luật và Thông tư vẫn thiếu một phần supporting chunks, đặc biệt nhóm đăng ký xe và kiểm định khí thải.

Quyết định kỹ thuật sau research hiện tại:

- Dùng `bm25_safe_router` làm baseline regression cho v1.1.
- Chỉ đưa metadata pre-filter vào pipeline nếu có router/fallback bảo vệ multi-hop.
- Ưu tiên bước tiếp theo là dense/hybrid hoặc graph-guided retrieval cho nhóm multi-hop; không cần làm GraphRAG production trước khi chứng minh được cải thiện trên `multihop-gold-set.yaml`.

---

## 15. Kết quả Phase 3 embedding/vector/hybrid

Đã triển khai `traffic_eval/retrieval/embedding_vector_ablation.py` và notebook `notebooks/research/02_embedding_vector_ablation.ipynb`. Môi trường hiện tại có `numpy` và `scikit-learn`, chưa có `sentence-transformers`, nên lượt đầu chạy local vector baseline:

- `tfidf_char`.
- `lsa_char`.
- Hybrid `bm25_safe_router` + vector bằng RRF.

Kết quả chính:

| Variant | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|
| `bm25_safe_router` | 0.775 | 0.817 | 0.950 | 0.654 |
| `dense_tfidf_char` | 0.550 | 0.608 | 0.875 | 0.384 |
| `dense_lsa_char` | 0.475 | 0.504 | 0.838 | 0.398 |
| `hybrid_bm25_tfidf_char_safe_router` | 0.775 | 0.817 | 0.950 | 0.654 |
| `hybrid_bm25_lsa_char_safe_router` | 0.775 | 0.817 | 0.950 | 0.654 |

Kết luận Phase 3 hiện tại:

- Best overall vẫn là `bm25_safe_router`.
- Best Phase 3 candidate là `hybrid_bm25_tfidf_char_safe_router`, nhưng chỉ hòa metric và chậm hơn baseline.
- Gate Phase 3 chưa pass vì chưa vượt All Recall@10 và Mean Chunk Recall@10 của baseline.
- Chưa đưa vector/hybrid local vào default retriever.
- Bước tiếp theo nếu tiếp tục Phase 3 là cài và đo neural embedding thật như `intfloat/multilingual-e5-small`; nếu vẫn không cải thiện multi-hop thì chuyển sang reranker hoặc graph-guided retrieval.
