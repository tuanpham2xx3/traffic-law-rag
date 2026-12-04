# Fresh90: independent audit of six invalid strict support contracts

Read-only audit, 2026-10-04. Frozen experiment: `reports/final-acceptance/E2/fresh-grounded90-v1`. No provider calls, validator changes, artifact repairs, score changes or deployment. This development component experiment is not an unseen holdout or live end-to-end acceptance.

## Finding

All six failures reproduce with the current pinned `proposition_review.validate_review` and original inputs. All six provider records have `ok: true` and pass `valid_result` prompt identity checks. All seven review-manifest artifact pins match; the two audited code files match the experiment's code pins. None is a transport failure, malformed top-level JSON, wrong segment identity, missing check, inexact source quote, or exceeded source budget.

They are **three `binding_status` failures** and **three `uncited_or_inexact_binding` failures**. For the latter, the quotes are exact substrings and IDs exist in the admitted Top20; the failure is specifically **not cited by the generated draft**. Admitted evidence is not automatically actual citation provenance.

Each draft is one full-body factual segment `p1`, as deliberately configured by `final_grounded_shadow.partition`. Thus the reviewer must support every assertion in that compound segment; a binding supporting one clause cannot certify the entire answer. Semantic support remains advisory even for a valid exact-binding contract.

| Case ID | Generation disposition | Exact strict failure | Substantive concern / bounded correction candidate |
| --- | --- | --- | --- |
| `gqv2_mh_license_points_auto_restore_12_months` | `unsupported_source` | `uncited_or_inexact_binding`: reviewer binds `TT-65-2024-BCA::dieu_1::0002`, but draft citations are empty. Quote is exact and source admitted. | Draft states that supplied sources lack the requested 12-month rule and additionally describes TT65 scope. Scope evidence does not prove the global absence statement or answer the requested restoration rule. Preserve source-gap/refusal classification; obtain source-pool diagnosis independently. A new candidate may cite scope only for the scope clause, never turn that into proof of the missing rule. |
| `gqv2_new_dev_001_rental_driver_license` | `unsupported_source` | `binding_status`: `supported`, `bindings: []`. | Reviewer approves a statement that supplied sources contain no applicable rental-license rule without binding evidence. Cannot mark factual support successful solely because retrieval missed a rule. New review should use `unmapped` with empty bindings when it cannot attest support; keep source-gap handling separate from supported legal answers. |
| `gqv2_new_dev_003_old_license_continues` | `answer` | `uncited_or_inexact_binding`: reviewer additionally binds `LAW-TTATGTDB-2024-P2::dieu_89::khoan_3::diem_a::0635`; draft cites only `...khoan_1::0623`. Both quotes exact. | Clause about exchange/reissue needs the uncited bridge. Draft says “chỉ thực hiện ... có nhu cầu”; the quoted conditional “Trường hợp ... có nhu cầu ...” does not by itself establish exclusivity across all circumstances. A future draft must independently verify or remove the exclusive “chỉ”, then cite every retained factual clause. Adding the ID alone is not semantic repair. Hard verifier separately rejects the `2024` number; that is a different issue and must not be silently waived. |
| `gqv2_new_dev_006_inspection_any_center` | `unsupported_source` | `binding_status`: `supported`, `bindings: []`. | No-source statement about registration-location requirement is not a source-attested legal answer. Diagnose retrieval/source availability separately; do not reinterpret no binding as successful evidence or as legal absence. |
| `gqv2_new_dev_012_recovery_test_authorities` | `answer` | `uncited_or_inexact_binding`: reviewer additionally binds `TT-65-2024-BCA::dieu_1::0002`; draft cites only article4 heading and clauses1/2. All quotes exact. | Actor list has cited article4 evidence; recovery-purpose bridge uses uncited article1. Hard verifier passes, but that does not override strict citation provenance or authorize dropping a necessary bridge. New candidate should explicitly cite admitted article1 if retaining the purpose assertion, then rerun independent support/completeness. |
| `gqv2_new_dev_027_self_drive_rental_and_road_eligibility` | `unsupported_source` | `binding_status`: `supported`, `bindings: []`. | Same no-source approval defect; also a multi-intent question. It does not answer the road-eligibility component. Treat as a source-gap/incomplete answer pending independent source audit, not a complete response after a schema adjustment. |

The four `unsupported_source` rows above have empty draft citations and account for the four answerable refusal dispositions reported in this run. The other two drafts have genuine missing citation-bridge problems. Exactly five of the six are rejected by the offline hard verifier; recovery-authorities is the sole hard-verifier pass. These counts do not make the strict errors harmless.

## Why the current code reports a generic error

`traffic_rag/runtime/proposition_review.py:109` rejects `supported` without bindings (`binding_status`); its source-binding guard rejects any source not in `cited_ids` even when it exists in admitted evidence (`uncited_or_inexact_binding`). This protects draft provenance, not merely schema cosmetics.

`tools/eval/final_grounded_shadow.py:231` invokes strict validation. Its subsequent catch merges `ValueError`, `KeyError` and `TypeError` into `support_error = provider_or_contract_failure`, losing the specific reason. This makes transport/schema/provenance triage harder but does not invalidate the rejection. Reporting provenance failures as generic transport failures would be incorrect.

## Small candidate changes to evaluate in a new frozen run

1. **Diagnostic reporting only:** preserve a whitelisted contract error code and explicit stage (`provider_identity`, `partition`, `review_schema`, `binding_provenance`) in future run rows. Retain the raw record, input hashes and failed denominator. Do not change `validate_review` acceptance criteria or rewrite this run.
2. **Tighten reviewer instruction:** prominently supply/bind only actual draft citation IDs; admitted but uncited sources may reveal a missing bridge, but cannot be emitted as supported bindings. When support needs an uncited source, emit `unmapped`/`unsupported` with empty bindings and a precise missing-citation explanation. Do not replace necessary bridging evidence with a weaker cited quote just to pass schema.
3. **Generation citation coverage:** in a separately budgeted new candidate, require every retained legal clause and necessary scope bridge to have an actual admitted citation. Old-license exclusivity requires substantive review, not just adding a citation. No automatic citation enrichment of these frozen outputs.
4. **Distinguish source insufficiency from legal support:** a bounded “I cannot verify from these supplied sources” response may be appropriate UX, but is not a supported legal answer and not evidence that the law lacks a rule. Keep it separately typed and scored; do not label it `nonlegal` merely to bypass the current all-factual partition, or allow `supported` with no binding.
5. **Retest targeted controls before larger run:** include supported-with-empty-bindings rejection; exact-but-uncited bridge rejection; source-pool absence versus legal absence; conditional versus exclusive old-license wording; correct actor list plus omitted purpose bridge; rental multi-intent partial response. Then run unchanged strict support, independent completeness and hard-verifier metrics on the same original denominators.

This audit recommends no threshold reduction, negative-label changes, unsupported-status promotion, score recalculation, live replacement or post-hoc success claim. Original strict validity stays **84/90**, advisory model support **83/90**, hard verifier **39/90**. Model reasons asserting “chính xác” do not establish legal truth.

## Input/code SHA256 evidence

| Artifact | SHA256 |
| --- | --- |
| `report.json` | `e3c8773f2cf030d8246d52a184034646a8aae2b86cdf3814b1d9c4fd46e5bf55` |
| `support-results.json` | `06acf8173f4cc601ddc5521018363d26a2b6468424cc1cc127d3e34561745bbe` |
| `support-jobs.json` | `1044a074a65501243b2eba02883ddddd49a85fe78caa6eb3fb6aea42e0708ed1` |
| `drafts.json` | `f0263085e5df79f3b7f4bd562917a145b3fdb33170b1b1f20a6b66939bf2e7bc` |
| `contracts.json` | `0f63cd1beaa9fe44c0e19cd97077eafb3e9e783cd38c0ec69941c75880268ee6` |
| `partitions.json` | `31bbb1a0a68a32db526084c2e475a0af0e9837943ab819d59f98a441cb843c7c` |
| `traffic_rag/runtime/proposition_review.py` | `b1544b2e32fc41a8487a974b8dd7d257ca2e6999722c5d199ec6d09fe8dad337` |
| `tools/eval/final_grounded_shadow.py` | `276481973b4f107d54002db0a7a45906e6516bf2aadf0e12f521d12b7687dc45` |

Navigation used graphify first: CLI unavailable; read-only graph fallback located `proposition_review` source nodes, followed by exact source inspection. No graph rebuild or extra artifact writes were performed.
