# Nghiệm thu thời gian và quan hệ văn bản — 13/10/2026

## Kết quả và giới hạn

Candidate local xử lý đúng **30/30** ca source-relative, baseline **8/30**. Đây không phải độ chính xác tổng thể chatbot hoặc chứng nhận luật hiện hành. Cổng current-law promotion vẫn **STOP_NOT_MET_SOURCE_COVERAGE**.

| Phép đo | Trước | Sau |
| --- | --- | --- |
| Nguồn cấp trực tiếp, mechanical temporal checks | 8/30 | 30/30 |
| Chỉ câu hỏi, BM25 runtime Top20/pool50 | 8/30 | 30/30 |
| Exact witness Recall@20 và @50 | 29/30 | 29/30 |
| Exact witness của22ca ngày/quan hệ | 22/22 | 22/22 |
| Wrong-active, structured trace checks | 0 | 0 |

Miss duy nhất là control temporal_024: thiếu witness mong đợi nhưng trả unknown đúng.8controls chỉ kiểm tra không kết luận hiện hành khi chuỗi chứng cứ chưa đủ. Semantic free-text judge và live/provider benchmark chưa chạy;30ca nhỏ và bám nguồn không thay thế Gold chatbot100ca hay đánh giá hiện hành độc lập.

Metadata:5612chunks/20docIDs;4850flags cũ giữ nguyên, thêm668flags ngày từ8witness đã rà PDF. Tổng5518cóflags,94chunks VBHN giữ unknown. Metadata ngày không phải cờ đang có hiệu lực; biểu mẫu không thành điều khoản quy phạm.

Gold:18biên ngày +4quan hệ +8unknown;9PDF/11unique source IDs, không lỗi bounds. Gemini tạo và rà PDF độc lập, Codex đọc đáp án/nguồn và đối chiếu trang gốc. HTML: `temporal-gold-v2/temporal-gold-review.html`; phê duyệt: `temporal-gold-v2/codex-review.json`.

Quan hệ:ND166 chuyển tiếp đến2028, LAWTTATGTDB bãi bỏ NQ73 có ngoại lệ, TT79 bãi bỏ TT24 có ngoại lệ, TT51 sửa TT79d4k4. Hai lượt đầu chưa đạt được giữ nguyên. Re-review có lý do đầy đủ; TT51 chỉ thừa dấu cách cuối quote, Codex đối chiếu PDFp1–2 và dùng lại nguyên văn pinned. Không sửa nội dung luật hay oracle để đạt điểm.

## Code và tích hợp

`temporal_validity.py`: interval theo exact provision, source hash/quote, conflict/thiếu coverage→unknown. `temporal_context.py`: ngày hỏi và nguồn thời gian. `temporal_answer_service.py`: registries source-only có hash, mốc riêng và quan hệ giữ ngoại lệ. `temporal_runtime_adapter.py`: wrapper opt-in sau auth/rate-limit/input guards; truy hồi + witness closure tối đa8; câu thường/injection/unknown quay lại base runtime.

**Chưa bật entrypoint live**, chưa đổi BE/FE, chưa thay corpus production. Không nhận registry/coverage/as_of từ payload người dùng. Adapter nguồn không tự xác nhận active; phải tiếp tục sử dụng guards của API.

## Artifact đối soát

- `local-baseline-v1.json`, `local-reviewed-registry-v1.json`, `local-reviewed-registry-v2.json`: giữ lịch sử8→22→26.
- `local-reviewed-registry-v3.json`, `local-query-only-v2.json`:30/30 trước scope guard cuối.
- `final-acceptance/source_provided.json`, `final-acceptance/query_only.json`:30/30 sau scope guard, hashes/runtime trace/citations đầy đủ; dùng hai file này làm số liệu cuối.
- `date-source-review/`:8nguồn, originalPDF audit, Gemini report, approvals.
- `relation-source-review/`:4nguồn, original/recovered/adjudicated reports, raw provider results, recovery prompt hashes.
- `candidate-reviewed-v1/candidate-report.json`:diff762rows và668dateflags mới. Không commit bản corpus/PDF/cache lớn; tái tạo từ pinned corpus theo lệnh dưới.

## Tái tạo

Yêu cầu corpus nguồn có SHA `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e` ở `reports/production-candidate-20261010/P4/source-corpus.jsonl`. Đây là incremental work trên baseline worktree đang dirty; commit này không phải release sạch độc lập.

```powershell
py -m tools.eval.build_temporal_metadata_candidate --output-dir reports/validity-current-v1/candidate-rebuilt --approvals reports/validity-current-v1/date-source-review/approvals.json --review-report reports/validity-current-v1/date-source-review/date-source-review-report.json
py -m tools.eval.run_temporal_acceptance --candidate reports/validity-current-v1/candidate-rebuilt/candidate-corpus.jsonl --output-dir reports/validity-current-v1/acceptance-repeat
py -m pytest -q tests/test_temporal_validity.py tests/test_temporal_context.py tests/test_temporal_answer_service.py tests/test_temporal_runtime_adapter.py tests/test_temporal_metadata_candidate.py tests/test_temporal_gold_pipeline.py tests/test_temporal_source_review.py tests/test_temporal_relation_review.py tests/test_temporal_review_recovery.py tests/test_benchmark_temporal_local.py
```

Benchmark CLI `tools.eval.benchmark_temporal_local` cần cả report/selection/hash ngày và quan hệ. Pin ngày report `42aa21fc23473747c30f6d578c4b5ab863f38ed076f608a166ce8099d02cce60`, selection `9086271f4a60fe4d5d048662e6d99de198e7685cfe492945eb1a35316d1be7cb`; pin quan hệ report `76d39eef99058696b6cc5fe0132e6ff1c7150262643057061764f49ab60d019f`, selection `40942379d7489822f9d932f61dd8c62832b90c788184fb3e71d619f6782d09da`.

## Bước tiếp theo đã khóa

Kiểm thử tích hợp thêm5ca với ProductionRuntime/RuntimeRetriever thật, provider mock: ask hợp lệ không gọi model; identity sai401, thiếu CSRF403; chào hỏi/follow-up giữ base flow. Scope guard không nhận nhầm Điều99, điều kiện ngoại lệ sai hoặc query ghép văn bản chưa có nguồn. Lượt full regression cuối sạch: **4004pass/5subtests,300.07giây**; bộ focused **151pass**. Có một lượt intermediate fail do fixture dùng khóa schema cũ; đã sửa fixture và chạy lại toàn bộ, không nới guard. Chi tiết `verification.json`.

Xác minh coverage văn bản sửa đổi/bãi bỏ trên nguồn chính thức theo từng doc/provision đến13/10/2026; dựng Gold current-applicability độc lập; đủ coverage mới live canary. Chưa có cơ sở tuyên bố tư vấn pháp luật hiện hành hoàn chỉnh.
