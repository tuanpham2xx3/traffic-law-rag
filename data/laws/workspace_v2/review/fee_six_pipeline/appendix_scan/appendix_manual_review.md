# Appendix/form discovery review

> Đây là kết quả quét phát hiện, chưa phải bản semantic đã duyệt. PDF gốc là nguồn sự thật; candidate cần đối chiếu theo trang trước khi parser/embedding.

- Run: `20260923T035830Z`
- Raw root: `data/laws/raw`
- PDF paths scanned: **6**
- Unique PDF contents: **6**
- Candidates: **12** (accepted=12, needs_review=0)
- OCR-v2 augmented pages: **48**
- Scan errors/warnings: **0**

## Candidate index

| # | Candidate | PDF | Trang | Loại dự đoán | Confidence | Decision | Warning |
|---:|---|---|---:|---|---:|---|---|
| 1 | `ND-166-2024::appendix_candidate::p21-21::01::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 21 | `attached_form` | 0.69 | `accepted` | one_or_more_pages_without_text_layer |
| 2 | `ND-166-2024::appendix_candidate::p22-22::02::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 22 | `attached_form` | 0.96 | `accepted` | one_or_more_pages_without_text_layer |
| 3 | `ND-166-2024::appendix_candidate::p23-23::03::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 23 | `attached_form` | 0.74 | `accepted` | one_or_more_pages_without_text_layer |
| 4 | `ND-166-2024::appendix_candidate::p24-31::04::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 24–31 | `certificate_template` | 0.86 | `accepted` | one_or_more_pages_without_text_layer |
| 5 | `ND-166-2024::appendix_candidate::p32-33::05::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 32–33 | `attached_form` | 0.74 | `accepted` | one_or_more_pages_without_text_layer |
| 6 | `ND-166-2024::appendix_candidate::p34-34::06::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 34 | `certificate_template` | 0.96 | `accepted` | one_or_more_pages_without_text_layer |
| 7 | `ND-166-2024::appendix_candidate::p35-35::07::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 35 | `attached_form` | 0.64 | `accepted` | one_or_more_pages_without_text_layer |
| 8 | `ND-166-2024::appendix_candidate::p36-36::08::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 36 | `attached_form` | 0.74 | `accepted` | one_or_more_pages_without_text_layer |
| 9 | `ND-166-2024::appendix_candidate::p37-37::09::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 37 | `attached_form` | 0.74 | `accepted` | one_or_more_pages_without_text_layer |
| 10 | `ND-166-2024::appendix_candidate::p38-38::10::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 38 | `attached_form` | 0.74 | `accepted` | one_or_more_pages_without_text_layer |
| 11 | `ND-166-2024::appendix_candidate::p39-39::11::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 39 | `attached_form` | 0.74 | `accepted` | one_or_more_pages_without_text_layer |
| 12 | `ND-166-2024::appendix_candidate::p40-40::12::64c50afe` | `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf` | 40 | `attached_form` | 0.74 | `accepted` | one_or_more_pages_without_text_layer |

## Review từng candidate

---

### 1. `ND-166-2024::appendix_candidate::p21-21::01::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `21–21`
- Heading: `Phụ lục I`
- Class dự đoán: `attached_form`; signals: `appendix_heading, blank_fields_or_checkboxes, signature_or_confirmation`
- Forms phát hiện: **0**

**Preview theo trang:**

- p.21 (1085 chars): Phụ lục I SỔ PHÂN CÔNG NHIỆM VỤ KIỂM ĐỊNH (Kèm theo Nghị định số 166/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ) 1. Trang bìa Cơ sở đăng kiểm (mã số) SỔ PHÂN CÔNG NHIỆM VỤ KIỂM ĐỊNH Tháng .... năm .... 2. Các trang trong Sổ \| Đăng kiểm viên, Nhân viên nghiệp vụ \| Thự

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**

---

### 2. `ND-166-2024::appendix_candidate::p22-22::02::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `22–22`
- Heading: `Phụ lục II`
- Class dự đoán: `attached_form`; signals: `appendix_heading, blank_fields_or_checkboxes, completion_instructions, form_heading, signature_or_confirmation`
- Forms phát hiện: **1**
  - p.22: Mẫu `?` — THÔNG BÁO SỰ CỐ HƯ HỎNG/THAY ĐỔI PHƯƠNG TIỆN ĐO

**Preview theo trang:**

- p.22 (1410 chars): **Phụ lục II** **MẪU THÔNG BÁO SỰ CỐ HƯ HỎNG/THAY ĐỔI PHƯƠNG TIỆN ĐO** *(Kèm theo Nghị định số 166/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ)* --- \| ...1<br>...2<br>Số: .../... \| **CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM**<br>**Độc lập - Tự do - Hạnh phúc**<br>*...3, ngày .

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**

---

### 3. `ND-166-2024::appendix_candidate::p23-23::03::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `23–23`
- Heading: `Phụ lục III`
- Class dự đoán: `attached_form`; signals: `appendix_heading, blank_fields_or_checkboxes, completion_instructions, signature_or_confirmation`
- Forms phát hiện: **0**

**Preview theo trang:**

- p.23 (1465 chars): Phụ lục III THÔNG BÁO THAY ĐỔI NHÂN SỰ (theo Nghị định số 166/2024/NĐ-CP) 1 [Cần điền thông tin] 2 [Cần điền thông tin] Số: .../... **CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM** **Độc lập - Tự do - Hạnh phúc** [Cần điền thông tin]3, ngày ... tháng ... năm... **THÔNG BÁO** **Về

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**

---

### 4. `ND-166-2024::appendix_candidate::p24-31::04::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `24–31`
- Heading: `Phụ lục IV`
- Class dự đoán: `certificate_template`; signals: `appendix_heading, form_heading, signature_or_confirmation`
- Forms phát hiện: **4**
  - p.24: Mẫu `?` — GIẤY CHỨNG NHẬN KIỂM ĐỊNH VÀ TEM KIỂM ĐỊNH
  - p.24: Mẫu `01` — Phôi giấy chứng nhận kiểm định, tem kiểm định màu xanh lá cây dùng cho xe cơ giới sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường
  - p.27: Mẫu `02` — Phôi giấy chứng nhận kiểm định, tem kiểm định màu vàng cam dùng cho các xe cơ giới khác
  - p.29: Mẫu `03` — Phôi giấy chứng nhận kiểm định, tem kiểm định màu tím hồng dùng cho xe máy chuyên dùng

**Preview theo trang:**

- p.24 (504 chars): Phụ lục IV MẪU GIẤY CHỨNG NHẬN KIỂM ĐỊNH VÀ TEM KIỂM ĐỊNH (Kèm theo Nghị định số 166/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ) Mẫu số 01: Phôi giấy chứng nhận kiểm định, tem kiểm định màu xanh lá cây dùng cho xe cơ giới sử dụng năng lượng sạch, năng lượng xanh, thân th
- p.25 (936 chars): + Phôi giấy chứng nhận được phát hành thống nhất và có các chi tiết chống làm giả; Quy cách: - Gồm 04 trang, kích thước trang giấy: 148 mm x 210 mm; - Vân nền: màu xanh lá cây (có logo phân biệt tại trang 1); - Các nội dung được in sẵn: toàn bộ nội dung trang 4 và một phần nội du
- p.26 (286 chars): - Mặt trước của tem: + Vành ngoài màu trắng, dòng chữ “BỘ GIAO THÔNG VẬN TẢI - CỤC ĐĂNG KIỂM VIỆT NAM” được in màu đen; + Phần trong hình bầu dục: vân nền màu xanh lá cây (có logo phân biệt); + Dòng chữ “AN TOÀN KỸ THUẬT - BẢO VỆ MÔI TRƯỜNG” được in màu đen, số seri Tem được in m
- p.27 (2811 chars): Mẫu số 02: Phôi giấy chứng nhận kiểm định, tem kiểm định màu vàng cam dùng cho các xe cơ giới khác 1. Mẫu phôi giấy chứng nhận kiểm định Trang 1 và trang 4 (từ phải qua trái) **BỘ GIAO THÔNG VẬN TẢI** **CỤC ĐĂNG KIỂM VIỆT NAM** MOT - Vietnam Register Số: (số seri) ### GIẤ
- p.28 (899 chars): Phôi giấy chứng nhận được phát hành thống nhất và có các chi tiết chống làm giả. Quy cách: - Gồm 04 trang, kích thước trang giấy: 148 mm x 210 mm; - Vân nền: màu vàng cam; - Các nội dung được in sẵn: toàn bộ nội dung trang 4 và một phần nội dung trang 1, cụ thể như sau: + Dòng ch
- p.29 (1900 chars): - Mặt trước của Tem: + Vành ngoài màu trắng, dòng chữ “BỘ GIAO THÔNG VẬN TẢI - CỤC ĐĂNG KIỂM VIỆT NAM” được in màu đen; + Phần trong hình bầu dục: vân nền màu vàng cam; + Dòng chữ “AN TOÀN KỸ THUẬT - BẢO VỆ MÔI TRƯỜNG” được in màu đen, số seri Tem được in màu đỏ. **Mẫu số 03: Ph
- p.30 (782 chars): Trang 2 và trang 3 (từ trái qua phải) Phôi Giấy chứng nhận được phát hành thống nhất và có các chi tiết chống làm giả; Quy cách: - Gồm 04 trang, kích thước trang giấy: 148 mm x 210 mm; - Vân nền màu tím hồng (có logo phân biệt tại trang 1); - Các nội dung được in sẵn: toàn bộ nộ
- p.31 (476 chars): Phôi Tem kiểm định được phát hành thống nhất và có các chi tiết chống làm giả; Quy cách: - Hình dạng bầu dục, kích thước bao: 76 mm x 68 mm; hình bầu dục phía trong, kích thước: 60 mm x 52 mm. - Mặt trước của Tem: + Vành ngoài màu trắng, dòng chữ “BỘ GIAO THÔNG VẬN TẢI - CỤC ĐĂNG

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**

---

### 5. `ND-166-2024::appendix_candidate::p32-33::05::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `32–33`
- Heading: `Phụ lục V`
- Class dự đoán: `attached_form`; signals: `appendix_heading, blank_fields_or_checkboxes, completion_instructions, signature_or_confirmation`
- Forms phát hiện: **0**

**Preview theo trang:**

- p.32 (990 chars): **Phụ lục V** **ĐỀ NGHỊ CUNG CẤP PHÔI GIẤY CHỨNG NHẬN KIỂM ĐỊNH, TEM KIỂM ĐỊNH** *(Kèm theo Nghị định số 166/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ)* --- ...1... ...2... **CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM** **Độc lập - Tự do - Hạnh phúc** *...3, ngày ... thán
- p.33 (1011 chars): **CƠ SỞ ĐĂNG KIỂM: [Cần điền thông tin]** **CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM** **Độc lập - Tự do - Hạnh phúc** **BÁO CÁO KIỂM KÊ PHÔI GIẤY CHỨNG NHẬN KIỂM ĐỊNH, TEM KIỂM ĐỊNH** *(kèm theo văn bản đề nghị số [Cần điền thông tin] ngày [Cần điền thông tin])* *(Từ ngày .../...

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**

---

### 6. `ND-166-2024::appendix_candidate::p34-34::06::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `34–34`
- Heading: `Phụ lục VI`
- Class dự đoán: `certificate_template`; signals: `appendix_heading, blank_fields_or_checkboxes, completion_instructions, form_heading, signature_or_confirmation`
- Forms phát hiện: **1**
  - p.34: Mẫu `?` — THÔNG BÁO CẤP PHÔI

**Preview theo trang:**

- p.34 (1137 chars): **Phụ lục VI** **MẪU THÔNG BÁO CẤP PHÔI** \| BỘ GIAO THÔNG VẬN TẢI<br>**CỤC ĐĂNG KIỂM VIỆT NAM** \| **CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM<br>Độc lập - Tự do - Hạnh phúc** \| \| :---: \| :---: \| **THÔNG BÁO CẤP PHÔI** **GIẤY CHỨNG NHẬN KIỂM ĐỊNH, TEM KIỂM ĐỊNH** Kính gửi: Cơ sở đăn

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**

---

### 7. `ND-166-2024::appendix_candidate::p35-35::07::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `35–35`
- Heading: `Phụ lục VII`
- Class dự đoán: `attached_form`; signals: `appendix_heading, signature_or_confirmation`
- Forms phát hiện: **0**

**Preview theo trang:**

- p.35 (769 chars): Phụ lục VII **SỔ THEO DÕI QUẢN LÝ NHẬP, CẤP PHÁT PHÔI GIẤY CHỨNG NHẬN KIỂM ĐỊNH, TEM KIỂM ĐỊNH** *(Kèm theo Nghị định số 166/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ)* --- **CƠ SỞ ĐĂNG KIỂM:** [Cần điền thông tin] ### SỔ THEO DÕI QUẢN LÝ NHẬP, CẤP PHÁT PHÔI GIẤY CH

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**

---

### 8. `ND-166-2024::appendix_candidate::p36-36::08::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `36–36`
- Heading: `Phụ lục VIII`
- Class dự đoán: `attached_form`; signals: `appendix_heading, blank_fields_or_checkboxes, completion_instructions, signature_or_confirmation`
- Forms phát hiện: **0**

**Preview theo trang:**

- p.36 (1213 chars): **Phụ lục VIII** **ĐỀ NGHỊ KIỂM TRA, ĐÁNH GIÁ VIỆC QUẢN LÝ SỬ DỤNG PHÔI GIẤY CHỨNG NHẬN KIỂM ĐỊNH, TEM KIỂM ĐỊNH** *(Kèm theo Nghị định số 166/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ)* --- ...1... ...2... Số: .../... **CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM** **Độ

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**

---

### 9. `ND-166-2024::appendix_candidate::p37-37::09::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `37–37`
- Heading: `Phụ lục IX`
- Class dự đoán: `attached_form`; signals: `appendix_heading, blank_fields_or_checkboxes, completion_instructions, signature_or_confirmation`
- Forms phát hiện: **0**

**Preview theo trang:**

- p.37 (1231 chars): **Phụ lục IX** **BIÊN BẢN KIỂM TRA, ĐÁNH GIÁ VIỆC QUẢN LÝ SỬ DỤNG PHÔI GIẤY CHỨNG NHẬN KIỂM ĐỊNH, TEM KIỂM ĐỊNH** *(Kèm theo Nghị định số 166/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ)* --- **CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM** **Độc lập - Tự do - Hạnh phúc** \_\_

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**

---

### 10. `ND-166-2024::appendix_candidate::p38-38::10::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `38–38`
- Heading: `Phụ lục X`
- Class dự đoán: `attached_form`; signals: `appendix_heading, blank_fields_or_checkboxes, completion_instructions, signature_or_confirmation`
- Forms phát hiện: **0**

**Preview theo trang:**

- p.38 (1938 chars): Phụ lục X THÔNG BÁO KẾT QUẢ THỰC HIỆN QUẢN LÝ HOẠT ĐỘNG KIỂM ĐỊNH TRÊN ĐỊA BÀN *(Kèm theo Nghị định số 166/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ)* --- \| ...(1)...<br>...(2)...<br>Số: .../... \| **CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM**<br>**Độc lập - Tự do - Hạnh phúc*

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**

---

### 11. `ND-166-2024::appendix_candidate::p39-39::11::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `39–39`
- Heading: `Phụ lục XI`
- Class dự đoán: `attached_form`; signals: `appendix_heading, blank_fields_or_checkboxes, completion_instructions, signature_or_confirmation`
- Forms phát hiện: **0**

**Preview theo trang:**

- p.39 (607 chars): Phụ lục XI BÁO CÁO DANH SÁCH PHƯƠNG TIỆN HẾT NIÊN HẠN SỬ DỤNG (Kèm theo Nghị định số 166/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ) CƠ SỞ ĐĂNG KIỂM [Cần điền thông tin] Số: ... CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM Độc lập - Tự do - Hạnh phúc ..., ngày ... tháng ... năm

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**

---

### 12. `ND-166-2024::appendix_candidate::p40-40::12::64c50afe`

- PDF: `LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf`
- Parent doc: `ND-166-2024`
- Trang: `40–40`
- Heading: `Phụ lục XII`
- Class dự đoán: `attached_form`; signals: `appendix_heading, blank_fields_or_checkboxes, completion_instructions, signature_or_confirmation`
- Forms phát hiện: **0**

**Preview theo trang:**

- p.40 (1559 chars): **Phụ lục XII** **THÔNG BÁO THU HỒI GIẤY CHỨNG NHẬN KIỂM ĐỊNH, TEM KIỂM ĐỊNH** *(Kèm theo Nghị định số 166/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ)* --- [Cơ sở đăng kiểm]1 [Cơ sở đăng kiểm]2 Số: ...3 [Cần điền thông tin] **CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM** *

**Checklist:**

- [ ] Đúng ranh giới phụ lục/mẫu
- [ ] Đúng parent document và số mẫu
- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)
- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ
- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục
- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`
- **Ghi chú:**
