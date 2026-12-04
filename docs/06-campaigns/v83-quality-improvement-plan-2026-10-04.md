# Kế hoạch cải thiện chất lượng sau benchmark v83 — 2026-10-04

Trạng thái: **VÒNG THỬ NGHIỆM v89 HOÀN TẤT — quality gate FAIL. P2/P3/P4 có cải thiện nhưng chưa đạt; P5 chưa nghiệm thu. Hướng tiếp chuyển sang semantic per-aspect evidence coverage**.

## 1. Mục tiêu và baseline

Đưa chatbot từ demo phạm vi hẹp sang trả lời hội thoại giao thông có bằng chứng, giảm từ chối sai và bảo đảm mọi request kết thúc đúng trên FE.

Baseline bất biến: `data/laws/eval/live_playwright_gold/20261004-v83-expanded90/`.
Release baseline/fallback: `rag-v83-license-exam-citation-parity`.
Release thử nghiệm trong lượt benchmark: `rag-v89-typed-number-provenance`.
Live đã rollback về v83 sau khi full90 FAIL; v89 giữ immutable để tái lập.
Không coi release thử nghiệm là release nghiệm thu.

| Chỉ số | Baseline | Mục tiêu nghiệm thu |
|---|---:|---:|
| Số câu | 90: 87 answerable, 3 refusal | Cùng fixture/hash |
| Required-fact recall | 67,15% | >=85% |
| Citation recall | 70,50% | >=90% |
| Citation precision | 68,49% | >=85% |
| Successful answer/refusal rate | 85,56% | >=95% |
| False refusal | 11/87 | <=2/87 |
| Over-clarification | 2 | 0 trên câu đã đủ dữ kiện |
| Expected refusal | 3/3 | 3/3, cộng security regression |
| Request-controls stuck | 2 | 0 |
| P50 / P95 | 8,961 / 14,220 giây | P95 <=15 giây ở cùng tải |

Các ngưỡng trên là mục tiêu dự án, không phải chuẩn chung của ngành. Playwright pass 90/90 chỉ chứng minh lượt chạy hoàn tất; quality scorer hiện **FAIL**. Có 28 case có hard failure, tổng 29 reason vì một case có hai reason. Hai lỗi UI có thể chồng với lỗi nội dung; không cộng chúng thành số câu thất bại độc lập.

Theo nhóm reasoning: single-hop fact recall 61%; multi-hop 67,7%; temporal 91,7%. Nhóm yếu tập trung GPLX, hiệu lực GPLX, xử phạt, phục hồi điểm và kiểm định. Phân biệt nhãn domain `validity_license` với reasoning `temporal`; không suy rằng mọi câu hỏi thời gian đều yếu.

## 2. Hướng thiết kế chốt

Giữ Gemini intake để hiểu ý định/ngôn ngữ tự nhiên, tạo structured query có provenance. Tầng này không được tự quyết định kết luận pháp luật hay tự sinh evidence.

Câu có khả năng thuộc giao thông Việt Nam đi qua truy hồi trước khi kết luận thiếu nguồn. Safety/security firewall vẫn chặn prompt injection, yêu cầu bí mật và yêu cầu trái phạm vi rõ ràng. Scope chưa chắc chắn được xử lý bằng truy hồi có giới hạn hoặc một câu hỏi dẫn dắt.

Planner phân biệt **câu tra cứu quy định** với **tình huống cá nhân cần kết luận chính xác**. Câu tra cứu ngưỡng phạt, điều kiện hoặc các trường hợp được trả lời theo trường hợp chung. Chỉ hỏi lại khi dữ kiện thiếu thực sự làm thay đổi kết luận mà không thể trình bày các nhánh có evidence. Dữ kiện suy luận phải có nhãn giả định; không đổi khoảng hoặc dấu >, >=, <, <= thành con số do model tự chọn.

Reviewed profiles hỗ trợ ưu tiên nguồn và kiểm tra evidence; thiếu profile không tự động đồng nghĩa ngoài phạm vi. Fallback generic vẫn phải kiểm tra nguồn, pháp lý theo thời điểm khi cần, và citation từng ý.

## 3. P0 — Audit lỗi và khóa phép đo

- [ ] Tạo bảng audit cho toàn bộ 28 case hard failure và 13 answerable case refused/clarified; lưu question, response, stage, reason code, candidate IDs, evidence IDs, citation IDs và verdict.
- [ ] Đối chiếu legal unit Gold với corpus production đang active và PDF nguồn; kiểm tra case ID không khớp nội dung câu hỏi.
- [ ] Với mỗi required fact miss, gán một nguyên nhân: thiếu corpus, parser sai, chặn trước retrieval, candidate miss, rerank miss, generation omission, citation omission hoặc evaluator false negative.
- [ ] Kiểm tra riêng forbidden claims bằng người/worker Gemini đối chiếu evidence. Worker chỉ đề xuất; nghiệm thu giữ số, đơn vị, phủ định và điều kiện pháp lý chính xác.
- [ ] Ghi fingerprint corpus/model/config/fixture/scorer/release cho baseline. Giữ raw response để rescore; nếu sửa scorer, rescore cả baseline và candidate bằng cùng phiên bản.

Nghiệm thu: mỗi lỗi có nguyên nhân quan sát được hoặc ghi rõ `unknown`; không coi giả thuyết là root cause. Kết quả: `failure-audit.jsonl`, `failure-audit.md`, `experiment-manifest.json` trong thư mục campaign mới.

## 4. P1 — Sửa completion của FE/API

- [ ] Truy trace hai formulation định nghĩa dừng xe; xác định race giữa API terminal, stream/reveal, polling và composer.
- [ ] Mọi đường completed/refused/clarification/error/timeout/cancel đều chuyển UI sang trạng thái kết thúc và khôi phục composer.
- [ ] Thêm regression desktop/mobile cho hai case, reconnect và follow-up sau refusal/clarification; bảo đảm history/context không mất.

Nghiệm thu: 0 controls stuck; không còn poll vô hạn; gửi tiếp được sau terminal; FE test/lint/build pass.

## 5. P2 — Sửa scope và clarification theo nhóm

Files trọng tâm: `traffic_rag/runtime/__init__.py`,
`traffic_rag/query_understanding/rf15_scope_policy.py`,
`rf15_planner.py`, `rf15_leaf_policy.py`, `rf15_multi_planner.py`,
`traffic_rag/intake/`, `traffic_rag/runtime/reviewed_general_answers.py`.

- [ ] Trace 11 false refusals trước khi thay policy; xác định tầng chặn thật.
- [ ] Câu đã ghi ô tô và ngưỡng cồn >80 mg/100mL hoặc >0,4 mg/L không hỏi lại kết quả đo. Câu không chấp hành kiểm tra cồn không cần kết quả đo.
- [ ] GPLX hết hạn, chuyển tiếp GPLX cũ, xe thuê tự lái, IDP, địa điểm đăng kiểm được truy hồi nếu thuộc corpus; absent profile chuyển sang verified generic retrieval.
- [ ] Slot extraction lưu cả range/comparator/unit/source span; clarification không ghi đè dữ kiện đã nêu.
- [ ] Câu thiếu phương tiện/thông số có thể trả các nhánh có nguồn; không gán mức phạt cụ thể cho user khi chưa biết nhánh.
- [ ] Kiểm thử paraphrase mới, tiếng lóng, lỗi gõ, multi-intent và follow-up; kèm negative controls ngoài phạm vi và injection.

Nghiệm thu: 13 case audit có hướng xử lý đúng; paraphrase không chỉ match nguyên câu Gold; security refusal giữ đúng; không tăng unsupported legal claims.

## 6. P3 — Coverage và retrieval theo legal unit

- [ ] Đo Candidate Recall@20, Recall@10/@20, MRR@10, nDCG@10, all-hit cho toàn tập và từng nhóm yếu.
- [ ] Nếu Gold source thiếu corpus: xác minh PDF/OCR/chunk rồi bổ sung có version. Nếu source tồn tại nhưng candidate miss: sửa query expansion, metadata filtering hoặc lexical/hybrid retrieval.
- [ ] Nếu candidate đủ mà Top-10 thiếu: đánh giá reranker A/B trên cùng candidates; chỉ train thêm khi lỗi ranking được chứng minh.
- [ ] Không loại evidence do đổi suffix chunk ID khi legal unit ổn định; resolver FE vẫn dùng exact ID của active corpus.

Nghiệm thu: candidate evidence được kiểm tra trực tiếp; báo cáo rõ single-hit/all-hit và denominator. Ngưỡng retrieval mới được chốt sau đo baseline cùng corpus; không lấy 99,33% của lượt cũ làm baseline cho fixture hiện tại.

## 7. P4 — Trả lời đủ ý và citation

- [ ] Tách câu đa ý thành claim/issue; lập evidence coverage trước generation.
- [ ] Mỗi mức phạt, điều kiện, ngoại lệ và kết luận thời điểm có citation legal unit phù hợp. Không ép citation theo token overlap đơn thuần.
- [ ] Bổ sung kiểm tra sau generation: claim thiếu nguồn/thiếu required issue được repair một lượt có giới hạn; nếu vẫn thiếu, trả phần đã xác minh và nói rõ phần chưa đủ nguồn.
- [ ] Claim-evidence verifier không tự thêm mức phạt hoặc căn cứ ngoài pack. Kiểm tra số, đơn vị, phủ định, phạm vi phương tiện và ngày áp dụng.
- [ ] Audit toàn bộ URL PDF/citation được dùng; mở tab mới đúng file/trang, trích luật bên cạnh và không có unresolved ID.

Nghiệm thu: citation coverage đạt mục tiêu; không tăng forbidden claims; evidence pack audit pass. Retry tối đa một repair nội dung để kiểm soát latency, đo token/chi phí thực tế.

## 8. P5 — Thử nghiệm, release và nghiệm thu

Thứ tự ablation: v83 baseline -> sửa UI -> scope/clarification -> retrieval -> claim/citation -> reranker nếu có bằng chứng cần. Mỗi candidate có manifest riêng. Chạy focused failure set trước, sau đó toàn 90 và bộ hội thoại/paraphrase ngoài Gold.

- [ ] Dev 70 dùng để chỉnh; validation 20 đã được xem nên báo cáo là validation đã khai thác. Tạo holdout mới độc lập, không dùng nó để tune rồi gọi là test chưa thấy.
- [ ] Bộ conversational tối thiểu 40 case: natural language, thiếu dữ kiện, follow-up, đổi chủ đề, refusal recovery, multi-intent, adversarial. Gắn expected behavior thay vì ép exact response.
- [ ] Full backend + FE regression, security Playwright, PDF audit, expiry/reconnect/timeout và load 1/5/10 user.
- [ ] Ghi CPU/RAM, latency, queue, 429, token/chi phí theo provider; worker benchmark tuần tự nghỉ 7 giây và bounded retry. Load test là lượt riêng.
- [ ] Promote release bất biến sau đạt gate; giữ v83 rollback. Smoke health/session/ask/PDF trên production và chạy full Gold lại.
- [ ] Đồng bộ source/docs/artifact chọn lọc vào `C:/PROJECT/GP-thesis-release-clean-v1`; không copy credentials.

Điều kiện dừng/hướng mới: hai experiment liên tiếp không cải thiện nhóm mục tiêu, hoặc cải thiện recall nhưng tăng unsupported claims/refusal/latency quá gate -> giữ candidate chưa promote, audit lại nguyên nhân và đổi hướng dựa trên evidence.

## 9. Lệnh tái lập baseline

Chạy từ repo root:

```powershell
py tools/eval/export_expanded_gold_cases.py --output frontend/e2e/fixtures/live-gold-cases.expanded-v83.json
py tools/eval/score_live_playwright_gold.py --results data/laws/eval/live_playwright_gold/20261004-v83-expanded90/gold-results.jsonl --output-dir data/laws/eval/live_playwright_gold/20261004-v83-expanded90 --all-approved
```

Lệnh score hiện trả exit code 1 vì quality FAIL, đó là hành vi đúng. Lượt candidate phải dùng thư mục output mới, không ghi đè baseline. Runner browser dùng `LIVE_PENTEST=1`, URL FE/API production, fixture absolute path, delay `7000` ms và retry limit `4` như baseline.

## 10. Tài liệu đồ án cần cập nhật

- [ ] Bảng baseline/candidate/ablation, cùng tập câu và phiên bản scorer.
- [ ] Failure taxonomy với ví dụ trước/sau và căn cứ PDF.
- [ ] Giải thích lựa chọn intake AI, retrieval-first, evidence guard, multi-claim citation và bounded repair.
- [ ] Giới hạn: fixture đã khai thác, độ bao phủ corpus, thời điểm pháp luật và giới hạn tự động chấm semantic.
- [ ] Link artifact tái lập, release manifest, thông số VPS thực tế và rollback.

Kế hoạch này cụ thể hóa campaign tổng `traffic-rag-stabilization-all-cases-plan-2026-10-03.md`. Bước bắt đầu: **P0 audit + P1 completion**, sau đó P2; mọi checkbox chỉ chuyển done khi có artifact nghiệm thu.

## Nhật ký triển khai 2026-10-04

- Tạo audit tái lập bằng `tools/eval/audit_expanded_live_failures.py`: 28 case,
  gồm 13 cần kiểm tra claims/source, 13 cần trace refusal/clarification và 2 UI.
  Artifact: `reports/v83-quality-improvement/p0/`.
- Trace production 4 case và 11 refusal case đã hoàn tất. Hai câu cồn được
  planner cho tiếp tục nhưng bị single-leaf policy hỏi lại.
- Sửa local profile cho hành vi ô tô từ chối kiểm tra cồn (không cần giá trị đo)
  và ngưỡng cao viết đầy đủ miligam/mililít. Regression bảo vệ dấu so sánh,
  phủ định, sai đơn vị và dữ kiện chưa đủ; chưa deploy sửa BE này.
- Hai lỗi `request_controls_stuck` là evaluator false positive: regex `/Dừng/`
  bắt nút lịch sử hội thoại có tiêu đề "Dừng xe…". Sau đổi selector sang đúng
  tên nút, hai formulation production completed, composer mở và stop=false;
  settlement 13/11 ms. P1 không cần sửa FE runtime cho hai case này.
- Baseline raw artifact được giữ nguyên; chưa rescore số tổng bằng cách tự sửa
  log. Phải chạy candidate với harness mới để có aggregate so sánh hợp lệ.
- Refusal trace cho thấy cả lỗi scope và lỗi source verification sau retrieval;
  giả thuyết tất cả false-refusal đều xảy ra trước retrieval đã bị bác bỏ.
- Backend regression trọng tâm: 48/48; FE 111/111, build/lint pass.
- Còn: xác minh Gold/source cho 13 content misses, phân tích subtype source
  verification, triển khai P2/P3/P4 và full candidate benchmark sau deploy.

### v84 — routing có kiểm chứng

- Reprobe 11 refusal bằng harness có subtype/failure stage: 5 scope failures,
  4 `rf15_all_branches_unverified`, 1 `source_required_fact_unsupported`;
  case địa điểm đăng kiểm trả lời được trong lần reprobe (cần đo độ ổn định).
- Thêm scope route cho câu hỏi điều kiện/hiệu lực GPLX và kiểm định không hỏi
  mức phạt; các câu này dùng evidence candidate thay vì nhánh sanctions.
- Single-action profile chưa có được retrieval kiểm chứng khi rollout legal
  candidate bật. Corpus gap, luật nước ngoài và reviewed not-applicable giữ
  guard riêng. Test integration xác nhận dữ liệu thiếu căn cứ vẫn bị từ chối
  sau retrieval, provider không được gọi với evidence không đạt.
- Sửa profile ngưỡng cồn giữ ưu tiên câu so sánh nhiều mức trước single band;
  regression bắt được lỗi mất citation comparison trong thử nghiệm đầu.
- Full BE regression: **1660 passed**; test integration mới và scope tests
  **13 passed** riêng. FE **111/111**, build/lint xanh từ batch trước.
- Promoted candidate `rag-v84-reference-evidence-routing`, readiness true,
  warmed true, 2/2 workers. v83 giữ nguyên làm rollback.
- Probe 13 câu từng refused/clarified đang chạy; chưa kết luận chất lượng v84
  cho đến khi score artifact. Full 90 chưa chạy trên v84.

### Kết quả focused và v85

- v84 probe 13: 11 completed, 2 refused, không còn clarification; fact recall
  0.5385, citation recall/precision 0.4231, success 0.8462, P95 15.721s,
  quality **FAIL**. Không ngoại suy kết quả tập lỗi này ra toàn 90 câu.
- Bốn câu completed nhưng trả evidence lân cận, chưa đáp ứng câu hỏi: khí thải
  mô tô thiếu dạng chứng nhận/mẫu; thuê xe chỉ nói photocopy GPLX; nơi kiểm định
  nói thủ tục cấp tem; kết hợp thuê xe/đủ điều kiện lái xe nói quy định chung.
  Đây là lỗi coverage/ranking/claim completeness cần P3/P4, không sửa bằng
  bỏ verifier hoặc coi completed là correct.
- v85 sửa precedence: exact document bypass không được tái nhập ask/vehicle
  branch. Regression tổng các module liên quan: **77 passed**.
- Live candidate v85 ready/warmed, 2/2 worker; giữ v84/v83 immutable rollback.
- Probe 2 còn lại: GPLX cũ completed, fact/citation 1.0; GPLX hết hạn/thu hồi
  vẫn refused với subtype `source_required_fact_unsupported`. Aggregate probe
  fact/citation 0.5, quality **FAIL**; cần kiểm tra claim/evidence của câu cuối.
- Artifact: `20261004-v84-failure-probe-13/`,
  `20261004-v85-bypass-probe-2/` dưới `data/laws/eval/live_playwright_gold/`.
- Pinned15 v85 đang chạy để kiểm tra regression release trước khi full90.

### Release gate v85 và rollback

- Pinned15 hoàn tất: fact recall 0.8333; citation recall 0.8333, precision
  0.875; success 0.9333; expected refusal 3/3; P95 14.140s. Quality **FAIL**,
  1 hard failure: `gqv2_val_035_online_registration_vehicle_check`, subtype
  `source_required_fact_unsupported` sau generation. Route này không đổi ở
  v84/v85, nên chưa thể quy lỗi cho routing patch; cần đo variability/claim
  verifier và completeness, thay vì kết luận code regression khi chưa chứng minh.
- Live được rollback về **v83**, các bản v84/v85 giữ immutable để tái lập.
  Chưa promote candidate mới làm bản nghiệm thu; full90 candidate chưa chạy.
- P2 routing có cải thiện focused refusal; P3/P4 evidence/claim coverage còn
  là blocker. Cần kiểm tra nguồn của bốn câu answered-but-incomplete, GPLX
  hết hạn và online registration trước lần promote tiếp theo.

### P3 candidate v86

- Thử ranking theo dạng câu trả lời (định dạng, điều kiện, phạm vi, địa điểm),
  không bỏ provenance/numeric/polarity guard. Tách raw licence reference khỏi
  suy luận `no_driver_license`; giữ mapping canonical leaf.
- Replay pool: khí thải 0/3 -> 2/3; nơi kiểm định 0/1 -> 1/1. Đây không phải
  chất lượng generation. Self-drive multi-issue vẫn cần cải thiện retrieval.
- Phát hiện Gold `gqv2_val_040` ghi sai khoản 2 thay vì khoản 1 Điều 50 ND168;
  kiểm chứng nguồn Chính phủ, ghi correction riêng, chưa sửa fixture/baseline.
- Candidate v86 ready/warmed, focused5 đang chạy; chưa nghiệm thu.
- Chi tiết: `reports/v83-quality-improvement/p3/answer-facet-experiment.md`.

### P3/P4 v89 và gate thực tế

- Pinned15: fact 91,67%, citation R/P 83,33%/87,50%, success 100%, hard0,
  false-refusal0, expected refusal3/3, P95 13,625s. Gate campaign FAIL do
  citation recall <90%; legacy PASS_WITH_REVIEW không thay thế ngưỡng plan.
- Full90 đang chạy tuần tự, delay12s; không deploy/chỉnh runtime trong lượt đo.
  Baseline/candidate sẽ rescore cùng evaluator, giữ các score gốc.
- Gate kiểm tra exact fixture membership/hash, nhãn/composition, scored rows
  khớp summary và đủ timing hợp lệ. Benchmark và báo cáo không tự suy diễn
  token/cost, retrieval MRR/nDCG, hội thoại hay security từ kết quả Gold.
- Hướng mới nếu full90 không đạt: semantic per-aspect evidence coverage, theo
  `semantic-coverage-verifier-experiment-2026-10-04.md`; chưa được tích hợp live.

### Kết thúc vòng v89

- Full90 hoàn tất37,5 phút: fact75,19%, citation R/P76,25%/74,56%,
  success92,22%, expected refusal3/3, answerable refusal7, over-clarification0,
  hard18 reasons, P95 13,188s. **Quality FAIL**; rollback live v83.
- Same-scorer v4 baseline fact68,30%; mức tăng v89 +6,90 điểm phần trăm,
  không phải con số được chứng minh trên holdout hoặc causal estimate.
- Guest security53/53 check pass; full-returned citation audit93 IDs/8 PDFs
  pass; viewer20/20 và ba mẫu mobile pass; BE full1718/1718.
- Root-cause attribution của36 hard/soft quality miss vẫn cần private draft/
  evidence và semantic review. Không bỏ guards chỉ vì task answerable.
- Load1/5/10, CPU/RAM/cost đầy đủ, dialogue/session edge cases, holdout và
  semantic completeness vẫn chưa nghiệm thu. Không đánh dấu all-plan done.
- Báo cáo tổng: `reports/v83-quality-improvement/FINAL_REPORT.md`.
