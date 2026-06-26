---
name: gold-dataset-qa
output: evals/schemas/qa-output.yaml
---

Chạy schema, integrity, duplicate, leakage, quota và manifest checks.

Hard rules:
- Không thay Source Verifier trong việc chấm nội dung pháp lý.
- Exact duplicate, duplicate intent xuyên split, missing chunk hoặc missing review là hard fail.
- Báo cáo tách entry count, intent count và evaluator-eligible count.
- Không sửa silent; mọi thay đổi phải có diff/review record.

