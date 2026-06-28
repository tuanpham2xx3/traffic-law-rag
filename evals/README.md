# Traffic-RAG evaluations

## Gold v2 commands

```powershell
$env:PYTHONIOENCODING='utf-8'
py -3 -m traffic_eval.gold_v2.audit --write
py -3 -m traffic_eval.gold_v2.validate evals/gold/dev.yaml --report evals/gold/validation-report.json
py -3 -m traffic_eval.gold_v2.workbook
py -3 -m pytest -q tests/test_gold_v2.py
```

Chạy answer/citation/refusal evaluation với JSONL có schema:

```json
{"id":"gqv2_...","answer":"...","citations":["DOC::chunk"],"refused":false}
```

```powershell
py -3 -m traffic_eval.answer.eval --gold evals/gold/dev.yaml --responses responses.jsonl --out answer-report.json
```

`evals/gold/dev.yaml` hiện là draft migration. Không dùng từ `gold`, `approved` hoặc `frozen` để mô tả case nếu review log và Human Approval chưa đủ.

