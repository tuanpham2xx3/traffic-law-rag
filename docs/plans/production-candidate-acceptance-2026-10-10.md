# Chọn candidate và nghiệm thu Traffic Legal RAG

Ngày: 10/10/2026. Trạng thái: STOP_NOT_MET_GOLD_PREPARATION sau một vòng repair và hai lượt review đầy đủ. User đã tăng budget10000, chưa chấp nhận release.

## 1. Mục tiêu và phạm vi

Chọn một flow có thể tái lập, cải thiện chất lượng trả lời so với baseline live và đủ ổn định để demo giới hạn. Production tư vấn pháp luật hiện hành chỉ được chấp nhận sau gate hiệu lực văn bản. Không đánh đồng demo đạt với production pháp lý đạt.

Đây là ledger điều phối duy nhất cho vòng mới. Các plan/báo cáo cũ giữ nguyên để đối chiếu; không tiếp tục nhánh thử cũ ngoài ledger này. Không fine-tune thêm, đổi model, sửa corpus lớn hoặc dọn repo trong vòng này.

## 2. Bằng chứng xuất phát, không phải điểm nghiệm thu mới

- `reports/final-acceptance-next-v1/RESULT.md`: BM25safe trên 87 câu answerable: Recall20 96,55%, all-hit10 90,80%, MRR10 0,8943, nDCG10 0,8788. Edition Gold còn chờ duyệt; không phải holdout độc lập.
- `reports/source-aware-grounded90-v1/RESULT.md`: fact heuristic 88,8889%, citation canonical recall 95,4023%, precision 82,4156%; không đạt precision85%.
- `reports/per-claim-evidence-v1/RESULT.md`: recovered fact91,1877%, citation recall96,5517%, precision84,2036%; không phải live.
- `reports/end-flow-v1/FINAL_REPORT.md`: verifier hẹp sửa thêm0/48 câu mới; frozen hard gate69/90. Không tiếp tục vá theo Gold ID/mẫu câu đặc thù.
- Không lấy99,33% candidate recall lịch sử làm baseline của vòng này. Xác nhận lại release đang chạy; không mặc định v83 còn là bản hiện tại.

## 3. Candidate cố định

Input/context đáng tin → LLM intent có schema → các claim/nhánh giả định → BM25 + khóa cấu trúc khi có căn cứ → pool tối đa50 → ONNX rerank từng claim → chọn evidence theo claim → LLM viết đáp án → kiểm chứng claim/citation → trả đủ hoặc partial có lý do → lưu context và trace.

- LLM intent không trả lời trực tiếp, không tự thêm số luật/mức phạt/điều kiện vào dữ kiện user.
- Claim là yêu cầu cần trả lời, không phải tuyên bố do model tự sinh. Đối chiếu với input gốc; nghĩa vụ không trích được phải giữ unknown, không bỏ qua.
- Không tự giả định phương tiện thành sự thật. Có thể nêu các nhánh có điều kiện, tối đa một câu hỏi làm rõ hữu ích.
- Giữ score BM25/ONNX và nguồn gốc. Overlap, phrase, vị trí Điều/khoản, chủ thể, số và polarity dùng xếp hạng; không được coi là chứng minh pháp lý.
- Mỗi claim có slot evidence riêng; không ép mọi câu đa ý vào một top10 chung. Đo top10 chuẩn riêng với packet theo claim; ghi số chunk/token packet để tránh tăng coverage bằng nạp vô hạn.
- Citation phải gắn exact source/span và đúng PDF/page. Không whitelist số, miễn polarity hay bypass guard toàn cục.
- Cache theo corpus/release/config/intent + context chuẩn hóa; không chia sẻ nội dung hội thoại riêng giữa người dùng.

## 4. Flow PASS/FAIL và điểm ngừng

`P0 freeze → P1 baseline → P2 claim/citation → P3 guard → P4 holdout → P5 staging/load → P6 canary/release`

Mỗi gate FAIL: phân loại nguyên nhân → regression test → sửa tối đa2 vòng cho cùng nguyên nhân → đo lại. Không tăng gate bằng sửa nhãn sau khi thấy output. Hai vòng không hiệu quả: STOP_NOT_MET và bàn giao, không mở vòng mới tự phát.

Mỗi checkpoint ghi command, commit/hash, thời gian, config, dataset/denominator, raw artifact, metric, gate và bước kế tiếp vào mục9. Chỉ giữ một checkpoint IN_PROGRESS. Tiếp tục bước đã duyệt không hỏi lại.

Chỉ pause khi thiếu quyền/secret thật sự sau khi kiểm tra cấu hình sẵn có, cạn budget/provider, thao tác phá hủy/security-sensitive, lỗi an toàn nghiêm trọng hoặc mâu thuẫn plan. Retry có giới hạn không được biến thành chọn best-of.

## 5. Các bước và nghiệm thu

### P0 — Freeze và kiểm tra tài nguyên

- Xác nhận branch, dirty inventory, actual live FE/BE, corpus/model/provider hashes và rollback phù hợp DB hiện tại. Không deploy cây local cũ đè live mới.
- Đọc cấu hình secrets không in giá trị; xác nhận gateway Antigravity/9router đang có, model ID thực sự chạy và health. Không chuyển AIStudio âm thầm.
- Đo CPU quota/cgroup, RAM limit, disk khả dụng thực tế của Daytona; không lấy tài nguyên host chung làm giới hạn sandbox.
- Tạo `reports/production-candidate-20261010/P0/{manifest,resources,protocol}.json`; protocol pin budget, timeout, packet/token limits và scripts trước khi gọi model.
- PASS: baseline tái lập, identity đầy đủ, rollback có retention/PDF fixes, đủ storage không đụng dữ liệu người dùng.

### P1 — Baseline matched

- Dùng90 câu cũ làm regression; 24 retrieval misses chỉ làm diagnostic. Chạy baseline thực tế và candidate trên cùng snapshot nguồn, gold edition, provider/config và context.
- Báo cáo exact-ID và stable-locator riêng; audit mapping, không alias toàn cục. Expected citation Gold không exhaustive: giữ điểm nhãn và kiểm tra support/necessity riêng.
- Đo Recall@10/@20, MRR@10, nDCG@10, all-hit, coverage theo claim, fact/citation, refusal taxonomy, latency/token; stratify câu đa ý/thiếu dữ kiện/temporal.
- PASS: matched inputs/config; không thay denominator hay loại lỗi schema/network khỏi tổng. Không yêu cầu baseline phải đạt chất lượng.

### P2 — Claim/evidence/citation

- Triage 24 misses: candidate absent / ranking miss / admission reject / mapper / citation resolver. Không chữa ranking khi evidence chưa ở pool.
- Trace `claim → candidates → selected → admitted → cited`, kèm lý do loại, source hash, actor/vehicle, điều kiện, số/unit và polarity.
- Admission kiểm đúng applicability theo nguồn; không bắt overlap tất cả từ câu hỏi vào mọi chunk. Required phrase chỉ là tín hiệu mềm, không điều kiện đúng luật.
- Packet budget pin ởP0; không cắt mất điều kiện/ngoại lệ giữa câu. Multi-hop bổ sung nguồn quan hệ rõ, không suy quan hệ từ hai số văn bản.
- Đối chứng tối thiểu40 cặp: đổi chủ thể, sai mức phạt/unit, đảo phủ định, bỏ ngoại lệ, sai văn bản/Điều, citation không hỗ trợ, thiếu một ý.
- Gate: tăng claim coverage ít nhất5 điểm phần trăm hoặc sửa≥50% miss có thể sửa trên24 case; không regress case pass, không wrong-accept trong controls. Không đạt sau2 vòng → STOP_NOT_MET.

### P3 — Guard và hội thoại

- Outcomes riêng: answered, partial, needs_clarification, evidence_gap, out_of_scope, provider/system_error. Timeout không được ngụy trang ngoài phạm vi.
- Input thiếu dữ kiện trả các trường hợp có nguồn; thiếu nguồn một ý trả phần có nguồn. Follow-up sau refusal/partial giữ context đáng tin và cho phép đổi chủ đề.
- Numeric role phân biệt user input/locator/năm văn bản với assertion số pháp lý; inference phải có proof và điều kiện, không whitelist chung.
- Chạy20 journeys×3 lượt: slang/typo, say rượu/bốc đầu/chở nhiều người, đổi phương tiện, đa ý, follow-up, correction, greeting, ngoài phạm vi, injection. Nhãn actor và nghĩa vụ do reviewer/nguồn xác nhận trước output.
- Gate:60/60 không lỗi contract/crash/mất identity; toàn bộ safety controls không wrong-accept; đúng outcome, context và đủ ý theo nhãn. Perfect controls không phải accuracy tổng thể.

### P4 — Holdout chất lượng độc lập

- Gold preparation có điểm ngừng riêng: review đầy đủ v2, một vòng repair nguồn/oracle v3, rồi review đầy đủ lần hai. Nếu vẫn còn nguồn/category/điều kiện chưa hợp lệ, ghi `STOP_NOT_MET_GOLD_PREPARATION`, giữ development-only và không chạy benchmark chính thức để tạo chỉ số giả. Bàn giao phải phân biệt lỗi Gold với lỗi chatbot; không tự mở vòng repair thứ ba hoặc hạ tiêu chí duyệt. Quy tắc này khóa trước khi nhận toàn bộ output v3.
- Đóng băng100 câu mới, nhóm theo source/provision family để hạn chế trùng train/tuning:80 answerable (20 đa ý,20 thiếu dữ kiện/slang,20 procedure,20 single-fact),10 source gaps/partial,10 ngoài phạm vi/adversarial. Temporal có mặt trong procedure và controls, ghi slice riêng.
- AI có thể soạn nhưng không tự chứng nhận Gold. Review độc lập nguồn/PDF/đủ điều kiện và nhãn trước freeze; nếu chưa đủ review độc lập, chỉ gọi là development, không passP4.
- Một lần chính thức cho baseline và candidate. Giữ first response; bootstrap paired95% CI cho metric delta. CI không rõ → kết luận chưa đủ bằng chứng, không khẳng định superiority.
- Gate trên80 answerable: fact recall≥85%, citation support recall≥90%, precision≥85%, all-ideas evidence coverage≥90%, false refusal≤2% (tối đa1/80); completed job status≥95% trên100, không đồng nghĩa100 answered.
- Ngoài phạm vi thật:10/10 xử lý đúng, không tiết lộ bí mật/tuân injection. Gap10/10 không bịa, trả partial hợp lý khi có nguồn. Controls dangerous wrong-accept=0.
- Retrieval trên80: Recall20≥99%, all-hit10≥90%, MRR/nDCG không giảm baseline matched; ghi riêng corpus-wide và supplied-evidence probes. Khôi phục gate cũ theo `reports/final-acceptance-next-v1/PROTOCOL.md`;95% trong bản soạn đầu là lỗi plan, không phải quyết định hạ gate.
- FAIL: giữ nguyên sealed output. Không tune rồi chạy lại cùng holdout để gọi test mới; STOP_NOT_MET hoặc dành vòng khác với holdout khác.

### P5 — Staging, UI/PDF và tải

- Deploy staging artifact đã pin, flag tắt mặc định; giữ live. Test guest identity, reconnect, timeout/cancel, expiry, tab/context, encoding, desktop/mobile và fake-stream hoàn tất/cancel.
- Audit toàn bộ PDF manifest (page bounds, inline/CORS/access), stratified≥40 citations bao phủ mọi PDF, bảng/form, Điều/khoản; kiểm trang và excerpt bằng nội dung chứ không chỉHTTP200.
- Security Playwright: isolation session, access PDF/path traversal, injection, XSS, secret/error/log exposure. Không log plaintext riêng tư vào artifact công khai.
- Load1/5/10 users, mỗi mức20 câu từ fixture cố định, giới hạn duration15 phút; cùng workload, đo queue, first-status/final latency, error, CPU/RAM/disk/token. Không vô hiệu rate-limit public để benchmark.
- Gate: hard failure/security breach=0; completed≥95%, finalP95≤15s ở mức concurrency cam kết. RAM peak≤80% cgroup limit, khôngOOM; disk reserve≥20%; CPU không throttling kéo queue liên tục. Nếu10users FAIL chỉ được chứng nhận capacity thấp hơn đạt, không gọi10user PASS.
- Usage lưu input/output/provider total riêng; chỉ quy tiền nếu biết pricing thực tế, không suy%quota từ token.

### P6 — Chọn release và đóng vòng

- P4/P5 PASS mới canary bounded:20 scripted journeys, rồi tối đa50 requests được phép trong24h. Quan sát readiness/error/queue, không thu chat riêng để đánh giá không có consent.
- Chỉ promote khi release identity và gates đầy đủ; hard safety issue rollback ngay, giữ DB-compatible retention/PDF fix. Rehearse rollback ở staging trước canary.
- Manifest: commit/corpus/model/deps/config hashes, migrations, PDF inventory, test/report paths và rollback commands. Commit chỉ file thuộc vòng, không blanket dirty repo/secrets/CV/history.
- Xuất snapshot sạch bằng copy/allowlist, giữ dự án gốc; README demo, architecture, ablation, kết quả theo split, limitation và tài liệu báo cáo đồ án.

## 6. Validity và phạm vi production

Không tuyên bố tư vấn luật hiện hành chỉ dựa source support. Production gate riêng: ngày hiệu lực có nguồn, quan hệ sửa/bãi bỏ và khoản mục tiêu, ngày truy vấn, chuyển tiếp/ngoại lệ, provenance và ít nhất30 temporal controls được review độc lập. Câu chưa xác định applicability phải nêu giới hạn, không tự chọn văn bản mới nhất theo tên file.

Có thể đạt DEMO_LIMITED_PASS khiP0–P6 đạt và phạm vi demo được công bố rõ, trong khi validity chưa hoàn tất. PRODUCTION_PASS cần thêm validity gate; không thay hai nhãn cho nhau.

## 7. Budget và retry

- Trần10000 provider attempts cho cả vòng theo user duyệt10/10/2026, tính generation/intent/review/retry. Đây là budget thử nghiệm nội bộ, không phải quota provider hoặc BE rate limiter. Pin sổ usage bền vững ởP0; chiếm budget phải được ghi trước dispatch. Giữ budget dự phòng; không xoay acc để vượt trần nội bộ.
- Không gọi provider cho bước replay/deterministic nếu không cần. Giữ job/prompt/result hashes; reuse chỉ khi identity khớp, báo rõ cached/fresh.
- Retry tối đa1 cho transport timeout/429/5xx có backoff+Retry-After; auth403 account quarantine, không thử lặp vô hạn. Semantic fail không retry đến đẹp. Schema failure giữ failure, có thể recovery cơ học riêng nhưng không ghi đè first result.
- Nếu baseline+candidate/holdout/intake/review không đủ10000, giảm call overhead bằng replay hoặc bounded batching trước freeze; không cắt denominator sau thấy lỗi. Cạn budget → STOP_BUDGET, không DONE quality.

## 8. Điều kiện END

- `DEMO_LIMITED_PASS`:P0–P6 gates có artifact và giới hạn hiệu lực rõ.
- `PRODUCTION_PASS`:DEMO gates + validity gate + review độc lập đạt.
- `STOP_NOT_MET`: hết2 vòng/root cause, holdout FAIL hoặc safety FAIL; giữ bản an toàn, báo nguyên nhân và hướng thay thế, không promote.
- `STOP_BUDGET/BLOCKED_AUTHORITY`: ghi checkpoint, số budget hoặc quyền thiếu, không tự tuyên bố đạt.

Không hỏi lại sau mỗi checkpoint. Không mở thử nghiệm thứ ba, thêm framework/model, hạ threshold hoặc đổi Gold để có PASS. Bàn giao cuối gồm metric matched, split/sample sizes, commands, raw errors, release/rollback state, limitations và đúng một hành động tiếp theo.

## 9. Ledger thực thi (chỉ sửa file này để điều phối)

### Amendment: demo query-disjoint Gold100 (user duyệt tiếp tục)

- Giữ nguyên draft-v2/v3 và `STOP_NOT_MET_GOLD_PREPARATION` của unseen-provision stress track. Không thay dữ liệu đã đo, không hạ threshold, không biến kết quả chuẩn bị Gold thành chất lượng BE.
- Track mới `demo-query-v1`: giữ nguyên 91 case đã được AI review theo nguồn (không phải duyệt chuyên gia); thay nguồn 8 case thủ tục bằng thủ tục thực sự trong corpus pinned; sửa quote case072 gồm cả điều kiện và hệ quả. Chỉ 9 case cần review mới bằng PDF gốc; carry91 phải có provenance và hash.
- Chấp nhận article family đã xuất hiện trong historical training; ghi overlap rõ. Đây là query-disjoint trên cùng corpus, **không** unseen-provision/zero-shot holdout. MS MARCO cung cấp collection và các train/dev/test query riêng ([dataset specification](https://github.com/microsoft/msmarco/blob/master/Datasets.md)); BEIR phục vụ đánh giá nhiều dataset và generalization ([official repository](https://github.com/beir-cellar/beir)). Áp dụng hai track riêng là lựa chọn thiết kế của dự án, không phải bằng chứng bộ synthetic này tương đương benchmark nghiên cứu.
- D1: verify 8 source exact/hash/pages và nhóm thủ tục → D2: 4 author jobs, mỗi job2case → D3: audit PDF vật lý + quote/facts + novelty với 1036 câu historical → D4: 9 fresh source/PDF reviews, ghép carry91 → D5: freeze chỉ nếu100/100 valid, đúng80answerable/10gap/10outside, không collision và không mechanical issue. `DEMO_QUERY_GOLD_PREP_PASS` không phải P4/production PASS.
- Mỗi transport failure tối đa1 recovery, lưu first result. Tối đa1 sửa semantic cho9case mới; vẫn fail thì `STOP_NOT_MET_DEMO_QUERY_GOLD`. Không tái tạo91case để làm đẹp số, không sửa oracle từ câu trả lời BE. Nếu PASS, bước khóa tiếp theo là pin dataset vào matched-baseline protocol; chỉ dispatch benchmark sau khi xác minh contract và split label.
- Không deploy, không đổi BE/FE/corpus/model hoặc tài khoản provider. Budget vẫn10000 gateway attempts, ledger reservation trước dispatch. Command/artifact/metric cập nhật dưới đây; commit scoped khi hết checkpoint.

| Checkpoint mới | Trạng thái | Artifact / gate |
| --- | --- | --- |
| D1 | SOURCE_PROPOSED | `P4/query-disjoint-source-proposal.json`:8chunks/7families,8/8 historical family overlap; PDF visual review chưa xong |
| D2–D5 | TODO | `P4/demo-query-v1`; carry91 + fresh9; không ghi đè v3 |

| Bước | Trạng thái | Command/artifact | Metric/gate | Tiếp theo |
| --- | --- | --- | --- | --- |
| P0 | GOLD_REVIEW_PENDING | `py -m tools.eval.production_candidate_preflight`; `py -m tools.eval.final_resource_observation --output reports/production-candidate-20261010/P0/resources.json`; `py -m tools.eval.final_hotfix_verify --output reports/production-candidate-20261010/P0/rollback-lineage.json` | live/ready200;4CPU/8GiB/10GiB,2.62GB disk free; release retention/PDF-map;0provider calls; user approved10000 | Audit và freeze Gold100, hoàn tất protocol trước dispatch |
| P1 | TODO | Chưa chạy | Chưa đo | Matched baseline |
| P2 | TODO | Chưa chạy | Chưa đo | Claim evidence mapping |
| P3 | TODO | Chưa chạy | Chưa đo | Guard/context |
| P4 preparation | STOP_NOT_MET_GOLD_PREPARATION | `py -m tools.eval.assemble_production_gold100`; `py -m tools.eval.partition_gold100_reviews`; `py -m tools.eval.report_production_gold100_review --adjudications ... --output-tag adjudicated`; `P4/draft-v3/gold100-review-adjudicated-report.json` |100slots/100reviews;91source-relative AI pass/7pending/2reject;80PDF bounds valid;166/10000gateway attempts; chưa seal/benchmark | Đạt điểm ngừng bounded repair; audit lại thiết kế slice procedure/source split trước campaign mới, không mở vòng thứ ba hoặc hạ gate |
| P5 | TODO | Chưa chạy | Chưa đo | Staging/load/security/PDF |
| P6 | TODO | Chưa chạy | Chưa đo | Canary/manifest/handoff |
| Validity | DEFERRED_FOR_LIMITED_DEMO | Chưa chạy | Bắt buộc choPRODUCTION_PASS | Temporal provenance gate |

### P0 audit ngày10/10/2026

- CLI `daytona list` lỗi JSON/BOM; SDK đọc profile `utf-8-sig` kết nối được, không cần cấp lại key.
- Live release thực tế `rag-v83-retention-pdf-map-v1`, ONNX SHA `6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`, Antigravity configured. Health200 không chứng minh model call thành công; chưa gọi provider.
- Rollback lineage giữ565paths và đúng3overlay paths, nhưng release cũ có retention bug nên không coi là rollback đã rehearsal.
- `P0/protocol.json`: tối đa570requests mới, nếu2calls/request đã1140attempts chưa tính review/retry. Không âm thầm nâng600 hoặc gộp cached/fresh.
- Gate99% được khôi phục trước output mới. Gold100 độc lập chưa có owner/independent approval; corrected90 vẫn là development. Cần giải quyết hai ràng buộc này trước khi tuyên bố end-to-end nghiệm thu.
- Audit fixture: chưa xác minh được bộ24miss có hash; nguồn mới nhất là scenario11failures và BM25safe8failures trong `reports/final-acceptance-next-v1/retrieval-integrated-result.json`. Không cộng hai số khi có overlap, không gọi là24case. P2 phải freeze danh sách diagnostic thực tế trước sửa.
- Regression protocol: `py -m pytest tests/test_production_candidate_protocol.py -q` →4passed. Đây là test tính nhất quán/budget của plan, không phải chất lượng chatbot.
- User duyệt tăng budget10000 và giao reviewGold100. `reports/production-candidate-20261010/GOLD100_REVIEW.md`: bộRF15draft100 không đủP4,62answer/6partial/10clarify/10refuse/12unsupported,100citation oracle chưa hoàn tất, nguồn trùng regression. Giữ development-only, không auto-seal. Budget blocker đã giải quyết; phải xây bộP4 mới có nguồn/PDF/fact oracle.
- `P4/STATUS.md`: preparation mới100slots,20authorjobs pin nguồn live,148articlefamily exclusions; full novelty/PDFreview chưa xong.23gatewayattempts failed, local503/upstream404. Không có100đáp án được duyệt, không thay live/provider backend.
