# Sealed Test Policy

- Sealed test có 30 intent mới, không lấy từ Dev/Validation và không dùng để tuning.
- Gold Coordinator chỉ quản lý ID/hash; nội dung do Sealed Test Custodian giữ.
- Threshold/config phải freeze trước khi mở test.
- Mỗi release chỉ chạy test sau khi Technical Owner phê duyệt.
- Không đưa question, answer, failure hoặc embedding của sealed test vào prompt, memory hoặc query expansion.
- Sau khi lộ nội dung cho nhóm tuning, split đó phải được retired và thay bằng intent mới.

Trạng thái RC1 ngày 2026-06-24: 30 test intent đã được mở để chạy benchmark quyết định retrieval. Split này được coi là đã tiêu thụ cho quyết định RC1 và phải được thay mới trước một vòng tuning/release độc lập tiếp theo.
