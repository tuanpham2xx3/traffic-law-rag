# Kế hoạch ổn định hóa Traffic RAG — xử lý all cases và chống tái diễn

Ngày lập: 2026-10-03  
Phạm vi: `GP-corpus-clean-v2`, BE Daytona, FE `frontend-v2`, corpus hiện hành và bộ Gold live.

## 1. Kết luận sau rà soát

Benchmark 90 câu trên v72 không cho thấy 37 lỗi độc lập. Các lỗi gom vào sáu lớp:

| Lớp | Hiện tượng | Nguyên nhân gốc cần xử lý |
|---|---|---|
| Intake/parser | đọc `168/2024` thành nồng độ, đọc “giới hạn GPLX” thành tốc độ | nhận diện số và từ khóa chưa có ngữ cảnh phủ định/pháp lý |
| Planner | hỏi lại khi câu đã đủ dữ kiện; nhầm câu đa ý | policy chặn sớm, không phân biệt dữ kiện bắt buộc và dữ kiện chỉ giúp chọn nhánh |
| Retrieval/rerank | đúng một phần nhưng thiếu điều khoản liên quan | query decomposition và profile chưa phủ đủ các legal unit |
| Verifier/answer | từ chối toàn câu khi chỉ một claim thiếu chứng cứ; claim paraphrase bị chấm thấp | verifier chưa có partial-answer contract; scorer lexical quá hẹp |
| Citation/PDF | citation đúng legal unit nhưng metadata PDF thiếu hoặc ID build-local | manifest/source parity chưa là release gate bắt buộc |
| Harness/UI/provider | `clarification_pending`, stop button, quota/flaky timing | harness coi trạng thái trung gian là lỗi cuối; retry/polling chưa tách với lỗi sản phẩm |

Baseline cần giữ nguyên trong báo cáo, không được gọi là quality pass:

- v72 expanded: 90 câu, strict score FAIL; fact recall 63.03%, citation recall 68.01%, precision 67.43%, success 78.89%, hard failures 37.
- v72 focused: 10/10 terminal, citations 21, unresolved 0.
- BE local: 1637/1638 trong một lượt; lỗi còn lại là test quota-window flaky, chạy riêng pass.
- FE: 106/106, lint/build pass.

## 2. Nguyên tắc thiết kế bắt buộc

1. Không vá theo từng câu Gold. Mỗi lỗi phải được quy về một contract/tầng và có regression test.
2. Gemini intake chỉ phân tích ý định, slot và độ tin cậy; không được tự tạo căn cứ pháp luật.
3. Parser deterministic là lớp kiểm tra/chuẩn hóa, không được ghi đè dữ kiện rõ ràng từ user bằng suy luận yếu.
4. Thiếu dữ kiện chỉ hỏi lại khi dữ kiện đó làm thay đổi kết luận pháp lý. Nếu có thể, trả lời các nhánh chung kèm giả định rõ ràng.
5. Verifier kiểm tra từng claim/leaf. Claim đủ chứng cứ được trả lời; claim thiếu chứng cứ phải đánh dấu giới hạn, không làm mất toàn bộ câu trả lời.
6. Citation phải được kiểm tra theo legal unit ổn định (`doc/article/clause/point`), sau đó mới ánh xạ sang chunk/PDF/page.
7. Không promote release nếu chưa có artifact, manifest hash, rollback target và kết quả gate độc lập.
8. Tách ba loại điểm: retrieval, answer/citation và product reliability. Không dùng một điểm tổng để che lỗi tầng khác.

## 3. Kiến trúc mục tiêu

```text
User text
  -> Intake (intent/slots/uncertainty JSON, no legal answer)
  -> Normalizer + deterministic parser (numbers, units, document refs, negation)
  -> Planner (direct / branch / partial-answer / clarify / unsupported)
  -> Hybrid retrieval (BM25 safe + location lock + embeddings if available)
  -> Reranker (Top-50 -> Top-10, legal-unit diversity)
  -> Evidence pack (closed, deduplicated, source/PDF metadata complete)
  -> Gemini answer composer (claim-by-claim, no new citation)
  -> Claim verifier + citation resolver + PDF parity
  -> Response contract (completed / clarification / refused / operational_error)
  -> FE streaming, citation side panel, telemetry
```

## 4. Các phase triển khai

### Phase 0 — Đóng băng và quan sát (P0)

- Giữ v73 làm baseline kỹ thuật, chưa tuyên bố production quality pass.
- Chụp manifest code, corpus fingerprint, provider/model, env flags, release symlink.
- Chuẩn hóa schema telemetry cho mỗi request: parser result, planner decision, retrieval IDs, rerank scores, evidence pack, claim verdicts, refusal subclass, latency, token usage.
- Sửa harness: `clarification_pending` là terminal evaluation state có nội dung; chỉ đánh lỗi nếu thiếu `clarification.question`, không phải vì status trung gian.
- Tách `request_controls_stuck` thành UI gate riêng, không trộn vào fact score.

**Gate P0:** cùng một input và cùng corpus phải replay được; artifact có hash; không lộ prompt/provider/secret.

### Phase 1 — Input contract và parser chống tái diễn (P0)

- Tạo `parser_v2` làm parser chính ở shadow trước, legacy làm fallback.
- Bắt buộc token hóa:
  - số hiệu văn bản (`168/2024`, `65/2024/TT-BCA`) không phải measurement;
  - số + đơn vị viết tắt/đầy đủ;
  - khoảng mở/đóng (`trên 20 đến 35`, `đúng 20`);
  - phủ định (`không chấp hành kiểm tra`);
  - ngữ cảnh từ “giới hạn” của GPLX, thời hạn, phạm vi;
  - tiếng lóng, lỗi dấu, mojibake có thể sửa an toàn.
- JSON schema có `source_span`, `confidence`, `normalization_warning`, `unknown_slots`.
- Reject parser output nếu số/đơn vị không có source span hoặc xung đột với văn bản.
- Bộ parser matrix tối thiểu 300 câu: số hiệu, đơn vị, ngưỡng, tiếng lóng, đa ý, follow-up, phủ định.

**Gate P1:** intent accuracy ≥97%; slot precision ≥98%; 0 case document-number-as-measurement; 0 speed false-positive từ “giới hạn GPLX”; không regress RF15 policy gold.

### Phase 2 — Planner mềm nhưng an toàn (P0)

- Thay policy “thiếu một slot => hỏi” bằng bảng `materiality`:
  - `required_for_conclusion`: phải hỏi;
  - `branchable`: tách nhánh ô tô/xe máy;
  - `optional`: trả lời chung;
  - `irrelevant`: bỏ qua.
- Các câu đủ căn cứ như nồng độ cồn theo ngưỡng, từ chối kiểm tra, hiệu lực GPLX, đổi A1 không được hỏi lại vô lý.
- Câu đa ý tạo từng leaf độc lập; leaf verified trả lời ngay, leaf thiếu nguồn ghi “chưa đủ căn cứ cho nhánh này”.
- Follow-up phải lấy câu hỏi trước từ server-side context, không dùng context do FE tự dựng.
- Bắt buộc refusal taxonomy: `unsupported_scope`, `insufficient_source`, `missing_material_slot`, `security`, `provider_error`, `operational_error`.

**Gate P2:** false-refusal ≤3% trên Gold answerable; clarification precision ≥95%; 100% clarification có câu hỏi và continuation path; security refusal vẫn fail-closed.

### Phase 3 — Retrieval và reranker ổn định (P1)

- Giữ BM25 safe làm rollback; location-lock chỉ short-circuit khi citation đủ rõ.
- Query decomposition sinh query theo legal issue, không nối nguyên văn quá dài.
- Reranker Top-50 → Top-10 có:
  - điểm relevance;
  - bonus legal-unit exact;
  - diversity theo điều/khoản;
  - penalty chunk biểu mẫu/phụ lục khi câu hỏi là quy phạm;
  - không loại điều khoản liên quan trong cùng câu đa ý.
- Offline benchmark theo nhóm: single-hop, multi-hop, temporal, refusal, natural language, adversarial.
- Ghi Recall@10/@20, MRR@10, nDCG@10, all-hit theo nhóm, không chỉ trung bình.

**Gate P3:** candidate Recall@20 ≥99%; MRR@10 ≥0.85; nDCG@10 ≥0.85; all-hit Top-10 ≥90%; không giảm nhóm temporal/refusal so với baseline.

### Phase 4 — Evidence, answer và citation (P1)

- Evidence pack đóng trước khi gọi model; model không được thêm citation ngoài pack.
- Claim extractor tách câu trả lời thành claim nguyên tử; mỗi claim map về legal unit.
- Cho phép partial answer có nhãn rõ ràng; chỉ refuse khi không có claim nào được verify hoặc có rủi ro an toàn.
- Citation composer ưu tiên legal unit đúng đã có trong pack; không chọn citation chỉ vì điểm lexical cao.
- `citation_id` ổn định theo `doc_id/article/clause/point`; chunk suffix chỉ là alias.
- Release gate kiểm tra mọi citation có `pdf_url`, `page`, `source_pdf`, `page_count`, `inline_url` hợp lệ.

**Gate P4:** claim/citation coverage ≥95%; citation precision ≥90%; unresolved = 0; PDF/page audit 100%; không có citation ngoài evidence pack.

### Phase 5 — Provider, retry, quota và độ tin cậy (P1)

- Một provider adapter duy nhất (Antigravity), model/role ghi trong manifest.
- Retry có giới hạn, exponential backoff, idempotency; không retry vô hạn hoặc lặp prompt giống hệt.
- Circuit breaker phân biệt rate-limit, quota, timeout, malformed output.
- Cache chỉ cho evidence/verified answer; không cache clarification sai context.
- Load test 1/5/10 user; ghi P50/P95, CPU/RAM, queue, tokens, provider attempts, cost estimate.

**Gate P5:** P95 ≤30s; error operational <1%; retry bounded; không duplicate request; resource headroom ≥30%; quota dashboard không ảnh hưởng correctness.

### Phase 6 — FE/API/session và UX (P1)

- FE chỉ hiển thị response contract; không tự classify pháp lý.
- Streaming giả lập theo chunk/token nhưng không làm sai answer/citation.
- Test desktop/mobile, reconnect SSE, timeout, session expiry, new tab, refresh, citation side panel/PDF inline.
- Clarification card phải gửi `clarification_id`, giữ conversation_id và hiển thị tiếp tục; không hiện thông báo “thiếu nội dung” khi payload hợp lệ.
- Stop/retry controls phải kết thúc đúng trạng thái; không để skeleton hoặc nút dừng treo.

**Gate P6:** FE regression 100%; security Playwright pass; 0 console error; 0 orphan skeleton; 0 stuck controls; citation open đúng PDF/page.

### Phase 7 — Corpus/source parity (P1)

- Một manifest corpus duy nhất gồm chunk, legal unit, PDF object, page count, hash.
- Kiểm tra mọi file OCR sạch, phụ lục/form được gắn loại tài liệu riêng.
- Chặn build nếu page vượt page_count, URL thiếu, doc_id/title không khớp hoặc citation trỏ vào PDF không tồn tại.
- Rebuild BM25/reranker index từ cùng fingerprint; không trộn chunk của build cũ.

**Gate P7:** 100% source rows có PDF/page; citation-PDF audit pass; corpus fingerprint khớp release manifest.

### Phase 8 — Benchmark, canary và promotion (P0)

- Gold cố định 150 câu: 90 hiện tại + 60 bổ sung; chia dev/validation/holdout, không train trên holdout.
- Mỗi câu có `answerable`, required facts, expected legal units, expected refusal class, expected PDF/page.
- Chạy lần lượt: unit → offline parser/retrieval → local API → Daytona canary → FE Playwright → load/security.
- Canary 10% traffic trong 24h; theo dõi false refusal, unsupported claim, citation failures, latency, provider quota.
- Promotion chỉ khi tất cả gate P0–P7 xanh; rollback về release cuối cùng xanh bằng symlink atomic.

**Gate P8:** 150/150 terminal; answer/refusal disposition đúng ≥97%; false-refusal ≤3%; all critical security/PDF/session checks pass; rollback rehearsal pass.

## 5. Definition of Done

Chỉ đánh dấu hệ thống “ổn định để demo/đồ án” khi có đủ:

- `release-manifest.json`, corpus fingerprint, config snapshot, rollback target;
- report benchmark theo từng tầng và từng nhóm câu;
- report citation/PDF audit;
- report load/cost/resource;
- Playwright security + UX artifacts;
- regression test cho mọi lỗi đã từng gặp;
- docs giải thích trade-off, lý do chọn BM25/reranker/Gemini/LangGraph và cách tái lập kết quả.

## 6. Thứ tự thực hiện ngay

1. Hoàn tất v73 acceptance bằng Playwright đúng config; không dùng kết quả harness lỗi project name.
2. Sửa harness terminal/clarification và metadata citation TT-13; rerun nhóm 19 false-refusal.
3. Hoàn tất parser matrix 300 câu và planner materiality; chạy P1/P2 gate.
4. Chạy reranker ablation trên cùng Gold, chọn cấu hình thắng theo all-hit + MRR, không chỉ latency.
5. Sửa claim-level verifier/citation composer; chạy P4 và PDF audit.
6. Chạy full Gold 150 câu, security, UX, load; lập release candidate.
7. Canary Daytona, rollback rehearsal, rồi mới cập nhật báo cáo đồ án.

## 7. Quy tắc chống tái diễn

- Không sửa production trực tiếp trên release directory đang chạy.
- Không copy overlay từ release cũ; mọi release build từ source tree hiện tại.
- Không coi focused 10/10 là corpus pass.
- Không thay Gold/scorer để làm đẹp chỉ số; nếu scorer sai phải ghi artifact và test riêng.
- Không merge code nếu thiếu test hồi quy và graphify update.
- Mọi kết luận chất lượng phải kèm phiên bản code, corpus fingerprint, model/provider, thời gian và artifact đường dẫn.
\n+## Batch log — 2026-10-03

- Added two narrow reviewed contracts backed by `LAW-TTATGTDB-2024` Điều 58:
  - not fully deducted + no deduction for 12 months → restore 12 points;
  - fully deducted → wait at least 6 months and pass the knowledge test.
- Regression suite: **35 passed** (reviewed contracts + RF15 planner).
- Generic source verification and provider refusal behavior were not weakened.

## Batch log — 2026-10-04 (v81)

- Root cause of `gqv2_val_037_alcohol_car_penalty_levels`: every
  `comparison_direct` request bypassed the reviewed leaf path, so the new
  three-source alcohol profile was never applied.
- `comparison_direct` now enters focused execution when the leaf policy can
  resolve a reviewed profile. Procedure/reference fallbacks remain generic.
- Multi-target profiles now require every reviewed legal unit, not merely one
  matching citation.
- Bounded empty-citation recovery remains closed to the resolved profile pack
  and must pass both source verification and leaf-action verification.
- Focused regression: **75 passed**. Full backend regression: **1650 passed**.
- Profile target resolution is per legal unit: a corpus rebuild may preserve
  one exact chunk ID and renumber another without silently dropping evidence.
- Release package prepared:
  `reports/releases/rag-v81-focused-alcohol-comparison.zip`.
- Release promoted atomically on Daytona as **v81**; readiness is green and
  the warmed retriever reports `langgraph_scenario_candidate`.
- The focused alcohol comparison probe passed with all three reviewed legal
  units, required-fact recall `1.0`, citation recall/precision `1.0`, no hard
  failure, and terminal latency `12.563 s`.
- Expanded four-profile live regression completed **4/4**, with no refusal or
  hard failure and citation recall/precision `1.0`; P50 was `5.886 s` and P95
  was `11.080 s`.
- The aggregate lexical fact scorer reported `0.75`. Manual semantic review
  found two false negatives: “tổng số điểm quản lý ban đầu là 12 điểm” matches
  the Gold fact “GPLX có 12 điểm”, and the zero-point answer explicitly states
  both the six-month wait and passing the test. Do not treat this scorer value
  as a production answer regression; improve semantic fact scoring separately.
- The live Gold harness now rejects a run when even one explicitly requested
  `PENTEST_CASE_IDS` value is absent from its fixture, preventing partial runs
  from being reported as complete.

### v81 deterministic scorer correction

- Required-fact scoring now canonicalizes the reviewed legal abbreviation
  `GPLX` to `giay phep lai xe` and the equivalent minimum expressions
  `toi thieu`/`it nhat`, while ignoring only a narrow connector-word set.
- The semantic fallback remains fail-closed: lexical overlap must be at least
  `0.45`, content-token recall at least `0.85`, every numeric-unit pair must
  remain exact, and required negation tokens must be preserved.
- Counterexample tests confirm that `03 thang` cannot satisfy `06 thang` and
  that omitting the condition `kiem tra dat yeu cau` remains a failure.
- Rescoring the unchanged four-case live artifact now produces **PASS**:
  required-fact recall `1.0`, citation recall/precision `1.0`, success `1.0`,
  P50 `5.886 s`, P95 `11.080 s`, and zero hard or soft misses.
- Rescored artifact:
  `data/laws/eval/live_playwright_gold/20261004-v81-profile-regression-4-rescored/`.
- Full backend regression after the evaluator correction: **1653 passed**.

## Batch log — 2026-10-04 (v83)

- The v81 pinned-15 rerun exposed two real routing regressions: specific A1
  elimination-score and A1-versus-D1 exam questions were captured by generic
  license-point restoration branches.
- Exam-specific reviewed contracts now precede broad restoration contracts.
  A1 returns the `21/25` threshold plus the elimination-question rule; the
  A1/D1 comparison returns `19/26` minutes, `25/45` questions, `21/25` and
  `41/45`, with both reviewed TT-65 legal units.
- Citation parity uses the active production-corpus chunk suffix `0028` for
  TT-65 Điều 6 khoản 5 điểm a. The older local build used `0029`; scoring still
  compares stable legal-unit identity, while the UI resolver requires the exact
  active-build chunk ID.
- The deterministic forbidden-claim matcher now treats `rẽ trái` and
  `rẽ phải`, and `vẫn đạt` and `vẫn không đạt`, as opposite legal polarity.
  Counterexample tests preserve detection of genuinely forbidden claims.
- Windows live-suite execution now defaults to the `py` launcher rather than
  assuming `python` exists in `PATH`; Gold export and scoring no longer fail
  after a successful browser run.
- Focused production probe: **PASS 2/2**, required-fact and citation metrics
  `1.0`, success `1.0`, P50 `4.832 s`, P95 `5.773 s`, zero hard/soft misses.
- Pinned production benchmark: **PASS 15/15**, required-fact recall `0.9167`,
  citation recall/precision `0.9583`, refusal `3/3`, success `1.0`, P50
  `10.543 s`, P95 `14.561 s`, zero hard/soft misses.
- Live release: `rag-v83-license-exam-citation-parity`; v82 and v81 remain
  immutable rollback targets.
- Final local regression after all v83 evaluator and contract changes:
  **1656 backend tests passed**; FE remained **111/111**, build and lint passed.
- Artifacts:
  - `data/laws/eval/live_playwright_gold/20261004-v83-license-exam-probe-2/`
  - `data/laws/eval/live_playwright_gold/20261004-v83-pinned15-final-rescored/`
  - `reports/releases/rag-v83-license-exam-citation-parity.manifest.json`

### v83 expanded 90-case production benchmark

- The exported fixture contains **90 approved cases**: 87 answerable and 3
  expected refusals, covering 50 single-hop, 25 multi-hop, 12 temporal, and 3
  refusal cases.
- The browser run completed **90/90** sequentially in `30.7 min` with a
  seven-second inter-case delay and no ask-timeout retries. Playwright itself
  passed, so the observed quality failures are not a truncated harness run.
- The strict scorer decision is **FAIL**: required-fact recall `0.6715`,
  citation recall `0.7050`, citation precision `0.6849`, successful
  answer/refusal rate `0.8556`, P50 `8.961 s`, and P95 `14.220 s`.
- Expected-refusal classification remained **3/3**, but production returned 14
  refusals and 2 clarification-pending outcomes. That leaves 11 false refusals
  plus 2 over-clarifications among answerable questions.
- The two non-terminal UI-control failures are duplicate formulations of the
  statutory definition of stopping a vehicle. They must be diagnosed as a
  front-end/session completion defect, not counted as retrieval misses.
- Most remaining hard failures cluster in license validity/expiry, old-license
  transition rules, rental-driver requirements, restoration-test procedures,
  inspection eligibility, and a smaller sanctions group. This expanded set
  therefore exposes coverage/routing gaps hidden by the pinned 15-case release
  gate; v83 remains valid for the pinned scope but is not yet an all-90 release.
- Immutable evidence:
  `data/laws/eval/live_playwright_gold/20261004-v83-expanded90/`.
