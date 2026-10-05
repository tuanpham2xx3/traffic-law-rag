# Calibrated evidence policy: kết quả preflight và component research

Ngày: 2026-10-05. Worktree `C:/PROJECT/GP-calibrated-evidence-v1`, branch `research/calibrated-evidence-policy-v1`.

Verdict: `stop_or_limited_research`. Dừng trước dispatch vì review tổng thể chứng minh luồng v1 chưa đủ để kiểm tra giả thuyết đã duyệt. Không có benchmark model mới hoặc gain về chất lượng được xác lập trong lượt này.

## Mục tiêu và kết quả

Mục tiêu là giảm chặn nhầm, giữ câu trả lời có căn cứ khi user thiếu dữ kiện, đồng thời không duyệt claim sai hoặc bỏ ý. Pilot đã xây bảy thành phần shadow và kiểm thử các hợp đồng của chúng. Kết quả test thành phần không đồng nghĩa đạt mục tiêu hội thoại hoặc hiệu quả RAG.

| Thành phần | Bằng chứng |
| --- | --- |
| Protocol | 24 calibration + 48 heldout, đúng strata 8/16; schema/offset/hash và overlap không làm mất mẫu |
| Intent audit | Role user/assistant reference, correction, unknown; matching exact anchor chưa xác nhận semantic equivalence |
| Evidence-role pack | Giữ nguồn gốc, one-hop theo frontier gốc, native identity/hash/quote được kiểm tra lại |
| Assessment adapters | Sáu stage, legacy validators tái sử dụng, support/coverage/final được bind vào input |
| Selective policy | Whole span và prerequisite closure; final review được revalidate thay vì tin flag/hash tự khai |
| Durable coordinator | 72 fake cases × 6 = 432 record; cap 500, crash reservation, cache drift và concurrent ingest |
| Reporter | Partial wrong accept, confusion denominator, all-labeled intent denominator, provenance/CI và missing-data blockers |

Regression cuối và commit được ghi trong `VERIFICATION.json` của public research snapshot. Các test dùng fake worker không đo năng lực pháp lý của Gemini.

## Những lỗi review đã bắt và sửa

- Aggregate case budget từng bỏ metadata; bổ sung canonical JSON cap và document split.
- Intent correspondence từng tạo tích Descartes vượt 100 KB; đổi thành anchor-level correspondence có bounds.
- Addition từng lách one-hop bằng chuỗi cạnh; admission giờ dựa trên frontier nguồn gốc bất biến.
- Public relation validator từng tin envelope tự khai; kiểm tra lại native content và các hash/span.
- Blank dependency scope từng được coi đã biết; empty/whitespace chuyển thành null/unknown.
- Finalizer từng tin nested review được tính lại hash; reconstruct payload và chạy lại validator Task4, kiểm tra input native.
- Concurrent ingest từng trả decision chưa lưu; transaction trả winning outcome/decision và loser tính duplicate.
- Confusion từng bỏ assertion chưa chạy; tính unresolved ở aggregate/provenance và ghi full assertion denominator.

## Vì sao chưa chạy model

Review độc lập luồng tổng thể phát hiện các điểm chưa nối:

1. Intent độc lập không đi vào coverage/final prompt; ledger obligations và intent khác schema.
2. Coordinator dựng pack gốc, chưa đưa augmentation sidecar vào luồng; A3 reporter vẫn yêu cầu nguồn gốc.
3. A0–A2 chưa được tạo từ shared stage records; semantic advisory được dùng ở artifact ngoài chưa đại diện legacy hard gate thực.
4. Partial cần complete coverage trong finalizer, nên phần đúng có limitation vẫn unresolved.
5. Mapping độc lập cho intent detection/omission chưa có; metric này unavailable.
6. Revision/reserve, đầy đủ transitive code pins và adapter worker thực chưa được nghiệm thu end-to-end.

Ngay cả payload model hoàn hảo cũng chưa làm đủ các điều kiện này. Vì vậy chưa gọi 432 attempts; ledger thực reserved/completed/pending đều 0. Không có background provider job.

## Nhãn và nguồn

72 cases, 91 assertion spans. Hai lượt audit nguồn bằng AI riêng biệt và adjudicator tạo nhãn versioned: 71 adjudicated theo nguồn, một silver; bảy case sửa intent/coverage/outcome, toàn bộ 91 assertion status được giữ. `validate_label` qua 72/72. Nhãn cũ được giữ.

Calibration có 13 case dùng evidence đã xuất hiện trong development; independent eligibility vẫn false. Corpus pin `0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21`, 5613 chunk/20 document là component snapshot, không được gọi là live corpus mới.

Review AI nguồn không xác nhận chuyên gia pháp lý, authenticity PDF/trang gốc hoặc hiệu lực pháp luật hiện tại. Heldout/audit chi tiết nằm ngoài public snapshot và không được đưa cho implementer để tune.

## Hướng tiếp theo

Kế hoạch `../superpowers/plans/2026-10-05-calibrated-evidence-integration-v2.md` chốt các sửa luồng: origin correspondence, intent handling, supported partial, augmentation sidecar, genuine matched arms, revision budget và adapter transport. Giữ sáu lần gọi/case nếu output paired assessment đủ token; nếu không đủ phải lập protocol mới trước dispatch.

Mốc hard gate lịch sử 69/90 không đổi. Không có Recall/MRR/nDCG, live accuracy, token/chi phí hoặc latency mới từ lượt preflight này. Daytona chỉ được kiểm tra read-only: sandbox STARTED, khoảng 2571 MB trống; worker có model `gemini-3.7-flash-medium`, output 3072, timeout 60s. Serving/FE không được deploy hoặc restart.

## Tài liệu tham khảo

Design ban đầu đã tổng hợp [ContractNLI](https://aclanthology.org/2021.findings-emnlp.164/), [FActScore](https://aclanthology.org/2023.emnlp-main.741/), [ALCE](https://aclanthology.org/2023.emnlp-main.398/), [TRUE](https://aclanthology.org/2022.naacl-main.287/), [LegalBench-RAG](https://arxiv.org/abs/2408.10343) và [LLM-as-a-Judge](https://arxiv.org/html/2306.05685v4). Các lựa chọn kiến trúc ở đây là đề xuất của dự án dựa trên review và yêu cầu đo lường; không dùng điểm số trong paper làm điểm số của chatbot tiếng Việt.
