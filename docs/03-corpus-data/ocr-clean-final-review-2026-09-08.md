# OCR / Legal RAG — research và clean-final review (2026-09-08)

## Quyết định đã chốt

Đã tạo thư mục strict-clean:

`data/laws/preprocessed/clean_final_20260908/`

Thư mục này **chỉ chứa 6 file Markdown** được đánh giá sạch ở cấp file. Đây là bản copy để review lần cuối; file gốc trong các thư mục `_runs/ocr_v2/` không bị sửa.

Để đối chiếu trực tiếp với bản gốc, đã tạo thêm thư mục con:

`data/laws/preprocessed/clean_final_20260908/source_pdfs/`

Thư mục con này hiện chứa **14 PDF nguồn**: 6 văn bản trong strict-clean và 8 văn bản đang review risk. Có 13 PDF đã chạy OCR (toàn trang hoặc một phần); `LAW-TTATGTDB-2024__phan2.pdf` là bản text native được giữ lại để đối chiếu cùng bộ. Tất cả đều copy nguyên byte và đã kiểm tra SHA-256 khớp với file trong `data/laws/raw/`.

“Sạch” ở đây nghĩa là sạch về OCR/format và không còn candidate bảng/phụ lục chưa được duyệt. Nó **không phải** chứng nhận nội dung pháp lý đã đúng tuyệt đối; trước khi promote vào corpus vẫn phải chạy gate kiểm thử bên dưới.

## 6 file được đưa vào strict-clean

| File review | Văn bản | Trang | Kiểu xử lý | Ghi chú |
|---|---|---:|---|---|
| `LAW-TTATGTDB-2024__phan1.clean.md` | Luật Trật tự, an toàn giao thông đường bộ — phần 1 | 21 | PDF text + OCR bổ sung, Gemini review | Không có candidate phụ lục/bảng cần review |
| `LAW-TTATGTDB-2024__phan2.clean.md` | Luật Trật tự, an toàn giao thông đường bộ — phần 2 | 61 | PDF text native | Không có candidate phụ lục/bảng cần review |
| `LAW-DUONGBO-2024.clean.md` | Luật Đường bộ | 69 | PDF text native | Không có candidate phụ lục/bảng cần review |
| `ND-168-2024.clean.md` | Nghị định 168/2024/NĐ-CP | 111 | OCR + official consensus + Gemini review | Không có candidate phụ lục/bảng cần review |
| `ND-238-2026.clean.md` | Nghị định 238/2026/NĐ-CP | 14 | OCR + Gemini cleanup | Không có candidate phụ lục/bảng cần review |
| `TT-51-2025-BCA.clean.md` | Thông tư 51/2025/TT-BCA | 4 | OCR + Gemini cleanup + chuẩn hóa thủ công Phụ lục 02 | Bảng mã biển số đã đối chiếu PDF gốc và chuyển thành bảng Markdown có nghĩa |

## Mirror PDF nguồn để đối chiếu

Các PDF dưới đây nằm trong `source_pdfs/`; tên file giữ theo văn bản gốc. Dấu `OCR` nghĩa là đã có route OCR trong manifest/run; không đồng nghĩa file đã pass semantic review.

| PDF | Trạng thái xử lý |
|---|---|
| `LAW-DUONGBO-2024.pdf` | OCR bổ sung 1 trang |
| `LAW-TTATGTDB-2024__phan1.pdf` | OCR bổ sung 1 trang |
| `LAW-TTATGTDB-2024__phan2.pdf` | Text native, không cần OCR |
| `ND-165-2024.pdf` | OCR toàn bộ 76 trang |
| `ND-168-2024.pdf` | OCR toàn bộ 111 trang |
| `ND-238-2026.pdf` | OCR toàn bộ 14 trang |
| `ND-241-2026.pdf` | OCR candidate 77 trang + tolerant review |
| `TT-13-2025-BCA__phan1.pdf` | OCR bổ sung 14 trang |
| `TT-13-2025-BCA__phan2.pdf` | OCR bổ sung 1 trang |
| `TT-47-2024-BGTVT.pdf` | OCR bổ sung 27 trang |
| `TT-51-2025-BCA.pdf` | OCR toàn bộ 4 trang |
| `TT-65-2024-BCA.pdf` | OCR toàn bộ 9 trang |
| `TT-79-2024-BCA.pdf` | OCR toàn bộ 73 trang |
| `TT-105-2026-BCA.pdf` | OCR toàn bộ 8 trang |

## 8 file cố ý để ngoài (risk/review)

Các file dưới đây **không được copy** vào strict-clean. Chúng vẫn nằm ở candidate gốc để review riêng:

`TT-51-2025-BCA` từng có lỗi OCR ở Phụ lục 02. Bản trong strict-clean đã được sửa trực tiếp ở phần cuối: khôi phục đủ 35 dòng bảng từ PDF gốc; dòng Lai Châu được ghi STT tuần tự 17 và có note rằng PDF in trùng số 16. Candidate gốc vẫn giữ nguyên để đối chiếu.

| Văn bản | Lý do giữ ngoài |
|---|---|
| `ND-165-2024` | Trang 76 OCR rỗng; đã xác nhận trang gốc rỗng thật nhưng vẫn cần quyết định nghiệp vụ: giữ marker trang hay loại trang khi ingest |
| `ND-241-2026` | 4 candidate phụ lục/biểu mẫu cần rà thủ công |
| `TT-105-2026-BCA` | 2 candidate phụ lục/biểu mẫu cần rà thủ công |
| `TT-13-2025-BCA__phan1` | 25 candidate phụ lục/format; false positive p.19, p.24, p.86 đã gỡ khỏi candidate và ledger; các candidate biểu mẫu còn lại vẫn cần duyệt |
| `TT-13-2025-BCA__phan2` | 6 candidate phụ lục/biểu mẫu cần rà thủ công |
| `TT-47-2024-BCA` | 20 candidate phụ lục/biểu mẫu cần rà thủ công |
| `TT-65-2024-BCA` | 2 candidate phụ lục/biểu mẫu cần rà thủ công |
| `TT-79-2024-BCA` | 1 candidate phụ lục/biểu mẫu cần rà thủ công |

Toàn bộ đợt quét có **60 candidate phụ lục**, trong đó summary hiện ghi **25 accepted** và **35 needs_review**. Vì candidate-bearing là risk ở cấp tài liệu, tao giữ nguyên cả file ngoài strict-clean cho đến khi mày duyệt xong từng candidate; accepted candidate không tự động biến cả file thành “clean”.

Riêng `TT-13-2025-BCA__phan1`: đối chiếu PDF xác nhận PDF p.30–p.94 là phụ lục/biểu mẫu, không có điều khoản luật mới; PDF p.95 chỉ là trang thông tin nhà xuất bản. Ba vùng từng bị nhận diện nhầm bảng ở p.19, p.24 và p.86 đã được khôi phục thành prose/form text; bản PDF gốc không bị sửa.

## Research đã tổng hợp cho hướng RAG luật

### 1. Tách lớp dữ liệu, không tách thành nhiều hệ thống rời

Pipeline dùng chung nên có các lớp:

1. **Document catalog**: `doc_id`, số/ký hiệu, tiêu đề, cơ quan ban hành, loại văn bản, ngày hiệu lực, nguồn chính thức.
2. **Legal units**: chương → mục → điều → khoản → điểm; kèm `article_path`, trang nguồn và `heading_chain`.
3. **Evidence chunks**: đoạn nhỏ dùng để retrieval/embedding, luôn giữ `source_md`, `page_start/end`, `content_hash` và đường dẫn điều khoản.
4. **Relations/validity**: `amends`, `repeals`, `repealed_by`, `implements`, `supersedes`, ngày hiệu lực/hết hiệu lực và ngoại lệ chuyển tiếp.
5. **Forms/appendices**: loại riêng (`form`, `template`, `reference_table`, `mixed_appendix`), không coi ô trống trong biểu mẫu là quy phạm pháp luật.
6. **Evidence/citation**: câu trả lời phải truy được về văn bản, điều/khoản/điểm và trang.

Akoma Ntoso/LegalDocML mô hình hóa cấu trúc pháp luật và metadata theo các đơn vị điều/khoản; ELI cung cấp metadata và quan hệ thay thế/sửa đổi/bãi bỏ để máy đọc được ([Akoma Ntoso](https://docs.oasis-open.org/legaldocml/akn-core/v1.0/akn-core-v1.0-part1-vocabulary.html), [ELI](https://op.europa.eu/en/web/eu-vocabularies/eli)). Đây là hướng schema tham chiếu, không bắt buộc phải đổi toàn bộ code ngay.

### 2. Retrieval nên đi theo route

- **Exact/legal lookup**: ưu tiên BM25 + location lock cho số điều/khoản/điểm, số văn bản, từ khóa mức phạt.
- **Semantic lookup**: dùng dense/hybrid khi câu hỏi diễn đạt khác văn bản; chỉ bật sau khi benchmark chứng minh có lợi.
- **Multi-hop/quan hệ**: truy văn bản gốc → văn bản sửa đổi/bãi bỏ → điều khoản liên quan → kiểm tra hiệu lực.
- **Global/summarization**: chỉ dùng summary/hierarchical retrieval cho câu hỏi tổng quan; không dùng summary thay evidence nguyên văn.

LegalBench-RAG cho thấy legal retrieval cần snippet tối thiểu và citation chính xác, không chỉ trả đúng document lớn ([LegalBench-RAG](https://arxiv.org/abs/2408.10343)). Nghiên cứu Summary-Augmented Chunking cho legal corpus cho thấy thêm summary ngắn của văn bản vào chunk giúp giảm truy nhầm văn bản khi các văn bản có ngôn ngữ lặp lại ([NLLP 2025 — SAC](https://aclanthology.org/2025.nllp-1.3.pdf)). RAPTOR là hướng hierarchical retrieval cho câu hỏi cần tổng hợp nhiều cấp ([RAPTOR](https://arxiv.org/abs/2401.18059)).

### 3. Chất lượng phải chấm bằng evidence và citation

Bộ eval cần có câu hỏi gold theo nhóm: exact điều khoản, mức phạt, hiệu lực, sửa đổi/bãi bỏ, ngoại lệ/chuyển tiếp, biểu mẫu và câu hỏi tổng hợp. Chấm riêng:

- recall@k/MRR của legal unit;
- đúng văn bản + đúng điều/khoản/điểm + đúng trang;
- citation correctness/completeness;
- validity theo thời điểm hỏi;
- latency và tỷ lệ fallback/“không đủ căn cứ”.

ALCE là tham chiếu cho đánh giá câu trả lời có citation ([ALCE](https://aclanthology.org/2023.emnlp-main.398/)). GraphRAG phù hợp hơn cho câu hỏi “toàn cục”; lookup điều khoản vẫn nên đi đường exact ([Microsoft GraphRAG](https://www.microsoft.com/en-us/research/publication/from-local-to-global-a-graph-rag-approach-to-query-focused-summarization/)).

## Audit nhanh trạng thái repo hiện tại

- Runtime đang cấu hình `data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl`: **4.825 chunks**, **12 logical doc IDs**, tương ứng **14 PDF**.
- Chunking hiện đã có article/clause/point và page metadata; BM25 safe-router/location lock là đường production ổn định nhất.
- Dense E5/hybrid và neural reranker hiện là research/ablation, chưa nên thay BM25 mặc định nếu chưa có benchmark thắng rõ ràng.
- Validity override đã có các quan hệ sửa đổi/bãi bỏ quan trọng, nhưng catalog vẫn đang hardcode ở mức văn bản; quan hệ chính xác tới điều khoản cần mở rộng dần.
- Legal-index hiện còn warning do đang trộn “chunk segment” với “canonical legal unit” (missing-parent/orphan/duplicate-location); cần sửa trước khi coi graph/index là nguồn chuẩn.
- Graphiti sidecar hiện chỉ là read-only hỗ trợ, không phải source of truth và loader mặc định mới đọc 200 chunk đầu.
- Các bản OCR/table curation tháng 09/2026 **chưa tự động được promote** vào runtime corpus hiện tại; phải qua gate kiểm thử.

## Gate trước khi thêm file risk vào corpus

1. Duyệt candidate phụ lục/bảng theo file; xác định đó là quy phạm, bảng tham chiếu hay biểu mẫu điền.
2. Kiểm tra marker trang liên tục, duplicate/missing page, encoding tiếng Việt và header/footer Công báo lặp.
3. Kiểm tra parser hierarchy: điều/khoản/điểm không bị nhận nhầm thành bảng; biểu mẫu giữ `appendix/form` metadata.
4. Kiểm tra quan hệ sửa đổi/bãi bỏ và validity theo ngày hỏi.
5. Chạy retrieval eval + citation eval trên bộ câu hỏi gold; so sánh với BM25 baseline.
6. Chỉ sau khi pass mới copy vào `clean_final_20260908` rồi rebuild/promote runtime corpus.

## Artifact dùng để review

- Strict-clean folder: `data/laws/preprocessed/clean_final_20260908/`
- PDF gốc đối chiếu (clean + risk): `data/laws/preprocessed/clean_final_20260908/source_pdfs/`
- Candidate index: `data/laws/preprocessed/_runs/ocr_v2/final_candidates_20260907.json`
- Appendix scan summary: `data/laws/eval/research/appendix_scan_summary_ocr_v2_augmented_final_20260907.json`
- Appendix candidate inventory: `data/laws/eval/research/appendix_candidate_inventory.jsonl`
- Runtime manifest: `data/laws/runtime/corpus/current/corpus-manifest.json`
- Legal-index validation: `data/laws/runtime/legal_index/current/validation-report.json`
