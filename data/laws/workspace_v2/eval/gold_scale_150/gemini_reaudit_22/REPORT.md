# Gemini Gold v2 audit

- Model: `ag/gemini-3.1-pro-low`
- Gold cases: **22**
- Corpus chunks: **5088**
- Verdicts: `{'pass': 19, 'needs_fix': 3}`
- Severities: `{'none': 19, 'high': 3}`
- Token usage: **201,451**
- Source Gold and corpus were not modified.

## Cases requiring attention

### synthetic_04a784163e61 — needs_fix / high

- Types: `missing_condition`
- Supported docs: `ND-168-2024`
- Analysis: Câu hỏi hỏi về mức xử phạt nhưng không xác định rõ loại phương tiện (ví dụ: ô tô hay xe máy), trong khi mức phạt thay đổi tùy theo đối tượng vi phạm (phạt 400.000 - 600.000 đồng theo Điều 6 hoặc 200.000 - 400.000 đồng theo Điều 7). Điều này vi phạm quy tắc 'Với mức phạt, bắt buộc câu hỏi xác định loại phương tiện/chủ thể nếu mức phạt thay đổi theo đối tượng'.
- Suggested action: Bổ sung loại phương tiện cụ thể vào câu hỏi (ví dụ: 'Người điều khiển xe ô tô...' hoặc 'Người điều khiển xe mô tô...') và cập nhật lại câu trả lời, required_facts tương ứng với phương tiện đó.

### synthetic_77f86ecaf968 — needs_fix / high

- Types: `missing_condition, contradictory_metadata`
- Supported docs: `ND-168-2024`
- Analysis: Câu hỏi hỏi về mức phạt nhưng không xác định rõ loại phương tiện (chỉ dùng từ 'xe'), vi phạm nguyên tắc 'bắt buộc câu hỏi xác định loại phương tiện/chủ thể nếu mức phạt thay đổi theo đối tượng'. Dù thiếu dữ kiện phương tiện, expected_answer vẫn mặc định đối tượng là xe thuộc Điều 21. Ngoài ra, trường 'answerable' đang được đặt là 'false' nhưng 'expected_answer' lại có nội dung trả lời đầy đủ, gây mâu thuẫn trực tiếp.
- Suggested action: Bổ sung loại phương tiện vào câu hỏi (Ví dụ: 'Người điều khiển xe ô tô tải chở hàng...') và sửa 'answerable' thành 'true'.

### synthetic_ff8df6fb94d9 — needs_fix / high

- Types: `missing_condition, vague_answer`
- Supported docs: `ND-168-2024`
- Analysis: Câu hỏi vi phạm nguyên tắc 'Với mức phạt, bắt buộc câu hỏi xác định loại phương tiện/chủ thể nếu mức phạt thay đổi theo đối tượng'. Câu hỏi chỉ dẫn chiếu 'Điều 8 và Điều 9' mà không nêu rõ loại phương tiện nào. Hơn nữa, các đoạn evidence cung cấp không chứa tiêu đề của Điều 8 và Điều 9, dẫn đến đáp án expected_answer phải gọi chung chung là 'phương tiện thuộc Điều 8' và 'phương tiện thuộc Điều 9' - một cách trả lời mơ hồ, thiếu trọn vẹn và không mang lại thông tin thực tế cho người dùng.
- Suggested action: Bổ sung evidence chứa tiêu đề của Điều 8, Điều 9 để xác định rõ loại phương tiện. Sau đó, sửa lại câu hỏi bằng cách nêu đích danh loại phương tiện (ví dụ: đối với xe mô tô, xe đạp...) thay vì chỉ gọi bằng số Điều.

