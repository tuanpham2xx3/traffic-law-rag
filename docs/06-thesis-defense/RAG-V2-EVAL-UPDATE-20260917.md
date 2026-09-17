# RAG v2 — cập nhật đánh giá ngày 2026-09-17

## Lý do sửa bộ Gold

Ba lỗi đánh giá được phát hiện khi đọc từng case thay vì chỉ nhìn điểm tổng:

1. `synthetic_0153748f9335` hỏi tỷ lệ đất giao thông của đô thị thông thường nhưng Gold cũ bắt buộc thêm trường hợp đô thị đặc thù. Phạm vi đáp án và citation đã được thu hẹp đúng câu hỏi.
2. `synthetic_a9d0aeaba09b` đã được sửa thành câu hỏi có chủ thể và hành vi cụ thể nhưng nhãn cũ vẫn là `insufficient_context`.
3. `synthetic_666e17ae9d31` đã nêu rõ cả hai loại cơ sở cần so sánh nhưng nhãn cũ vẫn là `insufficient_context`.

Sau sửa, 150 case được chia thành 140 câu trả lời được và 10 câu thực sự thiếu dữ kiện. Ngày 2026-09-18, `synthetic_984a4139c7e6` được sửa thêm loại phương tiện xe mô tô/xe gắn máy vì đáp án Gold vốn mặc định Điều 7 nhưng câu hỏi cũ chỉ ghi chung là “xe”. Checksum Gold hiện tại: `9c0df451aab97efb0125ccd79e188f6ad339cfe4de621e36035d9d2fa11109b2`.

## Kết quả retrieval 140 case

Candidate cố định: BM25 full + multilingual-E5-base + RRF + structural anchor + structural children, top-k 10.

- Any relevant chunk: 99,29% (139/140).
- All relevant chunks: 72,14%.
- Mean relevant-chunk recall: 87,92%.
- Supporting-document recall: 99,29%.
- MRR: 0,8350.
- Latency local trung bình/P95: 180,1/281,5 ms.

Không được diễn giải 99,29% thành độ chính xác trả lời pháp luật. Đây chỉ là xác suất có ít nhất một citation Gold trong top 10 trên dev set.

## Kết quả answer/citation 30 case

Gemini Flash qua 9Router, evidence pack 18 chunks, sau một targeted rerun cho nhóm cross-reference:

- Required-fact coverage: 100%.
- Expected-citation hit: 100%.
- Citation faithfulness: 100%.
- Latency trung bình/P95: 8,48/13,68 giây.
- Tổng token: 250.259.

Đây là kết quả dev đã đối soát sau targeted rerun, không phải sealed holdout và không phải product accuracy.

## Kết quả 10 case thiếu ngữ cảnh

- Retrieval đúng exact citation: 10/10; đúng document: 10/10.
- Câu trả lời nêu rõ dữ kiện thiếu hoặc trình bày điều kiện/ngoại lệ: 10/10.
- Citation faithfulness: 10/10.
- Expected-citation hit: 10/10.
- Mean required-fact coverage: 100%.

Miss cũ `synthetic_984a4139c7e6` là lỗi phạm vi Gold, không phải lỗi thuật toán: câu hỏi không nói loại xe nhưng đáp án chỉ chấp nhận quy định dành cho xe mô tô/xe gắn máy. Sau khi sửa câu hỏi, BM25 full và hybrid đều lấy đúng citation mà không cần thêm heuristic. Chỉ case này được gọi lại qua 9Router; chín output còn lại được tái sử dụng.

## Quyết định kỹ thuật

- Giữ candidate hybrid + structural expansion cho dev.
- Không promote chỉ dựa trên dev set; sealed holdout vẫn chưa được dùng.
- Với câu thiếu dữ kiện, trả lời các nhánh/ngoại lệ có căn cứ rồi hỏi tối đa một dữ kiện quyết định, thay vì từ chối trống.
- Không gọi lại Gemini khi chỉ cần lọc và tái chấm deterministic; lần cập nhật 10 case dùng lại output đã có, tiết kiệm 9Router.
- Đã kiểm tra `sealed_holdout_v1`: checksum holdout/corpus còn đúng, số case và profile-overlap đều hợp lệ. Tuy nhiên tập này đã có `first_run/` và `final_rulefix3_expanded16/`, đồng thời README ghi rõ từng dùng trong vòng sửa rule. Vì vậy nó không còn là holdout chưa quan sát cho candidate hiện tại và không được chạy lại để tuyên bố promotion.
- Bước kế tiếp: khóa candidate hiện tại, tạo `sealed_holdout_v2` từ câu hỏi mới không trùng Gold/dev và không đọc failure theo case trước khi quyết định cuối. Kết quả 100% trên 10 dev case nhỏ không được dùng thay cho holdout.

## Trạng thái promotion

`DEV READY, PROMOTION BLOCKED`.

Lý do blocked không phải vì test/code đang lỗi, mà vì chưa có holdout v2 độc lập và chưa quan sát. Holdout v1 chỉ còn giá trị làm bằng chứng lịch sử/baseline; tái sử dụng nó để chọn cấu hình sẽ gây leakage và làm số liệu bảo vệ không đáng tin.
