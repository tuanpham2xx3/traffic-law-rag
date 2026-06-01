# Tổng hợp khái niệm từ `docs/`

Bảng dưới đây tổng hợp các khái niệm cần nắm khi triển khai **Traffic-RAG** (theo các tài liệu trong thư mục `docs/`).

| Khái niệm cần tìm hiểu | Vai trò kiến thức đó trong dự án |
|---|---|
| Traffic-RAG | Mục tiêu sản phẩm: trợ lý AI trả lời về **pháp luật GTĐB VN** dựa trên corpus nội bộ, ưu tiên trích dẫn chuẩn và giảm ảo giác. |
| In-scope / Out-of-scope | Xác định câu hỏi nào được phép trả lời từ corpus; những gì ngoài phạm vi thì **refuse**/chuyển hướng để tránh trả lời sai luật. |
| Refusal “có kiểm soát” | Cơ chế từ chối có lý do khi thiếu căn cứ trong chunk/corpus; giúp chống ảo giác và giữ tính “pháp lý”. |
| Chống ảo giác (hallucination) | Nguyên tắc bắt buộc: **không bịa số** (mức phạt/điểm/tước GPLX…) nếu ngữ cảnh không có; quyết định thiết kế ảnh hưởng prompt, tool, và calculator. |
| Multi-intent (đa ý) & decomposition | Tách câu hỏi thành nhiều ý con; mỗi ý trả lời kèm trích dẫn hoặc đánh dấu “không có trong v1” để tăng độ tin cậy. |
| Cross-reference (tham chiếu chéo) | Khi điều khoản A dẫn chiếu B: retrieval/lookup bổ sung B (có **giới hạn độ sâu**) để câu trả lời đủ căn cứ. |
| Routing (định tuyến) | Phân luồng: legal Q&A / chit-chat / web / out-of-scope; giảm chi phí và tránh trộn nguồn “không quy phạm” vào trả lời pháp luật. |
| Router + specialized engines | Kiến trúc tách “engine” theo intent (penalty/rules/procedures/registry/…) để dùng filter/prompt/logic riêng, tăng chính xác. |
| Corpus lõi v1 | Tập nhỏ đã lược bớt còn 8 file PDF trong manifest hiện tại, ưu tiên ingest/index trước để kiểm soát chất lượng; là “baseline” cho metric và regression. |
| Mở rộng v2 theo topic | Chiến lược tăng corpus theo chủ đề sau khi v1 ổn định; tránh mở rộng sớm làm nhiễu retrieval và khó kiểm soát chất lượng. |
| `doc_id` | Mã định danh ổn định (ASCII) để filter/index/metadata; là khóa chính cho routing, retrieval, và trích dẫn. |
| `official_symbol` | Số/ký hiệu văn bản (vd `168/2024/NĐ-CP`) để hiển thị và ràng buộc trích dẫn pháp lý chính xác. |
| `doc_role` | Vai trò văn bản (luật/nđ xử phạt/tt thủ tục/qcvn…): dùng cho routing, ưu tiên retrieval, và giảm “lẫn loại” khi trả lời. |
| `implements_laws[]` (hoặc `parent_law[]`) | Liên kết dưới luật → luật mẹ; quan trọng cho cross-ref và cho trường hợp văn bản hướng dẫn **nhiều luật** (vd NĐ 165). |
| Topic taxonomy (`topics[]`) | Gán văn bản/chunk vào 8–12 chủ đề; hỗ trợ router và giới hạn không gian tìm kiếm khi hybrid retrieval. |
| Glossary/abbrev (bảng viết tắt) | Chuẩn hóa viết tắt (CSGT, GPLX, VPHC…); hỗ trợ hiển thị, query expansion, và giảm sai hiểu thuật ngữ. |
| Niên độ corpus & hiệu lực | Nắm “thời điểm áp dụng” (2024–2025) + metadata hiệu lực để tránh trích nhầm văn bản ngoài niên độ hoặc hết hiệu lực. |
| Metadata hiệu lực (`status`, `effective_date`, `version_date`, `effective_date_verified`) | Trường dữ liệu nền để filter/hiển thị/kiểm soát truy xuất; bắt buộc để sau này xử lý sửa đổi/bãi bỏ. |
| Data ingestion (offline, idempotent) | Pipeline chuẩn hóa PDF → Markdown/JSON chạy lại được; là bước nền trước chunking/embedding để ổn định dữ liệu. |
| Manifest corpus (`corpus_v1_manifest`) | “Nguồn sự thật” liệt kê PDF + metadata tối thiểu; giúp ingest có kiểm soát, tái lập, và chạy theo lô. |
| `pdfplumber` | Thư viện trọng tâm để trích text/bảng từ PDF; quyết định kỹ thuật ảnh hưởng chất lượng Markdown đầu ra. |
| Xử lý bảng (bbox exclude + render Markdown table) | Tránh duplicate text bảng và tăng khả năng truy xuất “mức phạt/bảng biểu” chính xác trong RAG. |
| Làm sạch văn bản (`clean_text`) | NFC Unicode, loại header/footer/page number, merge dòng gãy… để chunker và retrieval hoạt động đúng. |
| Chuẩn hóa Unicode (NFC) | Giảm lỗi so khớp/regex và lỗi embedding do ký tự tổ hợp; bắt buộc trong pipeline làm sạch. |
| Format headings theo cấu trúc pháp luật | Giữ cấu trúc Chương/Điều/Khoản/Điểm (hoặc Mục/Bảng/Phụ lục) để chunking và location-first lookup bám “địa chỉ”. |
| Chunking phân cấp (hierarchical) | Tách theo Điều→Khoản→Điểm với ngưỡng độ dài; giúp trích dẫn đúng cấp và tối ưu retrieval. |
| `article_path` | Biểu diễn chuẩn hóa “địa chỉ” (Điều/Khoản/Điểm…); là chìa khóa cho location-first và citation sanitation. |
| Location-first retrieval | Nếu user nêu trích dẫn (Điều/Khoản/Điểm…): ưu tiên parse+lookup theo cấu trúc, chỉ fallback similarity khi thất bại. |
| Hybrid retrieval (Dense + Sparse) | Kết hợp vector search và BM25 để xử lý cả truy vấn ngữ nghĩa lẫn truy vấn “từ khóa”. |
| BM25 (sparse) | Bắt tốt truy vấn theo cụm từ/thuật ngữ; giảm rớt các câu hỏi “từ khóa luật” (vd “nồng độ cồn”, “vượt đèn đỏ”). |
| Embedding model (đa ngôn ngữ/tiếng Việt) | Nền cho dense retrieval; ảnh hưởng trực tiếp đến recall khi user diễn đạt tự nhiên tiếng Việt. |
| Vector DB có metadata filter (vd Qdrant) | Cho phép filter theo `doc_id`, `doc_role`, `status`, `topics`… để tăng chính xác và giảm nhiễu. |
| RRF (Reciprocal Rank Fusion) | Hợp nhất kết quả dense+sparse mà không phụ thuộc thang điểm khác nhau; cải thiện ổn định retrieval. |
| Sibling enrichment | Kéo thêm “đoạn kề” (± khoản/điểm) để đủ ngữ cảnh cho điều khoản liệt kê dài. |
| Query rewrite (giới hạn) | Hạn chế rewrite ở turn đầu để không làm hại retrieval; chỉ “standalone hóa” khi có history. |
| Generation output schema (structured output) | Chuẩn hóa output (`answer_markdown`, `citations[]`, `sub_answers[]`, `refusal...`) để UI/consumer không phụ thuộc engine. |
| Citation sanitation | Loại trích dẫn “không khớp” metadata chunk trong context; chặn citation ảo/hallucinated citation. |
| Rule-based calculator (penalty/points/suspension/measure) | Ráp kết quả “có số” một cách deterministic từ điều khoản đã truy xuất; LLM chỉ diễn giải, không tự suy ra số. |
| Gold dataset (v1) | Tập câu hỏi chuẩn (25–50+) để đo chất lượng retrieval/citation/refusal; làm chuẩn hồi quy khi mở rộng. |
| Retrieval metrics (Recall@K, MRR) | Đo hiệu quả truy xuất; dùng để “gate” khi thay đổi chunking/embedding/index. |
| Citation metrics (Cit-P/Cit-R) | Đo đúng/sót trích dẫn; quan trọng nhất với bài toán pháp luật vì “trả lời đúng nhưng cite sai” vẫn lỗi. |
| Refusal rate (gắn với Cit-R) | Đo kỷ luật từ chối; dùng cùng Cit-R để tránh “trả lời bừa” chỉ để giảm refusal. |
| Regression gate (CI) | Chặn suy giảm chất lượng khi thay đổi pipeline; đảm bảo v1 ổn định trước khi mở rộng v2. |
| Observability / tracing | Theo dõi token/latency theo engine/node; quản lý cost center (legal_rag) và tối ưu top_k/cross-ref. |

## Bổ sung khái niệm AI / Computer Science / Frameworks (liên quan trực tiếp Traffic-RAG)

| Khái niệm cần tìm hiểu | Vai trò kiến thức đó trong dự án |
|---|---|
| LLM (Large Language Model) | Thành phần sinh câu trả lời; cần thiết kế prompt + output schema để **không bịa** và bám ngữ cảnh pháp luật. |
| Prompting (system/user/instructions) | Ràng buộc hành vi (trích dẫn, refusal, format multi-intent); là “hàng rào” chính chống ảo giác khi generate. |
| Structured output / JSON schema | Ép mô hình trả về cấu trúc (`answer`, `citations[]`, `refusal...`) để downstream kiểm tra và hiển thị ổn định. |
| Hallucination control | Tập nguyên tắc + kỹ thuật (refusal, citation sanitation, deterministic calculator) để ngăn “bịa số/bịa điều”. |
| RAG (Retrieval-Augmented Generation) | Kiến trúc lõi: truy xuất đoạn luật liên quan rồi mới trả lời; bắt buộc với bài toán pháp luật cần dẫn chiếu. |
| Context window / token budget | Giới hạn độ dài ngữ cảnh; ảnh hưởng top_k, cross-ref depth, sibling enrichment và chi phí/độ trễ. |
| Text embedding | Biểu diễn văn bản thành vector cho dense retrieval; quyết định khả năng tìm đúng khi query tiếng Việt đa dạng. |
| Embedding model (ví dụ multilingual-e5) | Lựa chọn model ảnh hưởng recall; đặc biệt quan trọng vì corpus tiếng Việt + truy vấn tự nhiên. |
| Vector similarity search (ANN) | Cơ chế tìm gần đúng nhanh (HNSW/IVF…); ảnh hưởng latency và chất lượng truy xuất. |
| Vector database (Qdrant/FAISS/pgvector) | Lưu vector + metadata filter; chọn giải pháp quyết định khả năng filter theo `doc_id`, `status`, `topics`. |
| Sparse retrieval (BM25) | Bắt truy vấn theo từ khóa/thuật ngữ pháp luật; bổ sung cho embedding khi query rất “keyword”. |
| Hybrid retrieval + fusion (RRF) | Kết hợp dense+sparse ổn định; giảm trường hợp một kênh truy xuất “lệch” làm rớt kết quả đúng. |
| Reranking (cross-encoder / LLM rerank) | Sắp xếp lại top candidates để tăng precision của context đưa vào LLM (nhất là câu hỏi mơ hồ). |
| Query understanding / intent classification | Nền cho router: xác định legal vs chit-chat vs web; chọn engine & filter đúng để giảm nhiễu. |
| Named Entity / pattern extraction (regex/NLP) | Dùng cho **location-first**: bắt “Điều/Khoản/Điểm”, số hiệu văn bản, năm, cơ quan ban hành. |
| Information extraction (IE) | Trích các trường “có số” (mức phạt, điểm trừ…) từ đoạn luật để đưa vào calculator hoặc kiểm tra ràng buộc. |
| Deterministic rules engine | Thực thi logic tính phạt/điểm/tước một cách chắc chắn; giảm phụ thuộc LLM ở phần nhạy cảm “có số”. |
| Data modeling (schema/metadata) | Thiết kế `doc_id`, `official_symbol`, `article_path`, `topics`… để lookup/citation/filter chạy ổn định. |
| Indexing strategy | Quyết định cách chia index theo corpus v1/v2, theo topic/role, và cách tái index khi thêm văn bản mới. |
| Chunking / splitting | Kỹ thuật chia văn bản theo cấu trúc pháp lý; ảnh hưởng trực tiếp chất lượng trích dẫn và retrieval. |
| Overlap / sibling context | Bổ sung đoạn kề để đủ ngữ cảnh; giảm “cắt cụt” dẫn đến hiểu sai điều khoản. |
| Deduplication / hashing | Tránh chunk trùng (bảng/footers/đoạn lặp) để giảm nhiễu retrieval và tiết kiệm chi phí index. |
| Evaluation (offline) | Đo chất lượng trước khi deploy: retrieval metrics, citation metrics, refusal behavior, regression gate. |
| IR metrics (Recall@K, MRR, nDCG) | Định lượng hiệu quả truy xuất; dùng để so sánh embedding/chunking/hybrid/rerank. |
| LLM-as-a-judge (RAGAS-lite, rubric) | Chấm chất lượng trả lời/citation theo rubric khi có ngân sách; cần dùng có kiểm soát để tránh bias. |
| Regression testing | Bảo vệ chất lượng khi thay đổi ingestion/chunking/index/prompt; tránh “trôi” sau mỗi lần mở rộng. |
| Caching | Giảm latency/cost cho các truy vấn lặp; đặc biệt hữu ích với lookup location-first và câu hỏi phổ biến. |
| Observability (logs/traces/metrics) | Theo dõi router quyết định gì, retrieve gì, token/latency ra sao để tối ưu và debug sai lệch. |
| Privacy / data governance | Quy tắc xử lý dữ liệu người dùng và corpus; quan trọng nếu sau này có web/tool hoặc log hội thoại. |
| Framework orchestration (LangChain/LlamaIndex) | (Tuỳ chọn) giúp ráp router, retrieval, tool calling, tracing; cần cân nhắc độ phức tạp vs tự code pipeline. |
| Python ecosystem | Nền triển khai ingestion + backend; cần nắm packaging, CLI, pytest để pipeline ổn định và tái lập. |
| FastAPI (hoặc Flask) | (Nếu làm API) phục vụ endpoint Q&A, ingest status, healthcheck; đóng vai trò “service layer”. |
| Pydantic | Định nghĩa schema input/output + validation (citations, refusal, engine result) để giảm lỗi runtime. |
| Qdrant client / SDK | (Nếu dùng Qdrant) thao tác collection, upsert, filter query; cốt lõi cho retrieval layer. |
| HuggingFace Transformers/Sentence-Transformers | Tải/chạy embedding model hoặc reranker; hỗ trợ fine-tuning nếu mở rộng sau này. |

