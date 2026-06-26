# Pilot sub-agent review summary

Ngày review: 2026-06-24. Phạm vi: 20 case trong `pilot-manifest.yaml`.

## Kết quả

| Gate | Passed | Changes requested | Rejected |
|---|---:|---:|---:|
| A3 Devil's Advocate | 13 | 7 | 0 |
| A4 Source Verification | 9 | 11 | 0 |
| Đồng thời qua A3 + A4 | 8 | 12 | 0 |

Tám case đã qua cả hai gate:

- `gqv2_ret_tt79_partial_online_plate_issue`
- `gqv2_ret_tt65_scope_restore_points`
- `gqv2_ret_tt65_motorbike_restore_points`
- `gqv2_ret_tt65_car_restore_points`
- `gqv2_ret_law_duongbo_road_components`
- `gqv2_ret_law_duongbo_infrastructure_protection`
- `gqv2_rag_tt65_motorbike_restore_points`
- `gqv2_rag_tt65_car_restore_points`

## Lỗi bắt buộc sửa

- Câu hỏi thiếu phạm vi loại xe, chủ thể hoặc điều kiện áp dụng.
- Expected answer bị cắt bằng dấu `...`, làm thiếu định nghĩa hoặc danh sách.
- Case thu hồi đăng ký bỏ phương án kê khai trực tiếp tại cơ quan đăng ký xe.
- Case dừng trong hầm thiếu nghĩa vụ cảnh báo đầy đủ và báo cơ quan có thẩm quyền.
- `gqv2_ret_nd165_maintenance_actions` trỏ sai căn cứ: phải dùng Luật Đường bộ Điều 35 thay vì ND-165 Điều 20.
- Các case ND-168 chưa thể fail-closed xác minh hiệu lực vì metadata chưa verified và OCR điều hiệu lực bị lỗi.
- Bốn cặp retrieval/RAG gần trùng intent cần `intent_group_id` hoặc weighting riêng.

## Trạng thái

Sub-agent review không thay Human Approval. Tám case qua A3+A4 vẫn giữ `human_approval: pending` cho tới khi người duyệt xác nhận.
