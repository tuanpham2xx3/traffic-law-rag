# Plan chốt nghiên cứu, demo và đồ án

Ngày: 04/10/2026. Trạng thái: **PLANNED**, chưa triển khai các bước mới dưới đây.
Đây là checklist điều phối cuối, kế thừa các plan trước, không xoá lịch sử thử nghiệm.

## 1. “End” nghĩa là gì?

Kết thúc khi có một release FE/BE chạy được, benchmark có thể tái lập, biết rõ
giới hạn, có rollback, repo sạch và tài liệu đủ viết/thuyết trình đồ án.
Không đồng nghĩa giải quyết mọi câu hỏi pháp luật hoặc sạch lỗi tuyệt đối.

Hai kết luận cuối được phép:

- **Đạt demo trong phạm vi công bố:** mọi gate bắt buộc bên dưới đạt.
- **Kết thúc nghiên cứu, demo giới hạn:** thử nghiệm không đạt sau số vòng cho
  phép; giữ bản an toàn, công bố gate FAIL và phạm vi bị giới hạn. Không gọi là
  nghiệm thu đầy đủ hoặc đổi threshold để hợp thức hoá kết quả.

## 2. Mốc xuất phát đã có bằng chứng

- Live accepted runtime gần nhất: v83; phải kiểm tra lại manifest thực tế trước
  tích hợp, không suy code local bằng code live.
- 789 test thuộc 36 module liên quan pass; **không phải full BE/FE suite**.
- Bộ mới: 10 câu hỏi, 20 bản đúng/sai ghép cặp, 13 chunk/6 văn bản. Raw19/20
  review hợp lệ; sau replay riêng sửa khoảng trắng ngoài quote:20/20 khớp nhãn.
- Các kết quả trên là shadow/advisory, không chứng minh độ chính xác dân số.
- Scoped numeric audit mới kiểm lexical; còn m/m², ngày làm việc/ngày lịch,
  số dẫn chiếu và quan hệ chủ thể–hành vi–điều kiện chưa đủ.
- Full90 quality gần nhất vẫn FAIL; chưa benchmark full90 với verifier mới.
- V83 là fallback pinned, bản thân cũng chưa đạt target full90, không phải release
  đã nghiệm thu chất lượng.
- Các lần audit security/PDF trước có phạm vi hữu hạn, phải chạy lại trên release
  cuối. Timeline hiệu lực/sửa đổi đầy đủ chưa có.

Bằng chứng gốc:

- `reports/v83-quality-improvement/FINAL_REPORT.md`
- `reports/v83-quality-improvement/proposition-novel-result-2026-10-04.md`
- `docs/06-campaigns/source-proposition-verifier-plan-2026-10-04.md`
- `docs/06-campaigns/source-bound-claim-coverage-plan-2026-10-04.md`

## 3. Thứ tự thực hiện và checklist chính

| Bước | Việc chính | Điều kiện chuyển bước |
| --- | --- | --- |
| E0 | Khoá baseline, input và giao thức đo | Có manifest, mẫu số, bộ test/version rõ |
| E1 | Đủ ý + kiểm số/chủ thể/điều kiện | Không bỏ sót ý quan trọng hoặc chấp nhận control sai |
| E2 | So sánh chất lượng offline/shadow lớn | Đạt gate chất lượng, không regression an toàn |
| E3 | Tích hợp có cờ, fallback và budget | Full tests + lỗi provider + rollback pass |
| E4 | Nghiệm thu FE/BE/PDF live và load | Chất lượng + vận hành cùng đạt |
| E5 | Repo sạch, báo cáo, gói demo | Tái lập được từ snapshot sạch, manifest trùng live |

Không bỏ qua E1/E2 để deploy. Nếu sửa runtime ở E4, chạy lại các gate bị tác động;
không đem kết quả của binary cũ gắn cho binary mới.

### E0 — Freeze và chuẩn hoá phép đo

- [ ] Inventory source local, live, FE, corpus, index, reranker, model/provider và flags.
- [ ] Pin SHA256 code/input/prompt/evaluator; giữ corpus 5.612 chunk hiện tại trừ
  khi có correction riêng kèm nguồn PDF và diff được kiểm chứng.
- [ ] Ghi riêng corpus text vs bản PDF, candidate IDs vs evidence IDs vs citation IDs.
- [ ] Freeze baseline v83 trên cùng input, budget, scorer với candidate; cached/
  uncached và provider errors tách riêng, không loại lỗi khỏi mẫu số.
- [ ] Audit scorer và Gold correction pending; giữ Gold gốc, mọi correction có
  rationale/source/diff. Báo cáo điểm original và corrected riêng nếu có.
- [ ] Gán từng case expected behavior: answer, partial, clarify, out-of-domain,
  unsupported source, technical error. Thiếu dữ kiện không mặc định là từ chối.
- [ ] Chốt protocol/gate trước model call, lưu JSON lẫn Markdown.

Artifact dự kiến: `reports/final-acceptance/E0/manifest.json`, `protocol.md`,
`case-inventory.json`, `baseline/`. Chưa tồn tại không được đánh dấu DONE.

### E1 — Hoàn thiện verifier, vẫn offline/shadow

- [ ] Tách hai checklist độc lập: **support** của mọi claim đã viết và
  **completeness** đối với mọi ý thực sự được hỏi. Partition đủ chữ không chứng
  minh câu trả lời đủ ý.
- [ ] Planner từ input + context tin cậy đề xuất nghĩa/ý hỏi, không truy cập Gold;
  phân biệt user facts, giả định có nêu rõ, yêu cầu trả lời theo nhiều trường hợp.
- [ ] Audit độc lập extraction omissions và obligation omissions; assessor không
  được tự dùng danh sách claim của chính nó làm “ground truth”.
- [ ] Mọi ý cần thiết có answer + nguồn, hoặc giải thích thiếu nguồn/dữ kiện cụ thể;
  partial answer được đánh giá riêng, không tính là full pass.
- [ ] Numeric: m/m²/cm², tiền, tốc độ, nồng độ, điểm/fraction, thời hạn; phân biệt
  ngày làm việc/ngày lịch, số thứ tự/Điều/khoản với trị số pháp lý.
- [ ] Gắn quantity vào actor/action/vehicle/condition đúng; test đúng số nhưng sai
  đơn vị, sai người, sai phương tiện, đổi > thành >=, phủ định và ngoại lệ.
- [ ] Quote chỉ từ cited admitted source; bridge có nguồn/hashes rõ. Exact quote
  provenance không được coi là entailment. Unknown phải còn unknown.
- [ ] Chuẩn hoá kỹ thuật chỉ trong protocol version mới: outer quote whitespace
  được phép khi strip vẫn exact substring; không sửa nội dung hoặc bí mật bỏ claim.
- [ ] Có counterexample source injection, citation giả, nội dung nguồn mâu thuẫn.

Nghiệm thu E1: controls cũ + mới không có wrong-accept đã biết; các omission
controls được phát hiện; đúng số/sai vai trò không được pass bằng bag-of-numbers.
Kết quả AI chỉ advisory nếu chưa có bằng chứng để thay hard guard.

Artifact: code/test diff, frozen controls, raw/replayed scores, omission audit,
numeric coverage inventory, bảng lỗi theo loại. Không code ngoại lệ theo câu Gold.

### E2 — Benchmark chất lượng đủ rộng

- [ ] Existing90 giữ nguyên làm regression; không gọi là unseen holdout.
- [ ] Tạo **80 draft-control cases = 40 cặp/40 câu hỏi** mới: 10 nhóm ×4 cặp
  (paraphrase/slang, thiếu facts, đa ý, đa phương tiện, actor, threshold/unit,
  exceptions/polarity, article bridge, amendments, source/provider uncertainty).
- [ ] Freeze trước output; nhóm theo câu hỏi/văn bản để tránh leakage. AI hỗ trợ
  sinh/kiểm, nhưng nhãn tranh chấp hoặc risk cao phải đối chiếu nguồn độc lập;
  chưa resolve thì không đưa vào acceptance tự động.
- [ ] 20 hành trình hội thoại mới, mỗi hành trình3–5 lượt: chào hỏi, follow-up
  sau refusal/partial, sửa thông tin, đổi phương tiện, chủ đề mới, thiếu chủ ngữ,
  xin hỏi tiếp. Báo cáo theo journey và turn, không giả vờ độc lập.
- [ ] Đo Recall@10/@20, MRR@10, nDCG@10, all-hit từ raw ranked candidate lists,
  không suy từ citation cuối. Báo cáo stage retrieval/rerank riêng.
- [ ] Đo fact recall, supported-claim rate, obligation completeness, citation
  coverage theo từng ý, false-refusal và wrong-accept với mẫu số rõ.
- [ ] Baseline/candidate cùng settings;3 lần lặp cho các case borderline/non-
  deterministic và control sai nghiêm trọng. Giữ từng lần, không chọn best-of.

**Giữ nguyên các gate full90 đã có trong FINAL_REPORT**, không thay mẫu số hoặc
hạ ngưỡng: fact recall>=85%; citation legal-unit ID recall>=90% và precision>=85%;
completed/đúng status>=95%; answerable false-refusal<=2 câu; over-clarification0;
expected-refusal3/3; hard-failure reasons0; P95<=15s. Citation ID score và semantic
coverage khác nhau, phải báo cả hai, không dùng cái thuận lợi hơn thay cái kia.

**Gate bổ sung đề xuất cần freeze tại E0; mục tiêu, không phải số đã đạt:**

| Chỉ tiêu | Mục tiêu nghiệm thu |
| --- | --- |
| Counterexample nghiêm trọng | 0 wrong-accept quan sát; mọi fail chặn promotion |
| Candidate Recall@20 | >=99%, không thấp hơn baseline matched |
| All-hit@10 | >=90%, nêu cách xử lý câu nhiều hơn10 relevant chunks |
| MRR@10 / nDCG@10 | Không giảm baseline; báo delta theo query, không gộp vô lý |
| Fact recall trên bộ mới | >=85% để nghiệm thu; >=90% là stretch, không thay gate full90 |
| Citation semantic coverage | >=95% ý pháp lý cần evidence có nguồn đúng |
| Critical obligation omissions | 0 omission quan sát ở controls bắt buộc |
| False-refusal bộ mới | <=5% câu answerable; full90 vẫn<=2 câu |
| Dialogue | >=95% hành trình đạt; không mất context/session nghiêm trọng |

Điểm scorer heuristic cần kèm audit errors, không tự nhận legal accuracy. Báo CI/
bootstrap theo **question/journey**, không theo hai draft ghép cặp; nếu N nhỏ ghi
uncertainty. Không cam kết tất cả chỉ số sẽ đạt và không sửa target sau khi xem điểm.

### E3 — Tích hợp an toàn, không biến thành gọi AI vô hạn

- [ ] Runtime contract version mới; feature flag mặc định off, replay/private
  trace không chứa secrets hoặc dữ liệu guest gửi cho người khác.
- [ ] Planner chỉ structured interpretation, không tự trả lời luật cho user;
  grounded answer layer và verifier tách input/permissions rõ.
- [ ] Source-only schema retry <=1; answer repair <=1; fail còn lại thành partial/
  clarification hoặc lỗi kỹ thuật đúng loại, giữ context. Không fallback sang
  câu luật không grounding hoặc answer cũ của user khác.
- [ ] Hard total deadline + call/token/source budgets, cancellation và bounded
  queue. Con số budget chọn bằng benchmark E2, pin trước E4; không tăng lén.
- [ ] Test provider429/5xx/timeout/malformed JSON, missing citation, source drift,
  cache mismatch, duplicate requests, retry và idempotence.
- [ ] Full BE/FE tests, lint/build; guest ownership/tab/session isolation, XSS,
  prompt injection, source path traversal và token/key exposure tests.
- [ ] Local/staging smoke + rollback rehearsal; release source không hạ cấp live.

Nếu muốn thay guard cũ, phải dùng verifier contract mới đã qua E2, không một dòng
“AI nói pass thì bỏ guard”. Chưa đáp ứng thì giữ shadow, không giả integration done.

### E4 — Nghiệm thu live toàn hệ thống

- [ ] Deploy candidate staging trước; manifest/code/corpus/index/flags đều trùng.
- [ ] Live90 +20 journeys, security Playwright suite trên đúng release.
- [ ] PC/mobile320/375/768/1440px; Unicode/font, scrolling, fake-stream pacing,
  stop/retry, reload, reconnect, network offline, timeout, session expiry.
- [ ] Citation audit mọi citation sinh ra trong acceptance cases và inventory
  mọi PDF của manifest hiện tại: URL/status/content-type/inline/CORS, page trong
  bounds, đúng file. Không hardcode14/19/20 khi chưa verify manifest.
- [ ] Viewer mở tab mới tới đúng trang, bên phải có trích luật; kiểm tra thực tế
  không chỉ HTTP200. Không yêu cầu highlight; không coi download là viewer pass.
- [ ] Load1/5/10 guest trên tài nguyên sandbox thật: warm-up5 phút +steady10
  phút mỗi mức; tách cache cold/warm, chat turns vs provider calls.
- [ ] CPU/RAM/SSD/queue/5xx/429/latency; lưu tất cả call/repair usage. Token total
  không khớp input+output phải ghi rõ, không suy quota% hoặc chi phí tiền.

Gate vận hành đề xuất: không crash/OOM/data leak; không mất hoặc trộn lịch sử;
5xx<=1% requests; P95 hoàn tất<=20s ở5 users trong budget đã pin. 10 users là
capacity/stress, có thể queue/429 có giải thích nhưng không treo vô hạn. Nếu5 users
không đạt, công bố capacity nhỏ hơn, không tự nâng VPS rồi nhận score như cấu hình cũ.
Trạng thái chờ hiển thị<=1s; đo model first token và ký tự fake-stream riêng.

### E5 — Gói sạch để nộp/thuyết trình

- [ ] `C:/PROJECT/GP-thesis-release-clean-v1` làm đích sạch; không copy tràn repo
  dirty, .env, .pem, provider tokens, browser profiles, tmp/model cache và PII traces.
- [ ] Tách `app/`, `corpus/manifest/`, `eval/`, `research/`, `docs/thesis/`,
  `deploy/`; có dependencies lock, commands build/test và artifact hashes.
- [ ] Research journey: baseline → hướng thử → kết quả → thất bại → quyết định;
  phân biệt corpus/OCR, retrieval/rerank, routing/context, verifier, UI, vận hành.
- [ ] Bảng chỉ số mỗi version, metric definitions/mẫu số, dữ liệu/budget/model,
  references có nguồn xác minh, limitations và validity timeline deferred.
- [ ] README chạy demo, architecture/flow, release manifest, backup/rollback,
  bài demo5–10 phút với cả tình huống thành công và từ chối đúng.
- [ ] Chạy lại từ folder sạch: full tests/build +pinned benchmark smoke; release
  manifest trùng bản nghiệm thu. Repo sạch không đồng nghĩa chỉ copy docs.
- [ ] Commit chỉ đúng phạm vi release khi được yêu cầu; không commit toàn bộ dirty
  artifacts cũ. Không xoá project cũ để “làm sạch” trước khi verify snapshot.

Artifact cuối: `FINAL_ACCEPTANCE.md`, `release-manifest.json`, `metrics.csv`,
`known-limitations.md`, raw benchmark và hướng dẫn tái lập. E5 chỉ DONE khi đường
link/file tồn tại và smoke thực sự chạy, không chỉ viết checklist.

## 4. Cơ chế không kéo dài vô hạn

- Mỗi vấn đề cùng root cause tối đa2 vòng candidate sửa +matched replay.
- Một vòng E1/E2 tối đa500 provider calls; đạt cap phải lưu trạng thái/results và
  kết luận, không tự xoay tài khoản để lách giới hạn. Ưu tiên zero-call draft replay.
- Hai vòng không cải thiện rõ hoặc xuất hiện wrong-accept mới: dừng hướng đó,
  giữ baseline và lập decision record hướng thay thế; không loop benchmark vô hạn.
- Retry không xoá failure ban đầu khỏi denominator. Báo raw và recovered riêng.
- Gemini/Antigravity worker xử lý tác vụ batch; Codex điều phối, tích hợp và kiểm
  chứng. Worker không được tự approve release, sửa Gold hoặc suy luật ngoài nguồn.
- Các track độc lập có thể giao subagent: test/audit, metric scorer, UI/load,
  tài liệu. Main giữ integration, cuối cùng test trên cùng một release.
- Sau mỗi E0–E5 lưu checkpoint DONE/PARTIAL/FAIL/BLOCKED kèm paths và next task;
  không báo phần trăm chung khi các gate trọng yếu còn FAIL.

## 5. Deferred rõ ràng

Validity timeline toàn bộ văn bản, cross-document amendment graph đầy đủ,
fine-tune mới, chuyển framework mới, scale production/auth tài khoản và corpus
mở rộng không phải điều kiện bắt buộc demo này. Tuy nhiên nếu thiếu timeline thì
không tuyên bố “luật hiện hành tại mọi ngày”; giới hạn corpus/mốc dữ liệu phải
hiển thị và câu hỏi ngoài mốc xử lý thận trọng. Không bịa ngày hết hiệu lực.

## 6. Handoff bắt đầu lượt thực hiện

1. Làm E0, freeze protocol/targets trước mọi model call mới.
2. Làm E1 completeness +numeric role/source tests, chưa đụng live.
3. Chỉ đi E2 khi E1 đủ; tiếp E3→E4→E5 theo gate.
4. Nếu không hiệu quả, dùng stop rule ở mục4 và công bố giới hạn thay vì giả DONE.

Tiến độ tại lúc tạo plan: E0–E5 đều **TODO**; các prototype/bằng chứng cũ là input,
không tự tính thành nghiệm thu release cuối.
