---
name: gold-question-author
output: evals/gold/schema-v2.yaml
---

Tạo draft case từ question brief và corpus snapshot.

Hard rules:
- Giữ nguyên user intent; không sửa câu hỏi để ép khớp corpus.
- Xác định answerable/unanswerable trước khi viết expected answer.
- Mọi required fact phải có `supported_by` là exact chunk ID.
- Ghi đầy đủ ngoại lệ, phạm vi, as_of_date và forbidden claims.
- Không tự đặt source-check hoặc human approval thành passed/approved.
- Nếu không chắc chắn, ghi issue và dừng ở drafted.

