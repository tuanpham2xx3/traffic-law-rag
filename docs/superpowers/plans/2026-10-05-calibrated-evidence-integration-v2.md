# Kế hoạch tích hợp evidence policy v2

Ngày: 2026-10-05. Phát sinh từ review luồng tổng thể của pilot v1; chưa triển khai. Đây là hướng sửa đề xuất, không phải kết quả benchmark.

## Vì sao cần sửa luồng

Pilot v1 có các hợp đồng và test thành phần, nhưng chưa thể kiểm chứng giả thuyết đã duyệt:

- Intent độc lập được validate rồi mất khỏi coverage/final prompt; primary obligations và intent ledger dùng schema khác nhau.
- Coordinator chỉ dựng pack nguồn gốc. Augmentation chưa được nối; reporter cũng chỉ chấp nhận pack gốc cho A3.
- Coordinator chưa sinh A0–A2. Artifact bổ sung dùng semantic vote không đại diện cho legacy hard gate thực.
- Finalizer yêu cầu complete coverage để chấp nhận partial. Phần trả lời đúng có gap được công khai vẫn unresolved.
- Chưa có mapping độc lập để đo precision/recall phát hiện intent và omission. Coverage câu trả lời không thay thế chỉ số đó.
- Manifest không cho revision trong cùng campaign; cơ chế dùng 68 reserve cho sửa calibration chưa được nối.
- Job/result mới khác schema worker Antigravity đang có. Worker thực dùng model `gemini-3.7-flash-medium`, 3072 output token, timeout 60 giây.

Các vấn đề này có thể xuất hiện ngay cả khi model trả đúng mọi payload. Chạy 432 lần gọi trước khi sửa sẽ không xác lập được mục tiêu thí nghiệm.

## Hợp đồng cần chốt

1. Giữ cả hai ledger nguyên dạng. So sánh origin bằng một adapter xác định, chuẩn hóa `question`/`raw_question`, giữ độc lập-only và disputed. Exact anchor không chứng minh đồng nghĩa semantic.
2. Coverage/final input chứa intent độc lập và correspondence; output có từng intent `addressed|limited|missing|unknown`, đoạn trả lời và lý do giới hạn. Không tự thêm dữ kiện user.
3. Final decision tách `all_rendered_claims_supported` khỏi `all_requests_answered`. Partial có thể qua khi mọi claim được render đủ căn cứ và mọi ý thiếu được ghi nhận bằng limitation hợp lệ; contradiction/unknown claim không được render.
4. Augmentation là sidecar label-free khóa theo case ID, source IDs và relation bindings, kiểm tra lại với corpus. Giữ nguồn gốc, tối đa bốn chunk thêm, một hop và tổng 20 nguồn.
5. Partition dùng chung. Support/coverage đánh giá pack gốc và pack bổ sung trong cùng hai lần gọi, kết quả có pack hash riêng. A0/A1 chạy đúng phiên bản legacy policy đã khóa; A2 dùng semantic proposal; A3 dùng selective final. Không gọi semantic vote là legacy outcome.
6. Reporter lấy bốn arm từ record coordinator bất biến; xác minh pack tương ứng và mapping assertion/intent. Giữ fact coverage, intent detection/omission, limited handling và citation thành các chỉ số riêng.
7. Revision có ID và attempt ID mới, cùng một ledger cap 500. Lưu failure/supersession, không đổi mẫu số hoặc thu hồi reservation sau crash. Pin toàn bộ validator ảnh hưởng kết quả và worker/transport thực.
8. Adapter transport chuyển đúng prompt/ID/hash/config sang worker cũ và nhập payload về schema mới; fake roundtrip phải pass trước dispatch.

## Thứ tự thực hiện và nghiệm thu

| Bước | Deliverable | Điều kiện qua |
| --- | --- | --- |
| 1 | Schema origin correspondence và intent handling | Câu hai phương tiện bị bỏ một ý phải xuất hiện ở coverage và final; positive vote không xóa disputed |
| 2 | Selective final với limitation | Supported partial có gap hợp lệ được giữ; claim sai/unknown và điều kiện bị bỏ vẫn chặn |
| 3 | Sidecar và paired assessment | Không cross-bind nguồn; A1/A2/A3 cùng augmented pin; không evict nguồn gốc |
| 4 | Four-arm coordinator và revision ledger | 72 fake cases sinh đủ bốn arm với 432 jobs; reserve dùng cùng cap và resume bất biến |
| 5 | Transport và output budget | Worst-case paired payload nằm trong output cap đã đo; ID/hash/version/config roundtrip đúng, failure được sanitize |
| 6 | Independent intent alignment và reporter | Phân biệt missed/duplicate/invented intent; đủ denominator, partial wrong accept, unknown handling và CI |
| 7 | Calibration rồi freeze | Review độc lập, regression, pin code/prompt/data; mọi revision tính reserve |
| 8 | Heldout và báo cáo | Không tune theo heldout; report thất bại/thiếu dữ liệu rõ, không đổi threshold hoặc mẫu số |

Ngân sách giữ 72 × 6 = 432, cap 500. Paired assessment làm response lớn hơn: đo worst-case trước khi chốt output cap. Nếu cần thêm 72 calls thì tối thiểu 504 và không còn nằm trong protocol này; phải lập protocol mới trước dispatch. Không tự cắt payload để có complete.

## Dữ liệu và phạm vi

Giữ 24 calibration + 48 heldout đã tạo; nhãn versioned hiện 71 source-adjudicated bằng AI, một silver và 13 calibration có development overlap. Đây chưa phải independent/human-expert acceptance. Không sửa các case để tạo điểm cao; mọi sửa nhãn có version, hai audit và adjudication riêng. Nếu cần bộ independent thật, tạo split mới trước khi chạy.

Thực hiện trong worktree riêng. Mốc lịch sử hard gate 69/90 giữ nguyên. Chưa triển khai serving, FE, corpus hoặc reranker trong kế hoạch này. Chỉ đề xuất thiết kế staging sau khi tất cả gate đã khóa và independent eligibility đều đạt, có matched result thật cho thấy useful output tăng và không thêm wrong accept. Thực thi staging/deploy thuộc giai đoạn riêng ngoài kế hoạch nghiên cứu này.

## Căn cứ

Xem design đã duyệt `../specs/2026-10-05-calibrated-evidence-policy-design.md`, phần research grounding: ContractNLI, FActScore, ALCE, TRUE, LegalBench-RAG và LLM-as-a-Judge. Hướng v2 là suy luận thiết kế từ review code và yêu cầu thí nghiệm của dự án; các paper không chứng nhận riêng kiến trúc này.
