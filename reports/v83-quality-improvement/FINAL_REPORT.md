# Kết quả vòng cải thiện v83 → v89 — 2026-10-04

Follow-up riêng: [semantic coverage shadow experiment](semantic-shadow-result-2026-10-04.md).
Đã triển khai và đo; có cải thiện evidence trên một ca khó nhưng draft vẫn chưa
ổn định, không promote. Các chỉ số full90 bên dưới không thay đổi.

**Vòng thử nghiệm đã hoàn tất. Toàn kế hoạch chưa đạt nghiệm thu.** V89 không
được promote làm release ổn định; live đã rollback về
`rag-v83-license-exam-citation-parity`. V83 cũng chưa đạt target expanded90,
chỉ là fallback pinned đã dùng trước vòng thử nghiệm.

## So sánh cùng evaluator v4, cùng 90 câu

| Chỉ số | v83 | v89 | Target |
|---|---:|---:|---:|
| Required-fact recall (heuristic) | 68,30% | 75,19% | ≥85% |
| Citation recall (legal-unit ID) | 70,50% | 76,25% | ≥90% |
| Citation precision | 68,49% | 74,56% | ≥85% |
| Completed answer / đúng status refusal | 85,56% | 92,22% | ≥95% |
| Answerable bị từ chối | 11 | 7 | ≤2 |
| Over-clarification | 2 | 0 | 0 |
| Expected refusal | 3/3 | 3/3 | 3/3 |
| Hard-failure reasons | 26 | 18 | 0 |
| P50 | 8,961s | 8,562s | theo dõi |
| P95 | 14,220s | 13,188s | ≤15s |

V89: 80 completed +10 refused, không request thiếu terminal; 90/90 case duy nhất,
đúng fixture/nhãn. Playwright chạy liên tục 37,5 phút, delay12s. Bảng dùng scorer
cùng revision; điểm v83 gốc67,15%/29 reasons và score v3 giữ nguyên ở artifact cũ.
Đây là so sánh quan sát, không phải thí nghiệm ngẫu nhiên/kiểm soát latency.

## Các kiểm tra đã xanh

- BE source full regression1718/1718; sửa reporting nhỏ sau đó có test riêng.
- FE111/111, lint và build pass.
- Security guest live v89:53/53 check, không check fail; positive controls,
  Origin/CORS, CSRF, guest/device/tab/session isolation, ownership, body limit,
  error leak và cleanup chỉ dữ liệu test. Không suy ra JWT/SameSite browser
  hay full prompt-injection safety từ suite này.
- Viewer20/20 citation trên6 tài liệu; ba mẫu mobile pass.
- Audit returned citation/PDF của full90:93 citation resolve,8 PDF đọc được,
  không lỗi metadata/page/inline response. Đây không phải audit mọi trang của
  mọi PDF trong corpus và không chứng minh đủ citation cho từng ý trả lời.
- Functional Playwright2/2: một UI test mocked API +một reload guest thật.

## Lỗi còn lại và điều đã biết

- Audit36 case có hard/soft quality miss:29 completed cần đối chiếu facts/
  citation,7 refusal cần private draft/evidence trace. Không gán root cause
  chính xác khi chỉ có reason code, không có draft bị chặn.
- Trong7 refusal:6 có `legal_candidate_number_unsupported`,1 có
  `legal_candidate_polarity_unsupported`. Không thể từ đó kết luận cả7 draft
  đều đúng hoặc nên bỏ guard.
- Counterexample offline cho thấy số thứ tự `1.` có thể bị coi là số pháp lý;
  cần phân biệt presentation/reference/quantity, kèm test số phạt/ngưỡng bịa.
- Câu đa ý/đa vai trò vẫn có thể lấy một nguồn gần đúng cho cả hai ý; lexical
  splitting/ranking và prompt bổ sung không giải quyết tổng quát completeness.
- Có evaluator false positives về predicate hết/mất hiệu lực và04/4 kW.
  Đã sửa bằng test đúng/sai, không hạ threshold; số sai trong required fact
  không còn tự pass nhờ word overlap. Scorer vẫn heuristic, không phải chứng
  nhận legal accuracy hay semantic citation support.
- Một Gold ghi nhầm khoản2 thay vì khoản1 Điều50 ND168. Correction versioned
  pending human review, không sửa Gold gốc. Advisory rescore của full90 không
  đổi aggregate vì case đó bị refuse; không dùng correction để tự nghiệm thu.

## Token, cache và giới hạn đo

-8 warm-cache /82 cache=false; P95 quan sát5,361s /13,188s. Cache=false không
  phải phép đo cold-cache có kiểm soát; local tests/viewer chạy song song một
  phần, pinned15 overlap đầu lượt đo.
-66 record uncached có token usage dương: input185.352, output19.686,
  total234.839 theo API. Total không bằng input+output; thought field báo0,
  không tự suy diễn phần chênh. Không coi usage0/null là zero cost.
- Usage chỉ là trường generation đã quan sát, không phải ledger mọi intake/
  retry/provider call. Chi phí tiền, quota% và CPU/RAM/load chưa đo đầy đủ.
- Không suy MRR/nDCG/candidate recall từ final evidence IDs. Holdout, hội thoại
  nhiều lượt và tổng quát tiếng lóng cũng chưa được chứng minh bằng Gold này.

## Tiến độ so với plan

| Phần | Trạng thái |
|---|---|
| P0 | Inventory/evaluator audit có artifact; semantic calibration và review các root cause còn mở |
| P1 | Fix/verify UI completion, viewer và smoke xong trong phạm vi test đã ghi |
| P2 | Routing fixes triển khai/thử nghiệm; refusal giảm nhưng chưa đạt target |
| P3 | Answer-facet ranking/retrieval/decomposition đã thử; chưa đạt coverage |
| P4 | Provenance/number guard sửa và test; completeness theo từng ý chưa xong |
| P5 | Full90/security/citation audit xong; quality gate FAIL, load/dialogue/session/cost chưa nghiệm thu |

## Hướng tiếp theo đã chuẩn bị

Chuyển sang thử nghiệm bounded semantic evidence coverage: input-only plan
theo vai trò/ý hỏi → retrieval từng ý trong budget chung → support spans chính
xác → generation/repair tối đa1 lần → deterministic guards +judge được hiệu
chuẩn. Không bỏ an toàn, không nhét Gold IDs, không mở retry vô hạn. Giữ shadow
cho đến khi có matched baseline/holdout/repeats và các gate còn lại đạt.

Plan: `docs/06-campaigns/semantic-coverage-verifier-experiment-2026-10-04.md`.
Chưa có semantic assessor được tích hợp vào live; không đánh dấu bước này done.

## Artifacts

- Raw/final score: `data/laws/eval/live_playwright_gold/20261004-v89-expanded90/`.
- Same-scorer baseline: `reports/v83-quality-improvement/baseline-evaluator-v4/`.
- Comparison +SHA256: `v89-final/campaign-comparison.json`.
- Full quality inventory: `v89-final-audit/failure-audit.jsonl` và `.md`.
- Security: `v89-guest-security/guest-security-results.json`.
- Source/PDF: `v89-final-pdf/citation-pdf-audit.json` và `.md`.
- Journey: `docs/09-thesis-demo/quality-experiment-log-2026-10-04.md`.
- Selected source/docs/reports sync sang `C:/PROJECT/GP-thesis-release-clean-v1`;
  không copy secret, model cache hoặc browser trace chứa session data.
- Tại chính snapshot sạch, test evaluator/gate/reporting58/58 pass; full suite
  snapshot chưa rerun. Graphify AST đã cập nhật;9 fileSQL bị bỏ qua vì thiếu
  tree_sitter_sql, nên graph không thay thế việc kiểm tra database trực tiếp.
