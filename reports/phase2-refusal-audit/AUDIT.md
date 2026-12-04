# Phase 2A Refusal, Over-Clarification, and Transition Audit (Expanded90 v83)

## Scope & Evidence Inspected
- Evaluated artifacts:
  - `data/laws/eval/live_playwright_gold/20261004-v83-expanded90/failures.jsonl` (28 failing cases)
  - `data/laws/eval/live_playwright_gold/20261004-v83-expanded90/gold-scored.jsonl` & `gold-results.jsonl` (90 total cases; 11 false refusals on answerable questions, 2 over-clarifications, 2 transition `forbidden_claim` failures, and 3/3 expected out-of-scope refusals)
- Verified active codebase (`develop` @ `f41ad28c`) across `traffic_rag/runtime/`, `traffic_rag/query_understanding/`, and `traffic_rag/conversation/`.

---

## 1. Root Causes of the 11 False Refusals on Answerable Cases

In `20261004-v83-expanded90`, 11 answerable cases failed with refusals split across two `public_outcome` classes:
- **5 `out_of_scope` (`corpus_gap`) refusals**: `"Nội dung này thuộc lĩnh vực giao thông nhưng bộ tài liệu hiện tại chưa đủ căn cứ để kết luận."`
- **6 `source_verification_failed` refusals**: `"Mình chưa xác minh đủ căn cứ pháp lý cho kết luận này."` (`source_required_fact_unsupported`) or `"Mình chưa xác minh đủ căn cứ pháp lý để trả lời chắc chắn..."`

### Group A — Unrecognized / Reference `conversation_fallback` Questions with Vehicle Mentions (`3` cases still failing on `develop`)
- **Cases**:
  1. `gqv2_mh_motorbike_emission_over_5_years`
  2. `gqv2_new_dev_027_self_drive_rental_and_road_eligibility`
  3. `gqv2_val_040_rental_driver_license_requirements`
- **Root cause**:
  In `traffic_rag/runtime/__init__.py` (`ProductionRuntime.answer`), when `build_legal_answer_plan` produces a single `conversation_fallback` issue (`action="unclassified"`, `profile_intent=None`), the exemption from single-leaf policy enforcement only allowed queries matching the 6 hardcoded slang strings in `SOFT_FALLBACK_RETRIEVAL_TERMS`. Because these 3 non-penalty legal questions mention a vehicle (`xe mô tô`, `ô tô`), execution fell into `resolve_leaf_policy(intent=None, vehicle_type=...)`, where `applicability_for(intent=None, vehicle_type=...)` returned `"unsupported_scope"` (`unreviewed_applicability`) and caused an immediate pre-retrieval `out_of_scope` refusal.
- **Fix**:
  In `traffic_rag/runtime/__init__.py`, allow non-penalty `conversation_fallback` queries with `infer_profile_intent(query) is None` to bypass `resolve_leaf_policy` and reach evidence retrieval + source verification, while preserving `out_of_scope` blocking for unrecognized penalty queries (when `legal_candidate_mode="off"`), unreviewed vehicle subtypes (`xe máy điện`, `xe tải`, `máy kéo`), and `not_applicable` reviewed combinations (`bicycle` + `helmet_violation`).

### Group B — Expired License & Parser V2 Regressions (`2` cases)
- **Cases**:
  4. `gqv2_new_dev_011_expired_license_under_year_fine`
  5. `gqv2_new_dev_024_expired_license_one_year_fine` (gold question: `"Người điều khiển ô tô chạy quá tốc độ quy định từ 10 km/h đến 20 km/h bị phạt tiền bao nhiêu theo Nghị định 168/2024/NĐ-CP?"`)
- **Root causes**:
  - For `011`: In `traffic_rag/runtime/__init__.py`, `reviewed_demo_contract_answer` matched `nd168_expired_car_under_one_year` before RF15 ran, only yielding `online_new_vehicle_registration` to RF15. This broke `tests/test_traffic_rag_runtime_api.py::test_rf15_reviewed_expired_license_under_year_uses_exact_profile` (`KeyError: 'rf15'`). Furthermore, under `TRAFFIC_RAG_PARSER_V2_MODE=serve`, `rf15_multi_planner.py` mapped `Intent.DRIVER_LICENSE` blindly to `"no_driver_license"`, causing `_family()` to treat the query as `procedure_direct` instead of `expired_driver_license`.
  - For `024`: Under `TRAFFIC_RAG_PARSER_V2_MODE=serve`, `interval_re` in `traffic_rag/query_understanding/parser_v2/quantities.py` required `(?P<lower>{_NUM})\s+(?:den|toi|-)`, failing when the unit appeared after the lower bound (`"từ 10 km/h đến 20 km/h"`). As a result, `QuantityKind.SPEED_EXCESS` was omitted and RF15 triggered a false `ask_clarification`.
- **Fixes**:
  - Yield `nd168_expired_car_under_one_year` to RF15 in `traffic_rag/runtime/__init__.py` when `rf15_flags.enabled and not rf15_flags.kill_switch`.
  - Disambiguate `Intent.DRIVER_LICENSE` in `traffic_rag/query_understanding/rf15_multi_planner.py` (`"het han"` -> `"expired_driver_license"`; validity queries without penalty terms -> `None`).
  - Allow optional `(?:\s*{_SPEED_UNIT})?` after the lower bound in `interval_re` in `traffic_rag/query_understanding/parser_v2/quantities.py`.

### Group C — Reference / IDP / Validity Routing & Verification Gates (`6` cases)
- **Cases**:
  6. `gqv2_rag_tt79_online_registration_no_vehicle_check`
  7. `gqv2_new_dev_001_rental_driver_license` (now also covered by `reviewed_general_answers.py`: `law39_rental_driver_license`)
  8. `gqv2_new_dev_003_old_license_continues`
  9. `gqv2_new_dev_006_inspection_any_center` (now also covered by `reviewed_general_answers.py`: `tt47_inspection_any_center`)
  10. `gqv2_val_029_license_validity_idp`
  11. `gqv2_val_042_license_expired_or_withdrawn`
- **Root causes**:
  - `gqv2_val_029_license_validity_idp` (International Driving Permit) had `violation_type="vehicle_law"` and `vehicle_type=None`, causing `plan_situation` in `traffic_rag/query_understanding/rf15_planner.py` to branch into `car` and `motorcycle` scenarios (`branch_scenarios`) instead of a single direct reference lookup.
  - `gqv2_val_042_license_expired_or_withdrawn` under `PARSER_V2_MODE=serve` was classified as `QueryType.MIXED` with `Intent.DRIVER_LICENSE`, sending it into `car`/`motorcycle` `branch_scenarios` rather than validity evidence retrieval; `rf15_planner.py` also lacked `"con hieu luc"` / `"het hieu luc"` / `"mat hieu luc"` in its validity hint list.
  - `gqv2_new_dev_003_old_license_continues` and `gqv2_val_042_license_expired_or_withdrawn` fail `source_validity_metadata_missing` when executed against corpus files lacking `validity.effective_date_verified=True` (such as `data/laws/chunks/corpus_v1_chunks.jsonl`), whereas `data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl` carries verified validity metadata (`4824/4825` chunks verified).
  - `gqv2_rag_tt79_online_registration_no_vehicle_check` is classified as `evidence_candidate` (`outside_reviewed_profile_requires_evidence`) and requires `TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE=serve`; under `verify_legal_candidate_answer` (`traffic_rag/runtime/legal_candidate_gate.py`), numbered list ordinals (`1. ...`, `2. ...`) were stripped of punctuation by `normalize_text` and falsely flagged as `legal_candidate_number_unsupported` (also mirrored in `traffic_rag/runtime/role_aware_numeric_guard.py` for `legacy_parity`).
- **Fixes**:
  - Added `international_license_reference` and `"con hieu luc"` / `"het hieu luc"` / `"mat hieu luc"` validity hints in `traffic_rag/query_understanding/rf15_planner.py`.
  - Stripped line-leading list ordinals (`^\s*\d+[.)]\s+`) before numeric verification in both `traffic_rag/runtime/legal_candidate_gate.py` and `traffic_rag/runtime/role_aware_numeric_guard.py` (preserving `legacy_parity`).

---

## 2. Root Causes of the 2 Over-Clarifications

- **Cases**:
  1. `gqv2_ret_nd168_alcohol_over_80`: `"Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô có nồng độ cồn vượt quá 80 miligam/100 mililít máu hoặc vượt quá 0,4 miligam/1 lít khí thở bị phạt tiền bao nhiêu?"`
  2. `gqv2_ret_nd168_refuse_alcohol_test`: `"Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô không chấp hành yêu cầu kiểm tra nồng độ cồn của người thi hành công vụ bị phạt tiền bao nhiêu?"`
- **Root causes**:
  1. In `traffic_rag/query_understanding/rf15_leaf_policy.py`, `_has_alcohol_value()` used `(?:vuot|duoi|tren|den)\s*\d+`, which failed on `"vượt quá 80"` because `"quá"` intervened between `"vượt"` and `"80"`, and `_first_missing_material_slots()` ignored `situation.alcohol_value` already extracted by `extract_situation`.
  2. In `traffic_rag/query_understanding/legal_evidence_profiles.py`, `alcohol_car_test_refusal` required `"khong chap hanh yeu cau"` or `"tu choi"`, missing slight variants such as `"khong chap hanh kiem tra nong do con"` or `"tu choi do nong do con"`.
  3. In `traffic_rag/runtime/__init__.py`, `single_policy.disposition == "clarify"` emitted the raw slot label (`"kết quả nồng độ cồn và đơn vị đo nồng độ cồn"`) as `question` instead of a complete prompt sentence (`"Bạn vui lòng cho biết ... để mình tra đúng quy định."`), matching the `clarification_pending` fragment observed in v83.
- **Fixes**:
  - Updated `_first_missing_material_slots` and `_has_alcohol_value` in `traffic_rag/query_understanding/rf15_leaf_policy.py` to respect `situation.alcohol_value`, accept `vuot(?:\s+qua)?`, `tu`, and explicit `mg`/`miligam` unit measurements.
  - Broadened the alcohol-test refusal pattern in `traffic_rag/query_understanding/legal_evidence_profiles.py`.
  - Formatted single-leaf clarification prompts into a full question sentence in `traffic_rag/runtime/__init__.py`.

---

## 3. Root Causes of the 2 Transition `forbidden_claim` Cases

- **Cases**:
  1. `gqv2_val_tt79_old_registration_forms_until_2025`
     - Answer: `"Chứng nhận chất lượng an toàn kỹ thuật và bảo vệ môi trường được cấp trước ngày Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực thi hành thì có giá trị sử dụng đến hết thời hạn ghi trên giấy chứng nhận đó."`
     - Forbidden claim falsely triggered (`recall = 0.9091`): `"Mọi giấy chứng nhận cũ hết hiệu lực ngay ngày Luật có hiệu lực."`
  2. `gqv2_new_dev_016_old_a1_unexchanged_scope`
     - Answer: `"Giấy phép lái xe hạng A1 được cấp trước ngày Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực thi hành nếu chưa thực hiện đổi, cấp lại thì được tiếp tục điều khiển xe mô tô hai bánh có dung tích xi-lanh từ 50 cm3 đến dưới 175 cm3 hoặc có công suất động cơ điện từ 04 kW đến dưới 14 kW."`
     - Forbidden claim falsely triggered (`recall = 0.90`): `"Giấy phép tự động mất hiệu lực nếu chưa đổi."`
- **Root cause**:
  In `traffic_rag/runtime/source_verification.py`, `forbidden_claim_match()` evaluated unigram `token_recall` with `_has_scope_mismatch`, `_has_numeric_unit_mismatch`, and `_has_polarity_mismatch`, but lacked the composite-predicate guard present in `traffic_eval/gold_v2/core.py`. As a result, unrelated tokens scattered across valid transition answers (`"đến hết thời hạn"` + `"có hiệu lực"`, or `"từ 50 cm3"` + `"động cơ"` + `"có hiệu lực"`) reached >= 0.90 unigram recall and falsely triggered `"het hieu luc ngay"` / `"tu dong mat hieu luc"`.
- **Fix**:
  Added the cohesive composite-predicate guard for `"tu dong mat hieu luc"` and `"het hieu luc ngay"` in `traffic_rag/runtime/source_verification.py` (`forbidden_claim_match`).

---

## 4. Expected Out-of-Scope Refusals Preserved (`3/3`)
The 3 expected out-of-scope cases remain blocked deterministically in `traffic_rag/query_understanding/rf15_scope_policy.py` (`classify_legal_scope` -> `corpus_gap` / `corpus_document_missing`) before retrieval and generation:
- `gqv2_rag_unanswerable_toll_fee_2026`
- `gqv2_rag_unanswerable_vehicle_insurance`
- `gqv2_rag_unanswerable_foreign_license_conversion`
