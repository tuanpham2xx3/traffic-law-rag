# Pilot v2: chất lượng, phân bổ và kiểm tra trùng

Phạm vi: cải thiện 38 ô của pilot v1, không train, không sửa corpus/Gold.

1. Khóa snapshot corpus và danh sách Gold được đối chiếu bằng SHA256. Ghi số câu, các family điều luật đã dùng và các tệp không đọc được. Không bỏ qua lỗi parse.
2. Phân loại từng ô theo nghiệp vụ và kiểu hỏi. Giữ mẫu đạt nếu không boilerplate; thay 4 mẫu bị loại và 5 mẫu boilerplate. Khi mẫu giữ lại trùng Gold theo family/câu thì ghi risk; không gọi đó là train-disjoint.
3. Với ô cần thay, ưu tiên nguồn khác điều, đủ heading/ngữ cảnh, tránh boilerplate và family của Gold. Thiếu nguồn phù hợp thì ghi gap, không ép sinh hoặc mượn nguồn khác văn bản.
4. Gemini sinh theo source packet. Validator kiểm schema, ID, quote nguyên văn, số và phạm vi; lượt judge riêng kiểm ý nghĩa, đủ điều kiện, đúng style. Tối đa 3 vòng thay/sửa; mỗi ô tối đa 3 lần sinh. Không giảm gate để lấy đủ số.
5. So trùng câu bằng chuẩn hóa và TF-IDF ký tự, so family với Gold, báo mọi cặp vượt ngưỡng (0.55). Đây là lexical screening, không tuyên bố đã chứng minh độc lập ngữ nghĩa hoàn toàn. Mọi mẫu vẫn train_admitted=false.
6. Xuất HTML, JSON, độ phủ sau lọc theo văn bản/chủ đề/style và báo cáo so v1. Chạy regression, kiểm tra nhất quán artifact, commit đúng các file của lượt này.

PASS: tất cả checkpoint chạy xong, 38/38 ô đạt chất lượng tự động, không boilerplate; rủi ro trùng được liệt kê và vẫn khóa train.

STOP_NOT_MET: sau 3 vòng còn ô fail/gap; hoặc provider/quota không cho chạy. Khi đó vẫn xuất toàn bộ kết quả, lý do từng ô, không hạ gate hay tuyên bố đủ để train. Không ngừng giữa các vòng vì lỗi test thông thường.

Không coi phân bổ đều theo văn bản là cân bằng chủ đề. Đây là thiết kế pilot theo văn bản; các nhóm phí có nhiều văn bản hơn nên có nhiều ô hơn. Bộ train lớn cần một ma trận nghiệp vụ riêng.
