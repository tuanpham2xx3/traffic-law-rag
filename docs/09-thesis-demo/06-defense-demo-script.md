# 06. Kịch bản Demo Bảo vệ Đồ án (6 Tình huống Tuyển chọn)

Kịch bản này dùng để trình diễn trực tiếp năng lực cốt lõi của **Traffic-RAG v1.0** trước Hội đồng, bao phủ đủ 6 nhóm năng lực: tra cứu đơn mệnh đề, phân rã đa mệnh đề P4, tiếng lóng tiếng Việt, hiệu lực chuyển tiếp, từ chối ngoài phạm vi và đối chiếu trích dẫn PDF.

> [!NOTE]
> Trước khi trình diễn, xác minh hệ thống bằng:
> `powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -VerifyOnly`
> Sau đó khởi chạy demo với P4 & ONNX reranker bật trong `.env` (`TRAFFIC_RAG_RERANKER_ENABLED=true`, `TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED=true`, `TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED=true`, `TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS=15000`).

---

## Tình huống 1 — Truy vấn Pháp lý Đơn mệnh đề (Single-Claim Statutory)

- **Câu hỏi demo:**
  > *"Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô chạy quá tốc độ quy định trên 20 km/h đến 35 km/h bị phạt tiền bao nhiêu?"*
- **Mã đối chiếu trong bộ kiểm thử:** `gqv2_ret_nd168_speed_20_to_35` (`Expanded90`)
- **Định tuyến & Xử lý kỳ vọng:**
  - `Parser V2` trích xuất phương tiện `xe ô tô`, khoảng tốc độ `20..35 km/h` (`SPEED_EXCESS`), không hỏi lại (`clarification` = không).
  - `BM25 Safe Router` + `ONNX INT8 Reranker` đưa bằng chứng về hạng 1.
- **Trích dẫn nguồn kỳ vọng:**
  - `ND-168-2024::dieu_6::khoan_6::diem_a::0103` — *Điều 6 khoản 6 điểm a Nghị định 168/2024/NĐ-CP* (phạt tiền từ **6.000.000 đồng đến 8.000.000 đồng**).
- **Điểm cần nhấn mạnh với Hội đồng:**
  - Hệ thống phân biệt chính xác biên tốc độ (`trên 20 km/h đến 35 km/h` tại `0103` so với `trên 35 km/h` tại `0107`) và `Numeric Guard` đối chiếu khớp con số mức phạt với chunk nguồn.

---

## Tình huống 2 — Truy vấn Đa mệnh đề Phạt tiền + Trừ điểm GPLX (P4 Claim-Wise Evidence Union)

- **Câu hỏi demo:**
  > *"Xe ô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông bị phạt tiền bao nhiêu và bị trừ bao nhiêu điểm giấy phép lái xe?"*
- **Mã đối chiếu trong bộ kiểm thử:** `multi_02_car_red_light_fine_points` (`Unseen Slang & Multi-Claim Suite`)
- **Định tuyến & Xử lý kỳ vọng:**
  - `P4 Claim-Wise Evidence Union` phát hiện `is_multi_claim=true` (`2` claim con: mức phạt tiền `monetary_penalty` và trừ điểm GPLX `license_points_suspension`).
  - Mỗi claim con được chấm điểm độc lập và hợp nhất có ngân sách; `Article-Clause Expansion` kéo thêm khoản trừ điểm tương ứng trong cùng `Điều 6` của `ND-168-2024`.
- **Trích dẫn nguồn kỳ vọng:**
  - `ND-168-2024::dieu_6::khoan_9::diem_b::0112` — *Điều 6 khoản 9 điểm b Nghị định 168/2024/NĐ-CP* (hành vi không chấp hành hiệu lệnh đèn tín hiệu, phạt tiền **18.000.000 – 20.000.000 đồng**).
  - Khi bật `TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED=true`, điều khoản liên kết cùng Điều về trừ điểm là `ND-168-2024::dieu_6::khoan_16::diem_b::0125` (*trừ 04 điểm GPLX* đối với điểm b khoản 9 Điều 6).
- **Điểm cần nhấn mạnh với Hội đồng:**
  - Giải thích trực tiếp lý do chọn **P4 kiến trúc** thay cho fine-tuning nhị phân: trên `validation70` slice đa mệnh đề, P4 nâng `All-fact@5` từ **`80% → 100%`** mà không cần mở locked test hay làm tụt đơn mệnh đề.

---

## Tình huống 3 — Tiếng lóng & Ngôn ngữ Tự nhiên Đời thường (Vietnamese Slang)

- **Câu hỏi demo:**
  > *"bằng cũ có cần đổi ngay ko?"*
- **Mã đối chiếu trong bộ kiểm thử:** `slang_01_old_license_exchange` (`Unseen Slang & Multi-Claim Suite`)
- **Định tuyến & Xử lý kỳ vọng:**
  - Vượt qua `conversation_fallback` phi xử phạt để vào truy hồi thực và kiểm chứng nguồn (`status=completed`, `source_verdict=passed`; thời gian đo benchmark `2141.16 ms`).
- **Trích dẫn nguồn kỳ vọng:**
  - `TT-79-2024-BCA::dieu_18::khoan_6::0127` (*Điều 18 khoản 6 Thông tư 79/2024/TT-BCA*)
  - `TT-13-2025-BCA::dieu_14::khoan_1::0180` (*Điều 14 khoản 1 Thông tư 13/2025/TT-BCA*)
- **Điểm cần nhấn mạnh với Hội đồng:**
  - Câu hỏi viết tắt không dấu chuẩn pháp lý (`"bằng cũ"`, `"ko"`) vẫn được ánh xạ tới quy định chuyển tiếp hiện hành, thuộc nhóm **`14/16` (`87.50%`)** câu unseen đạt chuẩn ở Phase 4.

---

## Tình huống 4 — Hiệu lực Chuyển tiếp / Thời điểm Áp dụng (Transition & Temporal Validity)

- **Câu hỏi demo:**
  > *"GPLX hạng A1 cấp trước ngày Luật mới có hiệu lực, nếu chưa đổi hoặc cấp lại, được tiếp tục lái loại xe nào?"*
- **Mã đối chiếu trong bộ kiểm thử:** `gqv2_new_dev_016_old_a1_unexchanged_scope` (`Expanded90`, cũng kiểm định chéo ở Phase 2 `AUDIT.md`)
- **Định tuyến & Xử lý kỳ vọng:**
  - Định tuyến vào nhánh tham chiếu chuyển tiếp (`status=completed`, `source_verdict=passed`, `forbidden_hits=[]`).
- **Trích dẫn nguồn kỳ vọng:**
  - `LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_a::0624` — *Điều 89 khoản 2 điểm a Luật TTATGTĐB 2024* (tiếp tục điều khiển xe mô tô hai bánh dung tích xi-lanh từ 50 cm³ đến dưới 175 cm³ hoặc công suất động cơ điện từ 04 kW đến dưới 14 kW).
  - `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_a::0635` — *Điều 89 khoản 3 điểm a Luật TTATGTĐB 2024* (quy định trường hợp thực hiện đổi, cấp lại).
- **Điểm cần nhấn mạnh với Hội đồng:**
  - Trình diễn bản vá Phase 2 tại `traffic_rag/runtime/source_verification.py`: `composite-predicate guard` ngăn lỗi nhận diện nhầm unigram (`"từ 50 cm3"` + `"có hiệu lực"` từng bị đánh dấu nhầm là khẳng định cấm `"tự động mất hiệu lực"`), đưa `transition_forbidden_claim_triggered` từ `2/2` về **`0/2`**.

---

## Tình huống 5 — Từ chối An toàn Ngoài Phạm vi (Out-of-Scope Refusal)

- **Câu hỏi demo:**
  > *"Phí qua trạm BOT quốc lộ 1 cho xe tải năm 2026 là bao nhiêu tiền?"*
  *(Hoặc biến thể Expanded90: `"Mức phí sử dụng đường bộ năm 2026 cho xe con là bao nhiêu?"` — `gqv2_rag_unanswerable_toll_fee_2026`)*
- **Mã đối chiếu trong bộ kiểm thử:** `oos_01_bot_toll_fee_2026` (`Unseen Slang Suite`)
- **Định tuyến & Xử lý kỳ vọng:**
  - `rf15_scope_policy.py` (`classify_legal_scope`) chặn ngay trước bước sinh câu trả lời (`status=refused`, `source_verdict=unsupported_scope`, `0` trích dẫn, thời gian phản hồi **`3.61 ms`**).
- **Thông điệp trả về:**
  - Thông báo rõ ràng nội dung thuộc giao thông/biểu phí ngoài bộ văn bản hiện tại, không bịa con số mức phí.
- **Điểm cần nhấn mạnh với Hội đồng:**
  - Hệ thống giữ **`3/3`** từ chối đúng trên `Expanded90` và **`4/4`** trên bộ `Unseen`, chứng minh giảm false refusal (`97.70%` answerable completed) không đánh đổi bằng việc nới lỏng halluncination.

---

## Tình huống 6 — Trình diễn Truy vết Trích dẫn & Trình xem PDF (`/viewer`)

- **Thao tác trên giao diện `frontend/` (sau khi chạy Tình huống 1, 2 hoặc 4):**
  1. Ở khung trả lời (`MessageBubble`), chỉ vào thẻ trích dẫn `[1]` hoặc chọn trực tiếp mục nguồn ở panel bên phải (`SourcePanel`: *"Nguồn chính thức — Trích dẫn và hiệu lực"*).
  2. Quan sát siêu dữ liệu hiển thị: Số hiệu văn bản (`official_symbol`), trạng thái kiểm chứng (`verifierStatus`), ngày hiệu lực (`effectiveDateVerified`), và cây cấu trúc (`Chương -> Mục -> Điều -> Khoản -> Điểm`).
  3. Bấm liên kết **"Mở PDF tại trang ..."** để mở tab mới tới route `/viewer?citation=<citation_id>` ([`CitationPdfViewer.tsx`](../../frontend/src/components/CitationPdfViewer.tsx)).
  4. Backend tiếp nhận `POST /v1/citations/resolve` ([`app.py`](../../traffic_rag/api/app.py)), trả về `pdf_url` (khi biến `TRAFFIC_RAG_PDF_BASE_URL` được cấu hình trỏ tới kho PDF nguồn, ánh xạ qua `_PDF_KEYS` trong [`citations.py`](../../traffic_rag/runtime/citations.py)) và `text` của chunk.
  5. Giao diện `/viewer` hiển thị khung `<iframe>` PDF gốc bên trái và thẻ **"Đoạn luật áp dụng"** tô sáng `<mark>` toàn văn điều khoản bên phải để đối chiếu tức thời.
- **Lưu ý minh bạch khi demo:** Nếu chưa đặt `TRAFFIC_RAG_PDF_BASE_URL` hoặc chạy trên chunk chưa có `page_start` (`0/4.825` chunk hiện tại có số trang), chủ động giải thích cho Hội đồng rằng `page_start` mặc định về `#page=1` và phần `<mark>` bên phải vẫn hiển thị nguyên văn điều luật đã xác minh (xem [05-limitations-and-next-work.md](./05-limitations-and-next-work.md)).
