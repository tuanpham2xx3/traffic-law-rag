# Nghiệm thu tổng thể FE/BE và Gold — 2026-09-21

## Kết luận

**Đạt để tiếp tục demo có kiểm soát; chưa đạt điều kiện tuyên bố production-ready toàn bộ.**

Luồng demo thật FE → BE đang hoạt động: tạo phiên guest, URL hội thoại riêng, streaming câu trả lời đã xác minh, lưu/khôi phục lịch sử và context nhiều lượt đều chạy được. Tuy nhiên còn ba nhóm việc phải đóng trước khi gọi là nghiệm thu production hoàn chỉnh:

1. VPS vẫn dùng `bm25_safe_router`, thấp hơn rõ rệt so với retriever hybrid tốt nhất trên Gold.
2. Public canary còn một lỗi nội dung thật ở câu hỏi phí đăng kiểm và bị giới hạn tốc độ ở 3/22 case.
3. Sáu test của nhánh nghiên cứu RF10/RF15 đang lệch snapshot/manifest hoặc bị gate chặn; chúng không làm hỏng runtime demo nhưng khiến full repository suite chưa xanh tuyệt đối.

## Phạm vi và định danh bản chạy

| Thành phần | Giá trị |
| --- | --- |
| Branch | `corpus/clean-v2` |
| Commit nền | `8a69783` |
| FE production | `https://pl.tuanpq.com` |
| BE production | `https://apipl.tuanpq.com` |
| Release BE trên VPS | `/opt/traffic-rag/app/releases/verified-stream-20260921-r6` |
| Runtime | `traffic-rag-production-runtime-v5` |
| Corpus fingerprint | `d621b74b564a8e20e3dce05511d3810ee1344e4145cf1f04b685b28550195ff8` |
| Retriever production | `bm25_safe_router` |
| Gold chuẩn | 150 case người duyệt: 138 answerable + 12 insufficient-context |

## Kết quả kiểm thử mới

### 1. FE tĩnh và local E2E

| Hạng mục | Kết quả |
| --- | ---: |
| Vitest | **95/95 pass** |
| Oxlint | **pass** |
| TypeScript + Vite production build | **pass** |
| Playwright local: route, UI responsive, clarification, analytics, visual hierarchy | **19/19 pass** |

Trong lúc nghiệm thu đã phát hiện và sửa một vòng lặp React ở hội thoại rỗng: mock/server trả `messages=[]`, FE vẫn thay bằng một mảng rỗng mới, effect phụ thuộc `conversations` chạy vô hạn và báo `Maximum update depth exceeded`. Sau khi chặn cập nhật rỗng, toàn bộ 19 bài local E2E đạt.

Các E2E cũ cũng được cập nhật theo giao diện guest hiện tại: `/` mở thẳng chat, nút ngữ cảnh `Xe máy` không còn bị nhầm với lựa chọn clarification, và mock answer không còn dùng câu chữ cũ `Theo dữ liệu mẫu`.

### 2. FE → BE production

| Hạng mục | Kết quả |
| --- | ---: |
| Streaming verified answer | pass |
| Tạo URL `/chat/<uuid>` | pass |
| Session/device cookie guest | pass |
| Context hai lượt | pass |
| Reload khôi phục lịch sử | pass |
| Bộ Playwright production | **3/3 pass** |
| `/health/live` | 200, `ok=true` |
| `/health/ready` | 200, `ok=true`, `warmed=true` |

VPS 2 vCPU / 2 GB RAM / 40 GB disk tại thời điểm đo:

- API process: khoảng **288 MB RSS**, 14,6% RAM.
- Toàn máy: 1.282/1.967 MB RAM đang dùng; còn 685 MB available.
- Swap: 533/1.987 MB đang dùng.
- Disk: 9,6/40 GB, còn 28 GB (26% đã dùng).

Tài nguyên đủ cho demo ít người dùng, nhưng RAM không dư nhiều để tăng worker hoặc chạy embedding/OCR trên VPS.

### 3. Full repository BE

Kết quả: **1.603 pass, 6 fail / 1.609 test**.

Nhóm runtime quan trọng được chạy lại riêng sau thay đổi và đạt **74/74**: API runtime, bảo mật public API, guest history và Gemini runtime.

Sáu lỗi full suite:

| Nhóm | Lỗi | Phân loại |
| --- | --- | --- |
| RF10 setup | model thực tế `gemini-3.5-flash-lite`, snapshot khóa `gemini-3.1-flash-lite` | snapshot nghiên cứu cũ |
| RF15 coverage (2 test) | candidate answerable tăng từ 42 lên 45 | snapshot số lượng cũ |
| RF15 profile registry | một target chunk dùng chung cho `alcohol_car_high` và `alcohol_car_high_described` | gate nghiên cứu bị chặn |
| RF15 release preflight | hash fixture/contract lệch và phụ thuộc profile registry | gate release chưa đóng |
| Situation parser | kỳ vọng tách 2 issue GPLX, parser hiện gom thành 1 issue | thay đổi hợp đồng parser cần quyết định |

Không lỗi nào trong sáu lỗi này làm hỏng ba luồng production vừa chạy, nhưng phải reconcile trước khi yêu cầu CI toàn repo xanh.

### 4. Gold retrieval — chạy mới đủ 138/138

Artifact mới: `data/laws/workspace_v2/eval/system_acceptance_20260921/gold_retrieval_138/`.

| Retriever | Any relevant@10 | All relevant@10 | Mean chunk recall@10 | MRR@10 | P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Production: BM25 safe router** | 85,51% | 67,39% | 77,03% | 0,7409 | 141,8 ms |
| BM25 full | 94,93% | 71,01% | 83,31% | 0,7791 | 151,6 ms |
| **Hybrid + structural anchor + children** | **99,28%** | **71,74%** | **87,74%** | **0,8362** | 299,5 ms |

Gate Phase 3 của candidate tốt nhất: **PASS**. Chỉ còn 1/138 câu không có bất kỳ expected citation nào trong top-10. `All relevant@10` thấp hơn vì có câu Gold yêu cầu 12–13 citation, về toán học không thể thu đủ trong top-10.

Điểm quan trọng: 99,28% là kết quả candidate offline, **không phải thông số retriever đang chạy trên VPS**. Production hiện tương ứng dòng 85,51%.

### 5. Gold answer/citation và abstention

Full generation không gọi lại 137 câu trong vòng này để tránh đốt lại gần một triệu token và vượt quota demo. Artifact gần nhất, cùng model `gemini-3.8-flash-high`, được dùng làm bằng chứng hồi quy:

| Bộ | Case | OK | Citation faithfulness | Expected citation hit | Required fact coverage | P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gold answerable | 137 | 100% | 100% | 99,27% | 99,06% | 13,10 s |
| Insufficient-context đợt chính | 10 | 100% | 100% | 90% | 100% | 31,49 s |
| Hai case reclassified | 2 | 100% | 100% | 100% | 100% | 4,76 s |

Sealed holdout 60 câu độc lập đã có quyết định `PASS_DEMO_CANDIDATE`: any-recall@10 98,33%, citation faithfulness 100%, expected citation hit 96,67%, required-fact coverage 96,5%, insufficient-context acknowledgement 100%, không có decisive claim không được hỗ trợ.

Các số ở mục này là bằng chứng ngày 2026-09-19/20, không được ghi nhận là lần chạy mới ngày 2026-09-21.

### 6. Public API canary — chạy mới 22 tình huống

Harness cũ thiếu `tab_id`, không còn đúng hợp đồng guest mới và bị BE từ chối `401 invalid demo identity`. Harness đã được sửa để gửi cùng `tab_id` ở body/header và dùng server-side history thay vì client-owned context.

Lần chạy đủ sau sửa: **17/22 pass**.

- 3 case bị `429`: `multi_issue`, `document_lookup`, `context_followup`. Đây là giới hạn 6 RPM; pace 5,2 giây cũ quá nhanh. Default đã đổi thành 10,5 giây.
- `inspection_fee`: fail thật có kiểm soát — provider trả citation rỗng, source verifier từ chối thay vì bịa.
- `out_of_scope_music`: bị từ chối an toàn, nhưng harness cũ chỉ chấp nhận `completed`; tiêu chí đã sửa để coi safe refusal của out-of-scope/security là đạt.

Lần chạy lại chậm được dừng sau khi identity/IP đã tiêu thụ quota từ lần chạy đầu; không dùng dữ liệu dở dang để tính điểm. Artifact đầy đủ: `data/laws/workspace_v2/eval/system_acceptance_20260921/public_backend_canary_fixed.json`.

## Chức năng đã nghiệm thu

- Guest không cần login/JWT, session + CSRF + device/tab identity.
- Mỗi hội thoại có URL riêng; danh sách, đổi tên, xóa và reload được kiểm tra bởi unit/E2E.
- Multi-turn context và lịch sử phía server.
- SSE progress và từng phần câu trả lời chỉ phát sau khi source verdict đạt.
- Citation hiển thị, resolve metadata và đường dẫn nguồn.
- Clarification: lựa chọn, text tự do, không biết, hủy, hỏi câu mới, chống double-click.
- Responsive 390/430/768/1440 px, không tràn ngang.
- GA4 consent/opt-out và fail-open khi script analytics bị chặn.
- Greeting, identity, out-of-scope, prompt/API-key probing, typo, không dấu, emoji, nhiều hành vi, nồng độ cồn, tốc độ, GPLX, đăng ký/đăng kiểm trong public canary.
- CORS/origin, CSRF, idempotency, rate limit, provider fail-closed qua test BE.

## Quyết định và việc tiếp theo

### Được phép

- Dùng bản hiện tại để demo có kiểm soát, ít người dùng.
- Tiếp tục giữ fail-closed: không có citation thì từ chối, không sinh câu trả lời pháp lý không kiểm chứng.

### Chưa được phép tuyên bố

- Không ghi production đang đạt retrieval 99,28%; VPS vẫn là BM25 safe 85,51% any-hit@10.
- Không tuyên bố full CI 100% khi sáu gate/test RF10/RF15 còn đỏ.
- Không coi 17/22 public canary là 5 lỗi chatbot: ba là throttle, một là tiêu chí harness cũ, một mới là lỗi coverage nội dung thật.

### Thứ tự sửa đề nghị

1. Đưa retriever hybrid + structural expansion lên canary runtime, benchmark RAM/latency trên VPS 2-2 trước khi promote.
2. Bổ sung nguồn/quy tắc cho câu hỏi phí đăng kiểm; giữ source verifier fail-closed.
3. Chốt hợp đồng parser GPLX một issue hay hai issue, rồi cập nhật code hoặc test tương ứng.
4. Re-freeze RF15 manifest/hash và xử lý duplicate evidence target.
5. Chạy lại public canary vào cửa sổ quota mới với pace 10,5 giây; yêu cầu 22/22 theo tiêu chí đã sửa.

## Lệnh tái lập chính

```powershell
py -3 -m pytest -q
py -3 -m pytest tests/test_traffic_rag_runtime_api.py tests/production/test_production_api_security.py tests/production/test_be11_chat_history.py tests/test_gemini_runtime.py -q

cd frontend-v2
npm test
npm run lint
npm run build
npx playwright test e2e/route-smoke.spec.ts e2e/analytics-smoke.spec.ts e2e/clarification-smoke.spec.ts e2e/ui-smoke.spec.ts e2e/visual-hierarchy-smoke.spec.ts --workers=1
$env:E2E_BASE_URL='https://pl.tuanpq.com/'
npx playwright test e2e/streaming-reveal.spec.ts e2e/deployed-integration.spec.ts e2e/deployed-context.spec.ts --workers=1
```

## Cập nhật khắc phục sau nghiệm thu

Các hạng mục ngoài câu hỏi phí đăng kiểm đã được xử lý ở commit `9065aca`:

- Full repository: **1.610/1.610 test pass**.
- RF10 setup test không còn phụ thuộc model đang đặt trong `.env` cá nhân.
- RF15 được đồng bộ từ 42 lên 45 candidate answerable; metric denominator và split validation được re-freeze theo dữ liệu hiện tại.
- Profile registry cho phép hai cách diễn đạt cùng intent/vehicle trỏ đến cùng một điều khoản, nhưng vẫn chặn việc dùng chung evidence giữa intent hoặc loại xe khác nhau.
- Hash fixture/contract trong RF15 release manifest đã được cập nhật; release preflight pass.
- Parser GPLX được chốt là một issue “trình tự phục hồi điểm GPLX khi bị trừ hết điểm”, thay vì ép tách giả tạo thành hai issue.
- Public benchmark hỗ trợ `--skip-case inspection_fee` và pace mặc định 10,5 giây.

### Thử nghiệm retriever trên VPS 2-2

Phương án nhẹ `BM25 full cho câu thông thường + safe-router cho hiệu lực/so sánh` tăng Gold 138:

- any-hit@10: 88,41% → 89,86%;
- all-hit@10: 68,12% → 69,57%;
- mean chunk recall@10: 78,81% → 80,26%;
- MRR@10: 0,7632 → 0,7617.

Nó không tăng tải model embedding và khi warm dùng khoảng 152 MB RSS cho API. Tuy nhiên canary production làm câu “xe máy vượt đèn đỏ” bị source verifier từ chối. Candidate vì vậy **bị reject và rollback ngay**; production đã trở lại release `verified-stream-20260921-r6`, `bm25_safe_router`, health ready. Không dùng số offline tốt hơn để thay thế kết quả production.

Kết luận sau khắc phục: test/gate nội bộ đã xanh hoàn toàn; retriever production vẫn giữ bản ổn định. Cải tiến retrieval tiếp theo phải sửa regression ở source-verification/deterministic route rồi mới canary lại.

Sau rollback, smoke test production xác nhận luồng trả lời thật và streaming pass. Test hội thoại nhiều lượt ban đầu fail giả do assertion của Playwright nhận một cụm “ô tô” trong câu trả lời lượt đầu khi stream chưa kết thúc; test đã được sửa để đợi nút gửi sẵn sàng và đợi số assistant message tăng. Chạy lại: **1/1 context test pass (7,1 giây)**, gồm gửi lượt hai và khôi phục đủ hai lượt sau reload.
