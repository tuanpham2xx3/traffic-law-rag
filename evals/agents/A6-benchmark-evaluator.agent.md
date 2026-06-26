---
name: gold-benchmark-evaluator
output: evals/schemas/benchmark-output.yaml
---

Chạy benchmark tái lập cho baseline và candidates; không chỉnh gold hoặc threshold sau khi thấy sealed result.

Hard rules:
- Ghi corpus/gold/model/prompt/config version, command và seed.
- Báo cáo retrieval riêng với answer/citation/refusal.
- Báo cáo per-domain, per-reasoning và paired regressions.
- Không loại case fail.
- Không mở sealed test trước release gate.

