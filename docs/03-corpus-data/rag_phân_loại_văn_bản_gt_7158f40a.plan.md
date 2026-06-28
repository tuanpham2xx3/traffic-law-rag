---
name: RAG phân loại văn bản GT
overview: doc_id, doc_role, cây pháp điển; NĐ 165 hai dòng danh mục + một ingest; glossary viết tắt; metadata chunk — bám [docs/03-corpus-data/data.md](c:\PROJECT\GP\docs\03-corpus-data\data.md).
todos:
  - id: normalize-catalog
    content: "Danh mục cây luật: NĐ 165 hai dòng (cùng doc_id); kho RAG: một ingest + implements_laws; TT đủ hậu tố CQ"
    status: completed
  - id: doc-id-name-role
    content: "Bảng mục 0 + NĐ 165: hai catalog_entry / một ingest / implements_laws — chuyển vào DB khi triển khai"
    status: pending
  - id: nd165-rag-impl
    content: "Khi code ingest: một file NĐ 165, chunk gắn implements_laws cả hai luật; UI đọc bảng CAT-ND165-*"
    status: pending
  - id: topic-taxonomy
    content: Khóa 8–12 topic và gán mỗi văn bản trong data.md vào topic + parent_law[]
    status: pending
  - id: chunk-metadata
    content: Định schema metadata chunk (doc_id, Điều, topics, audience, effective_date)
    status: pending
  - id: corpus-core-v1
    content: "Chốt corpus lõi v1 (6–12 văn bản) + tiêu chí mở rộng v2 theo topic — xem docs/03-corpus-data/traffic-rag-giai-doan-1-muc-tieu-corpus-v1.md"
    status: completed
  - id: router-specialized-engines
    content: "Thiết kế router + specialized engines (penalty/rules/procedures/registry/technical) + schema output chung"
    status: pending
  - id: location-first
    content: "Thiết kế Location-first: parser trích dẫn Điều/Khoản/Điểm/Mục/Bảng + lookup cấu trúc theo doc_id"
    status: pending
  - id: rule-calculator
    content: "Thiết kế rule-based calculator cho phần phạt/điểm/tước/giữ xe: lấy điều khoản từ RAG, ráp kết quả deterministically"
    status: pending
  - id: law-article-mapping
    content: Làm dần bảng map Luật Điều ↔ NĐ/TT theo topic ưu tiên
    status: pending
  - id: glossary-abbrev
    content: "Bảng glossary (viết tắt ↔ đầy đủ): ingest nhẹ hoặc file tham chiếu + optional query expansion"
    status: pending
  - id: raw-laws-rename
    content: "Đồng bộ tên file data/laws/raw theo doc_id + suffix phụ lục (đã thực hiện; xem mục 6b)"
    status: completed
isProject: false
---

# Tư vấn phân loại và sắp xếp nguồn cho Agent RAG (luật GTĐB VN)

## Bối cảnh từ [docs/03-corpus-data/data.md](c:\PROJECT\GP\docs\03-corpus-data\data.md)

Bạn đã có **2 Luật gốc** (2024): *Luật Trật tự, an toàn giao thông đường bộ* và *Luật Đường bộ*; phần còn lại là **Nghị định (NĐ-CP)** và **Thông tư (TT)** của các Bộ (BGTVT, BCA, BYT, BQP).

**NĐ 165/2024 — hai tầng (đã áp dụng trong tài liệu này):**

| Tầng | Cách làm |
|------|-----------|
| **Danh mục / cây theo Luật** (UI, Excel, [data.md](c:\PROJECT\GP\docs\03-corpus-data\data.md)) | **Hai dòng**: cùng `doc_id` = `ND-165-2024`, khác `catalog_anchor_law` — một dòng gắn nhánh *Luật TTATGTĐB* (nhấn mạnh Điều 77), một dòng gắn nhánh *Luật Đường bộ*. Phản ánh đúng việc văn bản hướng dẫn **cả hai** luật. |
| **Kho tri thức RAG** (ingest, vector) | **Một nguồn** PDF/HTML duy nhất; mọi chunk mang `implements_laws: ["LAW-DUONGBO-2024", "LAW-TTATGTDB-2024"]` và ghi chú phạm vi *Điều 77* nếu cần filter theo điều luật. **Không** embed hai bản trùng nội dung. |

**Lưu ý trùng số:** `Thông tư 36` có hai văn bản khác Bộ (**36/TT-BYT** vs **36/TT-BGTVT**) — metadata phải có **mã đầy đủ** (số + ký hiệu cơ quan), không chỉ “TT 36”.

---

## 0. Quy ước `doc_id` và danh mục **tên – vai trò**

### Quy ước `doc_id` (ASCII, ổn định cho DB và filter)

| Loại | Mẫu | Ví dụ |
|------|-----|--------|
| Luật | `LAW-{tên_viết_tắt}-YYYY` | `LAW-TTATGTDB-2024` |
| Nghị định | `ND-{số}-YYYY` | `ND-168-2024` |
| Thông tư | `TT-{số}-YYYY-{CQ}` | `TT-36-2024-BGTVT` |

**Hậu tố cơ quan (`CQ`):** `BGTVT` | `BCA` | `BYT` | `BQP`. Bắt buộc với TT; phân biệt **TT-69-2024-BCA** và **TT-69-2024-BQP**.

**Trường bổ sung (không thay `doc_id`):** `official_symbol` đầy đủ (ví dụ `168/2024/NĐ-CP`, `36/2024/TT-BGTVT`) để hiển thị cho người dùng và trích dẫn pháp lý.

### Vai trò (`doc_role`) — dùng cho routing RAG và mức ưu tiên trả lời

Mỗi văn bản gắn **một** `doc_role` chính (có thể thêm `secondary_topics[]` sau):

| `doc_role` | Ý nghĩa ngắn |
|------------|----------------|
| `primary_law` | Luật do QH ban hành; khung quy phạm cao nhất trong corpus |
| `implementing_decree` | NĐ CP chi tiết thi hành luật (điều kiện, khung thủ tục, phạm vi CP) |
| `sanctions_administrative` | NĐ/TT tập trung **xử phạt VPHC**, trừ điểm, phục hồi điểm GPLX |
| `licensing_training` | Đào tạo, sát hạch, cấp/thu hồi GPLX (dân sự hoặc quân sự) |
| `vehicle_registration_plates` | Đăng ký, biển số, đấu giá biển |
| `technical_regulation` | QCVN, báo hiệu, yêu cầu kỹ thuật xe/cơ sở (kỹ thuật sâu) |
| `administrative_procedures` | Trình tự, thủ tục hành chính (cấp giấy, chứng nhận, kiểm định…) |
| `enforcement_operations` | Tuần tra, kiểm soát, xử lý vi phạm, điều tra TNGT, chỉ huy giao thông |
| `surveillance_data_systems` | Hệ thống giám sát, thiết bị ghi hình/hành trình, trung tâm dữ liệu |
| `commercial_transport_infrastructure` | Vận tải hành khách/hàng, bến bãi, KCHT đường bộ, phí, cao tốc |
| `health_eligibility` | Tiêu chuẩn và khám sức khỏe người lái |
| `defense_military_vehicles` | Xe, GPLX, kiểm định, kiểm soát thuộc phạm vi BQP |

### Bảng master: `doc_id` | Tên hiển thị | `doc_role`

**Luật**

| doc_id | Tên (hiển thị / metadata `title`) | doc_role |
|--------|-----------------------------------|----------|
| `LAW-TTATGTDB-2024` | Luật Trật tự, an toàn giao thông đường bộ 2024 | `primary_law` |
| `LAW-DUONGBO-2024` | Luật Đường bộ 2024 | `primary_law` |

**Nghị định** (bảng dưới = **một dòng trên mỗi văn bản** duy nhất về mặt pháp lý; riêng NĐ 165 thêm **bảng danh mục cây luật** ngay sau bảng này)

| doc_id | Tên | doc_role |
|--------|-----|----------|
| `ND-168-2024` | NĐ 168/2024/NĐ-CP — Xử phạt VPHC về TTATGTĐB; trừ điểm, phục hồi điểm GPLX | `sanctions_administrative` |
| `ND-165-2024` | NĐ 165/2024/NĐ-CP — Hướng dẫn Luật Đường bộ 2024 và Điều 77 Luật TTATGTĐB 2024 | `implementing_decree` |
| `ND-166-2024` | NĐ 166/2024/NĐ-CP — ĐK kinh doanh kiểm định; tổ chức đăng kiểm; niên hạn xe cơ giới | `implementing_decree` |
| `ND-160-2024` | NĐ 160/2024/NĐ-CP — Đào tạo và sát hạch lái xe | `licensing_training` |
| `ND-161-2024` | NĐ 161/2024/NĐ-CP — Hàng hóa nguy hiểm, vận chuyển, GPLập/tập huấn lái áp tải | `implementing_decree` |
| `ND-156-2024` | NĐ 156/2024/NĐ-CP — Đấu giá biển số xe | `vehicle_registration_plates` |
| `ND-151-2024` | NĐ 151/2024/NĐ-CP — Hướng dẫn Luật TTATGTĐB | `implementing_decree` |
| `ND-158-2024` | NĐ 158/2024/NĐ-CP — Hoạt động vận tải đường bộ | `commercial_transport_infrastructure` |
| `ND-130-2024` | NĐ 130/2024/NĐ-CP — Thu phí sử dụng đường bộ cao tốc (chủ sở hữu toàn dân) | `commercial_transport_infrastructure` |
| `ND-119-2024` | NĐ 119/2024/NĐ-CP — Thanh toán điện tử giao thông đường bộ | `commercial_transport_infrastructure` |

**Hai dòng danh mục cây luật cho cùng văn bản `ND-165-2024`** (dùng cho UI / phân nhánh; `catalog_entry_id` tùy hệ thống, ví dụ UUID hoặc chuỗi dưới đây)

| catalog_entry_id | doc_id | catalog_anchor_law | Ghi chú ngắn |
|--------------------|--------|----------------------|---------------|
| `CAT-ND165-TTATGTDB` | `ND-165-2024` | `LAW-TTATGTDB-2024` | Liên kết nhánh luật TTATGT; hướng dẫn **Điều 77** Luật TTATGTĐB (cùng NĐ hướng dẫn Luật Đường bộ). |
| `CAT-ND165-DUONGBO` | `ND-165-2024` | `LAW-DUONGBO-2024` | Liên kết nhánh Luật Đường bộ 2024. |

**Thông tư Bộ Y tế**

| doc_id | Tên | doc_role |
|--------|-----|----------|
| `TT-36-2024-BYT` | TT 36/2024/TT-BYT — Sức khỏe, khám SK người lái / XMCĐ; CSDL sức khỏe | `health_eligibility` |

**Thông tư Bộ Công an**

| doc_id | Tên | doc_role |
|--------|-----|----------|
| `TT-83-2024-BCA` | TT 83/2024/TT-BCA — Hệ thống giám sát ANTT, TTATGTĐB | `surveillance_data_systems` |
| `TT-73-2024-BCA` | TT 73/2024/TT-BCA — Tuần tra, kiểm soát, xử lý vi phạm CSGT | `enforcement_operations` |
| `TT-79-2024-BCA` | TT 79/2024/TT-BCA — Cấp, thu hồi chứng nhận đăng ký xe, biển số | `vehicle_registration_plates` |
| `TT-82-2024-BCA` | TT 82/2024/TT-BCA — Chứng nhận CL ATKT & BVMT (NK, SX, LR, cải tạo, kiểm định) thuộc BCA | `administrative_procedures` |
| `TT-81-2024-BCA` | TT 81/2024/TT-BCA — QCVN biển số xe (BCA) | `technical_regulation` |
| `TT-72-2024-BCA` | TT 72/2024/TT-BCA — Quy trình điều tra, giải quyết TNGT (CSGT) | `enforcement_operations` |
| `TT-62-2024-BCA` | TT 62/2024/TT-BCA — QCVN hệ thống giám sát, thiết bị hành trình/ghi hình, trung tâm chỉ huy | `technical_regulation` |
| `TT-69-2024-BCA` | TT 69/2024/TT-BCA — Chỉ huy, điều khiển giao thông (CSGT) | `enforcement_operations` |
| `TT-65-2024-BCA` | TT 65/2024/TT-BCA — Kiểm tra kiến thức pháp luật để phục hồi điểm GPLX | `sanctions_administrative` |
| `TT-71-2024-BCA` | TT 71/2024/TT-BCA — Quản lý, vận hành CSDL thiết bị giám sát hành trình & ghi hình lái xe | `surveillance_data_systems` |

**Thông tư Bộ GTVT** (nhánh TTATGT / phương tiện / quy tắc giao thông)

| doc_id | Tên | doc_role |
|--------|-----|----------|
| `TT-52-2024-BGTVT` | TT 52/2024/TT-BGTVT — Yêu cầu kỹ thuật xe nghiên cứu phát triển tham gia GTĐB | `technical_regulation` |
| `TT-51-2024-BGTVT` | TT 51/2024/TT-BGTVT — QCVN báo hiệu đường bộ | `technical_regulation` |
| `TT-39-2024-BGTVT` | TT 39/2024/TT-BGTVT — Tải trọng, khổ giới hạn; quá tải/khổ; siêu trường trọng; GPLưu hành | `administrative_procedures` |
| `TT-35-2024-BGTVT` | TT 35/2024/TT-BGTVT — Đào tạo, sát hạch, GPLX; GPLX quốc tế; chứng chỉ bồi dưỡng kiến thức PL | `licensing_training` |
| `TT-54-2024-BGTVT` | TT 54/2024/TT-BGTVT — TTHC chứng nhận CL ATKT & BVMT (nhập khẩu) | `administrative_procedures` |
| `TT-55-2024-BGTVT` | TT 55/2024/TT-BGTVT — TTHC chứng nhận CL ATKT & BVMT (SX, lắp ráp) | `administrative_procedures` |
| `TT-46-2024-BGTVT` | TT 46/2024/TT-BGTVT — TTHC GCN đủ ĐK hoạt động kiểm định / đăng kiểm / khí thải XMĐ | `administrative_procedures` |
| `TT-47-2024-BGTVT` | TT 47/2024/TT-BGTVT — TTHC kiểm định, miễn KD lần đầu; chứng nhận ATKT&BVMT cải tạo; KD khí thải XMĐ | `administrative_procedures` |
| `TT-45-2024-BGTVT` | TT 45/2024/TT-BGTVT — Cấp, thu hồi chứng chỉ đăng kiểm viên | `administrative_procedures` |
| `TT-50-2024-BGTVT` | TT 50/2024/TT-BGTVT — QCVN CSVC đăng kiểm, KD khí thải XMĐ; QCVN cơ sở bảo hành, bảo dưỡng | `technical_regulation` |
| `TT-49-2024-BGTVT` | TT 49/2024/TT-BGTVT — QCVN Trung tâm sát hạch lái xe | `technical_regulation` |
| `TT-53-2024-BGTVT` | TT 53/2024/TT-BGTVT — Phân loại PTGTĐB; dấu hiệu xe năng lượng sạch/xanh | `technical_regulation` |
| `TT-38-2024-BGTVT` | TT 38/2024/TT-BGTVT — Tốc độ và khoảng cách an toàn | `technical_regulation` |
| `TT-56-2024-BGTVT` | TT 56/2024/TT-BGTVT — QCVN bến khách, bến hàng, trạm dừng nghỉ, công trình kiểm soát tải trọng | `technical_regulation` |
| `TT-40-2024-BGTVT` | TT 40/2024/TT-BGTVT — Phòng chống, khắc phục hậu quả thiên tai (lĩnh vực đường bộ) | `commercial_transport_infrastructure` |
| `TT-41-2024-BGTVT` | TT 41/2024/TT-BGTVT — Quản lý, vận hành, KTKH, bảo trì, bảo vệ KCHT đường bộ | `commercial_transport_infrastructure` |
| `TT-36-2024-BGTVT` | TT 36/2024/TT-BGTVT — Vận tải ô tô; bến, bãi, trạm dừng nghỉ; TTHC đưa bến/trạm vào khai thác | `commercial_transport_infrastructure` |
| `TT-58-2024-BGTVT` | TT 58/2024/TT-BGTVT — Đầu tư điểm dừng đỗ; trạm dừng nghỉ trên cao tốc | `commercial_transport_infrastructure` |
| `TT-34-2024-BGTVT` | TT 34/2024/TT-BGTVT — Hoạt động trạm thu phí đường bộ | `commercial_transport_infrastructure` |

**Thông tư Bộ Quốc phòng**

| doc_id | Tên | doc_role |
|--------|-----|----------|
| `TT-67-2024-BQP` | TT 67/2024/TT-BQP — TTHC chứng nhận CL ATKT & BVMT xe cơ giới (phạm vi BQP) | `defense_military_vehicles` |
| `TT-68-2024-BQP` | TT 68/2024/TT-BQP — GPLX quân sự; bồi dưỡng PL GTĐB (XMCĐ BQP) | `defense_military_vehicles` |
| `TT-66-2024-BQP` | TT 66/2024/TT-BQP — Kiểm định ATKT & BVMT xe BQP | `defense_military_vehicles` |
| `TT-69-2024-BQP` | TT 69/2024/TT-BQP — Đăng ký, quản lý, sử dụng xe BQP | `defense_military_vehicles` |
| `TT-70-2024-BQP` | TT 70/2024/TT-BQP — Cải tạo xe BQP | `defense_military_vehicles` |
| `TT-71-2024-BQP` | TT 71/2024/TT-BQP — Kiểm soát quân sự, kiểm tra xe quân sự tham gia GTĐB | `defense_military_vehicles` |

**Đếm số lượng:** **48 văn bản pháp lý duy nhất** (2 Luật + 10 NĐ + 36 TT). Nếu đếm **dòng trên cây danh mục theo luật** (NĐ 165 xuất hiện ở cả hai nhánh) thì **49 dòng** — chỉ khác cách trình bày, không tăng số file ingest RAG.

---

## 1. Phân loại theo **loại văn bản** (cho agent và filter)

| Loại | Đặc điểm ngắn | Gợi ý dùng trong RAG |
|------|----------------|------------------------|
| **Luật** | Quy phạm tổng quát, do Quốc hội; độ ưu tiên cao khi xung đột với dưới luật | Chunk theo **Chương / Điều / Khoản**; trích dẫn luôn kèm số Điều |
| **Nghị định** | Chi tiết thi hành luật, Chính phủ; thường có mức phạt, điều kiện kinh doanh, khung thủ tục | Ưu tiên cho câu hỏi “mức phạt”, “điều kiện”, “thẩm quyền CP” |
| **Thông tư** | Hướng dẫn kỹ thuật / thủ tục / quy chuẩn do Bộ trưởng | Tách rõ **quy chuẩn kỹ thuật** vs **quy trình hành chính** (độ dài và mức độ “hỏi người dùng cuối” khác nhau) |

Agent có thể map intent → bộ filter: ví dụ “tốc độ trên đường” → Luật + TT chi tiết tốc độ; “phạt nồng độ cồn” → NĐ xử phạt + Luật (nếu cần định nghĩa hành vi).

---

## 2. Phân loại theo **Luật mẹ** (cây pháp điển)

```mermaid
flowchart TB
  L1[Luật TTATGTĐB 2024]
  L2[Luật Đường bộ 2024]
  ND168[NĐ 168 xử phạt GPLX]
  ND151[NĐ 151 hướng dẫn TTATGT]
  ND165[NĐ 165 chung 2 luật]
  ND160[NĐ 160 GPLX]
  ND166[NĐ 166 đăng kiểm]
  ND158[NĐ 158 vận tải]
  L1 --> ND168
  L1 --> ND151
  L1 --> ND165
  L2 --> ND165
  L2 --> ND158
```

- **Nhánh TTATGT / CSGT / GPLX / xử phạt:** NĐ 168, 151, 160, 161, 156 + các TT BCA, BYT (sức khỏe lái xe), BGTVT (GPLX dân sự), BQP (GPLX quân sự).
- **Nhánh kết cấu hạ tầng, vận tải, phí, cao tốc:** NĐ 158, 130, 119 + TT 40–58 BGTVT (bến, trạm, thu phí, thiên tai, KCHT…).

Mỗi chunk nên có field: `implements_laws[]` (hoặc `parent_law[]`) — với NĐ/TT liên thể liệt kê **đủ** luật được hướng dẫn; `instrument_type`; `issuer`; `number_year`. Tùy chọn: `catalog_anchor_law` khi chunk được copy vào index theo một nhánh UI (thường không cần nếu chỉ dùng một chỉ mục chung).

---

## 3. Phân loại theo **chủ đề nghiệp vụ** (topic — tốt cho retrieval hybrid / routing)

Gom các mục trong [data.md](c:\PROJECT\GP\docs\03-corpus-data\data.md) thành **8–12 topic** ổn định, ví dụ:

1. **Quy tắc tham gia giao thông:** tốc độ, khoảng cách, báo hiệu (TT 38, 51… + Điều tương ứng trong Luật).
2. **Xử phạt hành chính / trừ điểm GPLX:** NĐ 168, TT 65, Luật TTATGT.
3. **GPLX – đào tạo – sát hạch (dân sự / quốc tế / quân sự):** NĐ 160, TT 35 BGTVT, TT 68 BQP.
4. **Đăng ký, biển số, đấu giá:** NĐ 156, TT 79, 81 BCA.
5. **Kiểm định, chất lượng ATKT, môi trường, phụ tùng:** NĐ 166 + chùm TT 46–55, 82 BCA, 67 BQP.
6. **Hàng nguy hiểm, quá tải, siêu trường trọng:** NĐ 161, TT 39.
7. **Tuần tra, giám sát, TNGT, chỉ huy giao thông:** TT 73, 72, 69, 62, 71 BCA, 83, 36 (camera).
8. **Vận tải, bến bãi, trạm dừng, cao tốc, phí:** NĐ 158, 130, 119 + TT 34, 36, 41, 56, 58 BGTVT.
9. **Sức khỏe lái xe:** TT 36 BYT.
10. **Xe quân sự / BQP:** TT 66–71 BQP.

Routing: câu hỏi người dùng → 1–2 topic → giới hạn corpus trước khi embed search (giảm nhiễu và trùng lặp).

---

## 4. Metadata tối thiểu cho mỗi đoạn (chunk)

- `doc_id`: mã chuẩn (ví dụ `ND-168-2024`, `TT-38-2024-BGTVT`).
- `title`, `effective_date`, `status` (nếu sau này có sửa đổi/bãi bỏ).
- `article_path`: `Điều X`, `Khoản Y` (hoặc `Mục` đối với quy chuẩn).
- `implements_laws[]`: danh sách `doc_id` luật mà đoạn này căn cứ (bắt buộc với văn bản dưới luật; với **NĐ 165** luôn gồm cả `LAW-DUONGBO-2024` và `LAW-TTATGTDB-2024`; có thể thêm trường tự do `implements_law_scope` ví dụ `"Điều 77 TTATGTĐB"` cho filter).
- `topics[]` (chủ đề nghiệp vụ RAG).
- Nếu schema cũ có `parent_laws[]`: cùng ý nghĩa với `implements_laws[]` — nên gộp về một tên để tránh trùng cột.
- `audience`: `driver` | `transport_operator` | `admin` | `technical` (một đoạn có thể gắn nhiều tag — giúp ưu tiên câu trả lời “người đi xe máy” vs “doanh nghiệp vận tải”).

---

## 4b. Bảng viết tắt (glossary) — **nên có**

**Vì sao cần:** văn bản và metadata dùng nhiều từ tắt (cơ quan, loại văn bản, nghiệp vụ). Bảng chuẩn giúp (1) **hiển thị** câu trả lời đầy đủ tên cơ quan / thuật ngữ; (2) **query expansion** — map “CSGT” ↔ “Cảnh sát giao thông”, “TTATGT” ↔ trật tự an toàn giao thông; (3) **đồng nhất** `doc_id` / topic với ngôn ngữ tự nhiên của người hỏi.

**Cách triển khai nhẹ:** một file CSV/JSON hoặc vài chục dòng trong DB (`abbrev`, `expansion_vi`, `optional_en`, `category`: cơ_quan | nghiệp_vụ | kỹ_thuật | meta_project). **Không** nhất thiết embed toàn bộ glossary vào vector trừ khi muốn RAG trả lời định nghĩa thuần túy — có thể inject vào **system prompt** hoặc tool lookup.

**Khởi điểm (bổ sung dần khi đọc luật):**

| Viết tắt | Mở rộng (tiếng Việt) |
|----------|----------------------|
| TTATGTĐB | Trật tự, an toàn giao thông đường bộ |
| GTĐB | Giao thông đường bộ |
| BGTVT | Bộ Giao thông vận tải |
| BCA | Bộ Công an |
| BYT | Bộ Y tế |
| BQP | Bộ Quốc phòng |
| NĐ-CP / NĐ | Nghị định Chính phủ |
| TT | Thông tư |
| QCVN | Quy chuẩn kỹ thuật quốc gia |
| GPLX | Giấy phép lái xe |
| VPHC | Vi phạm hành chính |
| CSGT | Cảnh sát giao thông |
| TNGT | Tai nạn giao thông |
| KCHT | Kết cấu hạ tầng |
| ATKT | An toàn kỹ thuật |
| BVMT | Bảo vệ môi trường |
| CSDL | Cơ sở dữ liệu |
| XMĐ | Xe mô tô, xe gắn máy (theo ngữ cảnh văn bản) |
| XMCĐ | Xe máy chuyên dùng |
| TTHC | Thủ tục hành chính |
| GCN | Giấy chứng nhận |

Các mã trong plan (`LAW-*`, `ND-*`, `TT-*`, `doc_role`) có thể thêm một cột “Ý nghĩa” trong cùng bảng glossary hoặc tách bảng **meta_schema** để agent không nhầm với trích dẫn pháp luật.

---

## 5. Thứ tự khi trả lời (giảm ảo giác và sai luật)

1. **Luật** (định nghĩa quyền nghĩa vụ, khung).
2. **Nghị định** (chi tiết có hiệu lực phổ biến với công dân: phạt, điều kiện).
3. **Thông tư** (thủ tục, quy chuẩn — chỉ trích khi câu hỏi đi sâu kỹ thuật).

Nếu hai văn bản **cùng cấp** nhưng khác lĩnh vực (BCA vs BGTVT), agent nên **nêu rõ cơ quan** trong câu trả lời.

---

## 5b. Kiến trúc triển khai đã chốt (theo lựa chọn của bạn)

Bạn đã chọn hướng:

- **Router + specialized engines**
- **Location-first** cho truy vấn có trích dẫn
- **Rule-based calculator** cho phạt/điểm/tước/giữ xe
- **Corpus lõi v1** để kiểm soát chất lượng trước khi mở rộng

### 5b.1 Router + specialized engines

Thay vì một `legal_rag` chung, tách các “engine” (mỗi engine có retrieval/prompt/rule riêng):

- **EnginePenalty**: câu hỏi về **mức phạt / trừ điểm / tước GPLX / xử lý phương tiện** (ưu tiên `ND-168-2024`, kèm luật gốc khi cần định nghĩa).
- **EngineRulesOfRoad**: quy tắc tham gia giao thông trong v1 ưu tiên `LAW-TTATGTDB-2024__phan2`; các văn bản chuyên sâu như `TT-38-2024-BGTVT`, `TT-51-2024-BGTVT` để lại cho v2 nếu mở rộng.
- **EngineProcedures**: thủ tục hành chính (đăng kiểm, chứng nhận ATKT&BVMT, …) (ưu tiên nhóm `administrative_procedures`).
- **EngineRegistryPlates**: đăng ký xe, biển số, đấu giá biển (ưu tiên `TT-79-2024-BCA`, `ND-156-2024`).
- **EngineTransportInfrastructure**: vận tải, bến bãi, cao tốc, phí (ưu tiên `ND-158-2024`, `ND-130-2024`, `ND-119-2024`, nhóm `commercial_transport_infrastructure`).
- **EngineOutOfScope / ChitChat**: trả lời mẫu, không gọi retrieval (tiết kiệm chi phí).

**Schema output chung** (để UI/consumer không phụ thuộc engine):

- `answer_markdown`
- `citations[]` (mỗi citation có `doc_id`, `official_symbol`, `article_path`, `snippet_id`/`chunk_id`)
- `sub_answers[]` (cho multi-intent: mỗi câu con có `label`, `answer`, `citations[]`, `missing_reason?`)
- `refusal` (bool) + `refusal_reason`
- `engine` (tên engine đã chọn) + `routing_confidence`

### 5b.2 Location-first cho truy vấn có trích dẫn

Khi user nêu dạng “Điểm a Khoản 4 Điều 13 …”, hệ thống ưu tiên:

1. **Parse** location (Điều/Khoản/Điểm/Mục/Bảng/Phụ lục) + **doc hint** (NĐ/TT/Luật, cơ quan, năm).
2. **Lookup theo cấu trúc** (không similarity) để lấy đúng chunk.
3. Chỉ khi parse/lookup thất bại mới fallback similarity retrieval.

Đề xuất metadata bắt buộc để lookup:

- `official_symbol` (vd `168/2024/NĐ-CP`)
- `article_path` chuẩn hoá (vd `Dieu=13, Khoan=4, Diem=a`)
- `chunk_id`

### 5b.3 Rule-based calculator cho “phạt/điểm/tước/giữ xe”

Với nhóm câu hỏi “có số” (đặc biệt NĐ 168), tránh để LLM “tự ráp”:

- RAG chỉ lấy các **điều khoản liên quan** (phần mô tả hành vi + khoản tham chiếu trừ điểm/tước/biện pháp bổ sung nếu có).
- Một lớp **rule-calculator** ráp kết quả theo schema:
  - `fine_range`
  - `points_deducted`
  - `license_suspension`
  - `vehicle_measure`
  - `notes` (điều kiện áp dụng)
- LLM chỉ làm nhiệm vụ **diễn giải** + format + gắn trích dẫn, không được “phát minh số”.

### 5b.4 Corpus lõi v1 đã lược bớt và mở rộng v2

Mục tiêu v1: kiểm soát chất lượng trên tập nhỏ đã lược bớt, ưu tiên số phạt/điểm, nền quy tắc đi đường ở cấp Luật, đăng ký/biển số và đăng kiểm.

Corpus v1 hiện hành bám manifest 8 file PDF (7 `doc_id` duy nhất, vì `LAW-TTATGTDB-2024` tách 2 phần PDF):

- `LAW-TTATGTDB-2024`
- `LAW-DUONGBO-2024`
- `ND-165-2024` (liên nhánh Luật Đường bộ / Điều 77 Luật TTATGTĐB)
- `ND-168-2024` (cốt lõi penalty / điểm GPLX)
- `TT-47-2024-BGTVT` (kiểm định: thủ tục kiểm định/miễn kiểm định lần đầu/cải tạo/khí thải)
- `TT-65-2024-BCA` (kiểm tra kiến thức để phục hồi điểm GPLX)
- `TT-79-2024-BCA` (đăng ký/biển số)

Mở rộng v2 theo topic: rules-of-road chuyên sâu (`TT-38`, `TT-51`), `vehicle_registration_plates` (thêm `ND-156-2024`, `TT-81/82`), `enforcement_operations` (TT 72/73/69), `commercial_transport_infrastructure` (ND 158/130/119, TT 34/36/41/56/58), …

---

## 6. Việc nên làm tiếp theo (không cần code ngay)

1. **Chuẩn hóa danh mục:** đủ ký hiệu Bộ cho mọi TT; **NĐ 165** hai dòng trên cây theo luật (bảng `catalog_entry_id` ở mục 0), **một** pipeline ingest; chunk có `implements_laws` đủ hai luật.
2. **Bảng mapping** Luật Điều ↔ NĐ/TT hướng dẫn (có thể làm dần theo topic ưu tiên: xử phạt + GPLX + tốc độ).
3. **Chính sách chunk:** Luật/NĐ theo Điều; Quy chuẩn QCVN có thể theo mục nhỏ hơn nếu quá dài.
4. **Kiểm tra phiên bản:** chỉ ingest bản **còn hiệu lực** và lưu `version_date` trong metadata.
5. **Glossary:** duy trì bảng viết tắt (mục 4b), mở rộng khi gặp thuật ngữ mới trong NĐ/TT; tích hợp prompt hoặc lookup tùy kiến trúc agent.
6. **Chốt hướng triển khai:** theo mục 5b (router + engines, location-first, rule-calculator, corpus v1) trước khi bắt đầu code.

---

## 6b. Đặt tên file raw `data/laws/raw` (đồng bộ `doc_id`)

**Quy ước đã chốt với bạn:**

- Tên file văn bản chính: **`{doc_id}.pdf`** (vd `ND-168-2024.pdf`, `TT-53-2024-BGTVT.pdf`).
- Phụ lục / kèm / biểu mẫu: **cùng thư mục văn bản mẹ** (hoặc thư mục con `…__phu_luc`), dùng suffix `__...` (vd `TT-51-2024-BGTVT__kem.pdf`).
- Phụ lục đánh số: **`__pl1`**, **`__pl2`**, … (**không** padding số 0). Nhiều file kèm tách riêng: **`__kem1`**, **`__kem2`** (cùng một thông tư).
- Luật / thông tư **nhiều phần** (cùng `doc_id`): suffix **`__phan1`**, **`__phan2`** (đồng bộ với `TT-41-2024-BGTVT__phan1|phan2`); ví dụ `LAW-TTATGTDB-2024__phan1.pdf`, `LAW-TTATGTDB-2024__phan2.pdf`.
- Ba thư mục **`pl-53-bgtvt`**, **`pl-54-bgtvt`**, **`pl-55-bgtvt`**: là **phụ lục của Thông tư 53 / 54 / 55** năm 2024 BGTVT — map `doc_id` tương ứng `TT-53-2024-BGTVT`, `TT-54-2024-BGTVT`, `TT-55-2024-BGTVT`.

**Thư mục:** đã đổi `pl-53-bgtvt` → `TT-53-2024-BGTVT__phu_luc` (và tương tự 54/55) trong `LAW-TTATGTDB-2024_bundle`.

### 6b.1 Đổi tên đề xuất — `pl-53-bgtvt/` → phụ lục `TT-53-2024-BGTVT`

| Tên hiện tại | Tên đề xuất |
|--------------|-------------|
| `pl1nhomchonguoiden8.pdf` | `TT-53-2024-BGTVT__pl1.pdf` |
| `pl2nhomotochonguoitren8.pdf` | `TT-53-2024-BGTVT__pl2.pdf` |
| `pl3nhomotochonguoichuyendung.pdf` | `TT-53-2024-BGTVT__pl3.pdf` |
| `pl4nhomototaithongdung.pdf` | `TT-53-2024-BGTVT__pl4.pdf` |
| `pl5nhomototaichuyendung.pdf` | `TT-53-2024-BGTVT__pl5.pdf` |
| `pl6nhomotochuyendung.pdf` | `TT-53-2024-BGTVT__pl6.pdf` |
| `pl7romooc.pdf` | `TT-53-2024-BGTVT__pl7.pdf` |
| `pl8somi.pdf` | `TT-53-2024-BGTVT__pl8.pdf` |
| `pl9xmcd1.pdf` | `TT-53-2024-BGTVT__pl9.pdf` |
| `pl10xmcd5.pdf` | `TT-53-2024-BGTVT__pl10.pdf` |
| `pl11xacdinhdientichpickupvan.pdf` | `TT-53-2024-BGTVT__pl11.pdf` |

*(Số thứ tự phụ lục: `__pl1`…`__pl11` — không padding số 0; có thể thêm slug mô tả sau số nếu cần tra tay, ví dụ `__pl1_nhom_chua_ngoai_den8`.)*

### 6b.2 Đổi tên đề xuất — `pl-54-bgtvt/` → phụ lục `TT-54-2024-BGTVT`

Ánh xạ theo số thứ tự ở đầu tên file gốc (`1.`…`21.`):

| Tên hiện tại (rút gọn) | Tên đề xuất |
|------------------------|-------------|
| `1.phuluci-...pdf` | `TT-54-2024-BGTVT__pl1.pdf` |
| `2.phulucii-...pdf` | `TT-54-2024-BGTVT__pl2.pdf` |
| … | … |
| `21.phulucxxi-...pdf` | `TT-54-2024-BGTVT__pl21.pdf` |

*(Đủ 21 file như listing; khi thực hiện rename nên dùng script theo thứ tự số để tránh nhầm.)*

### 6b.3 Đổi tên đề xuất — `pl-55-bgtvt/` → phụ lục `TT-55-2024-BGTVT`

Ánh xạ theo số thứ tự ở đầu tên (`1-`…`16-`):

| Tên hiện tại (rút gọn) | Tên đề xuất |
|------------------------|-------------|
| `1-phuluci-...pdf` | `TT-55-2024-BGTVT__pl1.pdf` |
| … | … |
| `16-phulucxvi-...pdf` | `TT-55-2024-BGTVT__pl16.pdf` |

### 6b.4 `TT-41-2024-BGTVT` — hai file (đã chốt: **phan1 / phan2**)

Trong `data/laws/raw/LAW-DUONGBO-2024_bundle/` có **hai PDF** cùng thông tư 41/2024/TT-BGTVT; bạn xác nhận đó là **hai phần** của cùng văn bản, đặt suffix **`phan1`**, **`phan2`** (đã đặt tên `TT-41-2024-BGTVT__phan1|phan2.pdf`).

| Tên hiện tại | Tên đề xuất |
|--------------|-------------|
| `2024_1355 + 1356_41-2024-TT-BGTVT.pdf` | `TT-41-2024-BGTVT__phan1.pdf` |
| `2024_1357 + 1358_41-2024-TT-BGTVT.pdf` | `TT-41-2024-BGTVT__phan2.pdf` |

### 6b.5 Đã thực hiện trên đĩa (2026-05-11)

- **Thư mục gốc:** `luat_duong_bo_2024` → `LAW-DUONGBO-2024_bundle`; `luat_trat_tu_an_toan_giao_thong_db_2024` → `LAW-TTATGTDB-2024_bundle`; `165-nd-cp-dung-chung` → `ND-165-2024`.
- **Luật TTATGTĐB hai tập PDF:** `LAW-TTATGTDB-2024__tap1|tap2.pdf` → `LAW-TTATGTDB-2024__phan1|phan2.pdf` (cùng quy ước **phan** với TT 41). Nội dung: `__phan1` = **Các quy định chung**; `__phan2` = **Quy tắc giao thông đường bộ** (xem `docs/03-corpus-data/data.md`).
- **Phụ lục TT:** thư mục `TT-53|54|55-2024-BGTVT__phu_luc` — file `…__pl1`…`__pl11` (TT 53), `…__pl1`…`__pl21` (TT 54), `…__pl1`…`__pl16` (TT 55), **không** padding số 0.
- **TT 50:** một file thân TT `TT-50-2024-BGTVT.pdf` (không dùng `__phan1`); kèm `TT-50-2024-BGTVT__kem1.pdf`, `TT-50-2024-BGTVT__kem2.pdf` (thay cho `__kem11` / `__kem12`).
- **QCVN kèm TT 56:** thư mục `56-bgtvt-qcvn` → `TT-56-2024-BGTVT__qcvn`; mỗi file đổi thành `TT-56-2024-BGTVT__qcvn_<tên_gốc_không_pdf>.pdf` để giữ vết nguồn cho đến khi map được số QCVN chính thức trong metadata ingest.

---

## Phạm vi RAG bạn có thể chọn (ảnh hưởng lớn tới phân loại)

- **RAG “người tham gia giao thông”:** ưu tiên Luật TTATGT, NĐ 168, TT tốc độ/báo hiệu, một phần GPLX; giảm trọng số QCVN bến xe, kỹ thuật camera trừ khi câu hỏi hỏi tới.
- **RAG “toàn diện nghiệp vụ”:** giữ đủ topic + routing theo intent.

Nếu bạn cho biết **đối tượng chính** (người dân / sát hạch GPLX / doanh nghiệp vận tải / nội bộ cơ quan), có thể tinh chỉnh lại **trọng số topic** và thứ tự ưu tiên ingest trong bước triển khai sau.

---

## Tài liệu liên quan

- [traffic-rag-muc-tieu-va-pham-vi.md](traffic-rag-muc-tieu-va-pham-vi.md) — mục tiêu, phạm vi, routing, tiêu chí thành công của hệ thống Traffic-RAG.
