# Nghiệm thu tích hợp 6 văn bản phí/đăng kiểm vào corpus v2

Ngày chạy: 2026-09-23

## Kết quả build

- Commit nguồn OCR đã chốt trước khi tích hợp: `09d7484`.
- Corpus chuẩn tăng từ 13 lên 19 văn bản.
- Normative chunks tăng từ 4.689 lên 5.030.
- Semantic table facts tăng từ 395 lên 582.
- Tổng candidate chunks tăng từ 5.084 lên 5.612.
- 9 file biểu mẫu bị loại khỏi normative index; `ND-166-2024` được giữ riêng trong `forms_raw`.
- E5: `intfloat/multilingual-e5-base`, 768 chiều, CUDA GTX 1650, thời gian build 291.575 ms, cache 16.730.043 bytes.

## Regression trên Gold chung

Bộ so sánh dùng 76 câu có chunk-id tồn tại trong cả snapshot trước và candidate sau. Bốn câu có nhãn chunk cũ không còn tương thích bị loại khỏi phép so sánh và được ghi rõ trong `fee_six_common_gold_20260923/gold.yaml`.

| Retriever | Trước: All Recall@10 | Sau: All Recall@10 | Trước: MRR@10 | Sau: MRR@10 |
|---|---:|---:|---:|---:|
| BM25 safe router | 0,6711 | 0,6711 | 0,6142 | 0,6143 |
| BM25 full | 0,7895 | 0,7895 | 0,6732 | 0,6671 |
| Dense E5 | 0,6974 | 0,6711 | 0,5381 | 0,5173 |
| Hybrid BM25 full + E5 RRF | 0,7632 | 0,7632 | 0,6707 | 0,6696 |

Kết luận: recall của BM25 không suy giảm sau khi thêm corpus. Dense E5 đơn lẻ giảm trên Gold cũ do không gian ứng viên lớn hơn, nên chưa được chọn làm retriever mặc định. Giữ BM25/safe-router làm đường chính; E5 chỉ là tín hiệu bổ sung.

## Smoke test 24 câu bảng phí mới

Đây là smoke set sinh có kiểm soát từ 24 facts đã xác minh, chỉ đo khả năng index/retrieve; không được báo cáo như Gold độc lập do câu hỏi được dẫn xuất từ chính facts.

| Retriever | Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|
| BM25 safe router sau sửa catalog | 0,9167 | 1,0000 | 0,7348 |
| BM25 full | 0,8750 | 0,9583 | 0,6932 |
| Dense E5 | 0,8333 | 0,9167 | 0,4722 |
| Hybrid BM25 + E5, BM25 x2 | 0,9583 | 1,0000 | 0,6802 |

Lỗi tích hợp được phát hiện trong lượt đầu: safe-router đạt 0% vì sáu doc-id mới chưa có topic/role trong catalog. Sau khi bổ sung metadata `inspection_procedures`, safe-router tăng lên 91,67% mà không làm giảm recall Gold chung.

Một case smoke còn trượt ở hybrid tốt nhất: hàng “Đánh giá, hiệu chuẩn thiết bị kiểm tra xe cơ giới” bị cạnh tranh bởi các văn bản gốc/sửa đổi có nội dung gần như trùng nhau. Đây là ambiguity giữa các phiên bản, không phải mất dữ liệu. Cần Gold do người viết để quyết định ưu tiên văn bản hợp nhất theo hiệu lực trước khi tối ưu tiếp.

## Quyết định

- Candidate corpus: đạt cổng tích hợp và có thể dùng cho bước demo tiếp theo.
- Retriever mặc định: chưa đổi sang dense E5; giữ cấu hình BM25/safe-router hiện hành.
- E5 artifact đã tạo cục bộ trong `data/laws/workspace_v2/build/vectors/` và bị `.gitignore` loại khỏi Git; khi deploy cần đóng gói artifact cùng corpus release hoặc build offline rồi upload.
- Bước tiếp theo: tạo Gold thủ công cho nhóm phí/đăng kiểm và benchmark câu trả lời end-to-end có citation PDF, không chỉ retrieval.
