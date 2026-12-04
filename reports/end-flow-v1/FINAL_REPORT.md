# Kết luận end-flow — 2026-10-05

## Quyết định

**Kết thúc vòng thử nghiệm này: chưa đạt điều kiện promotion. Không deploy candidate.** Hướng verifier theo mẫu câu hẹp sửa được canary nhưng không tổng quát được 48 câu mới. Giữ BE live `rag-v83-retention-pdf-map-v1`; không hạ cấp bằng cây code local cũ/dirty. Test code xanh không đồng nghĩa chất lượng tư vấn pháp luật đạt.

## Tiến độ theo plan gần nhất

| Bước | Kết quả | Trạng thái |
| --- | --- | --- |
| F0: xác nhận live, đóng băng dữ liệu/protocol/hash | Đã xác nhận current trên Daytona; giữ manifest và raw outputs | Hoàn thành |
| F1: date/query coverage, exam proof, document scope | Implement shadow-only; kiểm soát nguồn, mục đích phục hồi điểm và danh tính văn bản | Hoàn thành thử nghiệm thành phần |
| F2: replay 90/12, mở rộng 48, controls | Đã chạy và phân tích; lợi ích trên 48 câu mới bằng 0 | Hoàn thành, quality gate FAIL |
| F3: adapter phục vụ, retry/failure budgets | Không promotion vì F2 chưa đạt | Chưa nghiệm thu |
| F4: E2E live, PDF/security/session/load | Chỉ kiểm tra health/FE read-only ở vòng này | Chưa nghiệm thu đầy đủ |
| F5: báo cáo, snapshot nghiên cứu sạch | Báo cáo này và snapshot có manifest SHA | Bàn giao nghiên cứu, không phải release được chấp nhận |

Không quy đổi thành phần trăm “done toàn dự án”: các bước phục vụ và nghiệm thu toàn hệ thống còn thiếu.

## Số liệu, đúng mẫu số

| Phép đo | Kết quả |
| --- | --- |
| Frozen whole-answer hard gate, 90 câu cũ | 69/90; không được gọi là điểm live mới |
| Per-unit policy 90, baseline | 61 answered / 17 partial / 12 evidence_gap |
| Per-unit policy 90, candidate | 61 answered / 16 partial / 12 evidence_gap / 1 source-relative repair |
| Canary 12, baseline | 8 answered / 4 evidence_gap |
| Canary 12, candidate | 8 answered / 3 source-relative repairs / 1 evidence_gap |
| 48 câu mới, baseline và candidate | Cùng 34 answered / 1 partial / 13 evidence_gap; **0 sửa thêm** |
| Gộp synthetic 60, candidate | 42 answered / 3 source-relative repairs / 1 partial / 14 evidence_gap |
| Contrast controls | 0/11 negative được source-proof chấp nhận; **0/5 positive được nhận diện**, cả 5 trả unknown |
| Generation 48 | 48/48 transport và schema hợp lệ |
| Review 48 | 48/48 support advisory, 48/48 completeness advisory hợp lệ và positive |
| Provider usage vòng này | 144 calls: 48 generation + 96 review; Antigravity, không AI Studio, không retry/best-of |

42 answered không phải 42 câu được chứng nhận pháp lý độc lập. Ba repairs là **câu trả lời mới do server dựng từ nguồn**, không phải approval cho câu model trả lời ban đầu. Kết quả 48/48 advisory positive không vượt qua hard gate và không chứng minh hiện hành pháp luật. Control set trả unknown cho cả 5 positive: 0/11 negative acceptance chỉ là kết quả an toàn trong phạm vi grammar hẹp, không chứng minh bộ phân loại cân bằng hoặc hữu ích trên toàn bộ case.

## Nguyên nhân và giới hạn

13 gap mới có citation: 12 bị `claim_citation_missing`, 1 bị kiểm tra polarity. Phân nhóm: bãi bỏ 3; thi/phục hồi điểm 4; đường bộ 5; ngày văn bản 1. Không thấy numeric-unsupported trong 13 case này. Claim mapper lẫn từ khóa mục đích câu hỏi với vai trò nguồn, lẫn điều khoản dẫn chiếu với điều khoản đang chứa chứng cứ.

Không kết luận cả 13 đều false-refusal: hỏi B2 nhưng nguồn chỉ B cần quan hệ hạng; thời gian đăng ký khác thời điểm được tham gia kiểm tra; nguồn chỉ nói “cơ quan có thẩm quyền” không đủ tự đặt tên cơ quan; “luật giao thông 2024” còn mơ hồ danh tính. Partial về quy định chuyển tiếp trạm dừng nghỉ là có lý do.

Synthetic60 chỉ từ ba source families, dùng oracle evidence, không chạy truy hồi thật, không independent holdout. Generation và hai lượt review dùng cùng provider/model: là tín hiệu hỗ trợ phân tích, không đánh giá pháp lý độc lập. Completeness của bước trích obligation chưa được chứng minh; current validity chưa được xác minh. Không suy ra Recall/MRR/nDCG mới, live accuracy hay chất lượng toàn corpus từ phép đo này.

## Kiểm thử code và trạng thái live

- BE local: **3786/3786 tests pass** trên code cuối vòng này.
- FE local: **111/111 tests pass**, lint và build pass. Không khẳng định asset local trùng FE đã deploy.
- Focused new-component suite: **161 tests pass**; bao gồm danh tính văn bản/acronym collision, context sai kiểu, scope khác tài liệu, omission và câu hỏi mơ hồ.
- Graph AST cập nhật: 16.784 nodes, 54.173 edges, 520 communities; thiếu parser SQL ở 9 file không phải lỗi runtime Python.
- Kiểm tra read-only cuối vòng: API ready HTTP 200; FE HTTP 200; Daytona current vẫn `rag-v83-retention-pdf-map-v1`.
- Không deploy, restart, thay corpus live, commit blanket hoặc xóa các file dirty không liên quan.

Các lỗi lần chạy đầu được giữ trong lịch sử; không tuyên bố mọi lần chạy đều pass. Bản round1, bản chuẩn bị language48 chưa chạy và bản scope cuối là các artifact khác nhau, không ghi đè manifest cũ để che drift.

## Hướng tiếp theo được đề xuất

**Dừng mở rộng regex/verifier riêng cho từng cách hỏi.** Giữ các typed proof nhỏ cho ngày/thông số làm công cụ kiểm tra, không biến chúng thành router toàn bộ chatbot.

1. Tách query intent, giả định của user, dữ kiện thiếu và các ý cần trả lời thành schema độc lập; kiểm tra cả raw query để không tự bỏ ý khó.
2. Truy hồi parent/document scope và quan hệ dẫn chiếu/bãi bỏ có provenance. Không đoán mục đích từ số Thông tư hoặc câu user.
3. Kiểm tra semantic support và completeness theo từng ý với citation, hiệu chỉnh trên negative/omission controls; giữ hard checks cho số, quan hệ, danh tính nguồn. AI advisory không tự cấp quyền bypass.
4. Phân loại answer/general/partial/clarify/out-of-scope/evidence-gap/provider-error. Thiếu dữ kiện nên trả lời các trường hợp có nguồn và hỏi tiếp ngắn; không bịa điều kiện cá nhân.
5. Đóng băng holdout theo document/family, có review độc lập; đo false-refusal, unsupported acceptance, all-ideas citation coverage và latency cùng nhau. Chỉ promote khi vượt các gate gốc, không hạ target để có số đẹp.

Tiếp tục cần benchmark truy hồi thật và end-to-end trên candidate hệ thống mới trước khi đổi live. Parent plan vẫn giữ: fact recall ≥85%, citation recall ≥90%, precision ≥85%, completed status ≥95%, false-refusal answerable ≤2%, không over-clarify, expected refusal 3/3, hard failure 0, P95 ≤15 giây; thêm security/session/mobile/PDF/load acceptance.

## Artifact tái lập

- [Plan và protocol](PLAN.md).
- [Replay cuối và manifest](scope-replay-v1/report.json).
- [48 câu: kết quả và advisory reviews](language48-scope-v1/report.json).
- [Negative controls](scope-controls-v1/report.json).
- [Triage chi tiết](../../docs/06-campaigns/language48-generalization-triage-2026-10-05.md).
- Corpus candidate dùng thử: 5.613 chunks, SHA256 `0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21`; khác production baseline 5.612 chunks SHA256 `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`.
- Snapshot nghiên cứu sạch: `C:/PROJECT/GP-thesis-release-clean-v1/research/end-flow-2026-10-05-v1`. Chỉ dùng nghiên cứu/báo cáo; không khẳng định độc lập chạy được hoặc đủ nghiệm thu deploy. Kiểm tra `COPY_MANIFEST.json` và README của snapshot để biết chính xác file nào đã copy.
