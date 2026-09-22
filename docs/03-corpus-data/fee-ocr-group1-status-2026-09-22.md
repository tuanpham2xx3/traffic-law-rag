# OCR nhóm phí đăng kiểm — trạng thái 2026-09-22

## Đã lấy nguồn và OCR theo pipeline `traffic_corpus.ingestion.cli`

| Văn bản | Kết quả | Ghi chú |
|---|---|---|
| `TT-11-2024/TT-BGTVT` | OCR hoàn tất, 4 trang, `pdfplumber` | Điều 4 nêu 46.000 đồng/xe cho lập hồ sơ miễn kiểm định lần đầu và 23.000 đồng/lần/xe cho in lại giấy/tem; chưa gồm VAT. |
| `TT-40-2025/TT-BXD` | OCR hoàn tất, 3 trang, `pdfplumber` | Có hiệu lực 20/01/2026; quy định cơ chế giá, giá tối đa/giá cụ thể, VAT, lệ phí giấy, kiểm định lại và chi phí ngoài cơ sở; không chứa bảng giá tối đa cụ thể. |

Đầu ra đang ở khu vực review, chưa đưa vào corpus production:

- `data/laws/workspace_v2/review/fee_candidates/TT-11-2024-BGTVT/TT-11-2024-BGTVT.md`
- `data/laws/workspace_v2/review/fee_candidates/TT-40-2025-BXD/TT-40-2025-BXD.md`
- Báo cáo OCR: `data/laws/workspace_v2/review/fee_runs/ocr_quality_report.json`

## Nguồn còn thiếu trong workspace

Chưa có PDF local để OCR:

- `238/2016/TT-BTC` — bảng giá dịch vụ kiểm định nền.
- `55/2022/TT-BTC` — văn bản sửa đổi bảng giá.
- `08/VBHN-BTC-2023` — bản hợp nhất để đối chiếu.

Không được suy ra bảng giá từ `TT-40/2025/TT-BXD`: văn bản này chỉ nêu cơ chế quản lý giá và cách tính kiểm định lại; giá tối đa cụ thể do quyết định riêng của Bộ trưởng Bộ Xây dựng.

## Quyết định index

- `TT-11-2024` → `procedure_index`, nhóm `inspection_fee_first_inspection_and_reprint`.
- `TT-40-2025` → `procedure_index`, nhóm `inspection_price_policy_and_reinspection`.
- `TT-238/TT-55/VBHN` → `fee_index`, bắt buộc trước khi trả một con số phí kiểm định định kỳ.
- Chưa đưa hai file mới vào `normative_index` hoặc production BM25 cho đến khi review metadata, hiệu lực và bổ sung nguồn bảng giá.
