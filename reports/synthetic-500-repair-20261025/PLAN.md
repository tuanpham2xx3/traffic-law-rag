# Sửa bộ Silver theo hợp đồng reranker local

Kết thúc checkpoint: STOP_NOT_MET, 444/500 cặp còn phù hợp; 56 ô có backlog. Test 33 PASS. Các task kiểm/lọc/xuất được thực hiện; chưa làm capture live, sinh bù hay negative. Xem REPORT.md, không đánh dấu toàn bộ công việc dữ liệu train là done.

Mục tiêu: biến bộ 500 thô thành các cặp query–positive có thể kiểm tra, loại dữ liệu lặp hoặc mất evidence. Chưa được gọi là bộ train hoàn chỉnh khi chưa có negative và validation/test được duyệt.

Thiết kế đã chốt theo yêu cầu: giữ bản gốc, tái sử dụng câu tốt, không sinh lại toàn bộ. So với chỉ đổi văn phong hoặc train ngay, sửa theo cặp đầu vào thực của reranker cho phép đo lỗi có bằng chứng. Dùng pipeline Python hiện có, không sửa production. Người dùng đã yêu cầu tự xử lý lựa chọn thường lệ và không hỏi lại.

## Task 1 — kiểm hợp đồng và sửa candidate

- [ ] Đọc `_candidate_text`, `_inputs`, điểm gọi rerank. Đầu vào local là query + heading_text/text; max_length mặc định 384, tokenizer truncation longest_first. Chưa xác minh live.
- [ ] Dùng tokenizer v2 lưu trong workspace cũ chỉ để audit (hash phải ghi); không lấy dữ liệu Gold làm train.
- [ ] Test rồi triển khai `audit_pair(tokenizer, question, passage, quotes)` để xác định evidence trong passage còn được nhìn thấy sau encode pair 384 token bằng offsets. Mọi quote bắt buộc phải còn đủ; không suy luận từ số token tổng.
- [ ] Xây passage bằng đúng `_candidate_text` của runtime với chunk gốc. Mẫu quote chỉ có trong heading tổng hợp, không có trong passage runtime => quarantine, không tự thêm evidence.

## Task 2 — lọc gần trùng và xuất dữ liệu sửa

- [ ] Chuẩn hóa Unicode và câu; TF-IDF ký tự 3–5, ngưỡng 0.80. Gom connected-component câu gần nhau trong cùng group nguồn; giữ 1 câu/nhóm lặp, ghi mọi ID bị loại và câu được giữ. Không tự xem cặp khác group là negative; đưa vào risk queue.
- [ ] Giữ mẫu còn đủ quote sau tokenization. Query giữ nguyên dưới nhãn standalone_query, không tuyên bố đó là output parser/claim của BE live. Ghi rõ raw query vs normalized runtime còn cần capture.
- [ ] Xuất positive_candidates.jsonl, quarantine.json, replacement_backlog.json, report.json, review.html; có quote, hash nguồn, passage thực, token budget và cluster ID.

## Task 3 — nghiệm thu và điều kiện ngừng

- [ ] Regression, integrity: không sửa input; mọi ID có quyết định; không câu trùng gần trong cùng group ở accepted; mọi quote còn đủ trong tokens; không admission train.
- [ ] Commit đúng file lượt này, ghi số mất vì trùng và truncation, lượng thật còn dùng được và lượng cần bù.

PASS bước sửa nếu đủ 500 cặp đạt, không risk chưa xử lý. STOP_NOT_MET nếu sau kiểm định số còn lại <500 hoặc còn cross-group duplicate/risk; xuất backlog cụ thể để sinh bù theo hợp đồng mới. Không bù bằng giữ biến thể lặp, nới gate hoặc thêm passage không có trong runtime. Chưa gọi LLM sinh bù khi chưa xác định được phạm vi/token của những cặp thay thế.

Hành động sau checkpoint: capture query thực ở BE đang chạy, sinh bù đúng ô, rồi mine và chấm negative. Negative chưa được xác minh không được gán label=0, model chưa được train.
