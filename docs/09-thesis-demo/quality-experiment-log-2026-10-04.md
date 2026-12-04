# Nhật ký cải thiện chất lượng — 2026-10-04

Chưa nghiệm thu toàn bộ. Không dùng kết quả một tập nhỏ thay cho expanded90.
Các số dưới đây là quan sát, không phải chứng minh quan hệ nhân quả của patch.

## Latest source-bound checkpoint

Real-draft checkpoint:605 related tests pass.7 distinct frozen development drafts
across5 documents plus7 repeated-pattern invented-extra controls. Original hard
guard positive5/7, negative false acceptance1/7; new advisory positive7/7, false
acceptance0/7 after narrowly scoped whitespace metadata normalization. Raw13/14
and failed technical retry are retained.29 calls; no live promotion. Heading-aware
source scope matters; provenance and factual support do not prove full query
completeness. Small previously seen paired set is not independent heldout accuracy.
Report:`reports/v83-quality-improvement/proposition-real-result-2026-10-04.md`.

Updated heading-aware prompt regression:32 additional calls on16 old synthetic
controls;15 valid matched reviews and one uncited-binding failure blocked,zero
validated false accepts. Total calls for real replay +regression61. Do not merge
these paired/reused development sets into a population accuracy claim.

Whole-answer follow-up:520 related tests pass. Two-stage extraction/source review
on 16 synthetic drafts:16 exact partitions;15 valid matched final reviews;
one missing-actual-citation reviewer invented an uncited binding, blocked by
contract. Zero accepted negatives after validation, not a production accuracy
estimate. Thirty-two calls; all outputs retained. Scoped numeric proof,
multi-document holdout and real-draft replay remain pending. Live v83 unchanged.
Report:`reports/v83-quality-improvement/proposition-shadow-result-2026-10-04.md`.

Query-intent follow-up:440 related tests pass. Syntax candidate improves four
cached bridge-backed recovery drafts, but newly accepts three of seven frozen
wrong-answer controls; gateFAIL and no serving promotion. This unsuccessful
approach is retained rather than cherry-picking positive acceptance. Existing
source-bound reviewer matches8/8 synthetic complete/noncomplete controls in one
run (eight real calls), not legal accuracy/automatic extraction completeness.
Next: source-bound answer-proposition verifier, per-quantity semantic role and
condition/actor binding. Report: `reports/v83-quality-improvement/query-intent-guard-result-2026-10-04.md`.

Follow-up relation-obligation experiment:380 related tests passed,20 Antigravity
calls. Five necessity controls match; full recovery necessary citations0/4→4/4,
but old hard pass stays0/4. Theory comparison still fact1.0/hard0/3 per arm.
No serving promotion. Current GPLX alias works; corrected early audit hypothesis.
Real blockers: detached attribute context and question/source modality mismatch.
Report: `reports/v83-quality-improvement/source-relation-obligations-result-2026-10-04.md`.

318 related tests pass;37 real Antigravity calls. Manual reviewer controls20/20,
actual-citation controls6/6. Nine prepared development observations yield
advisory-complete8/9 versus unchanged hard-pass7/9; two raw preparation failures
remain in the11-observation denominator. This is calibration, not system accuracy.
Original PDF verifies TT65 missing clause4 heading. Isolated candidate resolves
both source bridges, but one-question replay still rejects two claims. No hard
acceptance gain, no live promotion;v83 unchanged. Next: source-attested bridge
obligations, not guard relaxation. Full report:
`reports/v83-quality-improvement/subject-bound-and-tt65-result-2026-10-04.md`.

| Lượt | Tập | Fact recall | Citation R/P | Hard failures | Kết luận |
| --- | --- | ---: | ---: | ---: | --- |
| v83 | 90 câu baseline | 67,15% | 70,50% / 68,49% | 29 reasons trên 28 case | FAIL, giữ nguyên artifact |
| v84 | 13 câu lỗi cũ | 53,85% | 42,31% / 42,31% | 6 | FAIL |
| v85 | 15 câu pinned | 83,33% | 83,33% / 87,50% | 1 | FAIL, rollback |
| v86 | 5 câu focused | 75% | 53,33% / 60% | 1 | FAIL |
| v87 | 5 câu focused | 80% | 63,33% / 80% | 1 | FAIL |
| v87 | 15 câu pinned | 80,56% | 79,17% / 79,17% | 1 | FAIL, rollback |
| v88 | 3 câu focused | 16,67% | 16,67% | 2 | FAIL; diagnostic chỉ ra numeric guard |
| v89 | 3 câu, scorer cũ | 83,33% | 66,67% / 100% | 1 | FAIL do false-positive forbidden claim |
| v89 | Cùng raw 3 câu, scorer sửa polarity | 83,33% | 66,67% / 100% | 0 | PASS_WITH_REVIEW, không phải nghiệm thu |
| v89 | 15 câu pinned | 91,67% | 83,33% / 87,50% | 0 | Campaign FAIL: citation recall <90% |
| v83 | 90 câu, rescore v4 | 68,30% | 70,50% / 68,49% | 26 reasons | FAIL; raw/gốc giữ nguyên |
| v89 | 90 câu, cùng scorer v4 | 75,19% | 76,25% / 74,56% | 18 reasons | FAIL; rollback live v83 |

## Các cải tiến đã thực hiện

- Hết false-positive UI “Dừng” do selector khớp cả tiêu đề lịch sử “Dừng xe”.
- Reference/profile-gap query được thử lấy evidence thay vì từ chối trước retrieval.
- Exact-location bypass không tái nhập nhánh hỏi phương tiện/xử phạt.
- Raw query nhắc GPLX không mặc nhiên là hành vi không có bằng lái.
- Ranking có tín hiệu trực tiếp cho định dạng, điều kiện, địa điểm, ngoại lệ.
- Truy hồi phụ từ anchor có trong input, không chèn ID Gold/đáp án pháp luật.
- Tách nghĩa vụ `vừa ... vừa ...`, giữ chủ thể chung ở mỗi claim.
- Claim contract có thể giữ các nguồn bổ sung nhau, thay vì chỉ một ID thắng điểm.
- Version selector/prompt/decomposition/retriever/gate được tăng để tránh cache cũ.
- Numeric guard chỉ dùng số trong nội dung nguồn cho thông số; số văn bản/điều/
  khoản đúng nguồn được xử lý như reference có nhãn. Test vẫn chặn việc biến
  số văn bản/điều thành mức phạt bịa. Mẫu 04 và 4 được chuẩn hóa tương đương.
- Benchmark ghi source issue codes/metrics và cache/provider usage, không ghi key.

## Hai lỗi đo lường cần nói rõ trong báo cáo

1. Gold GPLX tích hợp ghi sai khoản 2 Điều 50 ND168; nguồn Chính phủ và corpus
   đặt các điểm d/đ ở khoản 1. Correction được ghi riêng, chưa sửa Gold âm thầm.
   Xem [nguồn chính thức](https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-dinh-168-2024-nd-cp-quy-dinh-xu-phat-vi-pham-hanh-chinh-ve-trat-tu-atgt-duong-bo-119241231164556785.htm).
2. Scorer cũ khớp từ và coi câu phủ định “không kiểm định toàn bộ” là khẳng định
   forbidden “phải kiểm định toàn bộ”. Sửa matcher theo predicate có test câu
   đúng, câu sai, phủ định không liên quan và câu tự mâu thuẫn. Raw score cũ giữ
   nguyên; score mới nằm ở folder `20261004-v89-focused3-evaluator-v3`.

Keyword fact recall vẫn có thể bỏ sót ý điều kiện/ngoại lệ. Matching citation ID
không thay cho chứng minh citation hỗ trợ ý trả lời, nhất là văn bản sửa đổi.
Đây là hạn chế phương pháp đánh giá cần công bố, không phải lý do sửa benchmark
để làm đẹp điểm. Mục tiêu campaign riêng nghiêm hơn một số ngưỡng scorer legacy.

## Những điểm chưa giải quyết

- Câu thuê xe + điều kiện tham gia giao thông mới phủ một vai trò, thiếu nguồn
  độc lập cho vai trò còn lại. Splitting/ranking lexical chưa giải quyết tổng quát.
- Cần đánh giá theo supporting spans và completeness, không chỉ lexical overlap.
- Pinned15/expanded90 và security guest v89 đã hoàn tất; load/dialogue và full acceptance
  không được coi là đã hoàn thành bởi các probe này.

## Tái lập

Artifacts trong `data/laws/eval/live_playwright_gold/20261004-v*-*/`.
Production corpus tải về phục vụ audit:
`reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl`.
Replay và phân tích ở `reports/v83-quality-improvement/p3/`.

Script `tools/eval/check_v83_quality_targets.py` kiểm tra đúng mục tiêu campaign,
độc lập với scorer legacy; không chấp nhận probe nhỏ như một lượt 90 câu.

Hướng tiếp: `docs/06-campaigns/semantic-coverage-verifier-experiment-2026-10-04.md`.
Tham khảo ALCE/RAGAs/FRONT đã ghi trong plan; áp dụng cho tiếng Việt pháp luật
cần tự kiểm chứng, không mang số liệu nghiên cứu khác làm kết quả dự án.

## Kiểm tra phương pháp nghiệm thu

- Review độc lập phát hiện gate cũ chỉ đếm dòng, có thể bỏ lọt duplicate/missing
  identity hoặc summary không cùng scored rows. Gate v2 kiểm tra ID duy nhất,
  membership và hash fixture, nhãn answerable, đủ expected refusals, summary
  khớp scores/status và đủ latency hữu hạn, dương cho mỗi case.
- Scorer polarity được bổ sung test phủ định lặp: hai phủ định không tự biến
  thành khẳng định; một khẳng định xen lẫn phủ định vẫn bị flag.
- Audit độc lập hai case completed xác nhận lexical scorer ghép từ rời thành
  predicate “tự động mất hiệu lực”/“hết hiệu lực ngay” dù answer nói tiếp tục
  sử dụng. Predicate ghép phải xuất hiện như một cụm, không lắp từ “từ 50”,
  “động cơ” và “Luật có hiệu lực”. Đây vẫn là heuristic, không phải semantic judge.
- Evaluation-only canonicalization coi 04 kW/4 kW tương đương. Counterexamples
  05 kW và đổi 6 tháng thành 5 tháng phải fail; fact có số không được pass chỉ
  do lexical overlap cao khi thiếu số trong required fact. Không sửa hàm
  normalize phục vụ input/runtime. Ghép đúng số với từng vai trò/đơn vị vẫn
  cần semantic evidence review, không được suy từ set số cùng xuất hiện.
- Baseline rescore v4: fact68,30%, hard26 reasons, citation R/P70,50%/68,49%,
  success85,56%; FAIL. Pinned15 v89 không đổi. Folder v3 và raw/score gốc giữ nguyên.
- Baseline v83 được rescore bằng cùng evaluator mới tại
  `reports/v83-quality-improvement/baseline-evaluator-v3/`; số aggregate không đổi.
  Raw baseline và score gốc giữ nguyên.
- `summarize_quality_campaign.py` chỉ tính delta khi tập ID khớp, không suy
  token/cost bằng 0 từ telemetry thiếu. Cache=false chỉ là metadata quan sát,
  không phải phép đo cold-cache có kiểm soát.
- Full BE regression trước các test phương pháp bổ sung: 1696/1696 passed.
  FE 111/111, lint/build pass. Functional Playwright 2/2 gồm một test UI mocked
  API và một test reload guest thật; không thay thế full security/load suite.

## Kết thúc vòng

Full BE1718 passed; live guest security53/53, returned citation/PDF audit93 IDs/
8 PDFs, viewer20/20 và mobile ba mẫu pass. Full90 quality vẫn FAIL; v89 không
promote ổn định, live rollbackv83. Seven answerable refusals (six numeric, one
polarity reason); 36 case có hard/soft miss cần semantic/root-cause review.
Token API quan sát uncached partial: input185352/output19686/total234839 trên
66 record dương; total không khớp input+output, không suy chi phí/quota%.

Report cuối: `reports/v83-quality-improvement/FINAL_REPORT.md`.
P5/full-plan chưa done; hướng semantic assessor mới ở trạng thái prepared,
không được mô tả như đã triển khai hoặc chứng minh hiệu quả.

## Follow-up: semantic coverage shadow experiment

### Source-disjoint proposition controls and scoped numeric audit

Frozen20 paired drafts/10 distinct questions/13 source chunks/6 documents,
independently audited before40 Antigravity calls. Raw19/20 matched; a trailing
space quote contract failure recovered in an explicit zero-call replay. Effective
supported10/10, wrong accepted0/10; old standalone guard2/10 and2/10 respectively.
Do not report this selected small sample as population accuracy or live improvement.
Lexical numeric audit added, with3 advisory warnings (m/m²/reference digits);
semantic role/condition proof and answer completeness remain unproven. No original
corpus/Gold edits or live promotion. Full90 remains FAIL.
See `reports/v83-quality-improvement/proposition-novel-result-2026-10-04.md`.

Expanded development checkpoint: eight further questions, draft fact0.875 and
hard guard6/8; ledger schema6/8, reviewer complete6/6 valid cases, manual paired
reviewer calibration20/20. 224 relevant tests pass. This exposes source-bridge
and detached-claim failures; no promotion. Citation audit distinguishes ID drift
from absent mapped IDs; rental's cited sibling repeats the governing introduction,
so a real semantic omission is not established. Report:
`reports/v83-quality-improvement/requirement-expanded8-result-2026-10-04.md`.

Follow-up checkpoint: source requirement ledger and max-one draft repair have
been evaluated on five distinct positive questions and six reviewer controls.
209 relevant tests pass; no full90 rerun or promotion. The original and parser
replay scores are preserved. Full limitations and invocation/usage accounting:
`reports/v83-quality-improvement/requirement-ledger-result-2026-10-04.md`.

Đã triển khai thử nghiệm riêng, không thay live v83. 125 test liên quan pass;
50 lượt gọi Antigravity hoàn tất. Rà theo từng hành vi pháp lý và giữ pool50
giúp tìm đủ evidence cho ca thuê xe đa vai trò ở 3/3 lượt. Tuy nhiên draft chỉ
đạt fact recall50%,50%,100% khi giữ ngữ cảnh nguồn: vẫn chưa ổn định.

Kết luận nghiên cứu: quote đúng và guard pass không chứng minh đầy đủ điều kiện.
Không promote. Cần ledger điều kiện xuất phát từ nguồn và kiểm tra completeness
của draft; chưa đưa Gold required facts vào prompt, chưa sửa Gold cho đẹp điểm.

Báo cáo và dữ liệu tái lập:
`reports/v83-quality-improvement/semantic-shadow-result-2026-10-04.md`.
