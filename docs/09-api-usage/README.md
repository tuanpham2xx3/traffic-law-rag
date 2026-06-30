# Gemini API usage và model routing

Nhóm tài liệu này dành cho quản lý quota Gemini, benchmark model và handoff
backend liên quan đến việc chọn model.

## Nội dung

- `api-usage-backend-handoff.md`: trạng thái triển khai, phần còn lại và quy tắc
  an toàn dành cho agent backend tiếp theo.
- `gemini-api-usage-manager-report.md`: thiết kế quota theo project/model,
  reservation hai giai đoạn, token accounting và ops endpoint.
- `gemma4-api-benchmark-report.md`: benchmark Gemma 4 26B/31B và quyết định chọn
  model cho việc vặt.

Tài liệu vận hành sát code nằm tại:

```text
traffic_rag/api_usage/README.md
```
