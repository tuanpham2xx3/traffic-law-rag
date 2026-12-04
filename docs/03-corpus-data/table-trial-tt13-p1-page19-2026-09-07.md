# Trial table cleanup — TT-13-2025-BCA-P1 page 19

Status: **chờ owner kiểm tra**, chưa thay candidate chính.

## Nguồn và output

- PDF gốc: `data/laws/raw/amendments/TT-13-2025-BCA__phan1.pdf`, trang PDF 19 (in số 20).
- Candidate trước: `data\laws\preprocessed\_runs\ocr_v2\easy-native-tt13-p1-20260906\candidate_gemini_cleanup_v3\TT-13-2025-BCA-P1\TT-13-2025-BCA__phan1.md`.
- Candidate thử: `data\laws\preprocessed\_runs\ocr_v2\table_cleanup_trial_20260907\candidate_clean_v1\TT-13-2025-BCA-P1\TT-13-2025-BCA__phan1.md`.

## Phát hiện

Block Markdown cũ bị parser dựng sai thành 4 cột, lặp cùng một câu ở nhiều ô và sinh dòng `Diễn giải`. Đối chiếu ảnh/text PDF cho thấy đây là **đoạn văn tuyến tính**, không phải bảng. Candidate cũ cũng làm mất câu `Việc gửi thông báo vi phạm...`.

## Bản thay thế đã dựng

```text
1. Sửa đổi, bổ sung điểm b khoản 1 Điều 18 như sau:
“b) Gửi thông báo yêu cầu chủ phương tiện, tổ chức, cá nhân có liên quan đến vi phạm hành chính đến trụ sở cơ quan Công an nơi phát hiện vi phạm hành chính hoặc đến trụ sở các đội, trạm Cảnh sát giao thông thuộc Phòng Cảnh sát giao thông nơi cư trú, đóng trụ sở để giải quyết vụ việc vi phạm hành chính nếu việc đi lại gặp khó khăn và không có điều kiện trực tiếp đến trụ sở cơ quan Công an nơi phát hiện vi phạm hành chính theo quy định tại khoản 2 Điều 15 Nghị định số 135/2021/NĐ-CP.
Việc gửi thông báo vi phạm được thực hiện bằng văn bản giấy hoặc bằng phương thức điện tử (khi đáp ứng điều kiện về cơ sở hạ tầng, kỹ thuật, thông tin).”.
```

## Checklist owner

- [ ] Câu mở đầu `1. Sửa đổi...` đúng vị trí.
- [ ] Dấu ngoặc kép mở/đóng quanh toàn bộ điểm `b)` đúng PDF.
- [ ] Đủ đoạn `Việc gửi thông báo vi phạm...`.
- [ ] Không còn 4 cột giả hoặc dòng `Diễn giải`.
- [ ] Sau khi duyệt mới áp dụng pattern này cho các bảng tương tự.
