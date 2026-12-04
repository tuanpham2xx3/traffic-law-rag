# TRAIN432 Pre-training Readiness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Biến gói TRAIN432 đã admission thành một revision sẵn sàng cho thí nghiệm reranker, có nhãn nhất quán, positive/negative được kiểm định, split không rò rỉ và validation/test mới đủ sức phân biệt model.

**Architecture:** Giữ nguyên `reports/train432-missing12-source-relative-v1` làm input bất biến. Mỗi công đoạn ghi một derivative có manifest và gate chỉ đọc; lỗi quay về đúng công đoạn tạo ra dữ liệu, không sửa cờ để vượt gate. Evaluation được khóa theo component quan hệ trước khi tạo câu; sau cùng chỉ xuất bundle `READY_TO_TRAIN`, chưa chạy model.

**Tech Stack:** Python 3.12, JSON/JSONL, pytest, tokenizer pair 384 đã pin, BM25/dense/current reranker để mine candidate, SHA-256 manifests, HTML review.

**Spec:** `docs/superpowers/specs/2026-10-28-balanced-legal-reranker-dataset-design.md`

## Global Constraints

Execution checkpoint 2026-11-04: read `reports/train432-pretrain-v1/PROGRESS.md` and `BAO_CAO.md`. Metadata complete; all432 content-read,12 independently reviewed repairs,1 quarantined locator.431 content-reviewed questions/1338 pairs handed off. Evaluation feasibility has not been certified; full plan remains incomplete. Early feasibility inspection is a ledgered ruling, not a substitute for Tasks4–6.

- Không sửa trực tiếp TRAIN432, TRAIN382, TRAIN332, PDF, Gold cũ hoặc manifest đã pin.
- 72 family đánh giá đã lộ trong revision TRAIN432 chỉ là regression; không được tính là blind validation/test.
- TT-11-2024-BGTVT và TT-73-2024-BCA tiếp tục protected; không đưa vào TRAIN để lấp độ phủ.
- 31/33 chỉ là hiện diện văn bản, không được báo thành độ phủ điều khoản/fact.
- Topic phải suy ra từ fact; trường chưa xác định dùng `unknown`, không suy từ `doc_id` để làm đẹp phân bố.
- Candidate hỗ trợ dù chỉ một required fact là `partial/uncertain`, không được gắn negative.
- Negative “hard” phải do retriever thực sự trả về và được review 0-fact; không suy từ cosine hoặc gọi easy cross-topic là hard.
- Mọi pair phải dùng tokenizer đã pin, tối đa 384 token, và lưu visible-passage hash sau truncation.
- Validation chỉ dùng chọn checkpoint/cấu hình; test khóa và chỉ chạy một lần sau khi chọn.
- Plan kết thúc ở `READY_TO_TRAIN`; train, ONNX và promotion thuộc plan thí nghiệm kế tiếp.

## Review Focus

- Hai câu diễn đạt khác nhưng cùng fact bị tính thành hai coverage unit → Task 2 kiểm tra semantic duplicate/alias.
- Positive đúng đoạn nhưng thiếu actor, điều kiện, ngoại lệ hoặc mốc thời gian → Task 2 kiểm tra required-fact entailment.
- Negative cùng chủ đề chứa một phần đáp án → Task 3 bắt buộc fact-by-fact zero-support review.
- Component văn bản gốc/sửa đổi bị chia qua TRAIN và evaluation → Task 4 kiểm tra relation closure và lineage.
- Pool 10 candidate làm Recall@10 giả tạo 100% → Task 5 bắt buộc pool tối thiểu 50 và ghi retrieval miss riêng.

---

### Task 1: Freeze input và chuẩn hóa metadata trong derivative

**Files:**
- Create: `tools/data/train432_normalize_metadata.py`
- Create: `tools/data/verify_train432_metadata.py`
- Test: `tests/test_train432_metadata.py`
- Output: `reports/train432-pretrain-v1/01-normalized/`

**Interfaces:**
- Consumes: TRAIN432 `train.jsonl`, `training-pairs.jsonl`, manifests và source receipts.
- Produces: `questions.jsonl`, `pairs.jsonl`, `topic-taxonomy.json`, `normalization-ledger.jsonl`, `summary.json`, `manifest.json`.
- `normalize_record(record: dict, taxonomy: dict) -> tuple[dict, list[dict]]` chỉ thêm/chuẩn hóa metadata; không đổi query, passage, label hoặc source binding.

- [ ] Viết test fail cho 432 ID duy nhất, 1.341 pair, 432 positive/909 negative, byte/hash nguồn giữ nguyên và mọi thay đổi có ledger.
- [ ] Viết test fail cho taxonomy hợp nhất các nhãn tương đương như `infrastructure_safety`/`road_infrastructure`; 50 topic thiếu phải được review hoặc giữ `unknown`.
- [ ] Implement normalizer; chuẩn hóa `topic`, `negative_kind`, `review_status`, `validity_status`, `instrument_id`, `canonical_family`, provenance và tokenizer identity.
- [ ] Chạy `py -3.12 -m pytest tests/test_train432_metadata.py -q`; expected PASS.
- [ ] Chạy `py -3.12 -m tools.data.verify_train432_metadata`; gate `PASS_METADATA_NORMALIZED` chỉ khi nội dung/nhãn/source cũ không bị thay âm thầm.
- [ ] Nếu fail: sửa mapping hoặc để `unknown`; tuyệt đối không đoán nhãn để đạt tỷ lệ.
- [ ] Commit Task 1.

### Task 2: Audit toàn bộ 432 positive và semantic coverage

**Files:**
- Create: `tools/data/build_train432_positive_review.py`
- Create: `tools/data/verify_train432_positives.py`
- Create: `tools/data/render_train432_positive_review.py`
- Test: `tests/test_train432_positive_review.py`
- Output: `reports/train432-pretrain-v1/02-positive-audit/`

**Interfaces:**
- Consumes: output Task 1, source units, component/alias/relation receipts đã pin.
- Produces: 432 `positive-review.jsonl`, `semantic-aliases.jsonl`, `coverage-units.jsonl`, `holds.jsonl`, `review.html`, manifest.
- Mỗi review ghi `actor`, `action`, `object`, `conditions`, `thresholds`, `exceptions`, `outcome`, `time_scope`, exact quote, page/source hash và verdict `PASS|HOLD`.

- [ ] Viết test fail: mỗi câu đúng một positive review; required facts được quote hỗ trợ; locator appendix không bị gọi là article; source-relative/historical query có scope phù hợp.
- [ ] Xuất review packet theo rủi ro: amendment/validity, bảng, nhiều điều kiện, số liệu, multi-claim và nearest semantic neighbors.
- [ ] Rà 100% positive bằng nguồn đã khóa; reviewer thứ hai bắt buộc cho toàn bộ high-risk và mọi disagreement. Review máy không tự trở thành PASS.
- [ ] Gom paraphrase/cùng fact vào một `coverage_unit_id`; giữ nhiều query style nhưng không tính tăng coverage.
- [ ] Chạy verifier; gate `PASS_POSITIVE_SEMANTICS` yêu cầu 432 PASS, 0 unresolved source/scope, 0 confirmed semantic conflict.
- [ ] Nếu có HOLD: tạo derivative sửa đúng câu/answer/positive và re-review riêng các record liên quan; số câu có thể giảm, không lấp bằng câu nháp.
- [ ] Chạy test và verifier đến PASS; commit Task 2.

### Task 3: Audit negative và khai thác hard negative an toàn

**Files:**
- Create: `tools/data/mine_train432_hard_negatives.py`
- Create: `tools/data/review_train432_negatives.py`
- Create: `tools/data/verify_train432_negatives.py`
- Test: `tests/test_train432_negatives.py`
- Output: `reports/train432-pretrain-v1/03-negative-audit/`

**Interfaces:**
- Consumes: positive PASS của Task 2 và candidate corpus TRAIN-only.
- Produces: disposition cho toàn bộ 909 negative cũ; retrieval pool BM25/dense/current-reranker; negative replacement proposals; reviewed final pairs; hardness report.
- `supports_required_fact(candidate, required_facts) -> PASS_ZERO_FACT|PARTIAL|POSITIVE|UNCERTAIN` là quyết định review, không phải heuristic tự động.

- [ ] Viết test fail cho 909 negative có provenance/disposition và không negative nào trùng source unit/semantic alias của positive.
- [ ] Mine tối đa 20 candidate/query từ TRAIN component sạch, ưu tiên cùng chủ đề và sai actor/vehicle/threshold/exception/polarity.
- [ ] Review fact-by-fact; chỉ nhận `PASS_ZERO_FACT`; `PARTIAL`, `POSITIVE`, `UNCERTAIN` bị loại khỏi negative.
- [ ] Giữ ít nhất một easy negative để ổn định và thêm tối đa hai reviewed hard negatives/query khi có thật; không ép quota.
- [ ] Xuất feasibility: tỷ lệ query có hard negative, loại lỗi, reuse, topic/source distribution. Mục tiêu vận hành là ≥70% query có ít nhất một reviewed hard negative; nếu thấp hơn vẫn được đi tiếp khi báo đúng capacity và không hạ gate nhãn.
- [ ] Gate `PASS_NEGATIVE_LABELS`: 100% negative cuối có zero-fact receipt, pair≤384, không protected/evaluation leakage; commit Task 3.

### Task 4: Dựng split revision mới theo component và khóa leakage

**Files:**
- Create: `tools/data/build_train432_component_split.py`
- Create: `tools/data/verify_train432_split.py`
- Test: `tests/test_train432_component_split.py`
- Output: `reports/train432-pretrain-v1/04-split/`

**Interfaces:**
- Consumes: canonical families, semantic aliases Task 2, relation graph/amendment edges, baseline lineage và protected registries.
- Produces: `components.jsonl`, `component-split.jsonl`, `exposed-regression.jsonl`, `protected.jsonl`, `split-audit.json`, manifest.

- [ ] Viết test fail cho closure: original/amendment/repeal/guidance, exact/near duplicate, table-parent, semantic alias và protected lineage phải cùng component.
- [ ] Rebuild component closure; đánh dấu 72 old evaluation families là exposed regression.
- [ ] Khóa component TRAIN hiện dùng; chọn component chưa tiêu thụ cho validation/test mới, stratify theo topic/instrument/risk mà không xé component.
- [ ] Kiểm tra không giao nhau ở component, canonical family, source span, quote hash, coverage unit và semantic alias.
- [ ] Gate `PASS_SPLIT_ISOLATION`; nếu capacity evaluation không đủ thì `STOP_EVALUATION_CAPACITY`, quay lại bổ sung nguồn/heldout — không lấy câu TRAIN sang test.
- [ ] Commit Task 4.

### Task 5: Tạo validation/test mù mới và candidate pools có ý nghĩa

**Files:**
- Create: `tools/data/author_train432_evaluation.py`
- Create: `tools/data/build_train432_eval_pools.py`
- Create: `tools/data/verify_train432_evaluation.py`
- Create: `tools/data/render_train432_eval_review.py`
- Test: `tests/test_train432_evaluation.py`
- Output: `reports/train432-pretrain-v1/05-evaluation/`

**Interfaces:**
- Consumes: chỉ component validation/test được khóa ở Task 4; author và reviewer không được xem query TRAIN gần nhất làm mẫu.
- Produces: validation tối thiểu 70 câu, locked test tối thiểu 100 câu; mỗi case có required chunk IDs và fixed pool ≥50 candidate từ corpus retrieval thực.

- [ ] Viết test fail: không overlap với TRAIN/exposed regression; đủ topic/risk; multi-intent, typo, tiếng lóng, thiếu chủ ngữ và source-relative được phân tầng.
- [ ] Author evaluation sau split; review nguồn/đáp án/citation độc lập. Query multi-claim ghi từng required evidence và đo all-hit.
- [ ] Chạy BM25/hybrid trên corpus cố định để tạo pool; không tự chèn positive rồi gọi đó là retrieval success. Retrieval miss được ghi riêng.
- [ ] Bổ sung candidate cùng chủ đề đã review; mọi candidate tương đương supporting passage phải là relevant hoặc unresolved, không gắn âm lặng lẽ.
- [ ] Gate `PASS_BLIND_EVALUATION`: validation≥70, test≥100, pool min≥50, zero split leak, zero unresolved label; khóa hash test và không mở khi tune.
- [ ] Nếu không đủ capacity: dừng ở `STOP_EVALUATION_CAPACITY`; không train bằng bộ kiểm thử cũ.
- [ ] Commit Task 5.

### Task 6: Freeze TRAIN derivative và nested learning-curve subsets

**Files:**
- Create: `tools/data/freeze_train432_pretrain.py`
- Create: `tools/data/verify_train432_bundle.py`
- Test: `tests/test_train432_bundle.py`
- Output: `reports/train432-pretrain-v1/06-freeze/`

**Interfaces:**
- Consumes: positive PASS, reviewed final negatives, component split và locked evaluation.
- Produces: `train.jsonl`, `train-pairs.jsonl`, nested `S150`, `S300`, `S432`, validation/test, tokenizer, baseline identity, experiment contract và manifest.

- [ ] Viết test fail cho nesting thật `S150 ⊂ S300 ⊂ S432`, coverage-unit stratification và không row nào đổi split giữa subset.
- [ ] Chọn subset theo coverage unit/topic/instrument/risk; query thứ hai của cùng fact không được ưu tiên hơn fact mới.
- [ ] Freeze training config duy nhất cho lượt đầu: seed, base revision, max_length384, epoch cap, learning rate, batch/accumulation, checkpoint rule chọn bằng validation.
- [ ] Ghi baseline contract: cùng pool, tokenizer và metrics cho BM25, hybrid, reranker hiện tại, candidate mới.
- [ ] Gate `PASS_REPRODUCIBLE_BUNDLE`: mọi hash, count, pair token, split, source, reviewer receipt và baseline model identity PASS.
- [ ] Commit Task 6.

### Task 7: Nghiệm thu READY_TO_TRAIN và bàn giao Colab

**Files:**
- Create: `tools/data/train432_pretrain_acceptance.py`
- Create: `tests/test_train432_pretrain_acceptance.py`
- Create: `reports/train432-pretrain-v1/READY_TO_TRAIN.md`
- Create: `reports/train432-pretrain-v1/STATUS.json`

**Interfaces:**
- Consumes: sáu gate trước và manifests bất biến.
- Produces: đúng một trạng thái `READY_TO_TRAIN|HOLD_DATA|STOP_EVALUATION_CAPACITY`, kèm lỗi theo stage và lệnh tiếp tục chính xác.

- [ ] Viết test fail cho fail-closed: thiếu receipt/hash, topic unknown chưa disposition, split leak, pool<50 hoặc test từng bị mở đều không thể READY.
- [ ] Implement acceptance tổng hợp, không có auto-repair và không sửa input.
- [ ] Chạy toàn bộ focused suite và từng verifier read-only.
- [ ] Xuất báo cáo: số câu/pair thực giữ lại, coverage units, distribution, negative hardness, evaluation capacity và mọi HOLD.
- [ ] Chỉ khi tất cả gate PASS mới ghi `READY_TO_TRAIN`; tạo Colab bundle nhưng chưa chạy notebook.
- [ ] Commit Task 7.

## Decision flow và điều kiện dừng

```text
TRAIN432 immutable
  → metadata PASS?
      fail → sửa derivative metadata
  → 432 positive semantic PASS?
      fail → hold/sửa đúng record, re-review
  → negative zero-fact PASS?
      fail → bỏ/thay candidate, không ép hard quota
  → component split isolated?
      fail → merge/quarantine component
  → blind validation/test đủ capacity?
      fail → STOP_EVALUATION_CAPACITY, chưa train
  → frozen bundle reproducible?
      fail → sửa exporter/manifest
  → READY_TO_TRAIN
```

Plan chỉ DONE khi `STATUS.json` là `READY_TO_TRAIN`, tất cả verifier read-only PASS, validation/test mới đã khóa và bundle Colab có thể tái tạo. Hoàn thành một packet review, đạt 432 câu, hoặc có admission PASS không phải điều kiện dừng. Nếu capacity thật không đủ để dựng evaluation, trạng thái hợp lệ duy nhất là `STOP_EVALUATION_CAPACITY` cùng danh sách nguồn/component còn thiếu; không được chạy train để “thử trước”.

## Tiêu chí cho plan train kế tiếp

Sau `READY_TO_TRAIN`, plan thí nghiệm sẽ chạy `S150 → S300 → S432`, chọn checkpoint bằng validation, rồi mở locked test đúng một lần. Báo MRR@10, nDCG@10, Recall@10/@20, all-hit multi-claim, per-topic/per-risk, paired bootstrap 95% CI, latency/RAM và ONNX/INT8 parity. Candidate chỉ được xem xét promotion nếu validation không suy giảm quá 1 điểm nDCG@10, không nhóm trọng yếu nào giảm quá 2 điểm tuyệt đối và test/serving gates cùng PASS.

## Amendment checkpoint 2026-11-05 — quarantined row and clean evaluation pools

- The audited handoff contains **431 usable questions / 1,338 pairs** plus exactly one quarantined question, `next50-026`. Do not force the 432 target. The safe learning curve is **S150 → S300 → S431**; the quarantined row remains excluded unless a new source/family/split authorization is independently completed.
- `reports/train432-pretrain-v3/05-independent-eval-pools-v2/` supersedes the earlier evaluation pools for retrieval scoring. It was built from all 37 hash-pinned files in `reports/missing12-source-revision-bundle-v2`, with the pinned production chunker and runtime BM25 safe router; it injects no answer windows or source-unit snippets. There are 170 queries × 50 candidates; all evaluation-slot source hashes match the active source revision. The pool is frozen before model scoring.
- The older `05-retrieved-evaluation-pools*` and `05-independent-eval-pools-v1` are contaminated or stale and must not be used for metrics. Full independent candidate judgments for the v2 pool are still required before readiness; no unread candidate may be defaulted to zero relevance.
- Safe handoff derivative: `reports/train432-pretrain-v3/06-safe-training-data-v1/`; nested subsets: `06-nested-safe-train431-v1/`. These pass data-integrity checks only and keep `train_admitted=false`, `model_training_authorized=false`.
- `READY_TO_TRAIN` remains blocked until all 8,500 pool pairs have source-blind judgments, unresolved labels are zero, the validation/test retrieval misses and coverage metrics are reported, and a final fail-closed acceptance bundle passes. No provider call, training, or promotion is authorized by this amendment.
## Amendment 2026-11-05 — include TRAIN negatives in exposure audit

The first full-catalog exposure screen compared evaluation queries only with TRAIN-positive passages. That is insufficient for split-isolation acceptance: a passage labeled negative for one TRAIN query can still state a required fact for a validation/test query. Do not authorize evaluation from the positive-only screen.

The continuation now separately screens all **1,627** final and historical TRAIN-negative pairs with the pinned runtime BM25 and baseline reranker candidate channels. Every shortlisted pair must receive a content review against all required eval facts and source scope. The screen is a finite candidate shortlist, not a proof over all possible paraphrases. Keep every exposed or uncertain evaluation row held; do not change labels or open flags. `build_train432_negative_exposure_screen.py` writes an immutable v1 stage and does not alter TRAIN or evaluation sources. Final authorization must account for both the positive and negative screens, exact evidence scopes, and available clean validation/test capacity.


## Continuation 2026-11-05 ? fail-closed content review and reserve scopes

- A positive-screen structural PASS is insufficient if explanations are encoding-damaged. `verify_train432_train_exposure_reviews.py` now rejects U+FFFD and internal question-mark substitutions (`letter?letter`, `??letter`) while allowing normal quoted-question delimiters. Corrected C reasons must preserve all original files and use hash-bound derivatives.
- Negative shortlist review uses exact zero-based packet assignment: B 0?1049, A 1050?1329, C 1330?2659. The verifier selects a finished corrected reviewer shard only for that shard, while retaining other reviewers' batches. It checks every candidate ID, exact query/passage hash, review provenance, and reference target. Candidate-row completeness alone does not pass the gate.
- Full-catalog scoring was extended to the 169 unselected held source scopes against 2,390 final/historical TRAIN passages (403,910 BM25 comparisons and 8,450 reranker comparisons); it produced 2,689 review pairs. `shard_train432_reserve_scope_review.py` partitions whole scopes into disjoint A/B/C assignments; `verify_train432_reserve_scope_exposure_reviews.py` checks hash-bound, source-scope-specific receipts. A no-shortlist verdict is only bounded evidence and cannot clear relation/source obligations or authorize evaluation.
- All full/partial/uncertain overlap cases remain held. An independent second review may amend a verdict only through an immutable derivative with exact source and content-hash evidence; no hold is removed merely to reach the required validation/test count.
