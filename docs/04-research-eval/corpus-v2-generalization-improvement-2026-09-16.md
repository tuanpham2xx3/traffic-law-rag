# Cải thiện khả năng tổng quát hóa retrieval corpus v2

> Đính chính 2026-09-16: offline generator trong gate này đọc `required_facts` và
> `expected_citations` từ Gold. Các tỷ lệ fact/citation bên dưới chỉ phản ánh
> evidence-oracle có điều kiện trên Gold, **không phải chất lượng câu trả lời
> Gemini tự sinh**. `pass` chỉ là không-regression so với control, không phải
> chứng nhận product-ready. Xem kết quả E1/E2 tại
> `legal-rag-research-directions-evidence-plan-2026-09-16.md`.

Ngày đánh giá: 2026-09-16.

## Mục tiêu và nguyên tắc

Mục tiêu của vòng này là cải thiện retrieval trên câu hỏi chưa được gắn evidence profile thủ công, đồng thời giữ cấu hình phù hợp VPS demo 2 vCPU, 2 GB RAM, 40 GB đĩa.

- Chỉ tối ưu trên tập dev/validation.
- Loại khỏi tập tuning mọi case trùng target của evidence profile đã review.
- Không đọc lỗi theo từng case của sealed holdout và không chỉnh hệ thống theo holdout.
- RF2 có evidence profile chỉ dùng regression test, không dùng kết quả 100% làm số đo chất lượng sản phẩm.
- Gemini qua 9Router chỉ làm cố vấn phân cụm lỗi; không tự sửa Gold và không cung cấp chunk ID đích.

## Dữ liệu đánh giá

- Corpus candidate: 5.088 chunks.
- Tập tuning độc lập profile: 82 case (80 answerable, 2 refusal), 102 citation.
- Tập sealed holdout: 26 case (14 answerable, 12 refusal), đã khóa bằng SHA-256 trong `manifest.json`.
- Kiểm tra giao nhau với evidence-profile target: 0 case trong hai tập trên.

## Quá trình cải thiện trên dev/validation

| Phiên bản | Fact recall | Citation recall | Precision / refusal | p95 |
| --- | ---: | ---: | ---: | ---: |
| Baseline framework | 78,66% | 80,08% | 84,15% | 332 ms |
| Rule fix 1 | 81,71% | 84,15% | 86,59% | 305 ms |
| Context 16 | 84,15% | 86,59% | 87,80% | 216 ms |
| Rule fix 2 + context 16 | 85,37% | 87,80% | 89,02% | 316 ms |
| Rule fix 3 + context 16 | **92,07%** | **94,51%** | **96,34%** | **314 ms** |

Rule fix 3 không tạo case regression so với control trên fact recall, citation recall hoặc precision trong tập tuning.

Thử context 24 chỉ tăng khoảng 0,61 điểm phần trăm so với context 16 nhưng làm tăng lượng ngữ cảnh/token. Thử `top_k=15` không cải thiện kết quả. Vì vậy hai hướng này không được chọn.

## Vai trò của 9Router Gemini

Model `ag/gemini-3.1-pro-low` được gọi qua 9Router để phân cụm lỗi tổng quát. Lượt phân tích dùng 16.523 token (8.175 prompt, 8.348 completion). Kết quả chỉ được dùng để đề xuất alias/ngôn ngữ hội thoại mang tính tổng quát; không dùng để thay đổi nhãn Gold hoặc chèn ID tài liệu vào luật truy vấn.

## Cấu hình candidate đóng băng

- Retriever: BM25 + deterministic framework; không bật E5 để phù hợp VPS 2-2-40.
- `top_k=10`.
- `candidate_k=50`.
- Answer variant: `deterministic_context_expanded_v1`.
- `max_context_chunks=16`.
- Ngưỡng nghiệm thu: fact recall ≥85%, citation recall ≥90%, precision/refusal ≥95%, p95 <500 ms.

Sau khi đóng băng, cấu hình này chỉ được chạy đúng một lượt trên sealed holdout. Nếu không đạt, không tiếp tục chỉnh theo lỗi holdout; vòng nghiên cứu sau phải tạo holdout mới.

## Giới hạn còn lại

RF2 ở chế độ tắt profile đạt fact recall 93%, citation recall 93,33%, precision/refusal 98%, nhưng vẫn còn 8 strict false negative và 6 lỗi cross-issue nên chưa qua gate RF2 nghiêm ngặt. Đây là giới hạn cần báo cáo trung thực, không bị che bởi kết quả profile-assisted.

## Kết quả sealed holdout sau khi đóng băng

Lượt chạy duy nhất trên 26 case sealed holdout cho kết quả candidate bằng control:

- Required-fact recall: 46,15%.
- Citation recall và precision: 92,31%.
- Refusal accuracy: 92,31%.
- Forbidden claim và internal-term leak: 0%.
- p95: 213,57 ms.

Gate không-regression trả về `pass`, nhưng candidate không đạt ngưỡng tuyệt đối đã định trước vì fact recall thấp hơn 85% và precision/refusal thấp hơn 95%. Kết luận: đủ ổn định để làm baseline demo kỹ thuật trên VPS, chưa đủ bằng chứng để tuyên bố product-ready. Không phân tích lỗi từng case của holdout này để tuning; vòng cải thiện tiếp theo cần dev set mới và sealed holdout mới.
