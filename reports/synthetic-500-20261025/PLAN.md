# Đợt 500 câu Silver — chưa huấn luyện

Trạng thái cuối: PASS thu thập/lọc 500 câu sau nhánh D; audit PASS, 27 test PASS. Chưa train. REPORT.md ghi lệnh và nghiệm thu; kết quả dừng 493 của nhánh cũ được giữ nguyên.

Mục tiêu: 500 câu ứng viên train đã qua sinh và kiểm định, không đồng nhất với 500 câu sinh thô hoặc 500 Gold. Chưa train reranker và chưa tự gán hard negative.

## Checkpoint và phân nhánh

1. Khóa SHA256 corpus và inventory Gold. Loại family điều luật của Gold; gom các family có đoạn gần trùng liên văn bản thành cùng nhóm; nhóm nối với nguồn Gold bị loại. Chia nhóm còn lại thành train/validation/test trước khi gọi model. Không tách biến thể cùng nguồn qua các split.

   Bổ sung sau canary: lọc domain theo root điều thật của văn bản đa lĩnh vực, làm sạch heading dùng trong packet, quote quy tắc phải nằm trong body. Preflight revision 2 giữ bản manifest trước sửa và cân lại quota trước khi chạy full. Xem CANARY_NOTES.md.
2. Kiểm tra năng lực nguồn: tối đa 3 câu/đoạn, 8 câu/family. Khóa quota 7 nghiệp vụ và 4 kiểu câu. Quota dự kiến: xử phạt 120, đăng ký 100, kiểm định 70, quy tắc giao thông 80, hạ tầng 85, phí 30, phục hồi điểm 15. Nếu nhóm thiếu dung lượng, giảm quota trước khi sinh và phân bổ chênh lệch cho nhóm đủ nguồn; mọi nhóm phải còn ít nhất 5 ô. Ghi rõ quota thực tế, không tuyên bố cân bằng tuyệt đối.
3. Canary 50 ô đầu qua cùng toàn bộ gate. Nếu tỷ lệ qua gate <80%, rà nguyên nhân và thử 1 vòng sửa; nếu vẫn không đạt thì STOP_NOT_MET, không tự mở rộng. Canary thuộc 500, không cộng đúp. Sau canary bắt buộc điều phối rà mẫu và ghi canary-audit.json khóa hash snapshot trước khi lệnh --stage full được chạy; mặc định chỉ chạy canary. Phát hiện false-accept phải sửa regression và loại/sửa mẫu đó trước khi duyệt mở rộng.
4. Nếu canary đạt, chạy các ô còn lại. LLM qua 9router; batch nhỏ, tối đa 3 worker. Mỗi câu phải qua schema/ID, quote, số, chủ thể, boilerplate, judge đủ nghĩa/đủ điều kiện, exact duplicate và đối chiếu hàng xóm Gold. Câu nhiều ý cần ít nhất 2 required facts. Câu lỗi đổi source/sửa tối đa 3 vòng. Không hạ gate để đủ số.
5. Tối đa 400 request model cho toàn chiến dịch; dừng khi cạn nguồn/budget, 3 lỗi provider liên tiếp hoặc hết 3 vòng mà còn thiếu. Lưu cache, checkpoint, usage và lý do từng ô để chạy tiếp không trả tiền lại cho batch đã hoàn tất.
6. Xuất accepted.jsonl, quarantine.json, manifest split/quota, JSON metrics, HTML và báo cáo. Rà risk ngữ nghĩa và lấy mẫu thủ công ở cuối. Test regression và integrity; commit đúng các file của chiến dịch.

PASS: 500 ô qua gate, quota đã khóa đạt đủ, không trùng exact hay family với Gold được inventory, nhóm split không giao nhau, artifact/usage/test/commit hoàn tất.

STOP_NOT_MET: một nhánh dừng ở trên xảy ra. Vẫn phải xuất số thực đạt và gap; không lấy câu chưa đạt hoặc của Gold bù vào.

## Nhánh D — sửa lỗi thực thi đã được đối soát ở mốc 493

Kết quả 3 vòng đầu giữ nguyên ở initial-stop-summary.json và initial-quarantine.json. Không sửa con số 469 đạt vòng đầu.

Phát hiện: bộ chọn cứ chọn lại cùng source bị cắt dở; validator coi số thứ tự danh sách là số liệu pháp lý. Sửa regression, cấm các source bị xác minh cắt dở hoặc chỉ lặp đúng Gold, ưu tiên source mới. Cho phép bổ sung source ngắn 180–349 ký tự **trong family/group train đã khóa**, có đầy đủ điều kiện và ngữ cảnh, body nguyên gốc có hash; không đổi quota, không dùng family validation/test/Gold.

Chỉ xử lý 7 ô còn thiếu bằng phương pháp đã sửa, tối đa 2 vòng bổ sung; vẫn nằm trong tổng 400 request và mọi quality gate như cũ. Mẫu đúng chỉ vướng số thứ tự được chấm lại, không bắt sinh lại. Ghi source bổ sung và mọi request vào repair-manifest.json; không ghi đè manifest nguồn/split gốc. PASS khi đủ 500 và audit cuối pass; nếu 2 vòng vẫn thiếu thì STOP_NOT_MET thật sự với danh sách còn thiếu.

Hạn chế: judge cùng model có tương quan lỗi; TF-IDF không chứng minh độc lập ngữ nghĩa hoàn toàn; xác minh theo snapshot nguồn, không chứng nhận pháp luật hiện hành. train_admitted=false đến khi có kiểm định positive/negative, retrieval production và chốt split cuối. Validation/test mới chỉ được dành nguồn, chưa coi là đã có đủ câu đánh giá.
