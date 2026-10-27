# Kết quả mở rộng dữ liệu — checkpoint 2026-10-27

**STOP_NOT_MET_SOURCE_INTEGRITY. Mục tiêu550 chưa đạt; chưa được train/deploy dữ liệu này.**

## Lỗi đã xác minh

Phần tiếp khoản2 và khoản3 Điều45 NĐ168 bị gắn metadata thành Điều42/train. Markdown chuẩn vẫn có Điều45; chưa có bằng chứng nội dung OCR sai. `parser-source-integrity-repro.json` tái hiện regex splitter hiện tại nhận dòng dẫn chiếu bắt đầu “Điều42, Điều43…” thành heading mới vì cho phép dấu phẩy. Đây là lỗi hiện tại được tái hiện, chưa chứng minh lệnh build lịch sử.

`source-integrity-source-verification.json` lưu hash/vị trí Markdown chuẩn; `wave-002-codex-review.json` lưu bằng chứng rà Codex; `source-integrity-hold.json` khóa request/admission. Ba baseline positives đã biết ảnh hưởng metadata: s500_0086, s500_0190, s500_0240. Không suy từ việc Điều45 thiếu trong groups thành đã rò rỉ heldout: cần đối chiếu registry/split đầy đủ.

## Tiến độ thực tế

Đối soát cuối `source-integrity-impact.json`: span Điều45 là0968–0972, Điều46 bắt đầu0973. Có3 positive và10 negative records baseline tham chiếu0971/0972; không phát hiện tham chiếu trực tiếp hai ID/nội dung này trong positive/negative mới. Cả70 đầu vào Gold khớp hash; không thấy Điều45 trong ID/family rule Gold đã khóa. **Heldout leakage: NOT_CONFIRMED**. Sai canonical family/split vẫn phải sửa, không lấy việc chưa thấy leakage làm lý do bỏ hold. Các đoạn45 có nhãn đúng quá ngắn với structural gate; đoạn0972 bị gán42 lại lọt train.

| Hạng mục | Kết quả |
|---|---:|
| Nguồn A+B đã rà atom |428|
| Nguồn train cấu trúc chưa rà |703|
| Atom trích / slot sau cap-dedup |633 /166; không phải mẫu được nhận|
| Lượt sinh / primary positives / primary quarantine |89 /87 /2|
| Checkpoint pilot lịch sử |416=378+38; giữ38/49 attempts|
| Checkpoint wave001 lịch sử |429=378+51|
| Wave002 Codex |9 PASS /5 FALSE /6 NEEDS; downstream chưa hoàn tất|
| Root audit sau hold |378 cũ bất biến;87 mới quarantine|
| Mẫu được phép train |0|
| Test phần mềm |145/145 PASS,12.868s|

Checkpoint416/429 là lịch sử trước khi phát hiện lỗi nguồn, không còn chứng nhận train-ready. Baseline378/1.098 negative pairs giữ nguyên và chưa tái chứng nhận theo scope mới. Các lỗi final-review phía dưới phản ánh wave002 bị ngắt trước tích hợp; không lờ đi hoặc điền verdict giả. Chưa đo Recall/MRR/nDCG ở campaign này. Judge PASS, số câu/atom không phải độ chính xác chatbot. Silver không phải chứng nhận đúng100%.

## Tài nguyên và kiểm chứng

326 request reserve/gửi;4.758.809 reported tokens (4.269.891 prompt +488.918 completion),3 lỗi response và4 receipt pending/interrupted. Unknown usage không được tính0. Budget400request/6Mreportedtokens chưa hết; dừng vì toàn vẹn nguồn. Recovery local router/probe đã lưu bằng chứng thật, không gọi lỗi kết nối là hết quota mọi account. Worker campaign đã dừng; không thay BE/FE production.

`validator-test-results.json`:145 test thực chạy PASS, gồm hold trước reserve và chặn admission. `source-hold-browser-qa.json`: Playwright390×844, hiện cảnh báo khóa,0 accepted query cards, không tràn ngang. Không thay việc nhìn PDF nguồn. `review.html` để tra cứu; `manifest.json` khóa hash; các checkpoint416/429 chỉ để truy vết.

## Nhánh tiếp theo đã ghi trong plan

Edition mới → sửa heading kèm regression → rebuild/mapping ID cũ-mới → audit dẫn chiếu toàn corpus → dựng lại canonical source-group/split và đối chiếu Gold/heldout → rà nhãn ảnh hưởng cùngbaseline378 theo scope/token contract mới. Chỉ mở generation sau gatePASS với manifest/budget mới. Không sửa corpus/split cũ tại chỗ, không xóa hold để vượt gate, không fine-tune bộ đang bị khóa.

Bám `../reranker-ready-20261025/COVERAGE_EXPANSION_PLAN.md`; lệnh/artifact/gate tại `progress.md`.

## Chi tiết audit máy

- gate: "STOP_NOT_MET_SOURCE_INTEGRITY"
- baseline_retained: 378
- new_candidates: 87
- new_audit_accepted: 0
- final_draft: 378
- verified_negatives: 1098
- quarantine_rows: 87
- baseline_errors: []
- p0_errors: []
- final_review_errors: ["final_review_scope_changed", "final_review_ids_mismatch", "missing_prior_manual_reference:wave-002-codex-review.json", "semantic_positive_scope_changed", "changed_or_missing:scope-review.json", "changed_or_missing:scope-risk-flags.json", "scope_flag_manual_review_incomplete"]
- broader_sources_not_reviewed: 703
- source_integrity_errors: ["active_source_integrity_hold_requires_new_edition"]
- dataset_admission: "BLOCKED_BY_SOURCE_INTEGRITY"
- baseline_status: "RETAINED_IMMUTABLY_NOT_RECERTIFIED"
- source_integrity_hold_artifact: "source-integrity-hold.json"
- more_atoms_possible_sources: 8
- atom_scope_gate: "PASS_ATOM_SCOPE"
- new_topics: {}
- new_styles: {}
- new_negative_mining: {}
- new_queries_with_reviewed_hard_negative: 0
- new_hard_exemptions: []
- usage: {"reserved_or_sent_requests": 326, "failed_responses": 3, "pending_or_interrupted_requests": 4, "reported_usage": {"prompt_tokens": 4269891, "completion_tokens": 488918, "total_tokens": 4758809}, "request_limit": 400, "reported_token_limit": 6000000}
- train_ready: false
- train_admitted: 0
- evaluation_ready: false
- baseline_new_sibling_scope_reaudit: "NOT_RUN; frozen378 remains reviewed under the earlier protocol, not silently recertified by the new gate."
- training_blockers: ["Independent validation/test and same-protocol baseline remain required.", "Capture deployed final reranker query/passage contract before training.", "Reaudit frozen378 under the newly discovered scope/exception protocol before claiming all rows pass that protocol."]
- limitations: ["Silver/source-relative only, not expert certification or present legal validity.", "Candidate question counts and coverage are not Recall/MRR/nDCG measurements.", "Broader pending sources and capped/truncated atom extraction prevent a whole-corpus coverage claim.", "Subtopic, action, threshold, unit, polarity and outcome were not separately extracted; no coverage metric is claimed for those unavailable structured axes.", "Baseline hard-negative exceptions0022/0265/0466 remain unchanged unless separately rejudged."]

Next locked action: resolve reported integrity/final-review gates before training; independent validation/test and baseline remain mandatory.
