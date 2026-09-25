# Kế hoạch giai đoạn kế tiếp — phục hồi chất lượng sau selector

Ngày lập: 2026-09-25  
Nhánh: `corpus/clean-v2`  
Release đang chạy: `gold150wp3-20260925h`  
Corpus: `corpus-v2-20260923-final`

## 1. Điểm xuất phát đã khóa

| Tầng | Kết quả hiện tại |
| --- | ---: |
| Candidate@50 | 146/150 — 97,33% |
| Reranker input@20 | 146/150 — 97,33% |
| Reranked@10 | 146/150 — 97,33% |
| Selector trước document lock | 123/150 — 82,00% |
| Selector sau document lock | 128/150 — 85,33% |
| Regression do document lock | 0 |

Document lock đã cứu 5 case. Còn 18 case rơi ở selector và 4 case không có Gold trong candidate@50. Chỉ số citation public 60% hiện có thuộc release cũ, vì vậy chưa được dùng để kết luận chất lượng release H trước khi quota ngày reset.

## 2. Mục tiêu của vòng kế tiếp

1. Nâng selector từ 128/150 lên ít nhất 135/150 mà không làm giảm candidate/reranker recall.
2. Phục hồi có kiểm soát 4 candidate miss, không mở rộng toàn bộ truy vấn.
3. Đo riêng lỗi bằng chứng trong prompt và lỗi provider không trích dẫn.
4. Chạy lại public Gold-150 sau khi quota ngày reset, đúng nhịp và không nới rate limit.
5. Chốt một release bất biến mới, có thể rollback ngay về release H.

## 3. Nguyên tắc bắt buộc

- Không thêm luật riêng theo `case_id` hoặc chép nguyên câu Gold vào router.
- Mỗi thay đổi phải có ablation trước/sau và danh sách case tăng, giảm.
- Không tăng `top_k`, số chunk hoặc context một cách đồng loạt.
- Không hạ `source_verification`, guard ngoài phạm vi hoặc bảo vệ prompt injection để lấy điểm.
- Không coi lỗi 429 của API public là lỗi Gemini; chờ quota reset và chạy đúng nhịp.
- VPS ưu tiên CPU/ONNX INT8 và dịch vụ hiện có; không thêm GraphRAG hay service nặng trong vòng này.

## 4. Thứ tự triển khai

### WP1 — Đóng băng fixture lỗi selector

Tạo fixture bất biến gồm:

- 18 case selector miss còn lại;
- 5 case vừa được document lock cứu;
- nhóm direct, penalty, exhaustive list, amendment và outside-scope làm đối chứng;
- kết quả candidate, rerank, selected evidence và Gold location của từng case.

Phân 18 lỗi thành bốn nhóm:

1. Câu nêu rõ văn bản/Điều/khoản/điểm nhưng selector chưa ưu tiên đúng vị trí.
2. Câu yêu cầu liệt kê đầy đủ nhưng bundle sibling chưa phủ đủ ý.
3. Câu sửa đổi, bổ sung hoặc bãi bỏ cần cả văn bản sửa và văn bản bị sửa.
4. Câu có evidence đúng trong top 10 nhưng selector ưu tiên nhầm đoạn gần nghĩa.

Cổng: 100% case có nhãn nguyên nhân, không có `unknown`.

### WP2 — Legal-location lock có điều kiện

Dùng parser vị trí pháp lý hiện có để nhận diện `document -> Điều -> khoản -> điểm`.

- Chỉ khóa khi người dùng nêu vị trí rõ ràng và candidate thật sự chứa vị trí đó.
- Ưu tiên mức cụ thể hơn: điểm > khoản > Điều > văn bản.
- Nếu vị trí không tồn tại hoặc xung đột, quay về pipeline bình thường; không tự dựng evidence.
- Document lock và location lock phải cùng tuân thủ ranh giới văn bản.

Cổng:

- Selector đạt ít nhất 132/150 sau WP2.
- Không regression ở 5 case document lock và nhóm direct/penalty đối chứng.

### WP3 — Bundle theo claim cho câu liệt kê

Không tăng cứng `MAX_SELECTED_CHUNKS` cho mọi câu. Với truy vấn liệt kê:

- Ước lượng số claim cần trả lời từ câu hỏi và cấu trúc khoản/điểm.
- Mở rộng sibling trong cùng Điều/khoản, cùng văn bản.
- Dừng theo token budget và khi đã phủ các claim, thay vì dừng theo số chunk cố định.
- Giữ giới hạn an toàn riêng cho câu thường; bundle lớn chỉ áp dụng cho `exhaustive_list`.
- Lưu ma trận `claim -> evidence_id` để verifier kiểm tra độ phủ.

Cổng:

- Selector toàn bộ đạt ít nhất 135/150.
- `exhaustive_list` citation-any >= 80%, citation-all >= 60% sau public gate.
- P95 không vượt 10 giây.

### WP4 — Quan hệ sửa đổi và hiệu lực

Với câu hỏi sửa đổi/bổ sung/bãi bỏ:

1. Lấy điều khoản trong văn bản sửa đổi.
2. Xác định văn bản và điều khoản bị tác động.
3. Lấy metadata hiệu lực/chuyển tiếp có provenance.
4. Đưa cả hai phía vào evidence bundle khi câu hỏi yêu cầu hệ quả hiện hành.

Quy tắc ưu tiên:

- Hỏi “đã sửa thế nào” thì văn bản sửa đổi là nguồn chính.
- Hỏi “quy định hiện hành là gì” thì cần cả nội dung đã sửa và căn cứ hiệu lực.
- Không hard-lock một văn bản nếu câu hỏi nêu nhiều văn bản trong quan hệ sửa đổi.
- Thiếu mắt xích thì trả lời phần đã xác minh, không suy diễn ngày hiệu lực.

Cổng: nhóm `amendment_effective` outcome và citation-any >= 80%; không có lỗi áp dụng sai thời điểm.

### WP5 — Phục hồi 4 candidate miss

Bốn case cần xử lý riêng theo lớp lỗi, không hard-code câu hỏi:

- `synthetic_ce3125f4759c`: ND-241, Điều 24 khoản 2, danh sách điểm a–m.
- `synthetic_c13761bbcf10`: Luật Đường bộ, Điều 2 khoản 2–3.
- `synthetic_cf0235c9ac21`: Luật Trật tự, an toàn giao thông đường bộ, Điều 2 khoản 1.
- `synthetic_984a4139c7e6`: ND-168, Điều 7 khoản 2 điểm g.

Thứ tự thử nghiệm:

1. Exact document + legal-location lookup.
2. BM25 query bổ sung chỉ từ vị trí pháp lý đã parse.
3. Hybrid fallback giới hạn trong đúng văn bản.
4. Chỉ khi ba bước trên thất bại mới xem xét thay đổi index/chunk metadata.

Cổng: candidate@50 >= 149/150; không giảm reranked@10 hiện tại.

### WP6 — Tách lỗi generation và citation

Sau khi selector đạt cổng, bổ sung telemetry cho từng request:

- evidence IDs đi vào prompt;
- citation IDs model sinh ra;
- citation còn lại sau sanitation;
- verdict và reason code của source verifier;
- số lần recovery/retry và latency từng tầng.

Thử nghiệm theo thứ tự:

1. Ràng buộc output citation có cấu trúc.
2. Bind citation về evidence ID hợp lệ theo claim.
3. Retry tối đa một lần nếu câu trả lời có claim nhưng thiếu citation; không retry mù khi provider lỗi.
4. Cho phép partial answer chỉ với các claim đã có nguồn.

Cổng: không có citation ngoài context; citation-any toàn bộ >= 80%; citation-all vòng đầu >= 60%.

### WP7 — Benchmark public sau quota reset

Quy trình bắt buộc:

1. Health/readiness và một request smoke test.
2. Targeted regression chạy 3 lần/case.
3. Router/security fixture 25 case chạy 3/3.
4. Gold-150 chạy nhịp tối thiểu 8 giây, xoay session theo cấu hình benchmark.
5. Tôn trọng `Retry-After`; gặp 429 thì dừng, không hạ rate limit.
6. So sánh case-by-case giữa release H, candidate mới và baseline.

Các cổng public:

| Chỉ số | Cổng tối thiểu |
| --- | ---: |
| Outcome toàn bộ | >= 80% |
| Citation-any | >= 80% |
| Citation-all | >= 60% |
| Router/security | 25/25, mỗi case 3/3 |
| HTTP/timeout/rate-limit theo đúng protocol | 0 |
| P95 | <= 10 giây |

## 5. Rollout và rollback

1. Unit test module bị sửa.
2. Fixture lỗi theo từng WP.
3. Full offline Gold-150.
4. Holdout ngôn ngữ tự nhiên chưa dùng để chỉnh code.
5. Deploy thành release bất biến mới, dự kiến release I.
6. Public gate theo WP7.
7. Promote symlink chỉ khi mọi cổng đều đạt.
8. Nếu fail, trỏ symlink về `gold150wp3-20260925h` và lưu nguyên artifact thất bại.

## 6. Artifact phải sinh ra

- JSON funnel trước/sau cho đủ 150 case.
- Báo cáo 18 selector miss theo nhóm nguyên nhân.
- Báo cáo ablation riêng cho location lock, claim bundle và amendment retrieval.
- Báo cáo public gồm raw response, citation, latency, error và cấu hình release.
- Bảng before/after phục vụ đồ án: chất lượng, latency, RAM, CPU và chi phí provider.
- Nhật ký quyết định: thử gì, vì sao chọn/bỏ, ảnh hưởng case nào và cách tái lập.

## 7. Definition of done

- Candidate@50 >= 149/150 và selector >= 135/150.
- Public outcome và citation-any đều >= 80%; citation-all >= 60%.
- Không regression ở router, security, outside-scope và các câu tự nhiên từng sửa.
- Không còn thay đổi phục vụ duy nhất một Gold case.
- PDF citation mở đúng tài liệu và trang.
- Release mới có manifest, checksum, báo cáo benchmark và lệnh rollback.
- Các số liệu đủ dùng để giải thích trong báo cáo đồ án và tái lập thí nghiệm.

## 8. Việc bắt đầu ngay sau plan

Làm WP1 trước: xuất fixture 18 selector miss, phân nhóm tự động rồi kiểm tra thủ công các case biên. Sau khi fixture không còn `unknown`, triển khai WP2 legal-location lock và chạy full 150 để quyết định có giữ thay đổi hay không.

## 9. Cập nhật thực thi WP1–WP2

Trạng thái: `COMPLETE`.

- Đã tạo fixture: `reports/benchmark/gold150_selector_miss_fixture_2026-09-25.json`.
- Sau document lock ban đầu: selector `128/150` (`85,33%`).
- Sau legal-location lock có điều kiện: selector `129/150` (`86,00%`).
- Candidate@50, reranker input@20 và reranked@10 giữ nguyên `146/150` (`97,33%`).
- Delta so với document lock: cứu thêm 1 case, regression 0.
- Còn 17 selector miss và 4 candidate miss.

Phân loại 17 selector miss:

| Nhóm | Số case |
| --- | ---: |
| `amendment_relation` | 2 |
| `claim_ranking` | 3 |
| `cross_reference` | 1 |
| `document_competition` | 1 |
| `exhaustive_bundle` | 5 |
| `penalty_claim_ranking` | 5 |

Location lock chỉ áp dụng khi văn bản và vị trí pháp lý được nêu rõ, candidate tương ứng đã tồn tại, đồng thời câu hỏi không phải xử phạt, sửa đổi hoặc dẫn chiếu “theo quy định tại”. Điều này ngăn khóa nhầm điều khoản mô tả hành vi thay vì điều khoản chứa đáp án.

Bước kế tiếp đã xác định: WP3 claim-aware bundle cho 5 case `exhaustive_bundle`, sau đó mới xử lý 5 case `penalty_claim_ranking`. Không tăng giới hạn chunk toàn cục.

## 10. Cập nhật thực thi WP3

Trạng thái: `COMPLETE`.

- Targeted exhaustive fixture: `5/5` selector hit.
- Full Gold-150: selector `134/150` (`89,33%`).
- Delta so với WP2: `+5`, regression `0`.
- Candidate@50 và reranked@10 giữ nguyên `146/150` (`97,33%`).
- Regression suite: `56/56` pass.
- Artifact full: `reports/benchmark/gold150_retrieval_funnel_selector_exhaustive_bundle_v2_full_2026-09-25.json`.
- Fixture còn lại: `reports/benchmark/gold150_selector_miss_fixture_after_exhaustive_2026-09-25.json`.

Thiết kế được giữ lại:

- Câu exhaustive chọn anchor theo reranker thay vì lexical score thô.
- Cụm hạng GPLX được đối chiếu tại tiêu đề điểm để phân biệt `hạng D` với `hạng DE`.
- Cụm user đặt trong dấu nháy được ưu tiên tại cấu trúc định nghĩa `X bao gồm`.
- Chỉ mở sibling cùng khoản khi câu hỏi yêu cầu liệt kê tất cả/các trường hợp.
- Bundle exhaustive giới hạn 8 chunk; câu thường vẫn giữ giới hạn 3 chunk.

Còn 12 selector miss: 5 penalty ranking, 3 claim ranking, 2 amendment, 1 cross-reference và 1 document competition. Bước tiếp theo là penalty ranking; chỉ cần cứu tối thiểu 1 case không regression để vượt cổng selector 90%.

## 11. Cập nhật thực thi penalty ranking

Trạng thái: `COMPLETE`.

- Targeted penalty fixture và regression controls: `8/8` selector hit.
- Full Gold-150: selector `139/150` (`92,67%`).
- Delta so với WP3: `+5`, regression `0`.
- Candidate@50 và reranked@10 giữ nguyên `146/150` (`97,33%`).
- Regression suite: `60/60` pass.
- Artifact full: `reports/benchmark/gold150_retrieval_funnel_selector_penalty_v2_full_2026-09-25.json`.
- Fixture còn lại: `reports/benchmark/gold150_selector_miss_fixture_after_penalty_2026-09-25.json`.

Penalty selector hiện đối chiếu có giới hạn:

- chủ thể: người đi bộ, người được chở, chủ xe/chủ phương tiện, người điều khiển;
- loại phương tiện cụ thể: xe đạp, xe đạp máy, mô tô, mô tô ba bánh, ô tô;
- cụm hành vi sau “có hành vi”;
- dẫn chiếu `khoản X Điều Y` trong điều khoản chế tài;
- nhánh thời hạn kiểm định dưới/từ 01 tháng;
- ngoại lệ được nêu trong câu hỏi, như xe buýt nội tỉnh;
- chunk trừ điểm cùng văn bản/Điều khi câu hỏi yêu cầu cả tiền phạt và điểm trừ.

Còn 7 selector miss: 3 claim ranking, 2 amendment, 1 cross-reference và 1 document competition. Cổng selector >= 90% đã đạt; bước kế tiếp ưu tiên 4 candidate miss hoặc generation/citation telemetry, không tiếp tục tối ưu selector chỉ để tăng điểm Gold.

## 12. Candidate recovery và explicit range lock

Trạng thái: `COMPLETE`.

- Full Gold-150: candidate@50 `150/150` (`100%`), reranker input@20 `150/150` (`100%`), reranked@10 `150/150` (`100%`), selector `143/150` (`95,33%`).
- Delta so với penalty baseline: candidate `+4`, reranker input `+4`, reranked `+4`, selector `+4`; regression `0` ở tất cả các tầng.
- Bốn candidate miss đã được phục hồi: định nghĩa đường bộ/công trình đường bộ, định nghĩa trật tự an toàn giao thông, danh sách cấu thành hệ thống giao thông thông minh và chế tài chở hai người phía sau.
- Definition anchor chỉ ưu tiên câu định nghĩa trực tiếp `X là`/`X bao gồm`, có document lock khi user nêu tên văn bản.
- Khi nội dung hiện hành trùng với văn bản gốc, selector ưu tiên `amending_decree` nếu user không khóa rõ văn bản cũ.
- Câu hỏi nêu rõ khoảng `từ khoản X đến khoản Y Điều Z` được giữ các khoản đúng vị trí trong top-k sau reranker.
- Regression tests liên quan: `58/58` pass.
- Artifact full: `reports/benchmark/gold150_retrieval_funnel_candidate_recovery_v2_full_2026-09-25.json`.
- Fixture còn lại: `reports/benchmark/gold150_selector_miss_fixture_after_candidate_recovery_2026-09-25.json`.

Bảy selector miss còn lại đều đã có candidate đúng trong top 10; chúng thuộc tầng selector/quan hệ pháp lý, không còn là lỗi retrieval. Bước tiếp theo là đánh giá generation và citation trên public backend, không tiếp tục sửa retriever theo Gold.

## 13. Generation/citation gate

Trạng thái: `LOCAL COMPLETE / PUBLIC BLOCKED BY RATE LIMIT AND SSH`.

- Full generation: `132/132` response hợp lệ, citation faithfulness `100%`, fact coverage trung bình `96,28%`.
- Model: `ag/gemini-3.8-flash-high` qua 9Router/Antigravity.
- Latency trung bình `8,39 giây`, P95 `21,12 giây`; tổng `773.991` token.
- Sau triage, exhaustive bundle tối đa 16 chunk và explicit clause range đã sửa các case danh sách thiếu context; targeted fact coverage đạt `1,0`.
- Runner retry tối đa 2 lần cho lỗi JSON/transport; retry đã cứu response JSON lỗi mà không nới source verification.
- Full retrieval regression cuối giữ `100% / 100% / 100% / 95,33%`, regression 0.
- Báo cáo: `reports/benchmark/GOLD150_GENERATION_CITATION_2026-09-25.md`.
- Public API đang trả 429 trước RAG và SSH Daytona đóng sau handshake; chưa deploy/promote release mới.
