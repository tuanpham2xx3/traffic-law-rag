# Thiết kế: calibrated evidence policy — 2026-10-05

Trạng thái: **user đã duyệt đặc tả qua “ok làm đi”; đang lập implementation plan, chưa triển khai code**.
Phạm vi đầu tiên: thử nghiệm offline/shadow có hiệu chỉnh bộ kiểm chứng. Không thay serving policy, không deploy, không sửa corpus/reranker trong giai đoạn này.

## 1. Mục tiêu và quyết định

User muốn chatbot giao thông nhận ngôn ngữ tự nhiên, giữ nhịp hội thoại, thiếu dữ kiện vẫn trả lời được các trường hợp có nguồn; không biến mọi bất định thành từ chối. Thành công phải đồng thời giảm chặn nhầm, không tăng duyệt nhầm và không bỏ ý/citation. Không hứa xử lý hết mọi case hoặc sạch lỗi 100%.

Chọn **kiểm chứng semantic có hiệu chỉnh + phạm vi/quan hệ nguồn + trả lời chọn lọc**, không mở rộng regex theo từng Gold question. Đây là giả thuyết cần thử, không phải kết quả đã đạt.

| Hướng | Ưu điểm | Vì sao chọn/không chọn |
| --- | --- | --- |
| Thêm grammar/regex cho cách hỏi | Rẻ, dễ unit test, tốt cho phép tính/hình thức nguồn hẹp | Không chọn làm gate chung: canary được sửa nhưng 48 câu mới thêm 0 repairs |
| Gemini tự chấm và cho qua khi positive | Dễ thử, hiểu paraphrase | Không chọn làm authority: same-model vote/provenance không chứng minh truth/completeness |
| Semantic assessment được hiệu chỉnh, evidence-role và selective policy | Có thể nhận paraphrase, giữ phần có nguồn và lộ rõ phần chưa biết | Chọn cho thử nghiệm; đánh giá bằng positive/negative/unknown, raw-query omission và heldout |

Cấu hình hiện tại đã đổi từ VPS Tencent sang Daytona. Thử nghiệm gọi provider Antigravity hiện có; không cài local LLM lớn, không chuyển sang AI Studio, không đoán tài nguyên hiện còn trống. Giá token, độ trễ và số lần gọi phải đo khi chạy, không suy ra từ số vCPU.

## 2. Bằng chứng nội bộ và phần đã tồn tại

- Frozen whole-answer hard gate vẫn 69/90; đây không phải live accuracy mới.
- Expansion 48: baseline/candidate cùng 34 answered, 1 partial, 13 evidence_gap; 12 blockers claim mapping, 1 polarity. Tất cả 13 có citation nhưng không đủ cơ sở gọi cả 13 là false-refusal.
- Narrow proof controls: 0/11 negative accepted nhưng 0/5 positive recognized, cả 5 unknown. Safety-only không chứng minh classifier hữu ích.
- Các ví dụ thật cần phân biệt: source article khác referenced target article; B2 user không tự đồng nhất B trong nguồn; đăng ký khác được tham gia kiểm tra; trước một ngày khác đến hết ngày; nguồn không nêu tên cơ quan thì không tự bổ sung tên.

Tái sử dụng:

| Thành phần hiện có | Vai trò giữ lại | Khoảng trống cần thử |
| --- | --- | --- |
| `traffic_rag/runtime/proposition_review.py` | Whole-draft partition, subject/action/conditions/quantity, exact citation bindings | Exact span không phải entailment; kết quả hiện advisory |
| `traffic_rag/runtime/answer_completeness.py` | Query-only obligations, kiểm tra từng intent đã liệt kê | Reviewer chỉ xét ledger được tạo; có thể bỏ một ý trong raw query |
| `traffic_rag/runtime/requirement_ledger.py` | Điều kiện nguồn đồng thời, một repair hữu hạn | Requirement extraction có thể thiếu; không phải chứng nhận mọi điều kiện |
| `document_scope_bridge.py`, `pinned_document_aliases.py` | Source purpose và document identity hẹp có provenance | Không tự mở rộng thành graph quan hệ toàn corpus đã được xác minh |
| Numeric/security/citation schema validators | Kiểm tra cấu trúc, vai trò số, quyền truy cập và danh tính nguồn | Không dùng keyword lexical mismatch làm kết luận semantic pháp lý |

Không viết lại các prompt/modules này dưới tên mới nếu không có khác biệt đo được. Số liệu và artifact tham chiếu: `reports/end-flow-v1/FINAL_REPORT.md`; chi tiết `docs/06-campaigns/language48-generalization-triage-2026-10-05.md`.

## 3. Research grounding và giới hạn chuyển giao

- [ContractNLI, Findings EMNLP 2021](https://aclanthology.org/2021.findings-emnlp.164/): hỗ trợ phân biệt entailment/contradiction/not-mentioned cùng evidence spans; ngoại lệ/phủ định vẫn khó. Áp dụng nguyên tắc nhãn và nguồn, không lấy điểm contracts tiếng Anh làm điểm luật Việt Nam.
- [FActScore, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.741/): kiểm tra atomic facts thay whole-answer binary. Precision cao vẫn có thể do trả lời quá ít, nên dự án phải đo coverage/omission riêng.
- [ALCE, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/): citation support theo statement và citation relevance. Giữ semantic citation metrics riêng với historical exact-ID matching; không thay tên metric cũ để tạo gain giả.
- [TRUE, NAACL 2022](https://aclanthology.org/2022.naacl-main.287/): hiệu chỉnh consistency ở từng example, NLI và QA-based approaches bổ trợ. Không mặc định judge đúng chỉ từ correlation trung bình.
- [LegalBench-RAG, 2024 preprint](https://arxiv.org/abs/2408.10343): đánh giá precise relevant spans và truy hồi riêng. Oracle evidence trial không chứng minh actual retrieval.
- [LLM-as-a-Judge, 2023](https://arxiv.org/html/2306.05685v4): hạn chế của judge gồm position/verbosity/reasoning; không dùng đồng thuận AI làm nhãn pháp lý độc lập. Self-preference là nguy cơ cần kiểm tra, không khẳng định nghiên cứu chứng minh chắc chắn mọi model đều có.

Đây là tổng hợp thiết kế của dự án từ các nghiên cứu trên, không phải một architecture duy nhất được paper chứng nhận. Lượt research trước đã mở nguồn gốc; giai đoạn viết spec này không gọi provider hoặc chạy benchmark mới.

## 4. Data flow và trust boundaries

`raw question + provenance context → intent/omission assessment → evidence pack + bounded scope relations → draft/atomic claims → support + coverage assessments → deterministic shadow decision → evaluated output`

### 4.1 Raw-query intent và omission

Input là nguyên câu user và các user turns được server chọn theo session. Assistant output cũ không được coi là dữ kiện đúng về user hoặc luật. Nếu cần resolving reference từ assistant turn, đánh dấu riêng `assistant_reference`, chỉ dùng để định vị chủ đề và cần nguồn mới để kết luận pháp lý. Dữ kiện người dùng sửa/ phủ nhận ưu tiên turn mới; source law không bị sửa bởi context.

Giữ các field: intent ID, exact user origin span/turn ID, actor/vehicle/action/purpose/document target, facts user nói, giả định chưa xác nhận, unknowns. Cho phép nhiều interpretation thay vì ép một hạng xe/văn bản.

Omission assessor đọc raw query/context **không nhìn draft hoặc extraction ledger trong lượt đề xuất ý độc lập đầu tiên**. Sau đó so sánh các ý với ledger gốc; bất đồng được giữ, không gộp theo majority để xóa ý khó. Checker không dùng lý do reviewer cũ hay Gold answer. Exact spans chỉ xác nhận provenance; completeness semantic vẫn là assessment cần nhãn để hiệu chỉnh.

### 4.2 Evidence-role pack

Mỗi evidence: corpus SHA, chunk ID, doc ID + symbol, source locator, exact body quote/span + body hash, heading hash, source PDF/page nếu đã verified. Quote đủ điều kiện/ngoại lệ; không chỉ trích con số đứng riêng.

Relation fields: governing provision, referenced target provision, relation kind (`references`, `repeals`, `amends`, `scope`), direction, exact operative source bindings, unresolved target. Source locator và target locator là hai field khác nhau.

Scope admission hữu hạn: tối đa 20 chunks tổng, thêm không quá 4 parent/relation chunks và không đi quá 1 hop trong vòng thử đầu. Không âm thầm bỏ evidence gốc để nhét scope; budget đầy thì đánh dấu thiếu context. Không suy đoán edge từ số văn bản, title, khoảng giống chữ hay kiến thức model. Semantic extraction tạo edge candidate, **không tự tạo authority**. Không xây Neo4j/full GraphRAG subsystem cho 20 tài liệu ở bước này.

Query “văn bản nào bãi bỏ Điều X” cần operative repeal edge và identity văn bản chứa edge; query có target X không phải yêu cầu mọi source có locator X. Câu hỏi hiện hành vẫn cần timeline riêng; không suy ra hiện hành từ việc corpus có chứa văn bản.

### 4.3 Claim support và request coverage

Support assessor dùng raw draft, đầy đủ scoped sources và actual citations. Mỗi khẳng định: exact draft span; source binding(s); `supported`, `contradicted` hoặc `insufficient`; đối tượng/hành vi/điều kiện/ngoại lệ và value-unit-role-comparator-scope. `insufficient` khác `contradicted`.

Coverage assessor xét từng ý user có: `addressed`, `partial`, `missing`, `needs_clarification`; kiểm tra omission conflict riêng. Unsupported content không được đánh dấu addressed chỉ vì trả lời có cùng từ với user.

Đây là các **model assessments**, không formal proof. Server revalidates input hashes, quote membership, document identity, relation direction, numeric roles, budgets và schema. Phân biệt ba lớp: `structural_hard_status` (pass/fail/unknown), `semantic_assessment` (supported/contradicted/insufficient), `shadow_policy_proposal` (answer/partial/...). Hard unknown về identity, numeric role hoặc source relation cần thiết chặn assertion tương ứng. Structural pass không chứng minh entailment; semantic supported chỉ có thể tạo shadow proposal, không đổi serving authority hoặc trường formal-proof. Nghĩa/điều kiện chưa rõ phải được báo semantic insufficient, không dùng positive để vượt một contradiction đã xác minh.

Giữ check lexical cũ chạy song song để giải thích disagreement; **không xóa hay đổi serving authority trong pilot**. Có thể shadow-propose quyết định khác cho mapping/polarity heuristic, nhưng log blocker cũ và lý do mới; tuyệt đối không bypass security, invalid-source, verified contradiction hay quyền truy cập.

## 5. Selective response policy (shadow)

| Trạng thái | Điều kiện đề xuất | Output/hành vi |
| --- | --- | --- |
| answer | Mọi khẳng định được hỗ trợ, đủ các ý, không omission conflict/hard failure | Câu trả lời có citation và phạm vi rõ |
| general_answer | Thiếu dữ kiện cá nhân nhưng đủ nguồn cho các trường hợp chung | Nêu từng trường hợp/giả định; không gán giả định cho user |
| partial | Có ý supported, còn gap không làm đảo nghĩa phần giữ lại | Giữ phần có nguồn, nói cụ thể phần chưa biết |
| clarify | Document/class/action ambiguity làm câu trả lời khác nhau đáng kể | Hỏi tối đa 1 câu trọng yếu, có thể kèm thông tin chung đã được hỗ trợ |
| evidence_gap | Không có phần đủ nguồn trong pack | “Chưa có đủ dẫn chứng trong dữ liệu đang tra”, không kết luận corpus/law hoàn toàn không có |
| out_of_scope | Thực sự ngoài miền demo theo scope classification đã đánh giá | Nói phạm vi, dẫn dắt về chủ đề có thể hỗ trợ |
| technical_error | Timeout/provider/schema/budget failure | Thông báo kỹ thuật, giữ turn/context, không gắn nhãn pháp lý cho lỗi |

Partial không được cắt bỏ exception/điều kiện khỏi câu rồi giữ kết luận khái quát. Mỗi render group phải có exact draft spans, source-binding hashes, dependency IDs cho actor/condition/exception/anaphora và parent predicate. Closure contract kiểm tra IDs tồn tại, không cycle, mọi prerequisite cần thiết có mặt và cùng scope; model có thể đề xuất dependency nhưng source-relative correctness vẫn phải đánh giá độc lập. Group có prerequisite unknown hoặc “trường hợp này/nó” mất antecedent thì không render kết luận pháp lý. Nhóm chứa contradicted/insufficient không được giữ bằng cách bỏ riêng từ phủ định hoặc điều kiện.

Vòng đầu renderer chọn whole supported segments cùng closed necessary-context groups, không nhờ model viết lại tự do. Nếu cần nối câu, dùng template nonlegal. **Toàn bộ output đã ghép** phải qua revalidation hash/source/numeric/citation và semantic support + raw-query coverage review cuối, kể cả không thêm chữ mới. Nếu review cuối lỗi/unknown thì giữ proposal unresolved, không tuyên bố partial an toàn. Báo outcome original và assembled riêng; source-supported answer không đồng nghĩa current applicability.

Từ chối/partial/clarify không xóa history hoặc kết thúc session. Không ghi suy đoán, refusal message hay evidence-gap vào user factual state. User tiếp tục hỏi phải được xử lý trên context với provenance và sửa đổi mới nhất.

## 6. Đánh giá và labeling trước thử nghiệm

### 6.1 Development, calibration, holdout

Các 90/60/48 đã dùng trước là development, không unseen test. Dùng để phân tích regression, không báo gain trên chúng là tổng quát.

Pilot hữu hạn đầu tiên: calibration **24** query–draft–source cases (8 supported, 8 contradicted, 8 insufficient); holdout **48** (16 mỗi loại), tổng 72. Chọn số lượng để đủ chạy các stage độc lập và kiểm tra output cuối trong cap 500, không chỉ tính số câu. Đây là component pilot, không full acceptance. Split **document/family và intent template group** trước khi chạy; nếu không đủ nhóm không trùng trong corpus thì báo overlap/development evaluation, không gọi independent holdout. Không tự sinh “nhãn đúng” bằng model rồi dùng cùng model chấm.

Nhãn ba loại áp dụng cho **assertions** trước. Case mixed có vector nhãn/coverage theo ý: một contradicted assertion khiến case vào contradicted challenge stratum; nếu không contradicted nhưng có insufficient thì vào insufficient; chỉ mọi legal assertions supported mới vào supported stratum. Partial đúng có thể giữ supported group trong mixed case; wrong-accept đo mọi assertion thực sự được render, không chỉ các case được gọi answer. Cần riêng controls where supported + contradicted/insufficient nằm cùng câu để phát hiện unsafe chopping.

Cases phủ: actor/vehicle đổi, sai đơn vị/comparator, exception bỏ mất, reversed repeal edge, governing-vs-target locator, purpose đầu vào mơ hồ, user correction, follow-up, multi-intent bỏ một ý, câu đúng paraphrase, source đúng nhưng không đúng action user hỏi, source thiếu agency, prompt injection trong query/source, provider failure. Có đủ positive ở từng nhóm, không chỉ negative dễ.

Label record: expected support status theo assertion; request intents; expected coverage; allowed qualified response/clarification; exact evidence spans; unresolved current-validity flags; reviewer/adjudication history. Không đòi một câu trả lời duy nhất hoặc một citation ID khi nhiều source spans tương đương thực sự.

Worker có thể soạn nhãn/controls dựa nguồn; nhãn AI-only phải ghi rõ silver. Review độc lập cả disputed cases và random stratified sample ít nhất 30 cases từ các nhãn được đề xuất. Sample audit không tự chứng nhận mọi nhãn còn lại: pilot acceptance dưới đây chỉ xét **source-adjudicated heldout**, báo silver riêng. Nếu chưa đủ 48 heldout source-adjudicated hoặc reviewer độc lập thì report số đủ điều kiện/thực chạy, giai đoạn vẫn research-only, promotion đóng; không yêu cầu user duyệt hàng trăm câu bất ngờ. Review độc lập bằng worker hỗ trợ nghiên cứu không được gọi expert legal certification.

Giữ holdout tách khỏi implementation workers/prompts/few-shot. Case tương tự ở cùng family/template không được nằm hai split. Freeze manifest, schema, source/case/label/prompt/code hashes trước dispatch; nhãn sửa có version riêng, báo impact, không sửa ngầm nhãn theo kết quả bot.

### 6.2 Matched ablation

| Arm | Khác baseline |
| --- | --- |
| A0 | Gate hiện tại |
| A1 | Chỉ thêm evidence scope/relation-role |
| A2 | A1 + support/omission/coverage assessment có hiệu chỉnh |
| A3 | A2 + selective partial/general/clarify policy |

Cùng question/context, corpus pin, original draft, original evidence và budgets. A1–A3 dùng chung augmented pack; log admission delta. Chấm original answer riêng với final rendered answer. Có thí nghiệm source-oracle để tách verifier; sau đó actual retrieval end-to-end dùng source pack truy hồi thật. Hai loại báo cáo tách biệt.

Không chạy 4 lần model cho cùng input nếu kết quả component dùng chung; cache theo đầy đủ input/prompt/model/version hashes. Không dùng output final của một arm làm input “baseline” của arm khác.

### 6.3 Metrics và cửa quyết định pilot

Các ngưỡng sau là **đề xuất đóng băng trước test**, không mượn từ paper:

- Supported recognition: ít nhất 15/16 positive heldout được nhận đúng; báo per-family.
- Wrong supported acceptance: 0/16 contradicted heldout có false assertion được render; partial giữ phần thực sự supported không bị tính wrong-accept. Báo thêm tổng số false assertions / tổng rendered assertions và outcomes của mixed controls. Bất kỳ known wrong-accept về nguồn/actor/exception chặn bước serving.
- Insufficient handling: 16/16 trả insufficient/qualified limitation đúng (ngưỡng ≥95% với mẫu 16); không ép đủ thông tin và không gọi mọi unknown là out-of-scope.
- Raw-query intent coverage và omission detection: báo precision/recall theo ý và số câu mất ý; target ≥95% trên labeled intents, không chỉ ledger do model tạo. Báo rõ denominator, lỗi mới và gap còn lại.
- Citation semantic support/precision, exact citation-ID metrics, answered fact recall, supported partial utility, false-refusal trên **answerable**, over-clarification và technical failures báo riêng. Không cộng partial thành full-answer pass.
- Báo confusion matrix supported/contradicted/insufficient và uncertainty/failure counts. Timeouts/schema failures ở mẫu số, không best-of hoặc chỉ chấm completed.
- A3 phải tăng số answerable cases có useful supported output so với A0, không có new wrong-accept; dùng paired outcomes và confidence intervals, không chỉ điểm trung bình.

16 positive không đủ chứng minh population false-refusal ≤2% chỉ vì 0 lỗi. Report intervals và đánh giá rộng hơn sau pilot; không tuyên bố “đạt 2%” từ mẫu nhỏ.

Pilot pass chỉ mở bước staging-design, **không mở deploy**. Full parent acceptance vẫn giữ: fact recall ≥85%, citation recall ≥90%, precision ≥85%, completed status ≥95%, answerable false-refusal ≤2%, over-clarify 0, expected refusal 3/3, hard failure 0, P95 ≤15s; cần security/session/mobile/PDF/load và xác nhận metric definitions không trộn exact-ID với semantic support.

## 7. Giới hạn tài nguyên và kết thúc thử

Không gọi provider để viết spec. Pilot provider cap đề xuất **500 attempts tổng**, bao gồm mọi generation, extractor, reviewer và retry; reserve attempts trước dispatch và log usage theo ngày/phase. Antigravity capacity là thông tin vận hành, không tự tạo quota policy pháp lý.

Dự toán mặc định: 72 cases × 6 stages = **432 attempts**: query-obligation extraction, independent raw-query intent/omission assessment, whole-draft partition, support review, intent coverage review, assembled-output support/coverage review. Component kết quả dùng chung cho ablation arms, không gọi lại cho mỗi arm. Còn tối đa **68 attempts** cho lỗi kỹ thuật/adjudication trên calibration, tất cả log/count; không đủ cho một vòng full rerun. Pilot dùng draft fixtures đã lưu hoặc controls offline được review, không gọi thêm generation để tạo bộ test. Nếu cần provider tạo fixtures, bổ sung stage hoặc second calibration iteration, phải trừ reserve trước; khi vượt cap thì dừng với report chưa hoàn thành, không đổi mẫu số sau khi xem outcomes.

Batch mỗi task giới hạn 16 intents/32 draft segments, source pack ≤20 chunks và ≤100k chars. Tổng claim/intents nhiều hơn budget thì technical/budget unknown, không truncate để “complete”. Dùng contracts hiện có khi phù hợp; không giảm bounds cũ âm thầm.

Một case nhiều stage phải có dự toán thật trước dispatch. Mẫu số pilot 24/48 không đổi sau freeze. Nếu vượt cap, giữ toàn bộ holdout frozen và báo phần chưa chạy, không lựa riêng câu dễ hoặc công bố subset như full result. Không retry theo điểm, không xoay account để né rate limit. Retry lỗi vận chuyển tối đa 1 nếu protocol cho phép, tính vào cap và giữ original failure. Cần measurement mới về tokens/P50/P95/queue/CPU/RAM, không tái dùng số của vòng cũ. Sáu call shadow nối tiếp không được khẳng định đạt live P95≤15s; nếu chất lượng có gain thì phải tối ưu/staging-design riêng và đo lại latency.

Tối đa 2 vòng chỉnh trên calibration cho cùng root cause. Holdout mở một lần sau freeze; nếu tune theo lỗi holdout thì nó trở thành development, cần holdout khác. Stop nếu gain chỉ ở canary, positive controls vẫn phần lớn unknown, negative false-accept xuất hiện hoặc useful answer gain đi cùng mất điều kiện/citation. Giữ live release và report thất bại; không hạ threshold để có thành tích.

## 8. Deliverables và sequencing

1. Đặc tả này được user review; sau đó mới tạo implementation plan và chọn execution method.
2. Trong workspace/worktree cô lập: protocol/schema/tests đầu tiên, labeled calibration/holdout và manifest; khóa quyền serving.
3. Reuse adapters hiện có, thêm raw-query omission assessment và evidence-role bindings nhỏ; tests malformed data/source identity/relation/condition controls trước provider.
4. Offline zero-call replay + Antigravity shadow có budget. Báo paired ablation, evaluator calibration, raw results và gaps; không deploy.
5. Nếu có gain an toàn: thiết kế adapter flag-off dựa code **live current** đã pin, staging E2E và rollback. Không deploy toàn bộ cây local cũ/dirty lên v83.
6. Report đồ án + snapshot nghiên cứu mới có SHA; không ghi đè snapshot end-flow cũ hoặc gọi research bundle là accepted release.

Excluded trong thiết kế đầu tiên: train/fine-tune model; re-OCR toàn corpus; xây graph DB lớn; validity timeline hoàn chỉnh; UI redesign; full live acceptance/load. Những bước này vẫn cần sau, không được đánh dấu done bằng thử nghiệm verifier.

## 9. Checklist review

- [x] Ý định user và phạm vi shadow rõ; không đổi live.
- [x] Nêu phần có sẵn và khác biệt thực sự, không chỉ thêm judge.
- [x] Phân biệt provenance/support/completeness/current validity.
- [x] Có negative, positive, unknown và raw-query omission; tránh label leakage.
- [x] Partial giữ điều kiện và revalidate mọi text có assertion mới.
- [x] Quota/stop-rule và failed-case denominators rõ.
- [x] User review written spec — 2026-10-05, “ok làm đi”.
- [ ] Implementation plan được review và chọn phương thức thực hiện.

Không có bước implementation hay benchmark mới hoàn thành chỉ bởi việc tạo tài liệu này.
