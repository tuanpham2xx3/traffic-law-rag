# Traffic-RAG — Việc cần làm (đúc kết từ báo cáo hệ thống tham khảo)

Tài liệu này rút ra checklist triển khai cho dự án **Traffic-RAG** hiện tại, tham chiếu trực tiếp từ các quyết định/kỹ thuật trong [bao_cao_he_thong_tham_khao.md](bao_cao_he_thong_tham_khao.md), nhưng **điều chỉnh để khớp kiến trúc bạn đã chốt**:

- Router + specialized engines
- Location-first cho truy vấn có trích dẫn
- Rule-based calculator cho phần phạt/điểm/tước/giữ xe
- Corpus lõi v1 trước, mở rộng v2 theo topic

---

## 1) Chốt phạm vi sản phẩm và corpus lõi v1

- [x] **Xác định “core v1”** (6–12 văn bản) theo 4 nhóm câu hỏi phổ biến — **đã chốt 10 `doc_id`** trong [traffic-rag-giai-doan-1-muc-tieu-corpus-v1.md](traffic-rag-giai-doan-1-muc-tieu-corpus-v1.md):
  - **Penalty/points**: `ND-168-2024` + nền `LAW-TTATGTDB-2024`, `LAW-DUONGBO-2024`; bổ trợ `TT-73-2024-BCA`
  - **Rules-of-road**: `TT-38-2024-BGTVT`, `TT-51-2024-BGTVT` (+ `__kem`)
  - **Registry/plates**: `TT-79-2024-BCA`
  - **Inspection/procedures**: `TT-47-2024-BGTVT`; thêm `TT-35-2024-BGTVT` (GPLX), `TT-72-2024-BCA` (TNGT + biểu mẫu)
- [x] Định nghĩa rõ **in-scope/out-of-scope** và policy **refusal** — xem cùng file trên (mục 2).
- [x] Chốt **niên độ** và **trạng thái hiệu lực** (metadata `status`, `effective_date`, `version_date`) — xem cùng file (mục 3).

---

## 2) Data ingestion (chuẩn hoá PDF → Markdown/JSON) — “làm sạch trước, embed sau”

Đúc kết từ §2 báo cáo: pipeline offline, idempotent, dùng `pdfplumber`, xử lý bảng và nhiễu PDF rất kỹ.

**Triển khai trong repo:** package `ingestion/` (`py -m ingestion`), manifest [data/laws/corpus_v1_manifest.yaml](../data/laws/corpus_v1_manifest.yaml), hướng dẫn [README.md](../README.md); pytest `tests/test_ingestion_unit.py`.

- [x] Xây dựng pipeline ingest **offline + idempotent** (chạy lại được khi thêm văn bản).
- [x] Chuẩn hoá đầu ra ở mức **Markdown sạch** (giữ cấu trúc Chương/Điều/Khoản/Điểm).
- [x] Xử lý **bảng** để tránh duplicate:
  - lọc text “trong bbox bảng”
  - render bảng riêng thành Markdown table
- [x] Chuẩn hoá Unicode (NFC), loại header/footer/page number, merge dòng gãy câu (line-merge có điều kiện).
- [x] Output mỗi văn bản có:
  - `official_symbol` (vd `168/2024/NĐ-CP`)
  - `title`
  - `issuer`
  - `status` (active/…)
  - cảnh báo (warning) nếu văn bản bị sửa đổi/một phần bãi bỏ.

**Ghi chú quan trọng (học từ báo cáo):** có thể có file raw “rơi rớt” (rỗng sau cleaning hoặc ngoài scope) → pipeline nên skip an toàn.

---

## 3) Chunking phân cấp + index “location-first ready”

Đúc kết từ §3 báo cáo: hierarchical splitter theo Điều→Khoản→Điểm với ngưỡng token; chunk được “làm giàu” bằng tiêu đề điều khoản.

- [ ] Chọn chiến lược chunking **phân cấp** (Điều/Khoản/Điểm), có ngưỡng dài để split sâu hơn.
- [ ] Với mỗi chunk, bắt buộc lưu:
  - `doc_id` (chuẩn hoá nội bộ)
  - `official_symbol`
  - `article_path` chuẩn hoá (Dieu/Khoan/Diem, hoặc Mục/Bảng/Phụ lục nếu TT/QCVN)
  - `chunk_id`
  - `level` (Dieu/Khoan/Diem/…)
  - `topics[]`, `implements_laws[]`
- [ ] “Enrichment”: prepend vào chunk dòng kiểu “Văn bản: … | Điều …: …” để tăng retrieval.
- [ ] Deduplication theo hash nội dung để tránh chunk trùng (văn bản trích dẫn lặp).

---

## 4) Embedding + Indexing + Sparse

Đúc kết từ §4–§5 báo cáo: dùng E5-small đa ngôn ngữ, Qdrant để có metadata filter; BM25 để gỡ các câu “từ khoá”.

- [ ] Chọn embedding model đủ tốt cho tiếng Việt (báo cáo dùng `intfloat/multilingual-e5-small`).
- [ ] Vector DB ưu tiên có **metadata filter** (báo cáo chọn Qdrant vì filter quan trọng).
- [ ] Duy trì **Sparse BM25** (đặc biệt hữu dụng khi user hỏi “vượt_đèn_đỏ”, “nồng_độ_cồn”…).
- [ ] Thiết kế payload index cho các filter thường dùng: `status`, `doc_id`, `issuer`, `effective_date`, `topics`.

---

## 5) Retrieval: Hybrid + Cross-ref (nhưng phải khớp kiến trúc mới)

Đúc kết từ §6 báo cáo: Dense+Sparse→RRF→(opt) rerank→siblings→cross-ref; và kết luận RQ9: rewrite turn đầu làm hại.

### 5.1 Router + specialized engines (thay vì 1 legal_rag)

- [ ] Định nghĩa **router**: legal vs chit-chat vs web vs out-of-scope.
- [ ] Trong legal: route vào **engine** theo intent:
  - penalty/points → EnginePenalty
  - rules-of-road → EngineRulesOfRoad
  - procedures → EngineProcedures
  - registry/plates → EngineRegistryPlates
  - transport/infrastructure → EngineTransportInfrastructure
- [ ] Mỗi engine có policy riêng:
  - filter `doc_role`/`topics`
  - top_k/latency budget
  - prompt/rule khác nhau

### 5.2 Location-first (bắt buộc cho “Điều/Khoản/Điểm …”)

Đây là phần bạn chốt, và báo cáo cũng có “reference-pass” (lookup cấu trúc).

- [ ] Parser nhận dạng location (Điều/Khoản/Điểm + doc hint).
- [ ] Lookup theo `official_symbol` + `article_path` → trả về chunk đúng.
- [ ] Fallback: nếu parse fail → similarity hybrid retrieval.

### 5.3 Hybrid retrieval (cho truy vấn không có trích dẫn)

- [ ] Dense + Sparse → hợp nhất bằng **RRF** (tránh chuẩn hoá score khác thang).
- [ ] Sibling enrichment (± khoản) cho các điều khoản dạng liệt kê dài.
- [ ] Cross-reference pass:
  - scan top primary chunks để tìm pattern “điểm … khoản … điều …”
  - kéo thêm các chunk được dẫn chiếu (cap số chunk để tránh phình context)

### 5.4 Query rewrite

- [ ] Áp dụng kết luận RQ9 từ báo cáo: **không rewrite ở turn đầu** (giữ nguyên câu user).
- [ ] Chỉ resolve history/standalone khi có chat_history.

---

## 6) Generation: structured output + citation sanitation + refusal kỷ luật

Đúc kết từ §7 báo cáo: prompt rules tăng Cit-R và refusal; thêm “citation sanitation” để chặn citation ảo.

- [ ] Output chuẩn (JSON/Pydantic-style):
  - `answer_markdown`
  - `citations[]` (doc_id + dieu/khoan/diem hoặc article_path)
  - `sub_answers[]` cho multi-intent
  - `refusal` + `refusal_reason`
- [ ] Prompt rules tối thiểu:
  - chỉ dùng NGỮ CẢNH
  - mọi con số phải có citation
  - thiếu ngữ cảnh → refuse / partial answer
  - format rõ ràng cho multi-intent
- [ ] **Citation sanitation**: loại mọi citation không khớp chunk metadata trong context.

---

## 7) Rule-based calculator (phần phạt/điểm/tước/giữ xe) — điểm khác biệt lớn của dự án hiện tại

Báo cáo tham khảo “ghép cross-ref” bằng prompt rules; dự án hiện tại nên làm **deterministic** để giảm bịa số.

- [ ] Thiết kế schema “kết quả tính”:
  - `fine_range` (min/max)
  - `points_deducted`
  - `license_suspension` (thời hạn/điều kiện)
  - `vehicle_measure` (tạm giữ/khác)
- [ ] Định nghĩa pipeline:
  1. EnginePenalty retrieval + location-first nếu có
  2. Cross-ref pull (điều khoản dẫn chiếu về điểm)
  3. Rule-calculator ráp kết quả (không dùng LLM cho số liệu)
  4. LLM chỉ diễn giải + trình bày + gắn citation

---

## 8) Agent workflow và fallback web (tuỳ policy)

Đúc kết từ §8 báo cáo: analyzer structured output; fallback web; HITL interrupt trước web_finalize.

- [ ] Analyzer một call, structured output:
  - `category` (legal/chit/web/out)
  - `standalone_query`
  - `expanded_query` (chỉ dùng khi có history)
  - `engine` (nếu legal)
- [ ] Nếu có web_search: cân nhắc HITL (approve/reject) để tránh đưa luật “không chắc” từ internet vào câu trả lời pháp lý.
- [ ] Out-of-scope template: không gọi LLM để tiết kiệm chi phí.

---

## 9) Đánh giá và regression gate (để không “trôi chất lượng”)

Đúc kết từ §10–§12 báo cáo: gold set, Cit-R, refusal rate; RAGAS-lite để tránh throttle; CI gate Recall@10.

- [ ] Tạo **gold dataset v1** (tối thiểu 25–50 câu) tập trung 4 nhóm core v1.
- [ ] Metric tối thiểu:
  - Recall@K / MRR cho retrieval
  - Citation precision/recall (Cit-P/Cit-R)
  - Refusal rate (kết hợp với Cit-R để đọc đúng)
- [ ] Regression test trong CI:
  - chạy subset queries, assert Recall@10 ≥ ngưỡng
  - (tuỳ) assert Cit-R ≥ ngưỡng cho penalty queries
- [ ] Nếu dùng judge (RAGAS): bắt đầu bằng **RAGAS-lite** (1 call/metric/sample) để tránh RPM limit.

---

## 10) Observability + cost control

Đúc kết từ §11 báo cáo: legal_rag là cost center; analyzer rẻ; cần tracing.

- [ ] Bật tracing (LangSmith hoặc tương đương) để biết token/latency theo node/engine.
- [ ] Đặt budget:
  - giảm số chunk đưa vào prompt (top_k nhỏ + rerank nhẹ)
  - ưu tiên deterministic calculator cho phần “có số”
- [ ] Log key markers: route engine nào, retrieve được bao nhiêu chunk, cross-ref kéo thêm bao nhiêu.

---

## 11) Kế hoạch mở rộng v2

- [ ] Mở rộng theo topic (vận tải, hàng nguy hiểm, giám sát, BQP…)
- [ ] Mỗi lần thêm topic:
  - cập nhật glossary + doc_role/topic mapping
  - thêm ít nhất vài câu gold + regression gate
  - tái index offline

