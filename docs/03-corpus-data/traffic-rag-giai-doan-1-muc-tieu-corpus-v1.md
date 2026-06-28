# Traffic-RAG — Giai đoạn 1: Mục tiêu đã chốt & corpus lõi v1

Tài liệu này **chốt** nội dung mục §1 trong [traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md](traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md) (phạm vi sản phẩm, in/out-of-scope, refusal, niên độ metadata) và **danh sách corpus lõi v1** (ưu tiên ingest/index trước khi mở rộng v2).

Tham chiếu mục tiêu tổng quát: [traffic-rag-muc-tieu-va-pham-vi.md](traffic-rag-muc-tieu-va-pham-vi.md). Danh mục file gốc: [data.md](data.md).

---

## 1. Mục tiêu Giai đoạn 1 (đủ để bắt đầu ingest thử)

| Mục | Chốt |
|-----|--------|
| **Use case tối thiểu** | Trả lời câu hỏi phổ biến của người tham gia GTĐB và GPLX: **phạt / trừ điểm**, **quy tắc hành lang**, **đăng ký & biển**, **kiểm định & thủ tục**, kèm **trích dẫn** tới mức chi tiết có trong văn bản (Điều/Khoản/Điểm hoặc Mục/bảng). |
| **Chống ảo giác** | Không suy diễn **số** (tiền phạt, điểm trừ, thời hạn tước GPLX, …) khi chunk không chứa đúng căn cứ; ưu tiên **từ chối có kiểm soát** + hướng dẫn tra cứu (đúng tinh thần báo cáo tham khảo §1.1). |
| **Đa ý** | Phân tách câu hỏi nhiều phần; mỗi phần có trích dẫn hoặc được đánh dấu *không có trong corpus v1*. |
| **Corpus** | **8 file PDF trong manifest hiện tại** (7 `doc_id` duy nhất vì `LAW-TTATGTDB-2024` tách 2 phần); mở rộng v2 theo topic sau khi v1 ổn định metric. |

---

## 2. In-scope / Out-of-scope & refusal (v1)

### Trong phạm vi v1

- Câu hỏi có thể **giải đáp từ** các văn bản thuộc **bảng corpus v1** (mục 4) và **phần kèm** đã liệt kê trong [data.md](data.md) cho đúng `doc_id` đó.
- Tra cứu **định nghĩa, điều kiện, quy tắc, thủ tục, mức phạt** nếu nội dung nằm trong các văn bản đó.

### Ngoài phạm vi v1 (mặc định refuse / «chưa có trong v1»)

- Văn bản **không** nằm trong corpus v1 (dù đã có file trong `data/laws/raw` — ví dụ `TT-38`, `TT-51`, `TT-35`, `TT-72`, `TT-73`, BQP, QCVN TT 56, phụ lục NĐ 165, …): trả lời **không dùng** nội dung đó cho đến khi mở rộng corpus hoặc route rõ «ngoài v1».
- **Tư vấn pháp lý cá nhân hóa** thay luật sư / quyết định của cơ quan có thẩm quyền.
- **Tình huống thực tế không được văn bản điều chỉnh** (chỉ được phân tích nếu sau này có policy luồng suy luận có kiểm soát, gắn nhãn không phải trích dẫn pháp luật).
- **Pháp luật khác lĩnh vực** hoặc **giao thông không đường bộ** nếu không có trong v1.

### Refusal (policy ngắn)

1. **Thiếu chunk / thiếu căn cứ số** — không bỊa; trả lời phần chắc chắn + `refusal` cho phần còn lại (hoặc toàn bộ nếu không có đoạn nào liên quan).
2. **Hỏi ngoài v1** — mẫu: nêu corpus hiện tại chỉ gồm v1; gợi ý tra Cổng thông tin Chính phủ / văn bản gốc.
3. **Yêu cầu quyết định pháp lý chính thức** — từ chối + disclaimer.

---

## 3. Niên độ & metadata hiệu lực (v1)

- **Niên độ corpus v1:** khung **Luật / NĐ / TT 2024** (và TT/BCA/BQP liên quan trực tiếp đã chọn), bám nguồn PDF đã chuẩn hóa tên trong `data/laws/raw/`.
- **Trường metadata tối thiểu** (áp dụng khi ingest — khớp checklist §2):  
  `doc_id`, `official_symbol`, `title`, `issuer`, `status` (mặc định `active` cho v1 nếu chưa có bảng sửa đổi), `effective_date` / `version_date` (điền từ văn bản gốc hoặc Cổng dữ liệu khi có; trước đó để `null` + cờ `effective_date_verified: false`).
- **Không** trích dẫn «âm thầm» văn bản chưa ingest: filter retrieval theo **tập `doc_id` v1**.

---

## 4. Corpus lõi v1 — 8 file PDF đã lược bớt

Đường dẫn dưới đây là **tương đối** trong `data/laws/raw/` (cùng quy ước [data.md](data.md)).

| # | `doc_id` | Nhóm câu hỏi chính | File thân văn |
|---|----------|-------------------|---------------|
| 1 | `LAW-TTATGTDB-2024` | Luật nền TTATGTĐB 2024, phần quy định chung | `LAW-TTATGTDB-2024_bundle/LAW-TTATGTDB-2024__phan1.pdf` |
| 2 | `LAW-TTATGTDB-2024` | Luật nền TTATGTĐB 2024, phần quy tắc giao thông đường bộ | `LAW-TTATGTDB-2024_bundle/LAW-TTATGTDB-2024__phan2.pdf` |
| 3 | `LAW-DUONGBO-2024` | Luật nền hoạt động và quản lý đường bộ | `LAW-DUONGBO-2024_bundle/LAW-DUONGBO-2024.pdf` |
| 4 | `ND-165-2024` | Nghị định liên nhánh, hướng dẫn Luật Đường bộ và Điều 77 Luật TTATGTĐB | `ND-165-2024/ND-165-2024.pdf` |
| 5 | `ND-168-2024` | **Penalty / điểm / tước GPLX** | `LAW-TTATGTDB-2024_bundle/ND-168-2024.pdf` |
| 6 | `TT-47-2024-BGTVT` | **Kiểm định / chứng nhận ATKT&MT** | `LAW-TTATGTDB-2024_bundle/TT-47-2024-BGTVT.pdf` |
| 7 | `TT-65-2024-BCA` | Phục hồi điểm GPLX qua kiểm tra kiến thức pháp luật TTATGTĐB | `LAW-TTATGTDB-2024_bundle/TT-65-2024-BCA.pdf` |
| 8 | `TT-79-2024-BCA` | **Đăng ký / biển số** | `LAW-TTATGTDB-2024_bundle/TT-79-2024-BCA.pdf` |

**Ghi chú**

- Số lượng **8 file PDF** là lựa chọn đã lược bớt để kiểm soát chất lượng trước; riêng `LAW-TTATGTDB-2024` có 2 file PDF nhưng cùng một `doc_id`.
- Các nhóm **Penalty/points**, **Registry**, **Inspection/procedures** và nền **Rules-of-road cấp Luật** đều có đại diện; hai **Luật** đảm bảo `implements_laws` và cross-ref sau này.

---

## 5. Mở rộng v2 (không thuộc Giai đoạn 1 — chỉ định hướng)

- Theo **topic** trong [data.md](data.md): vận tải, hàng nguy hiểm, NĐ 165 (song luật), TT BQP, QCVN TT 56, phụ lục TT 53–55 chi tiết, …
- Mỗi lần mở rộng: cập nhật bảng corpus, glossary, gold set §9 checklist, và regression gate.

---

## Liên kết

- [traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md](traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md) — checklist đầy đủ (§1 đã thực hiện tại tài liệu này).
- [traffic-rag-muc-tieu-va-pham-vi.md](traffic-rag-muc-tieu-va-pham-vi.md) — mục tiêu sản phẩm.
- [data.md](data.md) — mapping file raw.
