# Traffic-RAG — Mục tiêu và phạm vi dự án

## Tóm tắt

**Traffic-RAG** là trợ lý AI trả lời câu hỏi về **pháp luật giao thông đường bộ Việt Nam**, ưu tiên **khung pháp lý mới (2024–2025)** gồm Luật, Nghị định và Thông tư đã được phân loại trong danh mục dự án (tham chiếu [data.md](data.md) và tài liệu phân loại metadata).

---

## Mục tiêu cụ thể

### 1. Trả lời bám sát văn bản gốc

- Mỗi câu trả lời **trích dẫn rõ nguồn** tới mức chi tiết **nhỏ nhất có trong văn bản** (ví dụ: **Điều / Khoản / Điểm** đối với Luật, Nghị định; **Mục / Tiểu mục / bảng** đối với Thông tư hoặc Quy chuẩn kỹ thuật khi không có cấu trúc Điều-Khoản-Điểm).
- Không diễn giải thành “số điều giả” hoặc trộn nội dung hai điều khác nhau nếu văn bản không cho phép suy ra.

### 2. Chống ảo giác (hallucination)

- **Không bịa** mức phạt tiền, mức trừ điểm, thời hạn tước GPLX, hoặc con số cụ thể nếu chunk / ngữ cảnh không chứa đúng nội dung đó.
- Khi **không đủ căn cứ** trong kho tri thức đã truy xuất: trả lời theo hướng **từ chối có kiểm soát** (nêu rõ phần chưa có trong tài liệu, gợi ý tra cứu điều khoản hoặc cơ quan có thẩm quyền), thay vì suy đoán.
- Phân biệt rõ **niên hạn văn bản** (ví dụ bộ luật 2024) với câu hỏi mang ngữ cảnh “trước đây / sau này” nếu sau này corpus mở rộng.

### 3. Xử lý đa ý (multi-intent)

- Một câu hỏi tự nhiên có thể gói **nhiều câu con** (ví dụ: mức phạt + trừ điểm GPLX + tước quyền sử dụng GPLX + xử lý hành chính đối với phương tiện).
- Hệ thống **phân tách ý** (decompose), trả lời **từng phần có căn cứ**, mỗi phần kèm trích dẫn; phần không có trong corpus thì xử lý theo mục 2.

### 4. Giải quyết cross-reference (tham chiếu chéo)

- Khi điều khoản A **dẫn chiếu** tới điều khoản B (cùng văn bản hoặc văn bản khác trong phạm vi corpus), pipeline **bổ sung ngữ cảnh** cho B (retrieval lần hai, graph, hoặc rule theo bảng mapping — tùy kiến trúc triển khai).
- Có **giới hạn độ sâu / số bước** kéo tham chiếu để tránh nổ tổ hợp ngữ cảnh và vượt token.

### 5. Định tuyến đa intent (routing)

- Phân luồng rõ: **Q&A pháp luật trong phạm vi corpus** / **chit-chat** / **tra cứu thông tin ngoài văn bản (web)** / **out-of-scope** (không phải pháp luật GTĐB VN, hoặc không thuộc niên độ đã ingest).
- Chỉ dùng nội dung web hoặc mô hình “suy luận tự do” khi **đã chọn đúng luồng** và có chính sách rõ (ví dụ: web chỉ để bổ sung tin **không** mang tính quy phạm pháp luật, hoặc từ chối nếu dự án chỉ cho phép corpus khép kín).

---

## Phạm vi (scope)

### Trong phạm vi

- Câu hỏi có thể giải đáp từ **văn bản pháp luật và dưới luật** đã được đưa vào hệ thống (Luật TTATGTĐB, Luật Đường bộ, Nghị định, Thông tư theo danh mục dự án).
- Tra cứu **định nghĩa, điều kiện, thủ tục, mức phạt, quy tắc kỹ thuật** ghi trong các văn bản đó.

### Ngoài phạm vi (cần từ chối hoặc chuyển hướng)

- **Tư vấn pháp lý cá nhân hóa** thay cho luật sư / quyết định của cơ quan có thẩm quyền.
- **Tình huống thực tế chưa có trong văn bản** (chỉ được phân tích nếu dự án sau này cho phép luồng suy luận có kiểm soát và gắn nhãn “không phải trích dẫn pháp luật”).
- **Pháp luật khác lĩnh vực** hoặc giao thông **không phải đường bộ** nếu không nằm trong corpus đã khai báo.

---

## Điều chỉnh so với phrasing ban đầu (để tránh hiểu nhầm)

| Ý gốc | Gợi ý |
|--------|--------|
| Trích dẫn tới “điểm/khoản/điều” | Bổ sung **Mục/bảng** cho TT và QCVN; không ép mọi nguồn vào cấu trúc Điều-Khoản-Điểm nếu văn bản không có. |
| Chống ảo giác | Thêm **không suy diễn số liệu** và **niên độ văn bản** khi người dùng hỏi lịch sử hoặc so sánh thời điểm. |
| Cross-reference | Thêm **giới hạn độ sâu** và chi phí token. |
| Routing | Thêm **miễn trừ**: không phải quyết định pháp lý chính thức; khuyến nghị xác minh tại văn bản gốc / Cổng thông tin Chính phủ / cơ quan ban hành khi cần. |

---

## Tiêu chí thành công (đo lường sau này — gợi ý)

- Tỷ lệ câu trả lời có **ít nhất một trích dẫn** đúng cấp chi tiết với chunk nguồn.
- Tỷ lệ câu hỏi “có số” mà hệ thống **không** bịa khi thiếu chunk (precision trên tập kiểm thử).
- Đa ý: tỷ lệ câu con được trả lời đủ với trích dẫn tương ứng hoặc được đánh dấu “không có trong corpus”.

---

## Liên kết tài liệu nội bộ

- [data.md](data.md) — danh mục văn bản 2024.
- [traffic-rag-giai-doan-1-muc-tieu-corpus-v1.md](traffic-rag-giai-doan-1-muc-tieu-corpus-v1.md) — **Giai đoạn 1:** mục tiêu đã chốt, in/out-of-scope, refusal, metadata niên độ, **corpus lõi v1** (10 `doc_id`).
- [rag_phân_loại_văn_bản_gt_7158f40a.plan.md](rag_phân_loại_văn_bản_gt_7158f40a.plan.md) — phân loại `doc_id`, `doc_role`, metadata chunk, glossary, NĐ 165 hai tầng danh mục / một ingest.
