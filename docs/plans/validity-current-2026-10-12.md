# Hoàn thiện hiệu lực trên corpus hiện tại

User duyệt triển khai 12/10/2026, tạo Gold qua9router và Codex đối chiếu nguồn. Execution: main integration, narrow independent workers. Không suy tỷ lệ hoàn thành từ số file.

Goal: hỗ trợ xác định theo ngày truy vấn bằng evidence gốc; chưa có bằng chứng đầy đủ phải trả unknown có lý do. Ngày hiệu lực chung không chứng minh mọi khoản đang áp dụng; VBHN không tự sinh ngày hiệu lực mới.

## Flow và điều kiện dừng

1. Inventory corpus pinned và dữ liệu hiệu lực thực tế; kiểm alias, witness IDs, ngoại lệ, quan hệ. Output `reports/validity-current-v1/inventory.md` và `source-proposals.json`.
2. Source ledger: mỗi mốc/quan hệ có chunk exact, quote offsets/hash, PDF/page; official URL chỉ là provenance, không tự chứng nhận nội dung. Bổ sung sáu nguồn mới nếu witness có thật; giữ unknown cho thiếu/conditional/VBHN. Không copy verified flag từ metadata cũ sang ID khác.
3. Resolver/runtime: deterministic interval [start,end), target provision, amendment effective date, direction, conflicts, transitions. Cần event verified/source-bound và chain đầy đủ trước kết luận active. Tests trước code: boundary day, partial repeal, future amendment, duplicate/conflict, missing evidence, split ID, VBHN, transition needs facts. Output trace per evidence.
4. Gold: tối thiểu30 source-bound temporal cases (date boundaries/exception/repeal/amendment/transition/unknown), question/source/oracle tách biệt.9router author, independent reviewer images; Codex adjudication ghi reasons. Preserve first failures và ledger10000; tối đa1 transport retry và1 semantic repair. Không dùng output runtime để sửa oracle.
5. Benchmark: tất cả case trong denominator, status accuracy, wrong-active, source coverage, unknown reasons, end-to-end retrieval/source selection; cached/fresh ghi riêng. Gate: wrong-active0, reviewed oracle100%, expected status≥95%; full runtime regression phù hợp phải xanh. Missing source/Gold→STOP_NOT_MET với inventory cụ thể; không gọi unknown coverage PASS.
6. Review integration và scoped commit, graphify AST update. Báo cáo exact metrics/limitation/deployment state. Live promotion chỉ sau local gates; báo cáo có thể kết thúc STOP_NOT_MET nếu source không đủ để xác minh chuỗi thay đổi.

## Checkpoints

| Step | State | Command/artifact/metric |
| --- | --- | --- |
| Inventory | PASS_INVENTORY | 5612chunks/20IDs;4850verified/762missing; 38refsmetadata cũ không khớp; embedded8932refs hợp lệ |
| Source ledger | PASS_SOURCE_RELATIVE | 8/8 date witnesses;4/4 relations after bounded re-review and explicit Codex trailing-space adjudication;668 new source-date flags,94 VBHN chunks remain unknown |
| Resolver/runtime | PASS_LOCAL_COMPONENTS | resolver/context/service + opt-in TemporalRuntimeAdapter; ordinary and unsafe queries retain base flow; live entrypoint unchanged |
| Gold/review | PASS_SOURCE_RELATIVE_GOLD | 30/30 Gemini PDF reviews + Codex review;18 date boundaries,4 relations,8 unknown controls; no current-law certification |
| Benchmark | PASS_LOCAL_QUERY_TEMPORAL | local-query-only-v2.json:8/30 baseline→30/30 candidate; source recall20/50=29/30; positive date/relation witnesses22/22; wrong-active0 structured checks |
| Integration | PASS_LOCAL_ACCEPTANCE / STOP_CURRENT_LAW_PROMOTION | final full regression4004pass/5subtests;151focused pass; real API integration5pass; graph AST update; adapter remains opt-in, live unchanged |

Gold100 demo-query đang có author outputs riêng; không thay corpus pinned trong campaign đó. New validity dataset/version cần manifest riêng và benchmark riêng. Giữ các thay đổi dirty thuộc những lượt trước.

Ruling: ngày hiệu lực theo nguồn và hiện hành tại ngày truy vấn có oracle riêng. 18dateboundary +4relations +8unknown đánh giá dữ kiện nguồn; muốn gate current-law cần event chain/source coverage được duyệt thêm, không tự gộp hai phép đo. Ngày hiệu lực của VBHN giữ null; transitionaldeadline không biến thành expiry chung.

## Điểm ngừng và hành động khóa tiếp theo (13/10/2026)

Hoàn thành campaign source-relative bằng kết quả local; không tiếp tục gọi model vô hạn để cố chứng minh corpus hiện hành đầy đủ. Gate promotion tư vấn pháp luật hiện hành: `STOP_NOT_MET_SOURCE_COVERAGE`.

Blockers cụ thể: chưa có inventory có thẩm quyền bao quát các văn bản sửa đổi/bãi bỏ của toàn bộ20docIDs đến ngày13/10/2026; mới duyệt4quan hệ, chưa xác minh toàn bộ target chains và điều kiện chuyển tiếp;94chunks VBHN không có ngày độc lập; chưa có live canary hoặc bộ current-applicability Gold độc lập.4850flags cũ được giữ nguyên, không được mô tả là tất cả đã được rà lại PDF lần này.

Next locked action: lập manifest coverage theo từng văn bản/điều khoản và mốc tra cứu, đối chiếu nguồn chính thức, bổ sung Gold hiện hành độc lập; sau khi coverage gate đạt mới canary adapter trên BE live. Không thay corpus live, không fine-tune, không thay model trong campaign này.
