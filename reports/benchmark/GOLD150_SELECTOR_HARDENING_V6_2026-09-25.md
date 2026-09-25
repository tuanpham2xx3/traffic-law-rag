# Gold-150 selector hardening v6 — 2026-09-25

## Kết quả chốt

| Tầng | Kết quả |
| --- | ---: |
| Candidate@50 | 150/150 (100%) |
| Reranker input@20 | 150/150 (100%) |
| Reranked@10 | 150/150 (100%) |
| Selector | 150/150 (100%) |

## Thay đổi

- Hiểu đúng quan hệ “văn bản A được sửa đổi bởi văn bản B”, lấy replacement
  provision và các điểm/khoản liên quan trong văn bản sửa đổi.
- Câu hỏi nhiều bước và nhiều ngưỡng nồng độ cồn được cấp bundle đầy đủ thay vì
  chỉ lấy một đoạn có nhiều từ khóa nhất.
- Retriever bổ sung tối đa bốn chunk hàng xóm cùng điều khi chunk kế tiếp chứa
  hậu quả `trừ điểm GPLX`, `tước GPLX` hoặc hình thức xử phạt bổ sung.
- Guardrail hàng xóm không mở rộng tùy ý sang điều khác và không thay evidence
  đã được claim set-cover xác nhận.
- Public benchmark gặp `429` có `Retry-After` dài hơn 60 giây sẽ fail-fast và
  ghi `retry_after_seconds`, không còn chờ khoảng ba phút trên mỗi case.

## Nghiệm thu generation các case từng yếu

- Luồng nhiều bước tai nạn đường sắt: fact coverage 1,0.
- Các ngưỡng nồng độ cồn cho xe máy chuyên dùng và xe thô sơ: fact coverage 1,0.
- Xe cứu hộ kéo sai đối tượng: đã lấy đủ mức tiền và hậu quả trừ 2 điểm;
  fact coverage 1,0, citation faithfulness 1,0, expected citation hit 1,0.
- Bộ test liên quan: 66/66 pass.

## Artifact

- `gold150_retrieval_funnel_v6_full_final_2026-09-25.json`
- `gold150_generation_lowcases_v5_2026-09-25/`
- `c9_penalty_consequence_generation_v6_retry2_2026-09-25/`

Lưu ý: lần gọi tên model `ag/gemini-3.8-flash-high` trên bản source 9Router cũ
trả 404 vì model đó không có trong registry của bản này. Nghiệm thu cuối dùng
model khả dụng `ag/gemini-3.7-flash-high`; đây là lỗi tên endpoint/model, không
phải lỗi retrieval hoặc selector.
