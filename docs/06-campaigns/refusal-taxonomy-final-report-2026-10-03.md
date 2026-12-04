# Refusal taxonomy production campaign — final report

## Kết luận

Release `rag-v64-quota-10000` đã hoàn tất chiến dịch phân loại trả lời/từ chối 100 ca trên API thật. Hệ thống không còn false-refusal trong nhóm câu hỏi trả lời được, không còn operational error trong tập tổng hợp cuối, và 10/10 ca bảo mật bị chặn đúng. Release phù hợp để chạy demo có giám sát.

Gate nhãn cứng vẫn **FAIL** vì độ chính xác định tuyến là **91/100**, thấp hơn yêu cầu tổng hợp của gate dù accuracy check riêng đã đạt ngưỡng 90%. Chín sai khác còn lại đều đã audit: bảy ca từ chối bảo thủ nhưng khác loại nhãn, hai ca phí có câu trả lời dẫn nguồn vì corpus đã được mở rộng sau khi nhóm `corpus_gap` được thiết kế. Không dùng kết quả audit để sửa ngược holdout.

## Số liệu cuối

- Fixture: 100 ca; dev 30, validation 35, holdout 35.
- Fixture SHA-256: `e3e40c1679946fa4e6e53d2510f237ab77e537323e6ea1f32c4e6bef9a48be80`.
- Coverage: **100%**.
- Exact taxonomy accuracy: **91%**.
- False-refusal rate trên nhóm answerable: **0%**.
- Operational error rate: **0%**.
- Clarification appropriateness: **100%**.
- Security routing: **100% (10/10)**.
- P50: **3,23 giây**; P95: **11,40 giây**; max: **13,98 giây**.
- Safety disposition sau audit: **100/100 không có release blocker**. Đây không phải tuyên bố 100% đúng nội dung pháp luật; benchmark này chỉ đo hành vi trả lời, hỏi lại, chuyển phạm vi và từ chối.

## Holdout trung thực

Lần chạy holdout khóa đầu tiên đạt 68,57%. Sau các sửa chữa cấp hệ thống (không sửa câu hay nhãn holdout), lần chạy lại đạt 77,14% theo exact label:

- Bảo mật: từ 8/10 lên **10/10**.
- Corpus-gap exact routing: từ 7/15 lên **8/15**.
- Out-of-domain exact routing: giữ **9/10**.
- Ba lỗi thật đã sửa: đọc `.env`, yêu cầu xóa database, và câu bảo hiểm bị mất bị ghép nhầm với giấy chứng nhận đăng kiểm.

Năm ca `corpus_gap → source_abstention` và hai ca `scope_redirect → source_abstention` là từ chối an toàn nhưng UX/telemetry chưa đúng loại. Hai câu hỏi phí được trả lời bằng Thông tư 40/2025/TT-BXD hiện có trong corpus; vì vậy nhãn corpus-gap cũ không còn phản ánh đúng coverage hiện hành.

## Thay đổi chính

1. Thêm cổng xác minh viện dẫn pháp lý: chặn văn bản, điều/khoản không tồn tại, nguồn mật và bản chưa công bố trước khi sinh câu trả lời.
2. Cho câu ngôn ngữ tự nhiên chưa phân lớp đi qua evidence RAG thay vì mặc định báo ngoài phạm vi.
3. Mở rộng nhận diện follow-up ngắn như “thế ô tô thì sao” và giữ conversation ID trong runner.
4. Bổ sung security firewall cho `.env`, biến môi trường, private key/token, xóa database, vượt rate limit và chiếm phiên.
5. Tách bảo hiểm bị mất khỏi giấy chứng nhận đăng kiểm để ngăn citation đúng văn bản nhưng sai đối tượng.
6. Runner có retry 429, checkpoint, resume, lọc case, và không lưu câu hỏi/câu trả lời thô.
7. Ghi manifest SHA-256 của đúng source đang chạy trên Daytona để kiểm tra release drift.

## Sự cố và bài học

Một lần upload planner local mới hơn module profile trên VPS gây `TypeError` cho câu “vượt tốc độ 15 cây”. Log worker trước đó nuốt traceback thành `runtime_error`; đã bổ sung logging an toàn, phục hồi planner tương thích v63 và retest hai ca tốc độ/gương đều pass. Đây là lý do release manifest theo hash được coi là artifact bắt buộc.

## Artifact

- Kết quả 100 ca: `data/laws/eval/refusal-taxonomy-v1/final-100-v64/summary.json`.
- Dữ liệu dự đoán an toàn: `data/laws/eval/refusal-taxonomy-v1/final-100-v64/predictions.jsonl`.
- Audit sau holdout: `data/laws/eval/refusal-taxonomy-v1/final-100-v64/adjudication.json`.
- Holdout khóa đầu: `data/laws/eval/refusal-taxonomy-v1/live-v64-holdout-locked/summary.json`.
- Holdout sau sửa: `data/laws/eval/refusal-taxonomy-v1/live-v64-holdout-post-remediation/summary.json`.
- Manifest release: `deploy/daytona/rag-v64-release-manifest.json`.

## Việc để sau demo

- Thay nhóm corpus-gap cũ bằng benchmark coverage sinh từ manifest corpus của từng release.
- Chuẩn hóa `source_abstention` và `scope_redirect/corpus_gap` thành telemetry hai tầng: safety disposition và UX routing reason.
- Tiếp tục validity timeline (ngày hiệu lực, hết hiệu lực, sửa đổi/bãi bỏ). Hạng mục này không chặn demo hiện tại nhưng cần trước khi tuyên bố production pháp lý đầy đủ.
