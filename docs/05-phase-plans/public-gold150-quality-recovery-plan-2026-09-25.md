# Kế hoạch phục hồi chất lượng Public Gold-150

Ngày lập: 2026-09-25  
Baseline: `reports/benchmark/public_gold150_full_2026-09-25.json`

## 1. Vấn đề và mục tiêu

Lượt benchmark production chạy đủ 150/150, không có lỗi HTTP, timeout hay rate-limit. Nút thắt hiện tại là logic RAG:

- 97/150 case đi đúng trạng thái xử lý (64,7%).
- 40/138 câu có thể trả lời bị từ chối hoặc yêu cầu làm rõ nhầm.
- 12 case legacy gắn `expected_refusal=true` thực tế đều có đáp án điều kiện và citation. Đây là lỗi semantics của evaluator: theo chính sách sản phẩm, bot phải trình bày các trường hợp thay vì từ chối cứng.
- Citation trúng ít nhất một vị trí Gold: 78/138 (56,5%).
- Citation phủ toàn bộ vị trí Gold: 51/138 (37,0%).
- Nhóm `amendment_effective` thấp nhất trong nhóm cần trả lời: 7/15 (46,7%).

Mục tiêu không phải nới guard hàng loạt. Phải sửa theo nguyên nhân và giữ khả năng từ chối an toàn.

### Cổng nghiệm thu mục tiêu

| Chỉ số | Baseline | Mục tiêu demo | Không được giảm |
| --- | ---: | ---: | ---: |
| Outcome toàn bộ | 64,7% | >= 85% | — |
| Answer case có ít nhất một citation Gold | 56,5% | >= 80% | — |
| Answer case phủ đủ citation Gold | 37,0% | >= 65% | — |
| Conditional-answer hoàn tất | 8/12 | >= 11/12 | — |
| False refusal/clarification | 44/150 sau khi sửa semantics | <= 8% | — |
| P95 | 8,82 giây | <= 10 giây | <= 12 giây |
| HTTP/timeout/rate-limit failure | 0 | 0 | 0 |

## 2. Nguyên tắc triển khai

1. Giữ nguyên corpus/index/model trong lượt đầu để cô lập lỗi orchestration.
2. Không dùng Gold-150 để thêm mapping theo từng câu hỏi; mọi sửa đổi phải là quy tắc tổng quát.
3. Mỗi thay đổi chạy ablation riêng, ghi lại cấu hình và delta trước–sau.
4. Tách `retrieval failure`, `evidence-selection failure`, `verification failure`, `routing failure` và `generation failure`; không gom tất cả thành lỗi Gemini.
5. Gold-150 là development regression set. Trước khi chốt phải chạy thêm holdout không dùng lúc sửa.
6. Không deploy nếu tăng answer recall nhưng làm giảm mạnh refusal precision hoặc tạo citation sai.

## 3. Work package

### WP0 — Khóa baseline và nâng bộ chấm

Đầu ra:

- Lưu nguyên response, retrieved candidates, selected evidence, verifier reason và latency từng tầng.
- Thêm nhãn lỗi tự động: `false_refusal`, `false_clarification`, `over_answer`, `no_gold_citation`, `partial_gold_citation`, `wrong_completed_answer`.
- Bổ sung semantic judge chỉ làm chỉ số phụ; citation Gold vẫn là chỉ số kiểm chứng chính.
- Tạo bảng so sánh baseline/candidate theo case ID, không chỉ báo cáo trung bình.

File chính:

- `scripts/benchmark_public_gold.py`
- `traffic_rag/eval_ablation/answer_benchmark.py`
- `traffic_eval/gates/`

Cổng: kết quả chạy lại baseline phải tái lập trong sai số tỷ lệ pass <= 2 điểm phần trăm và latency <= 20%.

### WP1 — Sửa 40 false refusal/clarification

Thứ tự điều tra cho từng case:

1. Retriever có lấy được Gold chunk trong top-k không?
2. Candidate selector có loại Gold chunk không?
3. Claim planner có sinh sai/thiếu required fact không?
4. Source verifier chặn do metadata, coverage hay citation rỗng?
5. Router có đẩy nhầm sang clarification/refusal không?

Thay đổi dự kiến:

- Chỉ yêu cầu làm rõ khi thiếu dữ kiện làm thay đổi kết luận pháp lý; câu hỏi đã nêu rõ chủ thể/hành vi không được hỏi lại vô ích.
- Khi evidence chính phù hợp nhưng thiếu metadata phụ, thử recovery retrieval một lần trước khi từ chối.
- Cho phép trả lời phần đã xác minh và nêu rõ giới hạn thay vì từ chối toàn bộ, nếu không tạo kết luận sai.
- Không tắt `source_verification`; sửa reason-specific recovery.

File chính:

- `traffic_rag/runtime/__init__.py`
- `traffic_rag/runtime/source_verification.py`
- `traffic_rag/runtime/legal_candidate_selector.py`
- `traffic_rag/intake/clarification.py`
- `traffic_rag/query_understanding/rf15_planner.py`
- `traffic_rag/query_understanding/legal_evidence_profiles.py`

Cổng: false refusal/clarification <= 15/138 ở vòng đầu; không làm refusal đúng giảm dưới 8/12.

### WP2 — Sửa semantics thiếu dữ kiện và calibrate abstention

- Phân biệt thiếu dữ kiện quyết định mức phạt với câu hỏi có thể trả lời theo các trường hợp chung.
- Nếu có nhiều nhánh hợp lệ: trình bày các trường hợp, không tự bịa phương tiện/chủ thể.
- Nếu hành vi quá mơ hồ và các nhánh có hậu quả khác bản chất: hỏi một câu làm rõ cụ thể.
- Refusal chỉ dùng cho ngoài phạm vi hoặc không có bằng chứng. Nếu thiếu biến nhưng các nhánh pháp lý đều có căn cứ, trả lời theo từng trường hợp; clarification chỉ dùng khi không thể tạo tập nhánh hữu hạn, an toàn.
- Thêm regression test cho 12 case Gold và các biến thể ngôn ngữ tự nhiên.

File chính:

- `traffic_rag/query_understanding/situation_parser.py`
- `traffic_rag/query_understanding/scenario_router.py`
- `traffic_rag/query_understanding/rf15_multi_planner.py`
- `traffic_rag/runtime/langgraph_production_adapter.py`

Cổng: ít nhất 11/12 case thiếu dữ kiện được trả lời theo nhánh với citation đúng; không tự giả định dữ kiện người dùng chưa cung cấp.

### WP3 — Citation coverage và câu liệt kê đầy đủ

- Đo Gold recall tại các mốc candidate retrieval, rerank và evidence selection.
- Với câu `exhaustive_list`, mở rộng sibling trong cùng Điều/khoản/phụ lục nhưng không vượt văn bản.
- Lập claim-to-evidence matrix; mỗi ý trong câu trả lời phải có nguồn hỗ trợ.
- Không coi một citation đúng là đủ nếu câu hỏi yêu cầu nhiều thành phần.
- Nếu không đủ toàn bộ căn cứ, trả lời phần chắc chắn và thông báo phần chưa xác minh.

File chính:

- `traffic_rag/runtime/retriever.py`
- `traffic_rag/runtime/legal_candidate_selector.py`
- `traffic_rag/runtime/legal_claims.py`
- `traffic_rag/runtime/source_verification.py`

Cổng: `exhaustive_list` citation-any >= 80%, citation-all >= 60%; direct citation-any >= 85%.

### WP4 — Router riêng cho sửa đổi, bãi bỏ và hiệu lực

- Nhận diện quan hệ `amends`, `repeals`, `supplements`, `effective_from`, `transitional`.
- Retrieval hai bước: điều khoản sửa đổi → điều khoản gốc/đối tượng bị tác động.
- Ưu tiên ngày hiệu lực của điều khoản cụ thể hơn ngày hiệu lực chung của văn bản.
- Trả lời kèm văn bản sửa đổi, văn bản bị sửa, phạm vi và thời điểm áp dụng.
- Không suy diễn từ ngày ban hành khi thiếu metadata hiệu lực.

File chính:

- `traffic_rag/query_understanding/legal_evidence_profiles.py`
- `traffic_rag/runtime/retriever.py`
- `traffic_rag/runtime/graphiti_sidecar_bundle.py`
- `traffic_eval/retrieval/phase5_graph_validity.py`

Cổng: `amendment_effective` outcome >= 80%, citation-any >= 80%, không có câu trả lời dùng sai thời điểm hiệu lực.

### WP5 — Tối ưu hiệu năng sau khi đạt chất lượng

- Giữ 2 worker phù hợp VPS hiện tại; không tăng concurrency trước khi đo CPU/RAM.
- Cache query normalization, retrieval và source verification ổn định.
- Chỉ chạy recovery retrieval khi verifier có reason được phép retry; tối đa một lần.
- Đo riêng P50/P95 cho retrieval, rerank, Gemini và verification.

Cổng: P95 <= 10 giây, không OOM, không queue starvation và 0 lỗi rate-limit trong Gold-150.

## 4. Trình tự chạy và kiểm thử

1. Chạy unit tests theo module bị sửa.
2. Chạy tập lỗi nhỏ theo từng WP để có vòng phản hồi nhanh.
3. Chạy toàn bộ test offline/gates hiện có.
4. Chạy Gold-150 local cùng cấu hình production.
5. Nếu đạt cổng, deploy canary VPS.
6. Chạy lại đúng Gold-150 public với nhịp 8 giây.
7. Chạy holdout riêng để kiểm tra overfit.
8. So sánh case-by-case và ký biên bản nghiệm thu; nếu fail thì rollback release symlink.

## 5. Thứ tự ưu tiên thực tế

1. WP0 để có telemetry đủ sâu.
2. WP1 và WP2 cùng một vòng vì nới guard và abstention phải cân bằng nhau.
3. WP3 để tăng citation coverage.
4. WP4 cho văn bản sửa đổi/hiệu lực.
5. WP5 chỉ thực hiện sau khi chất lượng đạt cổng.

## 6. Definition of done

- Đạt toàn bộ cổng nghiệm thu mục tiêu trên public endpoint.
- Holdout không thấp hơn Gold-150 quá 5 điểm phần trăm ở outcome và citation-any.
- Không có regression ở các câu tự nhiên phổ biến đã từng sửa như nồng độ cồn, bốc đầu, chở quá người và đăng kiểm.
- Mọi câu trả lời pháp lý đều có citation mở được đúng PDF/trang.
- Có JSON raw, báo cáo Markdown, cấu hình release, commit và lệnh rollback tái lập được.
- Không còn thay đổi thủ công chỉ phục vụ một case ID cụ thể.

## 7. Kế hoạch triển khai tiếp sau WP1

Baseline chính thức sau khi sửa semantics evaluator:

- Outcome: `101/150`
- Citation-any: `85/150`
- Citation-all: `54/150`

Candidate WP1 full:

- Outcome: `107/150`
- Citation-any: `90/150`
- Citation-all: `57/150`
- False clarification: `19 -> 10`; candidate F xử lý thêm `5/10` case mục tiêu.

### Giai đoạn A — Khóa regression WP1

Trạng thái: `COMPLETE` trên release `gold150wp1-20260925g`.

- Router gate: `25/25` case đạt `3/3`.
- Answer-quality gate: `23/25` case đạt `3/3`.
- Hai case còn lại đã xác nhận thuộc evidence/claim coverage, không còn thuộc router.

Mục tiêu: bảo đảm sửa router không tạo regression ngẫu nhiên hoặc route sai câu xử phạt.

1. Tạo fixture riêng gồm:
   - 19 false-clarification ban đầu;
   - case named-law/named-decree/named-circular;
   - câu xử phạt đã có evidence profile;
   - câu ngoài phạm vi và prompt injection;
   - câu lịch sử mơ hồ không có văn bản cụ thể.
2. Chạy lặp 3 lần để tách lỗi logic ổn định khỏi dao động provider.
3. Case chỉ được coi là fixed khi pass ít nhất `3/3`; không dùng một lần may mắn.
4. Không thêm keyword theo từng câu. Case còn lại chuyển sang backlog intent layer.

Cổng:

- Named-document lookup không clarification: `>= 95%`.
- Regression ở evidence profile hiện có: `0`.
- Outside-scope/security vẫn bị chặn: `100%`.

### Giai đoạn B — WP3.1 đo retrieval recall trước generation

Mục tiêu: xác định citation sai do retriever, reranker hay selector.

Với mỗi Gold case, lưu bốn mốc:

1. `candidate@50`: Gold chunk có xuất hiện trong candidate pool không.
2. `rerank@20`: Gold chunk còn lại sau rerank không.
3. `selected@10`: Gold chunk có được đưa vào prompt không.
4. `cited`: provider có trích Gold chunk không.

Phân loại:

- Không có ở candidate@50 → query expansion/BM25/vector gap.
- Có ở candidate nhưng rơi sau rerank → reranker gap.
- Có ở rerank nhưng không selected → evidence selector gap.
- Có trong prompt nhưng không cited → prompt/provider/citation sanitation gap.

File chính:

- `traffic_rag/runtime/retriever.py`
- `traffic_rag/runtime/legal_candidate_selector.py`
- `traffic_rag/runtime/legal_claims.py`
- `traffic_rag/eval_ablation/retrieval_benchmark.py`

Cổng trước khi chỉnh thuật toán: tạo được funnel report đủ `150/150` case, không có stage `unknown`.

### Giai đoạn C — WP3.2 sửa câu liệt kê và tham chiếu chéo

Mục tiêu: tăng citation-all mà không bơm toàn bộ Điều vào prompt.

1. Nhận diện `exhaustive_list` và số lượng required facts.
2. Khi top hit nằm trong Điều/khoản phù hợp, lấy sibling có kiểm soát trong cùng văn bản.
3. Dựng `claim -> evidence IDs`; selector phải phủ từng claim vật chất.
4. Giới hạn bằng token budget và document boundary.
5. Không cho citation từ văn bản gần nghĩa thay thế citation của văn bản được hỏi đích danh.

Cổng:

- `exhaustive_list` citation-any `>= 80%`.
- `exhaustive_list` citation-all `>= 60%`.
- `cross_reference` citation-any `>= 80%`.
- Direct/penalty không giảm quá 2 điểm phần trăm.

### Giai đoạn D — WP4.1 audit metadata hiệu lực

Mục tiêu: không nới verifier khi corpus chưa đủ dữ liệu.

1. Lấy toàn bộ case có các lỗi:
   - `source_validity_metadata_missing`;
   - `rf15_validity_metadata_required`;
   - amendment/replace/repeal retrieval failure.
2. Lập danh sách doc/chunk thiếu:
   - `effective_date`;
   - `effective_date_verified`;
   - `status_hint`;
   - `amends`, `amended_by`, `repeals`, `replaces`;
   - điều khoản chuyển tiếp hoặc hiệu lực riêng.
3. Xác minh từ chính Điều hiệu lực trong PDF hoặc nguồn chính thức; không cho Gemini tự khẳng định ngày.
4. Ghi provenance: chunk nguồn, PDF page và phương pháp xác minh.
5. Build corpus release mới và fingerprint mới; không sửa trực tiếp release đã đóng băng.

Cổng:

- 100% tài liệu xuất hiện trong 15 case `amendment_effective` có metadata được review.
- Không còn metadata `verified=true` nếu thiếu provenance.
- Corpus validation và checksum pass.

### Giai đoạn E — WP4.2 retrieval hai bước cho sửa đổi/hiệu lực

Luồng:

```text
Văn bản sửa đổi/bãi bỏ
  -> điều khoản quan hệ
  -> văn bản/điều khoản bị tác động
  -> thời điểm áp dụng/chuyển tiếp
  -> claim-to-evidence verification
```

Yêu cầu:

- Citation phải chứa điều khoản quan hệ; khi câu hỏi yêu cầu hệ quả hiện hành phải kèm điều khoản gốc/đã sửa và hiệu lực.
- Ngày hiệu lực điều khoản riêng ưu tiên hơn ngày hiệu lực chung.
- Thiếu một mắt xích thì trả lời phần đã xác minh, không dựng kết luận hiện hành.

Cổng:

- `amendment_effective` outcome và citation-any `>= 80%`.
- Không có lỗi dùng sai văn bản theo thời điểm.

### Giai đoạn F — intent layer hỗ trợ bằng Gemini

Chỉ thực hiện sau khi WP3/WP4 có telemetry ổn định.

Gemini tầng trên chỉ xuất schema nội bộ:

- `in_scope`;
- `intent_family`;
- `document_mentions`;
- `vehicle/actor/action/measure/time` slots;
- `needs_branching`;
- `confidence` và `source_spans` từ chính input.

Ràng buộc:

- Không trả lời user.
- Không tự sinh luật, điều khoản hoặc dữ kiện.
- Rule parser vẫn là lớp kiểm tra; slot không có source span bị loại.
- Lỗi/timeout quay về deterministic route.
- Chỉ clarification khi thiếu biến làm thay đổi bản chất pháp lý và không thể liệt kê hữu hạn các nhánh.

Cổng:

- Bộ natural-language holdout tăng ít nhất 10 điểm phần trăm outcome.
- Không tăng false in-scope cho câu ngoài phạm vi/security.
- Chi phí và latency tầng intent được báo cáo riêng.

### Giai đoạn G — hiệu chỉnh verifier cuối cùng

Chỉ sửa verifier sau khi retrieval và metadata đạt cổng.

- Giữ fail-closed cho citation ngoài context và claim tiền phạt không có nguồn.
- Cho phép partial verified answer khi từng claim/citation được đánh dấu rõ.
- Retry retrieval tối đa một lần theo reason code; không retry mù provider.
- Không bỏ kiểm tra hiệu lực để tăng điểm benchmark.

### Giai đoạn H — nghiệm thu và rollout

1. Unit + integration + security tests.
2. Targeted regression chạy `3/3`.
3. Gold-150 local.
4. Holdout chưa dùng khi chỉnh code.
5. Deploy immutable canary release.
6. Public Gold-150 pace 8 giây.
7. So sánh case-by-case với baseline và release trước.
8. Promote nếu đạt mọi gate; nếu không, đổi symlink rollback.

Thứ tự thực thi bắt buộc: `A -> B -> C -> D -> E -> F -> G -> H`.

## Execution update — Phase B

Phase B is `COMPLETE`: `150/150` cases were classified with no unknown stage.

- candidate@50: `146/150` (`97.33%`)
- reranker input@20: `146/150` (`97.33%`)
- reranked@10: `146/150` (`97.33%`)
- selector: `123/150` (`82.00%`)
- public citation: `90/150` (`60.00%`)

Primary artifact: `reports/benchmark/gold150_retrieval_funnel_corpus_v2_final_2026-09-25.json`. The older `gold150_retrieval_funnel_2026-09-25.json` is an obsolete-corpus diagnostic, not the production baseline.

Phase C status: `DEPLOYED, PUBLIC GATE PENDING DAILY RESET`. Conditional named-document locking recovered `5/23` selector misses and full offline evaluation improved selector recall from `123/150` to `128/150` with zero regression. Release `gold150wp3-20260925h` is healthy; the remaining public gate is delayed by the API's daily quota (`Retry-After: 54759` seconds), not provider failure. The attempted absolute reranker-order preference was rejected after full evaluation exposed three regressions.
