# 01. Tổng quan Kiến trúc Hệ thống Traffic-RAG (`v1.1`)

Traffic-RAG là hệ thống RAG pháp luật giao thông đường bộ Việt Nam được thiết kế theo hướng **kiểm chứng bằng chứng theo từng mệnh đề (claim-wise)**, **kiểm soát từ chối an toàn (refusal & transition guards)** và **truy vết trích dẫn tới văn bản gốc**.

## 1. Dữ liệu Corpus & Đóng gói Mô hình

### 1.1. Hai lớp dữ liệu pháp luật
1. **Bộ nguồn thống nhất (`data/laws/unified37/v1/`):**
   - Lưu trữ bất biến **37 file nguồn / 33 văn bản pháp luật**, giữ nguyên byte Markdown/PDF gốc (`sources/markdown/`, `sources/pdfs/`), bảng trích xuất (`tables/`), quan hệ pháp lý (`relationships/`) và nhật ký kiểm ảnh (`semantic/`).
   - Xem chi tiết tại `data/laws/unified37/v1/README.md` *(lưu trữ trên nhánh `archive/research-full`)*.
2. **Corpus runtime chuẩn (`data/laws/runtime/corpus/current/`):**
   - Phiên bản: `corpus-v1-validity-candidate-20260704-v8`.
   - Fingerprint (`corpus-manifest.json`): `8f54b275119790807577223272239413559965b5fac2040a9785e12d748a2a44`.
   - Quy mô phục vụ trực tuyến: **14 file tiền xử lý / 12 văn bản (`doc_id`) / 4.825 chunks** (`43` article, `1.580` clause, `2.737` point, `465` section_or_paragraph), gồm Luật TTATGTĐB 2024 (`LAW-TTATGTDB-2024`), Luật Đường bộ 2024 (`LAW-DUONGBO-2024`), Nghị định 165/2024 (`ND-165-2024`), Nghị định 168/2024 (`ND-168-2024`), Nghị định 238/2026 (`ND-238-2026`), Nghị định 241/2026 (`ND-241-2026`) và các Thông tư hướng dẫn/sửa đổi (`TT-47-2024-BGTVT`, `TT-65-2024-BCA`, `TT-79-2024-BCA`, `TT-13-2025-BCA`, `TT-51-2025-BCA`, `TT-105-2026-BCA`).
   - `corpus_v1_chunks.jsonl` SHA-256: `174da3757cd51bb46b29d18b151f6e88761ca07e52a25a3c7332d9846562028d` (`16.314.751` bytes).

### 1.2. Mô hình ONNX INT8 Reranker chuẩn
- Thư mục đóng gói: [`models/legal-reranker-int8/`](../models/legal-reranker-int8/)
- File mô hình: `model-int8.onnx` (`118.235.028` bytes, SHA-256 `6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`).
- Manifest kiểm toàn vẹn: [`models/legal-reranker-int8/MANIFEST.json`](../models/legal-reranker-int8/MANIFEST.json) xác thực **6 file** (`model-int8.onnx`, `config.json`, `sentencepiece.bpe.model`, `special_tokens_map.json`, `tokenizer.json`, `tokenizer_config.json`). Vì `model-int8.onnx` (`118,2 MB`) và `tokenizer.json` vượt ngưỡng lưu trữ Git thông thường và được loại khỏi git (`.gitignore`), CI xác thực schema + checksum metadata, còn máy triển khai/local xác minh đủ 6 file qua `scripts/verify_and_run_local.ps1 -VerifyOnly` hoặc [`build_v1_1_release_bundle.py`](../tools/deploy/build_v1_1_release_bundle.py).
- Lý do giữ mô hình cơ sở: Sau hai vòng thực nghiệm TRAIN431 và `anchoring-v1` trên Colab (`RETAIN_BASELINE_FINAL`), mô hình ONNX INT8 gốc là cấu hình duy nhất đạt `70/70` (`1.0000`) `All-fact coverage@10` trên `validation70` với `0` document mismatch.

## 2. Luồng xử lý Truy vấn End-to-End

```mermaid
flowchart LR
    U["Truy vấn người dùng (Frontend SPA)"] --> Q["Query Understanding: Parser V2 + RF15 Planner + Leaf/Scope Policy"]
    Q -->|Ngoài phạm vi / Thiếu văn bản| R["Refusal an toàn (corpus_gap / unsupported_scope)"]
    Q -->|Thiếu thông số bắt buộc| C["Clarification có cấu trúc"]
    Q -->|Trong phạm vi| B["BM25 Safe Router (corpus_v1_bm25.json)"]
    B --> K["Top-K ứng viên (mặc định K=20)"]
    K --> P4["P4 Orchestration (opt-in): Claim Decomposition + ONNX INT8 Rerank + Evidence Union + Article-Clause Pull"]
    P4 --> G["Tạo câu trả lời & Source Verification (Numeric Guard + Forbidden Claim Guard)"]
    G --> UI["Hiển thị câu trả lời + SourcePanel + /viewer PDF"]
```

### 2.1. Hiểu truy vấn & Chính sách Phạm vi (`traffic_rag/query_understanding/`)
- **Parser V2 (`parser_v2/`):** Trích xuất chủ thể phương tiện, hành vi vi phạm, khoảng tốc độ (`quantities.py` hỗ trợ cả mẫu `"từ 10 km/h đến 20 km/h"`), nồng độ cồn (`rf15_leaf_policy.py`), ý định (`rf15_multi_planner.py`) và ngữ cảnh chuyển tiếp/hiệu lực (`rf15_planner.py`).
- **Scope & Leaf Policy (`rf15_scope_policy.py`, `rf15_leaf_policy.py`):** Chặn tiền truy hồi đối với các câu hỏi ngoài corpus (ví dụ: phí trạm BOT 2026, bảo hiểm xe, luật nước ngoài, tra cứu điểm GPLX cá nhân), đồng thời cho phép các câu hỏi tham chiếu phi xử phạt (`conversation_fallback` không có `profile_intent`) đi tới bước truy hồi và xác minh nguồn thay vì từ chối sớm.

### 2.2. Truy hồi & Tầng P4 Claim-Wise Evidence Union (`traffic_rag/runtime/`)
- **Retriever (`retriever.py`):** Sử dụng `bm25_safe_router` với chế độ `enriched_text_lite`, sau đó áp dụng `OnnxCrossEncoderReranker` (`onnx_reranker.py`) trên top-`K` ứng viên (`K=20`, `batch_size=4`, `threads=2`).
- **P4 Claim-Wise Evidence Union (`claim_evidence_union.py`, phiên bản `p4-claim-evidence-union-v1`):**
  1. **Phân rã mệnh đề mù nhãn (label-blind):** Tách tối đa `MAX_ATOMIC_CLAIMS = 4` claim độc lập từ câu hỏi gốc (theo dấu câu, liên từ `và` / `đồng thời` / `cũng như`, hoặc đồng xuất hiện nhiều khía cạnh pháp lý như `monetary_penalty` + `license_points_suspension` trong `_ASPECT_PATTERNS`). Không đọc bất kỳ trường Gold nào (`GOLD_FORBIDDEN_FIELDS`).
  2. **Chấm điểm theo từng claim & Hợp nhất có ngân sách (`UnionConfig`):** Chấm điểm các ứng viên theo từng `retrieval_query`, giữ neo toàn cục (`anchor_global_k=1`), cấp `per_claim_slots=2` cho mỗi claim (loại bỏ ứng viên có khoảng cách điểm quá lớn `min_claim_score_gap_from_top=4.0`), và giới hạn tối đa `max_same_appendix_in_top_k=1` để tránh phụ lục lấn át điều khoản chính.
  3. **Mở rộng cùng Điều luật (`Article-Clause Expansion`):** Khi bật `TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED=true`, hệ thống kéo thêm tối đa `max_sibling_slots=1` (cấp retriever cấu hình `TRAFFIC_RAG_ARTICLE_CLAUSE_PULL_MAX`, mặc định `3`, hợp lệ `1..10`) điều/khoản cùng `doc_id` và `Điều` (ví dụ `Điều 6 khoản 16` trừ điểm GPLX đi kèm `Điều 6 khoản 9` phạt tiền trong NĐ 168/2024).

### 2.3. Kiểm chứng Nguồn & Bảo vệ Chống Bịa đặt (`source_verification.py`, `legal_candidate_gate.py`)
- **Numeric Guard (`role_aware_numeric_guard.py`, `legal_candidate_gate.py`):** Đối chiếu con số mức phạt/thời hạn/tốc độ giữa câu trả lời và chunk nguồn; loại bỏ số thứ tự đầu dòng (`1.`, `2)`) trước khi kiểm tra số học để tránh từ chối nhầm danh sách thủ tục.
- **Forbidden Claim Guard (`source_verification.py`):** Ngăn các khẳng định cấm trên câu hỏi chuyển tiếp hiệu lực (như *"giấy phép tự động mất hiệu lực"*, *"mọi giấy chứng nhận cũ hết hiệu lực ngay"*), sử dụng kiểm tra cụm vị từ gắn kết (`composite-predicate guard`) thay vì khớp unigram rời rạc.

### 2.4. Giao diện Người dùng Hợp nhất (`frontend/`)
- Từ Phase 2 (`2c5fea61`), toàn bộ mã nguồn frontend được hợp nhất về **một thư mục duy nhất [`frontend/`](../frontend/)** (loại bỏ bản trùng lặp `frontend-v2/`).
- Các thành phần chính: [`App.tsx`](../frontend/src/App.tsx) (quản lý phiên, SSE/polling fallback, chống kẹt nút điều khiển `request_controls_stuck`), [`SourcePanel.tsx`](../frontend/src/components/SourcePanel.tsx) (danh sách trích dẫn, ngày hiệu lực, cấu trúc điều khoản), và [`CitationPdfViewer.tsx`](../frontend/src/components/CitationPdfViewer.tsx) (route `/viewer?citation=...` mở PDF theo trang `#page=...` và tô sáng `<mark>` đoạn luật áp dụng).
