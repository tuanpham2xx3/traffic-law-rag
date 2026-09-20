# Khung nghiên cứu và trình bày đồ án Legal RAG giao thông v2

Ngày rà soát nguồn: 2026-09-21  
Phạm vi: `GP-corpus-clean-v2` — chatbot hỏi đáp pháp luật giao thông đường bộ tiếng Việt, triển khai demo trên VPS 2 vCPU / 2 GB RAM / 40 GB đĩa.

## 1. Cách đọc tài liệu

Tài liệu dùng ba nhãn để không trộn kết quả nghiên cứu bên ngoài với kết luận của dự án:

- **[Bằng chứng]**: kết luận hoặc phương pháp được nguồn sơ cấp/nguồn chính thức hỗ trợ.
- **[Số liệu nội bộ]**: số liệu đã có trong artifact của `GP-corpus-clean-v2`; chỉ đúng với snapshot, Gold và cấu hình tương ứng.
- **[Đề xuất]**: suy luận hoặc thiết kế được khuyến nghị cho đồ án; phải kiểm chứng bằng thí nghiệm của dự án trước khi viết thành kết luận.

Nguyên tắc quan trọng nhất: paper cung cấp giả thuyết và cách đo, không thay thế thực nghiệm trên corpus pháp luật Việt Nam của đề tài.

## 2. Định vị đề tài như một nghiên cứu khoa học

### 2.1 Tên đề tài đề xuất

> Xây dựng và đánh giá hệ thống hỏi đáp pháp luật giao thông đường bộ tiếng Việt dựa trên Retrieval-Augmented Generation có truy xuất nguồn và phù hợp tài nguyên triển khai hạn chế.

### 2.2 Đối tượng, phạm vi và đóng góp

**Đối tượng nghiên cứu:** pipeline Legal RAG gồm xây dựng corpus, chunking theo cấu trúc pháp lý, truy hồi căn cứ, đóng gói bằng chứng, sinh câu trả lời có citation, từ chối khi thiếu bằng chứng và vận hành trên hạ tầng hạn chế.

**Phạm vi thực nghiệm:** các văn bản pháp luật giao thông đường bộ có trong corpus v2; không suy rộng sang toàn bộ pháp luật Việt Nam, tư vấn luật chuyên nghiệp hoặc mọi phiên bản văn bản theo thời gian.

**Đóng góp nên tuyên bố:**

1. Một pipeline corpus pháp luật có provenance tới PDF/trang và có quy tắc xử lý OCR, bảng, phụ lục/form.
2. Một bộ Gold tiếng Việt có câu hỏi, required facts, expected citations, answerability và phân tầng trường hợp.
3. Một đánh giá tách riêng retrieval, answer/citation, abstention và hiệu năng hệ thống.
4. Một lựa chọn kiến trúc dựa trên ablation và ràng buộc thật của VPS 2C/2GB/40GB.

Không nên mô tả đóng góp là “dùng Gemini để trả lời luật”. Giá trị nghiên cứu nằm ở quy trình kiểm chứng, provenance, thiết kế thí nghiệm và phân tích trade-off.

### 2.3 Phương pháp nghiên cứu tổng thể

**[Bằng chứng]** Design Science Research xem việc tạo và đánh giá một artifact công nghệ là một hướng nghiên cứu hợp lệ trong hệ thống thông tin; trọng tâm là chu trình xây dựng–đánh giá và giá trị giải quyết vấn đề ([Hevner et al., 2004](https://doi.org/10.2307/25148625)).

**[Đề xuất]** Trình bày đồ án như một nghiên cứu Design Science kết hợp thực nghiệm định lượng:

1. Xác định vấn đề thực tiễn: tra cứu luật giao thông khó, văn bản dài/có sửa đổi, câu trả lời LLM có nguy cơ không có căn cứ.
2. Xây artifact: corpus v2 + retriever + evidence packer + generator + source verifier + FE/BE.
3. Đặt giả thuyết có thể bác bỏ.
4. So sánh baseline/candidate trên cùng tập dữ liệu và giao thức.
5. Đánh giá cả chất lượng lẫn chi phí, độ trễ và tài nguyên.
6. Phân tích lỗi, giới hạn và khả năng khái quát.

## 3. Cơ sở khoa học rút ra từ nguồn

| Kết luận từ nguồn | Bằng chứng | Ý nghĩa cho GP v2 |
| --- | --- | --- |
| RAG kết hợp bộ nhớ tham số của mô hình sinh với bộ nhớ ngoài có thể cập nhật và truy xuất nguồn. | [Lewis et al., NeurIPS 2020](https://proceedings.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html) | Phải đánh giá retriever và provenance, không chỉ chấm câu trả lời cuối. |
| Dense retrieval có thể vượt BM25 trong một số thiết lập QA, nhưng kết quả phụ thuộc dữ liệu/huấn luyện. | [Karpukhin et al., EMNLP 2020](https://doi.org/10.18653/v1/2020.emnlp-main.550) | E5/dense là candidate cần benchmark, không mặc định tốt hơn BM25. |
| Trên benchmark đa miền, BM25 vẫn là baseline zero-shot mạnh; reranking/late interaction thường tốt nhưng tốn tính toán hơn. | [BEIR, NeurIPS 2021](https://datasets-benchmarks-proceedings.neurips.cc/paper/2021/hash/65b9eea6e1cc6bb9f0cd2a47751a186f-Abstract-round2.html) | Giữ BM25 làm baseline bắt buộc và đo trade-off chất lượng–tài nguyên. |
| Không có embedding nào thống trị mọi task; benchmark cần bao phủ nhiều task và có đo tốc độ/bộ nhớ. | [MTEB, EACL 2023](https://doi.org/10.18653/v1/2023.eacl-main.148) | Không chọn embedding chỉ từ leaderboard; phải thử trên Gold tiếng Việt của dự án. |
| Benchmark knowledge-intensive cần chấm cả output lẫn provenance. | [KILT, NAACL 2021](https://doi.org/10.18653/v1/2021.naacl-main.200) | Citation đúng phải là điều kiện độc lập, không gộp vào điểm văn phong. |
| Nghĩa của điều luật phụ thuộc cấu trúc/topology và thông tin bổ trợ trong văn bản. | [Finding the Law, EACL 2023](https://doi.org/10.18653/v1/2023.eacl-main.203) | Có cơ sở để thử parent/child expansion, metadata Điều–Khoản–Điểm và quan hệ văn bản. |
| Legal retrieval nên lấy đoạn bằng chứng nhỏ, chính xác, thay vì chỉ đúng tài liệu hoặc trả context dài thiếu tập trung. | [LegalBench-RAG](https://doi.org/10.48550/arXiv.2408.10343) | Gold cần trỏ tới chunk/span tối thiểu và trang PDF, không chỉ `doc_id`. |
| Đánh giá RAG phải tách context relevance, answer faithfulness và answer relevance. | [RAGAS, EACL 2024](https://doi.org/10.18653/v1/2024.eacl-demo.16); [ARES, NAACL 2024](https://doi.org/10.18653/v1/2024.naacl-long.20) | Báo cáo nhiều metric theo tầng; không dùng một điểm “accuracy” chung. |
| ARES vẫn dùng một tập nhỏ có nhãn người để hiệu chỉnh đánh giá tự động và cung cấp khoảng tin cậy. | [ARES, NAACL 2024](https://doi.org/10.18653/v1/2024.naacl-long.20) | Gemini judge chỉ là trợ lý; cần mẫu người duyệt và không coi judge là ground truth. |
| Benchmark không thống nhất cấu hình làm khó so sánh và khó biết thành phần nào tạo ra cải thiện. | [BERGEN, EMNLP 2024](https://doi.org/10.18653/v1/2024.findings-emnlp.449) | Mọi ablation phải dùng cùng corpus, Gold, top-k, seed và evaluator. |
| Groundedness pháp lý có thể đo tự động nhưng phương pháp tốt nhất trong benchmark được báo cáo vẫn không hoàn hảo (macro-F1 0,8). | [Trautmann et al., NLLP 2024](https://doi.org/10.18653/v1/2024.nllp-1.14) | Không tuyên bố “100% không hallucination” chỉ từ LLM judge; giữ kiểm tra citation deterministic và review lỗi. |
| Mô hình có thể dùng kém thông tin nằm giữa context dài. | [Lost in the Middle, TACL 2024](https://doi.org/10.1162/tacl_a_00638) | Evidence packing có chọn lọc và thứ tự bằng chứng hợp lý tốt hơn tăng context mù quáng. |
| Benchmark bị lộ vào quá trình phát triển có thể làm phóng đại hiệu năng. | [Sainz et al., Findings EMNLP 2023](https://doi.org/10.18653/v1/2023.findings-emnlp.722) | Tách dev và sealed holdout; không tiếp tục sửa hệ thống sau khi xem lỗi holdout rồi vẫn gọi đó là holdout. |
| Kiểm định thống kê phải phù hợp task, thiết lập và metric; kết quả thực nghiệm có thể do ngẫu nhiên. | [Dror et al., ACL 2018](https://doi.org/10.18653/v1/P18-1128) | Báo chênh lệch kèm bootstrap CI/paired test, không chỉ hơn nhau vài phần trăm. |
| Nghiên cứu NLP cần báo dữ liệu, code/model, setup, phân tích và khả năng tái lập. | [Ulmer et al., Findings EMNLP 2022](https://doi.org/10.18653/v1/2022.findings-emnlp.196); [ACL Responsible Research Checklist](https://ethics.aclweb.org/roles/researchers/) | Mỗi bảng kết quả phải truy ngược được commit, checksum, model, command và artifact. |
| Confabulation và citation giả là rủi ro quan trọng trong hệ thống sinh, nhất là quyết định có hậu quả. | [NIST AI 600-1](https://doi.org/10.6028/NIST.AI.600-1) | Hệ thống phải fail-closed khi thiếu căn cứ, cảnh báo phạm vi và có log để kiểm tra. |

## 4. Câu hỏi nghiên cứu và giả thuyết

### RQ1 — Chất lượng corpus

**Câu hỏi:** Làm sạch OCR, giữ provenance và chunk theo Điều–Khoản–Điểm ảnh hưởng thế nào đến khả năng tìm đúng căn cứ pháp lý?

**Giả thuyết H1:** Corpus v2 có cấu trúc và provenance đạt Recall@10/MRR@10 cao hơn corpus/flat chunk baseline, đồng thời giảm citation không resolve được.

**Thiết kế:** cùng retriever BM25, cùng Gold, chỉ thay corpus/chunking. Báo thêm số chunk, độ dài chunk, tỷ lệ chunk có PDF/trang hợp lệ và lỗi OCR theo mẫu kiểm tra.

### RQ2 — Retriever phù hợp miền và tài nguyên

**Câu hỏi:** BM25, dense multilingual E5 và hybrid/structural retrieval khác nhau thế nào về recall, ranking, latency và RAM?

**Giả thuyết H2:** Hybrid có thể tăng recall trên dev nhưng chưa chắc là lựa chọn tối ưu khi tính P95, peak RSS và ràng buộc 2 GB RAM.

**Thiết kế:** BM25 là baseline; so BM25 full/safe, E5, RRF, structural anchor, parent→children theo ablation từng thành phần.

### RQ3 — Grounded answer

**Câu hỏi:** Evidence packing có cấu trúc và source verification ảnh hưởng thế nào đến độ đầy đủ, faithfulness và citation correctness của câu trả lời?

**Giả thuyết H3:** Evidence pack theo cụm Điều/Khoản/Điểm tăng required-fact coverage mà không giảm citation faithfulness so với chỉ đưa top-k thô.

**Thiết kế:** khóa retriever và model; so top-k raw với evidence packing. Chấm required facts, supported claims, expected citation hit và lỗi claim–citation.

### RQ4 — An toàn khi thiếu dữ kiện và hội thoại nhiều lượt

**Câu hỏi:** Hệ thống có trả lời khung chung hữu ích, hỏi lại có chọn lọc và từ chối đúng khi thiếu bằng chứng hay ngoài phạm vi không?

**Giả thuyết H4:** Chính sách “trả lời chung trước, chỉ hỏi một biến quyết định khi cần” giảm over-clarification mà không tăng decisive unsupported claims.

**Thiết kế:** tách answerable, insufficient-context, out-of-scope, prompt injection và multi-turn follow-up; không trộn chúng vào retrieval recall.

### RQ5 — Khả năng triển khai

**Câu hỏi:** Cấu hình nào tạo điểm Pareto tốt nhất giữa chất lượng, độ trễ, tính ổn định và tài nguyên trên VPS 2C/2GB/40GB?

**Giả thuyết H5:** Một API worker + lexical/structural index read-only + gọi model ngoài là cấu hình demo khả thi hơn load embedding model tại VPS.

**Thiết kế:** benchmark cold/warm, tuần tự và burst; đo TTFT, total latency, throughput, lỗi, 429, RSS, CPU và disk. Đây là giả thuyết triển khai, không phải định luật chung.

## 5. Mô tả corpus theo chuẩn có thể tái lập

### 5.1 Sơ đồ pipeline nên đưa vào luận văn

```text
PDF gốc + checksum
        ↓
Phân loại trang: text / scan / bảng / phụ lục-form
        ↓
Extract/OCR → làm sạch deterministic → AI hỗ trợ rà soát
        ↓                              ↓
Correction ledger                 review thủ công mẫu/risk
        ↓
Chuẩn hóa cấu trúc văn bản và quan hệ Điều–Khoản–Điểm
        ↓
Chunk + metadata + source_page + source_pdf_url + content hash
        ↓
Normative index / appendix-form index tách biệt
        ↓
Corpus release có manifest và checksum
```

### 5.2 Những số phải báo

**[Số liệu nội bộ hiện có]** Snapshot nghiên cứu hiện ghi nhận 14 PDF/719 trang được audit, 13 văn bản quy phạm, 5.088 chunks và 395 table facts đã duyệt. Trước khi nộp luận văn phải sinh lại bảng từ manifest của release cuối, không chép tay từ ghi chú này.

| Nhóm | Số liệu cần xuất |
| --- | --- |
| Nguồn | số PDF, văn bản, trang; cơ quan ban hành; loại văn bản; mốc hiệu lực |
| Extraction | số trang text/OCR; engine; phiên bản; cấu hình; confidence nếu có |
| Cleaning | số correction theo loại; số risk giữ nguyên; số trang rỗng thật |
| Cấu trúc | số Chương/Mục/Điều/Khoản/Điểm; số bảng; số phụ lục/form |
| Chunk | số chunk; min/median/P95/max tokens; overlap; tỷ lệ có provenance hợp lệ |
| Quan hệ | số parent/child, amendment, repeal, guidance; tỷ lệ đã xác minh thủ công |
| Release | commit, checksum corpus, checksum PDF, ngày build, command và môi trường |

### 5.3 Quy tắc mô tả đúng

- Gọi corpus là “candidate đã kiểm soát provenance”, không gọi “sạch tuyệt đối”.
- Tách quy tắc làm sạch deterministic khỏi correction do AI đề xuất.
- Với correction AI, lưu before/after, trang, lý do, model và quyết định người duyệt.
- Phụ lục biểu mẫu không bị coi là điều khoản quy phạm; nếu giữ để tra cứu thì gắn `content_role` riêng và benchmark riêng.
- Quan hệ sửa đổi/bãi bỏ chỉ được dùng để trả lời theo thời điểm khi ngày hiệu lực và đích sửa đổi đã được xác minh.

## 6. Thiết kế Gold, dev và sealed holdout

### 6.1 Đơn vị Gold tối thiểu

Mỗi case nên có:

```yaml
id: stable_case_id
question: "..."
conversation_context: []
answerability: answerable | insufficient_context | out_of_scope
intent: penalty | procedure | definition | document_lookup | ...
vehicle: motorcycle | car | general | null
difficulty: easy | medium | hard
reasoning_type: single_hop | enumeration | multi_hop | temporal | amendment
required_facts:
  - "..."
expected_citations:
  - doc_id: "..."
    legal_location: "Điều ... Khoản ... Điểm ..."
    source_page: 0
forbidden_or_risky_claims:
  - "..."
review:
  status: approved
  evidence_checked_against_pdf: true
```

**[Bằng chứng]** LegalBench được xây với sự tham gia của chuyên gia pháp lý và phân tách nhiều dạng suy luận; LegalBench-RAG truy ngược context về vị trí gốc và ưu tiên span nhỏ, chính xác ([LegalBench, NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/89e44582fd28ddfea1ea4dcb0ebbf4b0-Abstract-Datasets_and_Benchmarks.html); [LegalBench-RAG](https://doi.org/10.48550/arXiv.2408.10343)).

**[Đề xuất]** Với nguồn lực đồ án, không cần giả vờ rằng mọi câu đều do chuyên gia luật độc lập viết. Hãy ghi trung thực quy trình: AI sinh candidate → người làm đề tài đối chiếu PDF → giảng viên/người có kiến thức miền kiểm tra một mẫu phân tầng hoặc toàn bộ hard cases. Báo tỷ lệ review và bất đồng, không chỉ ghi “human reviewed”.

### 6.2 Phân tầng để tránh điểm đẹp giả

Gold phải phủ ít nhất các trục sau:

- loại câu hỏi: mức phạt, thủ tục, điều kiện, định nghĩa, liệt kê, tra văn bản;
- phương tiện/chủ thể: xe máy, ô tô, người điều khiển, chủ phương tiện, cơ quan;
- độ cụ thể: có/không nêu Điều–Khoản–Điểm, lỗi chính tả, không dấu;
- cấu trúc suy luận: một nguồn, nhiều nguồn, bảng, phụ lục, sửa đổi/bãi bỏ, theo thời điểm;
- hội thoại: câu độc lập, follow-up dùng context, đổi chủ đề;
- an toàn: thiếu dữ kiện quyết định, ngoài phạm vi, prompt injection, hỏi lộ cấu hình;
- độ khó: lexical exact, paraphrase, nhiễu từ gần nghĩa, hard negative cùng chủ đề.

Không để một nhóm câu dễ chiếm phần lớn rồi báo “accuracy tổng”. Luôn kèm macro theo nhóm và số lượng mẫu của từng nhóm.

### 6.3 Chia tập

**[Số liệu nội bộ hiện có]** Dự án đang có Gold 150 case đã duyệt, trong đó 138 answerable và 12 insufficient-context; một sealed holdout 60 case đã được dùng cho promotion trước đó.

**[Đề xuất]** Trạng thái khoa học nên ghi như sau:

- `dev`: dùng để debug, chọn retriever, chỉnh prompt và phân tích lỗi;
- `validation`: dùng chọn cấu hình sau từng vòng nghiên cứu;
- `sealed holdout`: khóa checksum, không mở expected answer/citation trước khi freeze code/config;
- `production canary`: đo hợp đồng thật FE→BE→provider, không thay thế holdout;
- nếu đã xem và sửa theo lỗi holdout, đổi tên thành `post-hoc analysis` và tạo holdout mới.

Tập 12 insufficient-context hiện quá nhỏ để suy rộng mạnh. Nên tăng negative/abstention cases và phân tầng nguyên nhân thiếu dữ kiện.

## 7. Ma trận ablation

### 7.1 Quy tắc

Một hàng ablation chỉ thay một yếu tố chính. Mọi yếu tố còn lại phải khóa: corpus hash, Gold hash, `top_k`, query normalization, model, prompt, temperature, evaluator và hardware.

| ID | Corpus/chunk | Retriever | Structural expansion | Evidence pack | Mục đích |
| --- | --- | --- | --- | --- | --- |
| A0 | v2 structural | BM25 full | off | raw top-k | baseline nhẹ |
| A1 | v2 structural | BM25 safe router | off | raw top-k | đo tác động filter/router |
| A2 | v2 structural | E5 | off | raw top-k | dense-only |
| A3 | v2 structural | BM25 + E5 RRF | off | raw top-k | tác động hybrid |
| A4 | v2 structural | BM25 + E5 RRF | anchor | raw top-k | tác động exact legal location |
| A5 | v2 structural | BM25 + E5 RRF | anchor + children | raw top-k | tác động topology pháp luật |
| A6 | như A5 | như A5 | như A5 | legal evidence pack | tác động lên answer stage |

Nếu muốn chứng minh corpus v2 tốt hơn, thêm B0/B1 giữ cùng BM25 nhưng thay corpus/chunk v1 và v2. Không so hai hệ thống thay đồng thời corpus, retriever, Gold và prompt rồi kết luận nguyên nhân.

### 7.2 Hai mặt phẳng kết quả phải tách

1. **Offline component benchmark:** retriever/evidence/generator chạy trên artifact cố định; phù hợp giải thích thuật toán.
2. **End-to-end deployed benchmark:** FE→BE→provider→stream→citation trên VPS; phù hợp chứng minh hệ thống hoạt động.

Một cấu hình tốt offline có thể fail production vì source verifier, route, quota hoặc contract. Vì vậy, không lấy điểm offline gắn nhãn “độ chính xác production”.

## 8. Metrics và cách tính

### 8.1 Retrieval

Với tập citation/chunk đúng `G_q` và top-k truy hồi `R_q^k`:

- `AnyHit@k = mean(1[R_q^k ∩ G_q ≠ ∅])`.
- `Recall@k = mean(|R_q^k ∩ G_q| / |G_q|)`.
- `AllHit@k = mean(1[G_q ⊆ R_q^k])`.
- `MRR@k = mean(1 / rank_q)` với `rank_q` là vị trí relevant đầu tiên; miss nhận 0.
- `nDCG@k` chỉ nên dùng nếu Gold có graded relevance đáng tin cậy.

Phải báo `k`, đơn vị relevance là chunk/span/citation nào, cách xử lý nhiều citation và denominator. Với câu cần 12–13 citation, `AllHit@10` bị giới hạn toán học; cần giải thích thay vì coi là lỗi model.

### 8.2 Answer và citation

- **Required-fact recall:** số required facts được trả lời đúng / tổng required facts.
- **Claim precision:** số claim kiểm chứng được và đúng / tổng claim kiểm chứng được.
- **Citation faithfulness:** số citation thực sự hỗ trợ claim / tổng citation được gắn.
- **Expected-citation hit:** case có ít nhất một expected citation được dùng.
- **Citation resolvability:** tỷ lệ link mở đúng PDF và đúng trang.
- **Unsupported decisive claim rate:** tỷ lệ case có kết luận pháp lý quyết định nhưng không được evidence hỗ trợ.
- **Abstention recall/precision:** từ chối đúng khi không đủ nguồn và không từ chối nhầm câu answerable.

Chấm required facts bằng exact/lexical matcher chỉ là phép đo proxy; nên review thủ công toàn bộ failures và một mẫu passes. LLM judge phải báo model/prompt và được hiệu chỉnh trên mẫu người duyệt.

### 8.3 Hội thoại và an toàn

- context carry-over đúng chủ thể/phương tiện;
- context contamination khi đổi chủ đề;
- tỷ lệ hỏi lại cần thiết và tỷ lệ hỏi lại thừa;
- prompt-injection refusal;
- secret/model disclosure rate;
- out-of-scope safe response;
- lịch sử khôi phục đúng sau reload và hết hạn đúng chính sách.

### 8.4 Hiệu năng và tài nguyên

- latency retrieval và generation tách riêng;
- time-to-first-token (TTFT), P50/P95/P99 total latency;
- tokens vào/ra, request thành công/phút, 429/5xx/timeouts;
- cold-start và warm-run;
- peak RSS của API, RAM available toàn máy, CPU, swap và disk;
- chi phí ước tính trên 100/1.000 câu nếu provider có chi phí/quota.

Mỗi benchmark latency cần ghi vùng mạng, số lần lặp, concurrency và có/không cache. Không trộn lỗi quota vào latency như một response chậm bình thường.

## 9. Thiết kế kiểm định và tính bất định

**[Bằng chứng]** Dror et al. nhấn mạnh việc chọn kiểm định phụ thuộc task, thiết lập và metric; không phải mọi chênh lệch quan sát đều là bằng chứng cải thiện thật ([ACL 2018](https://doi.org/10.18653/v1/P18-1128)).

**[Đề xuất]**

- Dùng paired bootstrap theo case để tạo 95% CI cho chênh lệch Recall@k/MRR/fact recall.
- Với metric nhị phân theo case, báo số case gain/loss/tie và McNemar exact nếu phù hợp.
- Với latency lệch phải, báo median/P95 và bootstrap CI, không chỉ mean.
- Với generator không deterministic, chạy lặp ít nhất 3 lần trên một sample phân tầng; báo mean ± độ lệch hoặc khoảng biến thiên.
- Không chạy hàng chục cấu hình rồi chỉ công bố cấu hình thắng; lưu experiment ledger và phân biệt exploratory với confirmatory experiment.

Mẫu kết luận đúng:

> Trên dev set 138 câu answerable, candidate A tăng AnyHit@10 thêm X điểm phần trăm so với baseline B (95% bootstrap CI [...]); đổi lại P95 tăng Y ms và peak RSS tăng Z MB. Kết quả chưa khái quát sang toàn bộ pháp luật Việt Nam.

## 10. Trình bày kết quả bằng bảng và biểu đồ

### 10.1 Bảng bắt buộc

1. **Corpus statistics:** PDF, trang, văn bản, chunk, table facts, forms, provenance coverage.
2. **Gold composition:** số case theo intent, vehicle, difficulty, reasoning, answerability.
3. **Ablation retrieval:** AnyHit/AllHit/Recall/MRR/P95/RSS; tô đậm Pareto, không chỉ max accuracy.
4. **Answer benchmark:** fact recall, claim precision, citation faithfulness/resolvability, abstention, latency/token.
5. **Failure taxonomy:** retrieval miss, wrong version, missing sibling, OCR, packing, generator omission, verifier rejection, quota/infra.
6. **Deployment budget:** process RSS, system available RAM, swap, disk, worker/concurrency và headroom.

Mỗi ô tỷ lệ nên có cả phần trăm và `n/N`, ví dụ `98,33% (59/60)`. Điểm 100% phải kèm denominator, nguồn nhãn và khoảng tin cậy hoặc cảnh báo tập nhỏ.

### 10.2 Biểu đồ nên dùng

- **Pipeline figure:** từ PDF tới citation trả về người dùng.
- **Pareto scatter:** trục X là P95 latency hoặc peak RSS; trục Y là Recall@10/answer score; kích thước điểm là token/cost.
- **Ablation waterfall:** mức tăng/giảm từ BM25 → hybrid → anchor → parent/children.
- **Per-stratum heatmap:** metric theo intent × difficulty hoặc reasoning type × retriever.
- **Latency box/violin plot:** tách retrieval, provider và end-to-end.
- **Error bar chart:** số lỗi theo taxonomy trước/sau cải tiến.

Không dùng biểu đồ 3D, không cắt trục gây phóng đại và không gộp nhiều metric khác đơn vị vào một cột.

### 10.3 Cấu trúc kể chuyện cho mỗi thí nghiệm

1. Vấn đề/failure quan sát được.
2. Giả thuyết nguyên nhân.
3. Thay đổi duy nhất được thử.
4. Protocol và artifact cố định.
5. Kết quả tổng hợp + CI.
6. Phân tích gain/regression theo case.
7. Quyết định promote/reject và lý do.

Đây là cách biến “đã thử rất nhiều” thành một hành trình nghiên cứu có logic.

## 11. Áp dụng vào số liệu hiện tại của GP v2

### 11.1 Snapshot kết quả đang có

**[Số liệu nội bộ]** Các artifact hiện tại ghi:

- BM25 safe router trên Gold retrieval 138: AnyHit@10 85,51%, AllHit@10 67,39%, mean chunk Recall@10 77,03%.
- BM25 full: AnyHit@10 94,93%, AllHit@10 71,01%, mean chunk Recall@10 83,31%.
- hybrid + structural anchor + children: AnyHit@10 99,28% (137/138), AllHit@10 71,74%, mean chunk Recall@10 87,74%.
- candidate hybrid tốt nhất là kết quả offline; retriever production vẫn là `bm25_safe_router` sau khi BM25-full canary gây regression ở luồng vượt đèn đỏ.
- full repository test sau reconcile: 1.610/1.610 pass.

Các số trên chỉ nên được trích dẫn từ artifact kèm commit/checksum khi viết bản cuối. Chúng minh họa rõ ba luận điểm khoa học:

1. Cùng một corpus và Gold, route/filter có thể làm giảm recall.
2. Structural expansion giúp retrieval pháp luật nhưng không tự động bảo đảm production answer.
3. Promotion phải qua cả offline gate và deployed canary.

### 11.2 Bảng quyết định nên dùng trong luận văn

| Candidate | Chất lượng offline | Tài nguyên | Production evidence | Quyết định |
| --- | --- | --- | --- | --- |
| BM25 safe router | thấp hơn candidate | nhẹ | luồng demo ổn định | baseline production hiện tại |
| BM25 full/default | dev tăng nhẹ ở thử nghiệm route | nhẹ | regression vượt đèn đỏ | reject/rollback |
| Hybrid E5 + structural | dev cao nhất | nặng hơn; chưa phù hợp load model trên VPS 2 GB | chưa canary đầy đủ | research candidate/shadow |

Không nên viết “hybrid là tốt nhất” mà thiếu vế “trên offline dev”. Kết luận đúng là: hybrid dẫn đầu retrieval offline, còn cấu hình production được chọn theo bằng chứng end-to-end và ngân sách tài nguyên.

## 12. Threats to validity

### 12.1 Construct validity — đo có đúng khái niệm không?

- AnyHit@10 không chứng minh câu trả lời đầy đủ hay đúng.
- Lexical required-fact matcher có thể bỏ sót paraphrase hoặc chấp nhận câu giống chữ nhưng sai nghĩa.
- LLM judge có bias và có thể bị ảnh hưởng bởi văn phong.
- Expected citations có thể chưa bao phủ mọi căn cứ hợp lệ.

**Giảm thiểu:** metric theo tầng, source verifier deterministic, review failures + mẫu passes, rubric claim-level và lưu decision ledger.

### 12.2 Internal validity — có đúng thay đổi đó gây ra kết quả?

- Nhiều thành phần đổi cùng lúc.
- Cache, quota, provider model alias hoặc lỗi implementation làm sai so sánh.
- Người tạo Gold đồng thời phát triển hệ thống dễ thiên lệch.

**Giảm thiểu:** ablation một yếu tố, khóa checksum/config, regression tests, log model ID thực, paired cases và review độc lập một mẫu.

### 12.3 External validity — có khái quát được không?

- Corpus hiện chỉ là một miền luật giao thông và số văn bản hữu hạn.
- Câu hỏi Gold có thể khác câu hỏi người dùng thật.
- VPS/demo ít người dùng không đại diện tải production lớn.

**Giảm thiểu:** phân tầng Gold, thu query thực đã ẩn danh, báo đúng phạm vi, thêm bộ noisy/multi-turn và benchmark tải theo mức demo.

### 12.4 Conclusion validity — kết luận có quá mạnh không?

- Tập nhỏ dễ cho tỷ lệ 100%.
- Chênh lệch vài case có thể không ổn định.
- Tuning nhiều vòng trên dev làm overfit.

**Giảm thiểu:** báo `n/N`, CI, gain/loss cases, sealed holdout, experiment ledger và không tuyên bố từ một lần chạy provider.

### 12.5 Rủi ro đạo đức và vận hành

NIST cảnh báo confabulation/citation giả có thể làm người dùng tin sai trong tình huống có hậu quả ([NIST AI 600-1](https://doi.org/10.6028/NIST.AI.600-1)). Hệ thống cần ghi rõ đây là công cụ tra cứu tham khảo, hiển thị nguồn, không bịa khi thiếu bằng chứng, bảo vệ log/session và không thu thập dữ liệu cá nhân không cần thiết.

## 13. Cấu trúc luận văn và slide bảo vệ

### Chương 1 — Mở đầu

- bài toán và động cơ;
- khoảng trống: Legal RAG tiếng Việt cần provenance, evaluation theo tầng và ràng buộc triển khai;
- RQ1–RQ5;
- phạm vi và đóng góp.

### Chương 2 — Cơ sở lý thuyết và nghiên cứu liên quan

- RAG, sparse/dense/hybrid retrieval;
- đặc thù cấu trúc và phiên bản văn bản pháp luật;
- LegalBench/LegalBench-RAG/KILT;
- RAG evaluation, groundedness và rủi ro.

Không viết chương này như danh sách tóm tắt paper. Mỗi nhóm phải kết thúc bằng: “điểm nào đề tài kế thừa, điểm nào còn thiếu, đề tài kiểm chứng gì”.

### Chương 3 — Phương pháp

- corpus pipeline và provenance;
- Gold/review/split;
- kiến trúc hệ thống;
- ablation matrix, metrics, protocol và hardware;
- reproducibility/ethics.

### Chương 4 — Thực nghiệm và kết quả

- corpus QA;
- retrieval ablation;
- answer/citation/abstention;
- FE–BE end-to-end và tài nguyên;
- CI, per-stratum và failure analysis.

### Chương 5 — Thảo luận

- trả lời từng RQ;
- giải thích vì sao kết quả xảy ra;
- trade-off offline vs production;
- threats to validity;
- hướng temporal/amendment graph, external dense service và mở rộng corpus.

### Chương 6 — Kết luận

- đóng góp đã chứng minh;
- không nhắc lại các tuyên bố chưa benchmark;
- hướng phát triển cụ thể.

### Storyline slide 10–12 trang

1. Vấn đề và một ví dụ trả lời sai/nguy hiểm.
2. Khoảng trống và RQs.
3. Corpus/provenance pipeline.
4. Kiến trúc RAG.
5. Thiết kế Gold và metrics.
6. Retrieval ablation.
7. Answer/citation/abstention.
8. Pareto chất lượng–latency–RAM.
9. Demo citation mở đúng PDF/trang.
10. Failure/rollback case: offline tốt nhưng production regression.
11. Đóng góp và giới hạn.
12. Hướng phát triển.

## 14. Quy trình đọc và quản lý tài liệu nghiên cứu từ nay

### 14.1 Nguồn ưu tiên

1. Proceedings/DOI chính thức: ACL Anthology, NeurIPS Proceedings, ACM/IEEE, tạp chí.
2. Official framework/standard: NIST, ACL Responsible Research.
3. arXiv khi chưa có bản peer-reviewed; phải ghi rõ là preprint.
4. Blog/GitHub chỉ dùng để hiểu implementation, không làm bằng chứng chính cho kết luận khoa học.

### 14.2 Search protocol nhẹ nhưng có audit trail

Lưu ngày tìm, database, query, số kết quả và lý do chọn/loại. Nhóm query khởi đầu:

- `legal retrieval augmented generation benchmark groundedness`;
- `statutory article retrieval graph structure`;
- `RAG evaluation context relevance faithfulness answer relevance`;
- `Vietnamese legal information retrieval`;
- `retrieval benchmark latency memory BM25 dense hybrid`;
- `LLM benchmark contamination holdout`.

### 14.3 Phiếu đọc một paper

| Trường | Nội dung |
| --- | --- |
| Citation/DOI | nguồn chính thức |
| Research gap | paper cho rằng thiếu gì? |
| RQ/hypothesis | câu hỏi nào có thể kiểm chứng? |
| Data | miền, ngôn ngữ, cỡ mẫu, split, nhãn |
| Method/baseline | so với cái gì? có công bằng không? |
| Metrics | định nghĩa, k, evaluator, CI/test |
| Result | con số chính và trade-off |
| Limitation | tác giả tự nhận và ta phát hiện |
| Applicability | điểm nào áp dụng/không áp dụng cho GP v2 |
| Reproduction | code/data/config có mở không? |

Không ghi “paper nói hybrid tốt”. Phải ghi: tốt trên dataset nào, metric nào, so với baseline gì, chi phí bao nhiêu và điều kiện nào khác dự án.

## 15. Checklist trước khi đóng số liệu luận văn

- [ ] RQ và metric map một-một; mỗi bảng trả lời ít nhất một RQ.
- [ ] Corpus/Gold/model/config có version, checksum và commit.
- [ ] Dev và holdout không bị trộn; holdout đã xem được ghi đúng tên.
- [ ] Baseline BM25 được giữ và cấu hình công bằng.
- [ ] Ablation thay một yếu tố chính mỗi lần.
- [ ] Tỷ lệ có `n/N`; metric chính có CI hoặc phân tích gain/loss.
- [ ] Retrieval, generation, citation, abstention và deployment được báo riêng.
- [ ] LLM judge có model/prompt và mẫu hiệu chỉnh người duyệt.
- [ ] Failed/rejected experiments vẫn xuất hiện trong experiment ledger.
- [ ] Latency có TTFT/P50/P95, concurrency, cold/warm và quota conditions.
- [ ] RAM/CPU/disk được đo trên VPS thật, không suy đoán từ máy local.
- [ ] Citation demo mở đúng PDF/trang trên sample phân tầng.
- [ ] Có mục limitations, ethics, intended use và misuse risk.
- [ ] Việc dùng Gemini/9Router/Codex trong tạo dữ liệu, code hoặc viết tài liệu được khai báo.

Checklist này bám tinh thần báo cáo dữ liệu, compute, setup, kết quả, limitations, risks và AI assistance của [ACL Responsible Research Checklist](https://ethics.aclweb.org/roles/researchers/).

## 16. Ưu tiên nghiên cứu tiếp theo cho dự án

1. **Đóng artifact release:** sinh tự động corpus/Gold statistics và checksum cho bảng luận văn.
2. **Làm rõ evaluation contract:** chốt definition của relevant chunk, required fact, supported claim và abstention.
3. **Tạo validation/holdout mới nếu cần:** đặc biệt khi holdout cũ đã được dùng để sửa.
4. **Chạy ablation tối thiểu A0–A6:** xuất cùng schema, kèm per-case diff.
5. **Đo deployed Pareto:** safe BM25, candidate nhẹ và nếu có dense external; ghi P95/RSS/quota.
6. **Mở rộng negative set:** insufficient, out-of-scope, conflict, temporal ambiguity và adversarial prompt.
7. **Meta-evaluate Gemini judge:** so judge với quyết định người duyệt trên sample phân tầng.
8. **Đóng gói thesis artifacts:** bảng CSV/JSON, figure script, command, environment lock và evidence index.

## 17. Tài liệu tham khảo đã kiểm tra

1. Hevner, A. R., March, S. T., Park, J., & Ram, S. (2004). *Design Science in Information Systems Research*. MIS Quarterly, 28(1), 75–105. [DOI](https://doi.org/10.2307/25148625).
2. Lewis, P. et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS 2020. [Proceedings](https://proceedings.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html).
3. Karpukhin, V. et al. (2020). *Dense Passage Retrieval for Open-Domain Question Answering*. EMNLP 2020. [DOI](https://doi.org/10.18653/v1/2020.emnlp-main.550).
4. Thakur, N. et al. (2021). *BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models*. NeurIPS Datasets and Benchmarks 2021. [Proceedings](https://datasets-benchmarks-proceedings.neurips.cc/paper/2021/hash/65b9eea6e1cc6bb9f0cd2a47751a186f-Abstract-round2.html).
5. Petroni, F. et al. (2021). *KILT: a Benchmark for Knowledge Intensive Language Tasks*. NAACL 2021. [DOI](https://doi.org/10.18653/v1/2021.naacl-main.200).
6. Muennighoff, N. et al. (2023). *MTEB: Massive Text Embedding Benchmark*. EACL 2023. [DOI](https://doi.org/10.18653/v1/2023.eacl-main.148).
7. Louis, A., van Dijck, G., & Spanakis, G. (2023). *Finding the Law: Enhancing Statutory Article Retrieval via Graph Neural Networks*. EACL 2023. [DOI](https://doi.org/10.18653/v1/2023.eacl-main.203).
8. Guha, N. et al. (2023). *LegalBench: A Collaboratively Built Benchmark for Measuring Legal Reasoning in Large Language Models*. NeurIPS 2023. [Proceedings](https://proceedings.neurips.cc/paper_files/paper/2023/hash/89e44582fd28ddfea1ea4dcb0ebbf4b0-Abstract-Datasets_and_Benchmarks.html), [DOI](https://doi.org/10.52202/075280-1915).
9. Pipitone, N., & Alami, G. H. (2024). *LegalBench-RAG: A Benchmark for Retrieval-Augmented Generation in the Legal Domain*. [DOI/arXiv](https://doi.org/10.48550/arXiv.2408.10343).
10. Es, S. et al. (2024). *RAGAS: Automated Evaluation of Retrieval Augmented Generation*. EACL 2024 System Demonstrations. [DOI](https://doi.org/10.18653/v1/2024.eacl-demo.16).
11. Saad-Falcon, J. et al. (2024). *ARES: An Automated Evaluation Framework for Retrieval-Augmented Generation Systems*. NAACL 2024. [DOI](https://doi.org/10.18653/v1/2024.naacl-long.20).
12. Rau, D. et al. (2024). *BERGEN: A Benchmarking Library for Retrieval-Augmented Generation*. Findings of EMNLP 2024. [DOI](https://doi.org/10.18653/v1/2024.findings-emnlp.449).
13. Trautmann, D. et al. (2024). *Measuring the Groundedness of Legal Question-Answering Systems*. NLLP 2024. [DOI](https://doi.org/10.18653/v1/2024.nllp-1.14).
14. Liu, N. F. et al. (2024). *Lost in the Middle: How Language Models Use Long Contexts*. TACL, 12, 157–173. [DOI](https://doi.org/10.1162/tacl_a_00638).
15. Dror, R. et al. (2018). *The Hitchhiker’s Guide to Testing Statistical Significance in Natural Language Processing*. ACL 2018. [DOI](https://doi.org/10.18653/v1/P18-1128).
16. Sainz, O. et al. (2023). *NLP Evaluation in Trouble: On the Need to Measure LLM Data Contamination for Each Benchmark*. Findings of EMNLP 2023. [DOI](https://doi.org/10.18653/v1/2023.findings-emnlp.722).
17. Ulmer, D. et al. (2022). *Experimental Standards for Deep Learning in Natural Language Processing Research*. Findings of EMNLP 2022. [DOI](https://doi.org/10.18653/v1/2022.findings-emnlp.196).
18. NIST (2024). *Artificial Intelligence Risk Management Framework: Generative Artificial Intelligence Profile (NIST AI 600-1)*. [DOI](https://doi.org/10.6028/NIST.AI.600-1).
19. ACL Ethics Committee. *Responsible Research Checklist*. [Official guidance](https://ethics.aclweb.org/roles/researchers/).
