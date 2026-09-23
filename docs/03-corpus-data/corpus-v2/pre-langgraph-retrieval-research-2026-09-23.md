# Nghiên cứu cải thiện retrieval trước LangGraph

## Kết luận

Trước khi thêm LangGraph, nên hoàn thành một vòng cải thiện retriever độc lập.
LangGraph chỉ điều phối các retriever; nếu thay retriever và workflow cùng lúc sẽ
không biết phần nào tạo ra cải thiện hoặc regression.

Thứ tự khuyến nghị:

1. audit Gold và chia dev/holdout;
2. document/location lock deterministic;
3. Gemini legal query rewrite nhưng luôn giữ query gốc;
4. rebuild E5 trên corpus v2 rồi thử hybrid BM25 + E5;
5. structural parent/child expansion có điều kiện;
6. rerank top 30–50 xuống top 10;
7. thử summary routing như ablation cuối.

## Bằng chứng nội bộ

Corpus cũ 5.088 chunks từng có kết quả:

| Variant trên Gold 138 cũ | Any@10 | All@10 | Chunk recall@10 | MRR@10 |
|---|---:|---:|---:|---:|
| E5 full corpus | 92,03% | 66,67% | 80,18% | 0,7227 |
| BM25 + E5 RRF | 94,20% | 68,12% | 82,79% | 0,8071 |
| BM25 full + E5 RRF + structural anchor | 97,83% | 70,29% | 86,29% | 0,8375 |

Nguồn: `data/laws/workspace_v2/eval/gold_scale_150/retrieval_dev_138/README.md`.

Không được coi đây là kết quả của corpus hiện tại. Release mới có 5.612 chunks,
Gold và mapping chunk đã thay đổi; dense embeddings phải được build lại từ đúng
fingerprint corpus v2.

## Hướng 1 — audit benchmark trước khi tối ưu

- Xác nhận 16 Common Gold case đang thiếu evidence không bị sai `chunk_id`,
  `doc_id`, trang hoặc yêu cầu thừa evidence.
- Tách dev và sealed holdout. Không chỉnh rule trên toàn bộ 76 câu rồi dùng chính
  76 câu để kết luận.
- Báo đồng thời Any@10, All@10, mean chunk recall, doc recall, MRR và nDCG.
- Với câu cần hơn `k` evidence, All@k là bất khả thi; đánh giá coverage hoặc tăng
  `k` riêng cho analysis, không tăng context gửi generator một cách máy móc.

## Hướng 2 — document/location lock

Đây là thay đổi rẻ và có khả năng sửa trực tiếp nhiều lỗi hiện tại:

- resolve ký hiệu văn bản, tên luật, Điều/Khoản/Điểm;
- khóa `doc_id` khi query nêu rõ văn bản;
- khóa legal location khi parse chắc chắn;
- câu hiệu lực/chuyển tiếp tìm song song section nội dung và section hiệu lực;
- confidence thấp thì chạy full-corpus, không khóa đoán mò.

Không cần model, gần như không tăng RAM/latency.

## Hướng 3 — legal query rewriting

GuRE cho legal passage retrieval cho thấy generative query rewriting giảm
vocabulary mismatch và cải thiện nhiều retriever khác nhau. Trong thí nghiệm của
paper, BM25 + GuRE tăng Recall@10 từ 28,19 lên 62,20 trên split 10K; con số không
chuyển trực tiếp sang corpus Việt Nam nhưng cho thấy rewrite đáng thử.

Thiết kế an toàn cho dự án:

- Gemini chỉ sinh một truy vấn pháp lý chuẩn hóa và các thuật ngữ đồng nghĩa;
- không được thêm số tiền, ngưỡng, Điều/Khoản hoặc kết luận không có trong query;
- retrieve cả query gốc và query rewrite;
- fusion bằng RRF để rewrite sai không xóa kết quả query gốc;
- JSON schema cố định, timeout ngắn, cache theo query hash;
- rewrite lỗi hoặc confidence thấp thì bỏ nhánh rewrite.

Nguồn: <https://aclanthology.org/2025.nllp-1.31/>.

## Hướng 4 — hybrid BM25 + dense

Hai tầng tín hiệu bổ sung nhau:

- BM25 giữ số hiệu, thuật ngữ pháp lý và exact match;
- dense retrieval bắt cách nói tự nhiên, không dấu và vocabulary mismatch;
- RRF tránh phải chuẩn hóa hai thang điểm khác nhau.

Nghiên cứu regulatory RAG dùng BGE-M3 + reranker đạt Recall@10 0,79 và MAP@10
0,66; hệ thống Vietnamese legal retrieval VLSP 2025 cũng dùng BM25 + BGE-M3 rồi
cross-encoder rerank.

Nguồn:

- <https://aclanthology.org/2025.regnlp-1.14.pdf>
- <https://aclanthology.org/2025.vlsp-1.20.pdf>
- <https://arxiv.org/abs/2402.03216>

### Lựa chọn theo tài nguyên

| Phương án | Chất lượng kỳ vọng | VPS 2 GB |
|---|---|---|
| multilingual-e5-base hiện có | Đã có bằng chứng nội bộ tốt | Borderline nếu giữ model resident |
| multilingual-e5-small | Nhẹ hơn, cần benchmark lại | Khả thi hơn |
| BGE-M3 | Mạnh, hỗ trợ Việt + sparse/dense | Không nên chạy resident trên VPS 2 GB |
| Embedding API | Không tốn RAM VPS | Phụ thuộc mạng, quota và chi phí |

Document embedding được tạo offline. Tuy nhiên query vẫn phải được encode bằng
cùng model ở runtime; không được giả định chỉ upload vector là đủ. Vì vậy thử
E5-small/base trên máy local trước, sau đó đo RSS thực trên VPS.

## Hướng 5 — structural parent/child retrieval

Các câu “bao gồm đầy đủ”, “đồng thời”, “ngoại lệ” thường trúng heading hoặc một
khoản nhưng thiếu các khoản con. Sau first-stage retrieval:

- nếu trúng parent Điều và query yêu cầu liệt kê, thêm direct children;
- nếu trúng một điểm có câu dẫn ở khoản, thêm parent;
- amendment/transition chỉ nối qua quan hệ đã xác minh;
- giới hạn số slot structural, không mở rộng neighbor toàn corpus.

Nội bộ từng cho thấy structural anchor tăng Any@10 96,38% → 97,83% và chunk
recall 85,21% → 86,29% trên Gold cũ. Graph expansion rộng trước đây lại làm giảm
All Recall, vì vậy chỉ dùng expansion có điều kiện.

## Hướng 6 — reranking

Pipeline nghiên cứu phổ biến là retrieve top 50 rồi rerank top 10. Nhưng với VPS
hiện tại:

- cross-encoder BGE reranker resident có thể vượt ngân sách RAM;
- Gemini rerank top 30 từng cặp sẽ chậm và tốn request;
- lựa chọn đầu tiên là feature reranker nhẹ: BM25 rank, dense rank, explicit-doc,
  legal-location, facet coverage, validity và duplicate penalty;
- chỉ thử cross-encoder/API rerank nếu hybrid tăng recall nhưng MRR/precision giảm.

Không áp dụng threshold `0.99` từ paper trực tiếp; score của reranker không được
calibrate giống nhau giữa mô hình và corpus.

## Hướng 7 — Summary-Augmented Chunking

Legal corpora có nhiều văn bản gần giống nhau dễ bị Document-Level Retrieval
Mismatch. Nghiên cứu SAC cho thấy prefix/tín hiệu summary cấp văn bản làm giảm
chọn nhầm document và cải thiện text-level precision/recall.

Trong dự án, `enriched_text_lite` từng làm nhóm phí kém hơn `text_only`, nên không
nối summary trực tiếp vào text chính. Tạo index document-summary riêng, dùng để
route/boost nhẹ rồi ablation.

Nguồn: <https://aclanthology.org/2025.nllp-1.3/>.

## Những hướng chưa ưu tiên

- **SPLADE:** có bằng chứng mạnh trên BEIR nhưng thêm model/index và chưa có bằng
  chứng trực tiếp cho corpus Việt nhỏ; thử sau hybrid E5.
- **BGE-M3 resident trên VPS:** chất lượng hấp dẫn nhưng không hợp RAM 2 GB.
- **Knowledge graph toàn corpus:** phase graph expansion nội bộ đã regression;
  chỉ giữ quan hệ pháp lý xác minh cho structural completion.
- **Fine-tune retriever/reranker ngay:** Gold hiện quá nhỏ, dễ overfit.
- **LLM rerank tất cả candidate:** latency, quota và khó tái lập.

## Ma trận ablation cần chạy

Giữ cùng corpus fingerprint, Gold split và `top_k=10`:

1. `B0`: `bm25_text_normalized`.
2. `B1`: B0 + document/location lock.
3. `B2`: B1 + original/rewrite RRF.
4. `B3`: B1 + BM25/E5 RRF.
5. `B4`: B1 + rewrite + BM25/E5 RRF.
6. `B5`: B4 + structural parent/child.
7. `B6`: B5 + lightweight feature reranker.
8. `B7`: B6 + summary routing, chỉ như ablation.

Mỗi variant phải báo:

- Common Gold: Any/All/chunk/doc recall, MRR, nDCG, p50/p95;
- fee/inspection 24: bắt buộc 24/24;
- regression/fixed case IDs;
- RAM cold/warm, index size và latency trên VPS;
- answer/citation gate cho variant thắng retrieval.

## Gate trước LangGraph

Chốt retriever candidate khi:

- Common All Recall@10 `>= 0.85`;
- mean chunk recall@10 `>= 0.88`;
- MRR@10 `>= 0.70`;
- fee/inspection giữ `24/24`;
- sealed holdout không regression;
- RSS tổng phù hợp VPS 2 GB;
- fallback deterministic và index version khớp corpus fingerprint.

Sau đó LangGraph chỉ điều phối các primitive đã thắng: planner, route, retrieve,
coverage check, retry và verifier.
