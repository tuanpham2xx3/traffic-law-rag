# Rà soát bảng ở các PDF ngoài TT-47

Ngày rà: 2026-09-09  
Phạm vi: 13 PDF trong \`data/laws/preprocessed/clean-gemini-9router-20260908/\`, loại trừ \`TT-47-2024-BGTVT\`. Ảnh trang PDF gốc được render để đối chiếu header, cột, hàng, ô gộp và dòng mẫu trống; nội dung được đối chiếu với file \`.clean.md\`.

## Kết luận nhanh

- Có bảng thật trong 8/13 PDF; tổng cộng **26 block/trang bảng** cần quản lý.
- **Không có bảng thật** trong 5 PDF luật/nghị định còn lại; các candidate trước đây đều là false positive do khung trang, dấu phân cách hoặc văn bản nhiều dòng.
- Đã sửa trong lượt này 3 lỗi chắc chắn:
  1. Khôi phục STT 1–8 của \`TT-79-2024-BCA\` p.56.
  2. Loại 8 dòng record giả \`không áp dụng...\` ở \`TT-79-2024-BCA\` p.57–64.
  3. Dựng lại nested header của \`TT-13-2025-BCA-P1\` p.31.
- Còn lại chủ yếu là risk semantic của các form có ô gộp; không có bằng chứng mất giá trị hàng/cột.
- Các bảng còn lại nhìn chung **đúng giá trị và thứ tự hàng**, nhưng một số bảng form cần giữ schema merged-cell trong semantic metadata để không làm mất quan hệ cột khi embedding.

## Ma trận đối chiếu

| PDF | Trang/bảng thật | Cấu trúc trong PDF gốc | Trạng thái clean hiện tại | Kết luận |
|---|---|---|---|---|
| \`LAW-DUONGBO-2024\` | p.67, 2 bảng | Hai bảng 3 cột: \`Mã mục – Nội dung/quy định – Cơ quan/văn bản\`; và \`STT – Tên quy hoạch – Văn bản quy định\` | Nội dung được serialize thành prose; sidecar t1/t3 có đúng hàng nhìn thấy | **Đúng nội dung/cột-hàng**; sidecar còn \`needs_semantic_review\` theo manifest nhưng đã đối chiếu ảnh |
| \`ND-241-2026\` | p.32, p.41, p.42, p.54, p.59, p.65 | p.32: 2 cột, 4 dòng; p.41: hai khối 3 cột song song, STT 1–34; p.42: 2 cột, 5 dòng; p.54: 2 cột, 2 dòng; p.59: 2 cột, 2 dòng; p.65: 2 cột, 4 dòng | Các dòng mẫu đã được khôi phục, thứ tự và mã/range khớp ảnh | **PASS về nội dung**; giữ dạng \`Mẫu số – mô tả\`/\`TT – địa phương – số hiệu\`, không cần coi form rỗng là dữ liệu |
| \`TT-13-2025-BCA-P1\` | p.31, p.80, p.82, p.90 | p.31: bảng rộng, 9 nhóm cột; \`Hậu quả thiệt hại\` có nhóm con người/phương tiện/ước tính; p.80 và p.90: 17 cột, có nhóm \`Kết quả xác minh, xử lý\`; p.82: 8 cột, 3 dòng mẫu | p.31 đã dựng lại nested header; p.80/p.82/p.90 giữ đủ nhãn và STT mẫu | **PASS nội dung**, cần visual QA schema trước promotion |
| \`TT-13-2025-BCA-P2\` | p.2 | Bảng ghi chú 3 cột: \`ký hiệu – ở Trung ương – ở địa phương\`, các dòng (1),(2),(3),(4),(6),(7) | Dòng và marker được giữ; không tự thêm dòng (5) vì PDF không có | **PASS**; p.11–12 là form dòng, không phải bảng |
| \`TT-51-2025-BCA\` | p.4 | 3 cột \`STT – Tên địa phương – Ký hiệu\`, 35 dòng | Dòng và ký hiệu không lệch cột | **PASS**; STT 16 lặp cho Khánh Hòa/Lai Châu là lỗi in trong PDF gốc, đã note, không tự sửa |
| \`TT-65-2024-BCA\` | p.9, bảng I và II | Mỗi bảng: \`Số điểm tối đa – Số điểm đạt được – Kết luận – Cán bộ kiểm tra (CB1/CB2)\` + hàng gộp người dự kiểm tra/phiên dịch | Clean tóm tắt thành các trường cùng tên, không mất giá trị vì bảng trống | **Đúng dữ liệu**, nhưng cần giữ hai bảng I/II và merged-cell riêng |
| \`TT-79-2024-BCA\` | p.56; p.57–64 | p.56: 2 cột \`STT – Tên cơ quan, đơn vị\`, 8 dòng; p.57–64: chuỗi bảng 3 cột \`STT – Tên địa phương/quốc gia – Ký hiệu\`, STT 1–206 | Đã khôi phục STT p.56 và bỏ 8 dòng giả p.57–64; giá trị/mã vẫn đúng | **PASS sau patch**, cần chạy QA số dòng trước index |
| \`TT-105-2026-BCA\` | p.8, bảng I | \`Số điểm tối đa – Số điểm đạt được – Kết luận – Cán bộ kiểm tra (CB1/CB2)\` + hàng gộp người dự kiểm tra/phiên dịch | Clean giữ đủ trường nhưng flatten thành bullet | **Đúng dữ liệu**; cần lưu schema bảng trong metadata |

## Lỗi cần xử lý

### Đã sửa trong lượt này (P0 trước patch)

**TT-79 p.56 — mất STT 1–8**

- Nguồn: \`TT-79-2024-BCA.pdf\`, p.56.
- PDF có các dòng STT 1–8; clean \`TT-79-2024-BCA.clean.md:L1200-L1211\` chỉ còn tên cơ quan.
- Đã thêm lại STT 1–8, giữ STT 5 là một record duy nhất dù mô tả dài.

**TT-79 p.57–64 — dòng dữ liệu giả**

- Các dòng \`L1217\`, \`L1287\`, \`L1322\`, \`L1362\`, \`L1402\`, \`L1442\`, \`L1482\`, \`L1522\` có nội dung \`không áp dụng (ký hiệu --- trong bản gốc)\` ở cả ba cột.
- PDF gốc không có record này; đây là placeholder do rule clean sinh ra khi gặp vùng \`---\`/ô trống.
- Đã xóa khỏi bảng; không còn record địa phương/quốc gia giả có mã \`---\`.

### P1 — đúng dữ liệu nhưng mất cấu trúc semantic

**TT-13 P1 p.31 — header lồng đã được dựng lại**

- Trước patch, clean \`L484-L535\` tách từng token header thành dòng riêng.
- Hiện đã biểu diễn nested header:
  - cột chính: STT, ngày giờ nhận tin, người báo tin, nội dung/diễn biến, hậu quả thiệt hại, thuộc tuyến/địa bàn, ý kiến lãnh đạo, nguyên nhân/kết quả điều tra, hình thức giải quyết;
  - nhóm \`Hậu quả thiệt hại\`: số người (chết/bị thương), phương tiện (đầu máy/toa xe/ô tô/xe máy/mô tô/PT khác), ước tính thành tiền.

**Các bảng form có merged-cell**

- \`TT-13 P1\` p.80 và p.90: giữ nhóm \`Kết quả xác minh, xử lý\` cùng các cột con; dòng \`...\` là dòng tiếp tục của mẫu, không phải dữ liệu.
- \`TT-13 P1\` p.82: 8 cột, 3 dòng mẫu, hiện nhãn và thứ tự đúng.
- \`TT-65\` p.9 bảng I/II và \`TT-105\` p.8 bảng I: giữ hai cột chữ ký CB1/CB2 và hàng gộp người dự kiểm tra/phiên dịch; không gộp hai bảng thành một.
- \`TT-13 P2\` p.2: giữ bảng ghi chú 3 cột; không thêm marker (5) vì nguồn không có.

## False positive đã loại

- \`LAW-TTATGTDB-2024-P1\`: candidate p.1, p.2, p.12 — văn bản luật nhiều dòng, không có hàng/cột.
- \`LAW-TTATGTDB-2024-P2\`: candidate p.11–16, p.35, p.39–47, p.58–59 — toàn bộ là prose/điểm khoản, không có bảng.
- \`ND-168-2024\`: p.76 bị MinerU nhận nhầm bảng 17×2; thực tế là prose Điều 33–34, vạch dọc là artefact scan.
- \`ND-165-2024\`: không có table block; các candidate p.8, 17, 20, 38, 41, 53, 67 là prose/số trang/ký tự OCR.
- \`ND-238-2026\`: toàn văn sửa đổi/bãi bỏ, không có bảng.
- \`TT-13 P2\` p.11–12: form thông tin hóa đơn điện tử dạng dòng, không phải bảng.
- \`TT-79\` p.37–55 và p.65–73: form/certificate hoặc narrative kèm hình H1–H15, không coi là bảng dữ liệu; chỉ p.56–64 là bảng thật.

## Quyết định dùng cho corpus

1. Có thể dùng về **giá trị hàng/cột**: \`LAW-DUONGBO p.67\`, toàn bộ bảng danh mục của \`ND-241\`, \`TT-13 P2 p.2\`, \`TT-51 p.4\`, và \`TT-79 p.56–64\` sau patch.
2. \`TT-13 P1 p.31\` đã đủ schema semantic; chỉ cần visual QA lần cuối trước promotion.
3. Bảng form rỗng không sinh fact giá trị; chỉ lưu \`form_schema\`, \`column_groups\`, \`sample_rows\`, \`merged_cells\` và provenance trang PDF.
4. Các lỗi chữ còn lại trong form (ký tự OCR, placeholder, hình minh họa) là track riêng; không được dùng chúng để kết luận sai cột/hàng.

## Nguồn kiểm tra

- PDF gốc đã gom: \`data/laws/preprocessed/clean-gemini-9router-20260908/source_pdfs/\`.
- File clean tương ứng trong: \`data/laws/preprocessed/clean-gemini-9router-20260908/\`.
- Bảng đã semantic hóa của \`LAW-DUONGBO\`: \`data/laws/curation/tables_v1/all_20260907/\`.
- Bundle bảng TT-47 (để đối chiếu cùng quy ước): \`docs/03-corpus-data/table-review-bundle-2026-09-09.md\`.
