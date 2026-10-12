# Kế hoạch hoàn thiện hiệu lực hiện hành và quyết định promotion

Ngày khóa kế hoạch: 13/10/2026 (Asia/Bangkok)  
Baseline code: commit `662041f`  
Corpus pin: `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`  
Nguyên tắc điều phối: thực hiện tuần tự theo gate; một gate không đạt phải đi đúng nhánh sửa của gate đó, không đổi model/fine-tune hoặc tối ưu tầng khác để che lỗi.

## 1. Kết quả đã đạt và cách diễn giải

| Hạng mục | Kết quả | Kết luận được phép |
| --- | ---: | --- |
| Corpus pinned | 5.612 chunk / 20 doc ID | Đủ tái lập candidate hiện tại |
| Metadata ngày mới | 668 chunk từ 8 witness đã rà PDF | Xác nhận mốc ngày theo nguồn; không tự chứng nhận đang còn hiệu lực |
| Gold source-relative | 30/30 được Gemini rà PDF và Codex duyệt | Oracle nguồn đạt; không phải Gold hiện hành |
| Benchmark source-provided | baseline 8/30 → candidate 30/30 | Resolver/service xử lý đúng khi có nguồn |
| Benchmark query-only BM25 | baseline 8/30 → candidate 30/30 | Luồng local trả đúng 30 case đã khóa |
| Exact witness Recall@20/@50 | 29/30 = 96,67% | Một control unknown không lấy exact witness nhưng vẫn trả unknown đúng |
| Positive date/relation retrieval | 22/22 | Không có miss trong các case cần kết luận nguồn dương |
| Wrong-active structured checks | 0 | Không phát hiện khẳng định active sai trong 30 case; semantic judge chưa chạy |
| Regression | 4.004 test + 5 subtest pass | Không có regression đã biết tại commit baseline |
| Local API integration | 5/5 | Identity 401, CSRF 403, fallback chat cũ và zero-provider temporal path hoạt động |

Trạng thái đúng: `PASS_LOCAL_SOURCE_RELATIVE_ACCEPTANCE`.  
Trạng thái chưa đạt: `STOP_NOT_MET_SOURCE_COVERAGE`.  
Không được dùng con số 30/30 để quảng bá độ chính xác chatbot hoặc tuyên bố tư vấn pháp luật hiện hành hoàn chỉnh.

## 2. Yêu cầu bắt buộc của giai đoạn kế tiếp

1. Map đủ 20 corpus doc ID thành **18 legal identities** (LAW-TTATGTDB P1/P2 và TT13 P1/P2 là hai cặp file vật lý dùng chung identity). Mỗi legal identity phải có một hồ sơ coverage tại mốc 13/10/2026: bản gốc, ngày bắt đầu, văn bản sửa đổi/bổ sung/thay thế/bãi bỏ/ngưng hiệu lực, phạm vi toàn bộ hay điều-khoản-điểm, ngày sự kiện và ngoại lệ/chuyển tiếp.
2. Dùng thứ tự nguồn: CSDL quốc gia về VBPL (`vbpl.vn`, gồm Thuộc tính/Lịch sử/VB liên quan/Lược đồ/PDF) → PDF/văn bản gốc trên `vanban.chinhphu.vn` hoặc cơ quan ban hành → Công báo điện tử (`congbao.chinhphu.vn`) để đối chiếu việc công bố. Nếu VBPL thiếu/chậm cập nhật, nguồn cơ quan ban hành chỉ PASS khi được đối chiếu thêm Công báo. Nguồn tổng hợp thương mại chỉ dùng để phát hiện ứng viên, không được duyệt event.
3. Một event chỉ được admission khi có URL nguồn chính thức, snapshot/hash, số hiệu, target chính xác, quote đầy đủ, trang PDF/HTML, ngày hiệu lực và trạng thái review độc lập.
4. Không suy ra “còn hiệu lực” chỉ vì không tìm thấy văn bản bãi bỏ. Kết luận active cần chứng minh search coverage và chain đóng tới cutoff; nếu không thì `unknown_current_applicability`.
5. VBHN là bản trình bày hợp nhất, không tự tạo ngày hiệu lực mới và không thay thế event chain của văn bản gốc/sửa đổi.
6. Phụ lục biểu mẫu chỉ thừa hưởng quan hệ tài liệu; không được dùng làm evidence quy phạm nếu câu hỏi đòi nghĩa vụ/chế tài.
7. Gold hiện hành phải độc lập với runtime/candidate; model chỉ đề xuất, Codex đối chiếu nguồn; giữ mọi fail/retry và không sửa oracle theo output hệ thống.

## 3. Luồng thực hiện có nhánh rẽ

### G0 — Đóng băng baseline và kiểm tra tái lập

Artifacts: `baseline-manifest.json`, hash code/corpus/reports, lệnh rebuild và benchmark.  
PASS khi candidate rebuild byte-identical, test temporal focused xanh và hai report cuối đúng pin.  
FAIL → sửa riêng packaging/hash/line-ending; không bắt đầu tra cứu pháp lý.  
STOP nếu pinned corpus hoặc artifact duyệt bị thay mà không có migration manifest.

### G1 — Inventory nguồn chính thức theo 18 legal identities / 20 corpus IDs

Tách ID vật lý P1/P2 khỏi legal identity. Với mỗi identity, truy vấn exact số hiệu trên ba nguồn ưu tiên; lưu trang Thuộc tính, Lịch sử, VB liên quan/Lược đồ và PDF/Công báo. Lưu cả kết quả “không tìm thấy” kèm query, nguồn và thời điểm.

Output:

- `current-law-v1/document-inventory.jsonl`;
- `current-law-v1/source-snapshots-manifest.json`;
- `current-law-v1/coverage-matrix.html` cho người review.

PASS từng document khi xác định được canonical identity, nguồn chính thức và toàn bộ candidate relations đến cutoff. Mỗi identity phải tìm cả outgoing clause trong chính văn bản và incoming later instrument theo exact symbol/title trên Lịch sử/VB liên quan.  
REVIEW khi nguồn mâu thuẫn, trang không truy cập được hoặc chỉ có nguồn thứ cấp.  
UNKNOWN khi chưa chứng minh chain đóng; document đó không được phép trả active.  
Nếu dưới 18/18 legal identities (20/20 corpus IDs) đủ inventory, chuyển G2 cho phần đã đủ nhưng promotion toàn corpus vẫn STOP.

### G2 — Chuẩn hóa event graph và review PDF/HTML

Schema event tối thiểu:

`event_id`, `kind`, `source_doc`, `target_doc`, `target_provision`, `published_date`, `effective_from`, `effective_to`, `conditions`, `transition_until`, `source_url`, `source_snapshot_sha256`, `source_chunk_id/quote/page`, `review_status`, `coverage_cutoff`. Coverage certificate phải ghi query đã chạy, incoming/outgoing candidates, unresolved candidates, thời điểm snapshot, reviewer và certificate hash; `coverage_complete` được suy ra từ certificate, không nhận boolean từ request/config.

Các loại event: `start`, `amend`, `replace`, `repeal`, `suspend`, `resume`, `correct`, `transition`; phân biệt whole-document và partial provision. Mỗi edge phải đi đúng hướng source→target và có ngày riêng; không kế thừa ngày văn bản sửa đổi cho mọi điều khoản nếu văn bản quy định ngoại lệ. Resolver hiện chưa hỗ trợ `suspend/resume`, vì vậy gặp hai loại này phải STOP promotion cho đến khi có test boundary và implementation riêng.

PASS event khi deterministic validator + reviewer độc lập cùng đạt.  
REPAIR nếu chỉ lỗi biểu diễn/ID/whitespace và nguồn gốc vẫn khớp; giữ raw fail, tối đa một lượt repair.  
REJECT nếu target, ngày, ngoại lệ hoặc quote khác nguồn.  
CONFLICT nếu hai nguồn chính thức không thống nhất → `unknown`, đưa review thủ công; không tự chọn nguồn thuận lợi.

### G3 — Coverage closure theo document và provision

Tính coverage từ event graph, không từ tên file mới nhất. Một target được `coverage_complete=true` chỉ khi:

- đã duyệt ngày bắt đầu và mọi exception;
- đã duyệt toàn bộ incoming amendment/repeal/suspension candidates đến cutoff;
- target provision của partial event tồn tại và map được sang corpus;
- không có conflict/unresolved external relation;
- điều kiện chuyển tiếp cần cho câu hỏi đã có facts hoặc hệ thống trả conditional/unknown.

Nhánh quyết định:

- **A — full closure:** document/provision được phép resolver trả `active`, `not_yet_effective`, `repealed/replaced` theo ngày.
- **B — partial closure:** chỉ những provision đã đóng chain được kết luận; phần khác trả unknown, không lan cờ document xuống toàn bộ chunk.
- **C — no closure:** giữ source-relative/date-only; chatbot giải thích thiếu nguồn nào và vẫn tiếp tục hội thoại.
- **D — conflict:** hard fail current-law cho target đó, log conflict ID và chuyển reviewer.

Gate toàn corpus: 18/18 legal identities và 20/20 corpus IDs có mapping/inventory; 100% event admitted có source binding; không unresolved relation ảnh hưởng các chủ đề demo. Nếu chưa đạt nhưng demo cần chạy, chỉ được `DEMO_LIMITED_PASS` với allowlist provision đã closure.

### G4 — Gold current-applicability độc lập

Tạo trước 60 case, mở rộng 100 sau pilot:

- 20 case biên trước/đúng/sau ngày hiệu lực;
- 15 case sửa đổi/bãi bỏ một phần và replacement;
- 10 case ngoại lệ/chuyển tiếp/điều kiện;
- 10 case đa văn bản hoặc hỏi lịch sử tại ngày cũ;
- 5 case thiếu coverage/mâu thuẫn phải unknown.

Mỗi case có `as_of`, claim tách nhỏ, expected status, required/forbidden facts, exact official evidence, chain path và lý do. Không đưa expected fields vào runtime. Split theo legal identity/family để không rò paraphrase cùng điều khoản giữa develop và holdout.

Pilot gate 60: 100% source reviewed; wrong-active=0; status accuracy ≥95%; citation chain coverage=100%; unknown precision=100%; exact required witness Recall@20≥95%; all-required-witness hit≥90%; MRR@10≥0,80; nDCG@10≥0,85; unsupported legal claim=0.  
Nếu đạt → mở rộng Gold100 và chạy holdout.  
Nếu không đạt, phân loại và rẽ:

- retrieval miss → sửa query/relation expansion rồi đo Recall;
- correct source, wrong order → sửa resolver/event graph;
- correct status, thiếu dẫn chứng → sửa claim→citation allocation;
- false refusal/unknown thừa → bổ sung coverage hoặc dialogue response, không nới guard mù;
- oracle/source sai → cách ly case, sửa dataset và review lại, không tính vào regression cho đến khi duyệt.

### G5 — Local end-to-end và kiểm thử phi chức năng

Chạy cùng base ProductionRuntime, BM25/dense/reranker production candidate và adapter opt-in. Bắt buộc:

- Gold current-law60/100;
- parser câu thiếu chủ ngữ, tiếng lóng, đa ý và follow-up;
- regression citation/PDF đúng file/trang;
- injection/auth/CSRF/rate-limit/session expiry;
- latency và RAM trên profile tương đương deploy;
- không có payload nào chọn registry, coverage flag hoặc trusted `as_of`.

PASS local: wrong-active0; Gold status≥95%; all required claim citations=100%; 4.004+ regression cũ vẫn xanh; P95 không vượt ngân sách demo đã khóa; memory không OOM.  
FAIL → quay đúng G2/G3/G4 theo taxonomy, tối đa hai vòng cùng một giả thuyết. Không cải thiện sau hai vòng → STOP và viết decision record đổi hướng.

### G6 — Live shadow canary rồi mới promotion

Triển khai temporal adapter ở shadow trước: chạy song song, không thay câu trả lời user; log `base vs temporal`, evidence IDs, status và latency, không log secret/PII. Sau tập shadow đủ đại diện, bật allowlist nhỏ cho provision closure.

Shadow PASS: không auth regression, provider call không tăng ngoài dự kiến, wrong-active0 trong mẫu review, citation mở được, lỗi/latency trong budget.  
Canary PASS: Gold live đạt cùng threshold local, không tăng false refusal, rollback thử thành công.  
FAIL → tắt feature flag và giữ base runtime; không hot-fix trực tiếp registry live.

### G7 — Nhãn phát hành

- `LOCAL_SOURCE_RELATIVE_PASS`: hiện đã đạt.
- `DEMO_LIMITED_PASS`: chỉ allowlist target đã closure; UI ghi ngày tra cứu và giới hạn phạm vi.
- `PRODUCTION_PASS`: coverage gate + Gold current-law holdout + live canary + rollback đều đạt.
- `STOP_NOT_MET_SOURCE_COVERAGE`: mặc định hiện tại cho kết luận pháp luật hiện hành toàn corpus.

## 4. Thứ tự ưu tiên thực tế

1. G0 rồi G1 theo 18 identities. P0 hubs: TT238–TT55–VBHN; TT79–TT51; LAW-TTATGTDB; TT13; ND166. P1: LAW-DUONGBO, ND165, ND168, TT47, TT65. P2: ND238/241-2026, TT105-2026, TT11, TT40.
2. G2–G3 dựng event graph và allowlist provision closure; phí/đăng kiểm TT238–TT55–TT40 xử lý thành một chain riêng. 4.850 cờ cũ phải được revalidate ở cấp document/provision chain, không mặc nhiên grandfather thành chứng cứ current-law.
3. G4 pilot Gold60; Gemini/9router đề xuất và review ảnh nguồn, Codex adjudication toàn bộ case.
4. Chỉ khi Gold60 đạt mới làm Gold100, G5 và shadow G6.

Không ưu tiên lúc này: fine-tune reranker, đổi LLM, LangGraph, mở rộng corpus ngoài domain hoặc deploy adapter live. Các việc đó không sửa blocker coverage pháp lý.

## 5. Điều kiện DONE của plan

Plan hoàn tất theo một trong hai kết quả hợp lệ:

1. **PASS:** 18/18 legal identities và 20/20 corpus IDs có inventory/mapping, event graph không còn relation ảnh hưởng demo chưa xử lý, Gold holdout đạt gate, local E2E và live canary đạt, rollback đã thử; phát hành nhãn phù hợp.
2. **STOP có chứng cứ:** còn source/conflict/coverage blocker không thể xử lý trong phạm vi; xuất danh sách exact document/provision/source thiếu, giữ runtime fail-closed và không tuyên bố production current-law.

Không được gọi DONE chỉ vì test code xanh, Gold source-relative đạt hoặc model review trả pass.

## 6. Căn cứ chọn nguồn

- CSDL quốc gia về VBPL cung cấp trạng thái hiệu lực, ngày hiệu lực, mục Lịch sử/VB liên quan/Lược đồ và bản gốc; đây là nguồn đầu tiên để dựng candidate chain: <https://vbpl.vn/>.
- Công báo điện tử cung cấp bản công bố chính thức và các danh mục hết/ngưng hiệu lực để kiểm tra chéo: <https://congbao.chinhphu.vn/>.
- Hệ thống văn bản Chính phủ cung cấp thuộc tính và tài liệu đính kèm của văn bản trung ương: <https://vanban.chinhphu.vn/he-thong-van-ban>.

Các trang trạng thái là snapshot theo thời điểm thu thập; phải lưu URL, `retrieved_at` và SHA, không chỉ lưu nhãn “còn hiệu lực”.
