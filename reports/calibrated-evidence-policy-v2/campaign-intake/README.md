# v2 Campaign Intake — 2026-10-05

Đây là intake inventory, chưa phải frozen campaign và chưa được dùng để mở heldout.

## Nguồn đã kiểm tra

- `data/laws/eval/live_playwright_gold/20261002-gold-v61-pdf-final/gold-results.jsonl`: 15 case live có kết quả/citation.
- `data/laws/eval/rf10_6/eval_set_answer_gold_cleaned/eval_cases_answer_gold_cleaned.json`: 338 case parser/situation.
- `data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl`: corpus runtime hiện có.

## Quyết định dữ liệu

- 15 live case được giữ làm **legal development seed**, không đủ 24 calibration.
- 24 candidate mới đã được Gemini qua 9Router sinh từ các chunk corpus và validator citation xác nhận 24/24 quote khớp. File: `candidate-cases.jsonl`.
- Gemini review lần cuối qua 9Router: 24/24 `pass`; validator cứng sau review: 24/24 hợp lệ. File: `candidate-review.jsonl`.
- Đã tạo `calibration-manifest-v2.json` và `calibration-cases-v2.jsonl`, pin corpus/candidate SHA-256 và provenance.
- Manifest chỉ có trạng thái `frozen_for_review`, `formal_proof=false`, `eligible_for_independent_pilot=false`; AI review không được coi là adjudication độc lập.
- 338 parser/situation case không được tự động coi là legal evidence case; nhiều bản ghi thiếu expected citation/fact fields và phải được adjudicate trước khi dùng.
- Không tự sinh 57 case còn thiếu, không sao chép answer để làm gold, không đưa parser case vào heldout.

## Gate hiện tại

```json
{
  "campaign": "calibrated-evidence-policy-v2-intake",
  "calibration_cases_available": 15,
  "calibration_cases_required": 24,
  "heldout_cases_available": 0,
  "heldout_cases_required": 48,
  "eligible_for_independent_pilot": false,
  "shadow_only": true,
  "dispatch_eligible": false,
  "reason": "insufficient_frozen_legal_cases_and_independent_adjudication"
}
```

## Việc cần làm để mở campaign chính thức

1. Bổ sung ít nhất 9 legal calibration cases có citation/source/page/required facts.
2. Bổ sung 48 legal heldout cases độc lập, đóng băng trước khi chạy.
3. Adjudicate intent, citation và handling; ghi provenance reviewer/adjudicator.
4. Sinh campaign/revision manifest và pin corpus snapshot.
5. Chạy validator v2 trước khi reserve bất kỳ provider attempt nào.
