# TRAIN432 — kế hoạch dẫn tới READY_TO_TRAIN

Ngày khóa kế hoạch: 2026-11-05. Phạm vi: chuẩn bị thí nghiệm reranker source-relative trên corpus 37 tệp/33 văn bản đã pin. Kế hoạch này không chứng nhận pháp luật hiện hành, không thay đổi production và không cho phép model training trước cổng cuối.

## 1. Trạng thái đầu vào đã khóa

- TRAIN gốc 432 câu giữ bất biến.
- Derivative dùng cho thí nghiệm: 431 câu, 1.349 pairs (431 positive, 918 negative); một câu `next50-026` bị cách ly.
- Các tập lồng nhau đã khóa: S150, S300, S431.
- Evaluation hiện có đủ hình dạng 70 validation + 100 test, mỗi câu 50 candidates; 8.500/8.500 candidate judgments đã review.
- 14 evaluation rows bị lộ vào TRAIN: 8 validation và 6 test. Chúng phải được thay, không được sửa nhãn để giữ lại.
- 169 reserve scopes đã qua PDF/page binding và bounded exposure review; 121 không có exposure trong shortlist, nhưng chưa scope nào được cấp quyền evaluation.
- 56 scope thuộc NĐ151, NĐ158 và TT73 đã qua bounded official locator screen; chưa hoàn tất source/effect/alias closure.
- Cổng hiện tại: `STOP_EVALUATION_CAPACITY`; `model_training_authorized=false`.

## 2. Nguyên tắc bất biến

1. Không sửa TRAIN432, Gold cũ, test cũ hoặc receipt lịch sử tại chỗ.
2. Mọi đầu ra mới là derivative có manifest và hash đầu vào.
3. Không chuyển câu TRAIN sang validation/test.
4. Không dùng số lượng scope để suy ra capacity; một scope chỉ được cấp khi source, relation/effect, alias, component và split đều PASS.
5. Không mở test metrics trước khi chọn checkpoint bằng validation.
6. Một lệnh STOP có exit code khác 0 là fail-closed có chủ đích, không phải lý do nới gate.
7. Không gọi provider để quyết định admission. AI có thể soạn nháp sau khi slot đã được cấp; bằng chứng và verifier quyết định kết quả.

## 3. Đồ thị thực hiện

```text
S0: kiểm toàn vẹn TRAIN431 + evaluation cũ
  └─PASS→ S1: đóng source/effect/alias cho reserve scopes
              ├─<14 scope độc lập→ S1X: mở rộng pool nguồn rồi quay lại S1
              └─≥14 scope độc lập→ S2: cấp 8 validation + 6 test slots
                                    ├─split/component conflict→ thay scope, quay lại S1/S2
                                    └─PASS→ S3: soạn và review 14 câu thay thế
                                              ├─semantic/source HOLD→ thay câu hoặc scope
                                              └─PASS→ S4: dựng/review 14 pool × 50
                                                        ├─pool miss→ sửa retrieval, rebuild cùng query
                                                        ├─label uncertain→ review lại, không auto-pass
                                                        └─PASS→ S5: refreeze 70/100, audit leakage
                                                                  ├─leak→ giữ row ở regression, thay row
                                                                  └─PASS→ S6: bundle S150/S300/S431
                                                                            └─PASS→ FINAL ACCEPTANCE
                                                                                       ├─READY→ được train
                                                                                       └─STOP/HOLD→ quay đúng stage
```

## 4. Hợp đồng từng stage

### S0 — Baseline integrity

Đầu vào: `06-safe-training-data-v3`, `06-nested-safe-train431-v4`, `05-independent-eval-pools-v2`, verified 8.500-pair review và feasibility v4.

PASS khi:

- TRAIN derivative đúng 431/1.349/431/918;
- S150 ⊂ S300 ⊂ S431 và manifest còn đúng hash;
- evaluation có 170 queries, pool 50, 8.500 reviewed judgments, zero uncertain;
- exposure union đúng 14 rows và không row nào được ngầm authorize.

Nếu sai: `HOLD_BASELINE_INTEGRITY`; sửa producer/verifier hoặc repin derivative, không đi tiếp.

### S1 — Source/effect/alias closure

Chỉ xét scope để thay 14 rows. Với từng scope phải có:

- exact Markdown/PDF hash, page, quote và parent context;
- official-source identity hoặc nhãn source-relative rõ ràng;
- danh sách amendment/repeal/replacement ảnh hưởng đúng điều/khoản;
- alias screen với toàn bộ positive và negative TRAIN, gồm historical baseline;
- component ID và same-split obligations;
- quyết định `APPROVE_REPLACEMENT_SCOPE` hoặc `HOLD` có lý do.

PASS khi có ít nhất 14 scope độc lập, đủ phân bổ 8 validation và 6 test, không dùng scope whole-instrument repealed cho current-law claim. Không bắt buộc mở toàn bộ 56 scope; phần chưa chọn vẫn HOLD.

Nhánh xử lý:

- Thiếu quan hệ: thêm edge vào derivative relation inventory, pin nguồn chính thức, chạy lại.
- Văn bản đã bị thay/bãi bỏ: chỉ dùng nếu experiment được gắn mốc source-relative/historical; nếu không thì loại.
- Alias/exposure với TRAIN: loại khỏi evaluation, giữ làm regression nếu hữu ích.
- Thiếu capacity: mở rộng reserve scopes từ 121 no-shortlist, sau đó chạy lại đầy đủ các gate trên.

Đầu ra bắt buộc: `reports/train432-ready-to-train-v1/01-source-effect-closure/STATUS.json` cùng receipts và manifest.

### S2 — Allocation và split freeze

Chọn đúng 8 validation + 6 test replacements từ các component độc lập đã PASS S1. Không để cùng semantic component xuất hiện ở cả TRAIN, validation và test.

PASS khi:

- 14 slot có scope witness và component witness;
- validation/test không dùng chung component hoặc alias family;
- 156 row sạch cũ được giữ nguyên byte; 14 row lộ chuyển sang regression-only;
- allocation + split manifest được freeze.

Đầu ra: `02-allocation/STATUS.json`, `allocation.jsonl`, `manifest.json`.

### S3 — Authoring và independent review

Soạn đúng 14 câu theo slot, mỗi câu gồm query, answer, atomic required facts, exact positive evidence, citation PDF/page, source hash, effective/source-relative note.

PASS khi 14/14:

- câu hỏi tự nhiên, đủ dấu, không chứa đáp án;
- required facts nguyên tử và được evidence che phủ;
- answer không thêm fact ngoài evidence;
- citation mở đúng PDF/trang;
- reviewer độc lập PASS; không còn HOLD/UNCERTAIN.

Đầu ra: `03-replacement-questions/STATUS.json` và review receipts.

### S4 — Retrieval pools và labels

Dựng pool tối thiểu 50 candidates bằng production chunker + BM25 safe router, không chèn answer window. Review đủ 14 × 50 = 700 labels theo `SUPPORTS_ALL`, `SUPPORTS_PARTIAL`, `ZERO_FACT`.

PASS khi:

- mỗi pool có đủ evidence cho mọi required fact;
- zero uncertain, exact pair keys và candidate hashes;
- pool/query/source manifests khớp;
- test labels vẫn khóa khỏi metric reporting.

Nếu evidence không vào top 50: ghi `RETRIEVAL_MISS`, sửa retrieval chung rồi rebuild; không tiêm positive thủ công.

Đầu ra: `04-replacement-pools/STATUS.json`, pools, judgments, manifest.

### S5 — Refreeze evaluation 70/100

Ghép 156 row sạch cũ với 14 replacements. Chạy lại full positive + negative TRAIN exposure, alias closure, component isolation, PDF/source binding và candidate-pool verification.

PASS khi:

- validation 70, test 100;
- exposed rows 0, uncertain 0;
- split frozen, all manifests/hash pass;
- validation metrics được phép tính; test aggregates vẫn khóa.

Đầu ra: `05-frozen-evaluation/STATUS.json`, frozen datasets/pools/manifests.

### S6 — Reproducible Colab bundle

Bundle chỉ chứa TRAIN S150/S300/S431, validation70, tokenizer/base-model lineage, notebook/script, seed/config, manifest và verifier. Không xuất test labels vào training bundle.

PASS khi fresh-runtime dry run xác minh được input hashes, imports, one-batch forward/eval và output schema; không cần hoàn tất train để mở gate dữ liệu.

Đầu ra: `06-colab-bundle/STATUS.json`, bundle manifest và command/check notebook.

### S7 — Final acceptance

`READY_TO_TRAIN` chỉ khi S0–S6 đều PASS, validation=70, test=100, split frozen, bundle reproducible và không còn integrity error. Khi đó mới đặt `model_training_authorized=true` trong final derivative; không sửa cờ của artifact cũ.

## 5. Thí nghiệm sau READY

1. Train S150, đánh giá validation.
2. Train S300 cùng seed/config, đánh giá validation.
3. Train S431 cùng seed/config, đánh giá validation.
4. Chọn checkpoint duy nhất theo validation contract đã khóa.
5. Mở test đúng một lần cho checkpoint đã chọn.
6. So với baseline bằng MRR@10, nDCG@10, all-fact coverage@10/@20, latency và kích thước model.
7. Promote chỉ khi không regression ở hard gates và có cải thiện theo tiêu chí đã khóa; nếu không, giữ baseline.

## 6. Điều kiện DONE và quyền dừng

Plan chỉ DONE khi final harness trả `READY_TO_TRAIN` và `model_training_authorized=true`. Được dừng sớm duy nhất khi harness trả một STOP/HOLD kèm invariant cụ thể và `next_action`; lần chạy tiếp theo phải bắt đầu từ stage đó. Không được báo “ready” từ một receipt riêng lẻ hoặc từ đủ số lượng câu.

Lệnh điều phối:

```powershell
py -3.12 -m tools.data.train432_readiness_supervisor
py -3.12 -m tools.data.train432_readiness_supervisor --json
```

Harness là read-only. Nó không gọi provider, không tạo câu hỏi, không sửa data và không train model.


## Execution ruling ? 2026-11-05 final evidence audit

Independent audit found16retained pools without complete model-visible evidence:10fee rows truncated inside an article chunk and6missing actor/lead-in headings. Therefore retaining historical pool bytes is insufficient for S5. The156clean QUESTION lines remain byte-identical, but every pool is rebuilt using one common target-blind corpus rendering (source heading chain plus exact table rows/headers/unit). No query/fact is changed to fit retrieval; no target window inserted. Historical pools/receipts remain immutable.

New artifacts:08-context-corpus-v3 (13674chunks,1267table rows),09-context-evaluation-pools-v3 (170x50),10-context-miss-recheck-v1 (16/16focused source-evidence checksPASS),11-context-label-review-v1 (8449changed/new visible pairs,51exact bytes),12-context-pool-reviews-v1 (three independent review shards). S5 requires all8500new pair bindings verified and allatomicfacts present in eachpool, with fullvs partial evidence distinguished. Exact oldbody+newheading may receive a documented independent delta review, preserving priorbodyreceipt provenance; this is not reported as a freshfullbodyread. New/truncated passages require actual model-visible reading. No blanket oldlabelcopy.

S5 final output becomes13-frozen-context-evaluation-v2; S6 final bundle becomes14-colab-bundle-v2. The earlier05-frozen-evaluation-v1 and06-colab-bundle snapshots are historical and cannot authorize training. Fresh isolated local CPU-process one-batch forward/BCE/eval verifies portable code/model/tokenizer readiness; it does not certify an unrun ColabGPU environment. Notebook repeats preflight on Colab before any training step. This distinction must appear in final report.


## Final execution record — 2026-11-05

Final evidence audit superseded the in-progress state above. The retrieval routing recheck identified one additional miss among 11 ambiguous sanction queries. The v4 generic soft-topic route removed the inferred-topic hard filter for ambiguous sanction questions without explicit document lock; the rule contains no query IDs or target chunk IDs. Existing explicit document-lock behavior remains covered by tests.

The first partial changed-pool receipt in 17-soft-topic-reviews-v1 contained only 200 of 550 changed pairs and was not used for acceptance. Three disjoint reviewer receipts were made under 18-independent-changed-review-v1: 200 + 200 + 150 = 550 direct passage reviews. Each receipt binds current pool/query/fact/passage hashes. All 11 changed pools have complete required-fact coverage. The accepted pool review combines these 550 with 7,950 byte-equivalent, provenance-preserving labels for unchanged complete query pools.

Acceptance commands and outcomes:

- `py -3.12 -m tools.data.verify_train432_context_pool_reviews` — PASS_CONTEXT_POOL_REVIEW, 170 queries, 8,500/8,500 pairs, 0 uncertain, missing_fact_indices={}, errors=[].
- `py -3.12 -m tools.data.finish_train432_readiness` — READY_TO_TRAIN; froze 13-frozen-context-evaluation-v2, created 14-colab-bundle-v2 and 15-final-acceptance-v1.
- `py -3.12 -m tools.data.train432_readiness_supervisor --json` — READY_TO_TRAIN, 7/7.
- `py -3.12 -m pytest tests -q -k "train432 or train431"` — 76 passed, 5,538 deselected.
- Bundle dry-run — PASS_OFFLINE_ONE_BATCH_DRY_RUN; CPU, tokenizer parity true, train forward [2,1], finite BCE, validation forward count 2 / 70 questions, optimizer steps 0, test labels not exported. `cuda_colab_runtime_verified=false`.

No provider calls, model optimizer steps, model training, promotion, or production changes occurred. The readiness plan is DONE. The separate controlled training/learning-curve experiment is the next phase and was not executed here.

Limitations remain explicit: this is source-relative readiness, not global current-law/effect certification or broad model correctness. The held test remains locked until a checkpoint is selected using validation.
