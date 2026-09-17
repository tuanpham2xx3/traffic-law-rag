# Gemini Gold v2 audit

- Model: `ag/gemini-3.1-pro-low`
- Gold cases: **3**
- Corpus chunks: **5088**
- Verdicts: `{'insufficient_evidence': 2, 'pass': 1}`
- Severities: `{'high': 2, 'none': 1}`
- Token usage: **32,252**
- Source Gold and corpus were not modified.

## Cases requiring attention

### synthetic_04a784163e61 — insufficient_evidence / high

- Types: `missing_evidence`
- Supported docs: ``
- Analysis: Các chunk evidence được cung cấp (như 0073, 0159) chỉ ghi chung mức phạt đối với 'người điều khiển xe' mà không có thông tin (tiêu đề Điều khoản hoặc nội dung) xác định rõ Điều 6 áp dụng cho xe ô tô và Điều 7 áp dụng cho xe mô tô. Do đó, hệ thống không có đủ căn cứ để phân loại mức phạt cho từng loại phương tiện như câu trả lời kỳ vọng.
- Suggested action: Cần bổ sung các chunk chứa tiêu đề hoặc đối tượng áp dụng cụ thể của Điều 6 (xe ô tô) và Điều 7 (xe mô tô) vào evidence, hoặc điều chỉnh chiến lược chunking để bao gồm tên điều khoản vào text của mỗi chunk.

### synthetic_ff8df6fb94d9 — insufficient_evidence / high

- Types: `missing_evidence`
- Supported docs: ``
- Analysis: Evidence cung cấp thiếu chunk chứa tiêu đề hoặc phạm vi áp dụng của Điều 8, không có bất kỳ thông tin nào trong evidence đề cập đến 'xe máy chuyên dùng'. Do đó, không đủ cơ sở để kết nối các mức phạt ở Điều 8 với 'người điều khiển xe máy chuyên dùng' như yêu cầu của câu hỏi và nội dung câu trả lời.
- Suggested action: Bổ sung chunk chứa tiêu đề của Điều 8 (quy định đối với người điều khiển xe máy chuyên dùng, máy kéo...) vào danh sách evidence để làm cơ sở trả lời đầy đủ câu hỏi.

