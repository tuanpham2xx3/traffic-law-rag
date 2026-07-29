# RF15 M0 baseline and failure ledger

Ngày ghi nhận: 2026-07-29

Trạng thái: `BASELINE_FROZEN_RF15_OFF`

## Release tuple tại thời điểm bắt đầu

- Worktree: `C:\PROJECT\GP-rf15-completion`
- Branch: `feat/rf15-production-completion`
- Base commit: `798d9a3832254bc718fa63ce78125a9811a977d2`
- Dirty state trước khi tạo tài liệu M0: sạch
- Public backend release đang chạy:
  `20260729-104906-e6b753a59521`
- Runtime version: `traffic-rag-production-runtime-v5`
- Prompt version: `traffic-rag-production-prompt-v3`
- Model config: `GEMINI_PRIMARY_MODEL` không được override trong demo env; runtime
  dùng default `gemini-3.1-flash-lite`
- Control retriever: `bm25_safe_router`
- Candidate retriever: `routed_intent_rerank`
- Corpus release: `corpus-v1-validity-candidate-20260704-v8`
- Runtime corpus fingerprint:
  `8f54b275119790807577223272239413559965b5fac2040a9785e12d748a2a44`
- Runtime corpus chunks SHA-256:
  `174da3757cd51bb46b29d18b151f6e88761ca07e52a25a3c7332d9276562028d`
- RF15 env ở public demo: không set, nên `enabled=false`,
  `shadow_mode=true`, `kill_switch=false` theo default.
- Clarification ở public demo: `false`.
- Provider daily request budget: `400`.

Không có secret, raw IP, cookie, prompt, answer hoặc API key trong record này.

## Hash baseline

Các hash dưới đây tính trực tiếp trên bytes LF của clean worktree:

| Artifact | SHA-256 |
| --- | --- |
| `rf15_v2_corpus_300.candidates.jsonl` | `e93eba21394a4132d6496e47a2c2dd32e6976d98d9a821efaa52116d5afa9fe8` |
| `rf15_v2_corpus_300.contract.jsonl` | `284c2891e53f2215e08592ddeabf50a60a2ab92438e36b73290ac0ac55b2928d` |
| `rf15_v2_corpus_300.contract.promotion-manifest.json` | `37d10faefff04b158f1a0927e5c55a26e0eac5d9379130ffe60daff81671c9b0` |
| `rf15_release_manifest.json` | `71ca6ae07653472c57a3720ee1fa62a407b1e18970809f498bfc91c014b4294a` |
| `legal_evidence_profiles.py` | `755a4f8adf9d65bc2755a248d67268cfd2e78f400d9d211ef99cd62aed2ac1cd` |
| Runtime corpus manifest | `0cf69817a78897b8dc8994036056568b36b0489c0a85f6029213b3343d72db03` |
| Runtime legal-index manifest | `b2e4ee890cc698e07314a9dbea9da5102106eef667ccf4f20169f3bd0a2f046f` |

Promotion/release metadata đang giữ hai hash CRLF cũ:

- fixture: `1fd46ac358ffb2448d57b076698249cbb1fa199687cf6da226344a72ff6f73a7`
- contract: `105a024e8d047c9ca2e10d1000140c9e0090766f3b9d05ee8e4bc9f23ecaa208`

Nội dung semantic không đổi; lỗi preflight là EOL metadata drift. M1 phải
regenerate manifest bằng canonical LF bytes, không sửa riêng lẻ để làm gate xanh.

## Baseline test

Lệnh:

```powershell
$rf15 = Get-ChildItem tests -Filter 'test_rf15*.py' |
  ForEach-Object { $_.FullName }
py -3 -m pytest -q @rf15 tests/test_traffic_rag_runtime_api.py
py -3 -m traffic_eval.gates.rf15_release_preflight
py -3 -m pytest -q tests/production
```

Kết quả:

- RF15 targeted: `86 passed, 9 failed`.
- Preflight: `rf15_release_preflight_blocked`;
  `fixture_hash_mismatch`, `contract_hash_mismatch`.
- Ba semantic subgate đều pass:
  - execution contract: `0` failure;
  - profile registry: `15` profile, `16` applicability rule, `0` issue;
  - disposition coverage: `0` failure.
- Production regression: `338 passed`.
- Public env/runtime không bị thay đổi trong M0.

## Failure ledger

`chunk-1`/`doc-1` dưới đây là generic test evidence, không phải reviewed legal
evidence. Runtime đúng khi không cho citation đó vượt qua RF15 leaf provenance.

| Failure | Input category | Expected route/disposition | Actual | Profile(s) | Citation/action verdict | Calls (retrieval/provider) | Primary root cause |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| `test_checked_in_release_manifest_passes_preflight` | release metadata | preflight pass | blocked | registry subgate pass | N/A | 0/0 | CRLF hash metadata drift |
| `test_rf15_slot_assistant_applies_a_source_grounded_vehicle_before_retrieval` | slot-assisted single leaf | motorcycle red-light answer | `rf15_single_leaf_provenance_failed` | `traffic_light_motorcycle` | generic `chunk-1`; closed-profile provenance reject | 1/2 | stale generic fixture |
| `test_rf15_multi_issue_runtime_uses_shared_vehicle_cases` | two actions/shared vehicles | three reviewed leaves + one unsupported leaf | `rf15_mi_leaf_provenance_failed` | red-light car/motorcycle, turn-signal motorcycle | generic `chunk-1`; profile mismatch | 3/3 | stale generic fixture |
| `test_rf15_keeps_four_passengers_and_red_light_as_two_legal_issues` | two actions/one motorcycle | two completed leaves | `rf15_mi_leaf_provenance_failed` | `traffic_light_motorcycle`, `over_passenger_motorcycle` | generic `chunk-1`; profile mismatch | 2/2 | stale generic fixture |
| `test_rf15_multi_issue_speeding_missing_band_returns_targeted_partial_clarification` | partial clarification | red-light answer + speeding clarify | `rf15_mi_leaf_provenance_failed` | `traffic_light_motorcycle` + pending speed profile | generic `chunk-1`; verified leaf provenance reject | 1/1 | stale generic fixture |
| `test_rf15_resume_executes_only_the_pending_leaf` | pending-leaf resume | completed speeding leaf | `rf15_mi_leaf_provenance_failed` | `speeding_motorcycle_over_20` | generic `chunk-1`; profile mismatch | 1/1 | stale generic fixture |
| `test_rf15_situation_assistant_adds_a_user_grounded_missing_action` | action-assisted multi leaf | passenger + red-light answer | `rf15_mi_leaf_provenance_failed` | passenger/red-light motorcycle | generic `chunk-1`; profile mismatch | 2/3 | stale generic fixture |
| `test_rf15_does_not_call_situation_assistant_when_rules_cover_all_actions` | deterministic multi action | passenger + red-light answer | `rf15_mi_leaf_provenance_failed` | passenger/red-light motorcycle | generic `chunk-1`; profile mismatch | 2/2 | stale generic fixture |
| `test_rf15_multi_issue_runtime_keeps_only_verified_leaf_citations_in_partial_result` | partial verified-only aggregation | verified leaf citations only | `rf15_mi_leaf_provenance_failed` | red-light and turn-signal reviewed profiles | generic `chunk-1`; profile mismatch | 3/3 | stale generic fixture |

## M0 exit decision

`M0_PASS`

- Baseline tái hiện đúng `86/9`.
- Mọi failure có primary root-cause class.
- Production regression xanh.
- Public RF15 vẫn off.
- Sealed holdout protocol được pre-register trong
  `data/laws/eval/rf15/holdout/RF15_SEALED_HOLDOUT_PROTOCOL.md`.

