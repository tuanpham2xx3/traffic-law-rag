# Sinh bổ sung theo khoảng trống tri thức — kế hoạch lịch sử

> **Đã được thay thế:** công việc kế tiếp dùng `docs/superpowers/specs/2026-10-28-balanced-legal-reranker-dataset-design.md` và `docs/superpowers/plans/2026-10-28-balanced-legal-reranker-dataset.md`. File này chỉ giữ lịch sử và artifact cũ; không dùng topic heuristic hoặc quota bên dưới để sinh edition mới.

## Trạng thái hiện tại 2026-10-28: STOP_NOT_MET_CURRENT_POOL_CAPACITY

- Lượt sâu49 nguồn đã hoàn tất49extract/49judge:12fact,10qualifiednew và2uncertain/rejected. Không sinh câu mới trong qualification.
- Ba lượt tổng387atoms/101qualifiednew. Frozen vẫn299câu/1467negative, thiếu251để550. Fact mới chưa phải câu đạt.
- Audit raw-backed final-capacity-v2:52prioritynonveto+16backlog→trần367ứngviên kèm299baseline; kể cả bỏdedup/caps trần400<550. Một nguồn sâu cònmorepossible; không khẳng định toàncorpus đã cạn.
- Budget chung283/1600requests,5,624,824/20Mreportedtokens,0pending,0providerfail liên tiếp. Lượt sâu dùng42requests/833,923reportedtokens. Không hếtquota.
- STOP theo điều kiện sourcecapacity của plan. Không đạt550, khôngtrain/deploy, không nớiGold/split/caps. Existing68candidateintents còn cần sinh/scope/negative/semanticgates, không tính thànhaccepted.
- Muốn550 cần revision nguồn/context có capacity đủ trước khi sinh thêm. Toolprepareuniongeneration đã cótest, chưaactivate.
- Lệnh: py -X utf8 -m tools.data.run_deeper_coverage; py -X utf8 -m tools.data.audit_deeper_expansion_capacity. Evidence: ../reranker-expansion-20261028/qualification-v1/capacity-stop-checkpoint.json. Codecommit34b5b344, finalcommit xemgitlog.

### Lịch sử checkpoint nguồn2026-10-27

### Tiếp tục được người dùng giao sau checkpoint4bdd09dc — rejudge edition riêng

**Bổ sung yêu cầu2026-10-28:** người dùng chốt “tiếp cho đủ” mục tiêu550. Sau khi R4 chốt số thật, tự chuyển sang qualification/generation theo coverage trên correctedsource đã quarelations-v2, giữ caps3/chunk8/family vàGold/heldout exclusions. Không dừng chỉ vì draft nhỏ hơn550; chuẩn bị wave/budgetmanifest riêng cóước tínhđủcáccôngđoạn, chạy pilot→wave→audit đến550 hoặc STOP budget/provider/sourcecapacity đã xác minh. Rejudge1000/12M vàcampaigncũ400/6M vẫngiữtrần, khôngreset usage. WorkerAPI tổngtốiđa2 xuyêncácnhánh; offlinecapacityaudit cóthểchạysongsongR3. Khôngpromisecapacity trước kiểm; khôngloosenquote/token/scope/dedup đểnhồisố. Mục tiêu550làSilverdata audit, khôngđồngnghĩatrainready.

CheckpointR4: PASS_REJUDGE_DRAFT299câu/1467negative, original465→166quarantine; 2695semanticjobsrawPASS. Usage671requests/7,856,259reportedtokens+4interruptedunknown. Freeze `../reranker-rejudge-20261027/scope-v2/freeze-v1`, immutable. Thiếu251. Đã chuẩn bị qualification-v1 từbaselinehash thật:152jobs=60freshunused+92legacyrequal,133hints khôngkếthừanhãn. Activationbudget expansionriêng1600request/20Mreportedtokens choqualification→generation→gates,2workers/600s/2attempt/3failSTOP; oldbudgetsunchanged. Qualification upper254requests including2attempt; downstream phải preflight sauatomqualified, khôngtựtăngtrần. Nếu capacity/budgetkhôngđủ phảichốt STOP cóbằngchứng, khôngparaphrase/nớigate. Artifacts `../reranker-expansion-20261028/qualification-v1/{manifest,qualification-activation,budget,admission-gate}.json`.

Qualification152PASSraw:227atoms=77new/123covered/27uncertain,128requests/2,658,758reportedtokens. Dedup/capchỉ56slots (cần251), nên đây làthiếucapacitywave đầu, chưachứngminhtoànpoolthiếu. Tiếp113nguồn cònchưaqualification sauloại15nguồnhếtcap, `remaining-sources-v4` dùngchungbudgetcha1600/20M qua billing, khôngresetcounter. v2/v3 giữlịchsửunactivated khôngdùng. Pilot20từ56slots đãauthor/judge20/20 nhưngCodexfull20thấy16PASS/3FALSE/1NEEDS,20/20quotevisiblekhôngđủscope;4veto phảiđượcdowstreamgiữ.80%chỉđạtngưỡngmởwave,khôngphảiaccuracytoànbộ.

Incident: helperprepare gọiqualificationaudit cóghi manifestcuốn20generationdescendants làmhashđổi vàgatechặnpilot. Đãarchivebadmanifest, phục hồiexactoriginalhash0aaab280e8e1d2250d04d799d6b47f1b69aaf0858e2464e848f650d8f34afb4e (CRLFbytes), khôngđổinhãn/raw/expectedhash đểbỏgate. Helperremainingv4 dùngread-onlyverify,regressionchứngminhparentbyteskhôngđổi. Evidence `qualification-v1/manifest-recovery/`. Khônggọiauditwritertrênparentđãpin nữa.

Capacityaudit haiqualification:265/280nguồnđãrà,15hếtcap;375atoms→91qualifiednew. Cảbỏdedup/captrần299+91=390, backlogtheoprotocol299+64=363ứngviên, khôngphảiaccepted. Gate `STOP_NOT_MET_CURRENT_POOL_CAPACITY` tại final-capacity-v1 chỉápdụngfiniteextractiontốiđa4atom/nguồn, khôngchứngminhcorpusđãcạn. Vì49nguồncònmore_atoms_possible, yêu cầu“tiếpchođủ” được thực thi bằngrevisionextractsâuhơnđúng49nguồnnày, giữown384evidence,caps3/8, all465priorqueries+375factsnovelty,4pilotveto. Khôngtăngbudgetcha1600/20M. Chỉdừngtoànhướngkhi hếtfacthợplệ trongphạmviđãkiểm/khônghiệuquả cóbằngchứng hoặcbudget/providerSTOP; khôngnớiheldout/split hoặcparaphraseđể550.

Ruling: yêu cầu “làm đi” sau đề xuất mở lượt duyệt riêng cho phép thực thi revision mới; giữ budget400/6M vàsourcehold cũ nguyên vẹn. Revision `../reranker-rejudge-20261027` có trần riêng **1.000 request /12M reportedtokens**,2worker,600s/request,2attempt/packet,3providerfail liên tiếp thìSTOP. Đây là budget điều phối, không phải quota provider hay chi phí bảo đảm. Không tự tăng trần khi hết, không fake usage/response; pendingreceipts giữ reservation qua restart.

Đã đóng4mapping:3đích duy nhất chờrejudge, s500_0394 nguồn thựcĐiều47 thuộcGold→loạiTRAIN. `relations-v2` kiểm70Goldhashes,142families,61exactlinks+230lexicallinks,giữoldgroupunions vàdomainTT13road-only. Chỉ280nguồn cấu trúc/phạm vi đủ đề xuấtrejudge; chưatrainadmitted. Các conflict/unknown/foreignorigin/heldout bịexclude/quarantine, không tựchuyểntrain.

Queue thực tế354=326baseline+28mới;111/465quarantine với lýdo (97sourcegate,13priorCodexnonPASS,1Goldconflict), không coi111là111câu sai. Query/answer/facts khôngviếtlại; pair384/tokenizerv2 quotechecked, priorrecordhash vàsourceversionmới. CờscopePASS chỉSilver; khôngđèCodexveto.

Luồng tự động: R1 scope354/packetbatch3 vàrawprovenanceaudit → R2 chỉscopeadmitted dùngsourcepool280 để rejudge mapped oldnegativepairs +mining thật bổ sungtối thiểu2distinctnone/query; partial/full/uncertain khôngnegative → R3finite semantic/Goldneighbor audit giữuncertainexcluded → R4freeze draft với hashes vàđếm đạtcácgate. Mọi bước FAIL thường thì sửa/retryđúng2attempt, xongchuyểnbước; STOP nếuprovider/budget/sourceintegrity thật. Khôngsinhcâu mới/train/deploy trongrevisionnày. Nếu cuối khôngđủ550 thì báo STOP_NOT_MET_TARGET550 và coverageworkload mới, khôngnhồi/paraphrase đểđủ số. Independentvalidation/test vàbaselinecùngprotocol vẫnkhóa train.

Ruling contractfix: baseline reranker có290/354proseanswer null; đây không tự là lỗi facts. Đã dừng cấp request mới R1v1 khi thấy judge từchối chỉ vìanswerblank. Root `contract-stop.json` giữ nguyên raw/usage, khôngdùngverdictv1. Chạy R1v2 tại `reranker-rejudge-20261027/scope-v2` với prompt làm rõ proseansweroptional, query/facts/quotes vàsourcekhôngđổi. `billing.json` tính cảparent+child raw vào cùng1000/12M, khôngresetbudget hoặc bộđếmlỗiprovider. Chỉ3attempt tự ý khôngđược phép; sốattempt2 áp dụng từngpacket/promptrevision. Hợp đồngv2 phải qua packetrepresentative kiểm thủ công trước mở toànwave.

Trạng thái IN_PROGRESS phía dưới là lịch sử. Campaign này dừng đúng gate toàn vẹn nguồn: đoạn Điều45 NĐ168 bị gán Điều42, làm sai canonical family/split; đã xác minh trên Markdown nguồn và tái hiện regex hiện tại. Không sửa corpus/split đã khóa tại chỗ. Bằng chứng: `../reranker-coverage-20261026/source-integrity-hold.json`, `source-integrity-source-verification.json`, `parser-source-integrity-repro.json`, `audit-summary.json` và `REPORT.md` cùng thư mục. Không tuyên bố OCR sai nội dung hoặc đã có heldout leakage khi chưa đủ bằng chứng.

Kết quả:89 lượt sinh,87 positive sơ bộ; checkpoint lịch sử429 không còn được chứng nhận để train. Root audit giữ378 cũ bất biến, khóa87 mới, train_admitted=0. 145 test phần mềm PASS; không phải độ chính xác mô hình. 326 request/4.758.809 reported tokens, chưa hết budget nhưng không được tiêu thêm trên nguồn sai. Mục tiêu550 CHƯA ĐẠT.

### Nhánh sửa nguồn kế tiếp — điều kiện mở lại generation

**Đã tiếp tục sau yêu cầu người dùng:** parser sửa theo regression và tạo candidate-v5 tại `../reranker-source-correction-20261027/`. Bước1 (PDF Điều45 trang93) và bước2 đã có bằng chứng;58test liên quan PASS trước đối soát split. Bước3 đang đối soát mapping/content; bước4–6 chưa được coi đạt. Candidate mới không thay nguồn đang khóa, không tự kế thừa verdict/validity/split cũ. Tham chiếu `../reranker-source-correction-20261027/REPORT.md` để xem trạng thái mới nhất.

**Checkpoint cuối nhánh sửa nguồn:**203testPASS24.27s; candidate-v5contentdiagnostic72/72 bảo toàn; splitrebind chỉ làreport (341baseline giữnhóm/37quarantine). `rejudge-preflight.json` kiểm465query,461mapped/4unresolved; giữbatch3 thì baselinecần126request tối thiểu, campaigncòn74. Chốt **STOP_NOT_MET_REJUDGE_PREFLIGHT**, không gửiAPI để chạy dở rồi thiếu budget. Để mở bước5 phải: xử lý4mapping vànear-relation/split gate, chuẩn bị budget/manifest rejudge mới bao gồmpositive+1302negativepairs+dedup+retry. Không được tựnângtrần400request cũ. Proxy tokenizer reranker không phải providerbilledtokens. Nhánh sinh550 vẫnkhóa; corpus/BE/FE productionkhôngđổi.

1. Tạo edition nguồn/split mới với manifest riêng, không ghi đè baseline/corpus/split cũ. Ghi chính xác nguồn Markdown/PDF, hashes và code version; kiểm trực quan vị trí Điều45 liên quan trên PDF.
2. Sửa recognizer trên nhánh mới: dòng dẫn chiếu “Điều42, Điều43…” không thành heading; heading Điều hợp lệ vẫn nhận. Regression phải gồm dòng dẫn chiếu, page break, heading OCR, dấu chấm/phẩy và các văn bản sửa đổi. Nếu fixture vẫn sai thì sửa tiếp, chưa rebuild dữ liệu train.
3. Rebuild corpus mới; lập mapping ID/hash/article cũ→mới và rà toàn corpus các heading nghi ngờ. PASS khi không còn lỗi đã biết, không mất nội dung và citation/page/source được đối chiếu; ghi rõ phần chưa kiểm.
4. Dựng lại source-group/split theo điều thực sự và quan hệ nguồn. Đối chiếu đầy đủ Gold/heldout registry, không tự chuyển nguồn sang train. Nếu đụng Gold/heldout thì loại khỏi train và ghi tác động; nếu chưa rõ thì quarantine.
5. Rejudge dữ liệu ảnh hưởng và rà378 baseline theo scope/exception/token contract mới. Không tái sử dụng verdict chỉ vì fact text giống; kiểm query/passage384 thực tế. Wave002 chưa xong phải hoàn tất negative/semantic review từ raw hợp lệ sau khi mapping đạt.
6. Chỉ mở campaign bổ sung mới khi nguồn/split/labels PASS, manifest mới khóa, budget mới nêu rõ và có bộ validation/test độc lập. Sau đó mới xét550 và learning curve; chưa tự train/deploy.

Mỗi bước ghi command/artifact/hash/metric/gate vào ledger hiện có và tự chuyển bước khi PASS. FAIL thông thường thì sửa và chạy lại; STOP khi thiếu nguồn xác minh, mâu thuẫn split không giải được hoặc budget hết. Hold cũ chỉ được thay thế bằng quyết định có hash trỏ tới edition mới đã đạt, không được xóa để bỏ qua gate.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans hoặc superpowers:subagent-driven-development. Đọc AGENTS.md và file này trước khi làm; đánh dấu checkpoint, ghi bằng chứng rồi đi tiếp, không hỏi lại lựa chọn đã khóa.

**Ngày:** 2026-10-26. **Trạng thái:** IN_PROGRESS — cập nhật2026-10-27: P0/P1 đã khóa A328+B100; repairedpilot38/40 PASS, toàn49attemptgiữ38. Pilotfullaudit416câu/1213negative,0integrityerrors. ĐangP4wave00120câu trongbudget400request/6Mreportedtokens; chưatrain/chưađạt550. Ledger: `../reranker-coverage-20261026/progress.md`.

**Chốt nối tiếp:** mốc train đầu tiên550 câu (378 cũ +tối đa172 câu mới đạt), nếu inventory đủ nghiệp vụ;800 chỉ xem xét sau evaluation/learning curve, không tự mở trong campaign này. Thực thi P0→pilot40→wave50→audit/freeze liên tục đến PASS/STOP. Giữ trần200 câu mới/budget như cơ chế an toàn; không dùng paraphrase để lấp550.

**Điểm dừng theo chốt550:** Khi đủ550 mẫu đạt audit, khóa edition và báo phần atom còn thiếu; `PASS_TARGET550` không đồng nghĩa `PASS_COVERAGE_SCOPE_COMPLETE`. Không tự sinh lên578/800 để xóa backlog. Nếu thiếu nguồn hợp lệ hoặc hết budget thì chốt số thực và STOP_NOT_MET_TARGET550. Evaluation/training vẫn là nhánh sau.

**Goal:** Bổ sung câu train có nghiệp vụ mới và phân bố hợp lý, dựa trên khoảng trống đã kiểm chứng; không tăng số bằng paraphrase. Đưa ra bản khóa có độ phủ đo được, lý do loại và tiêu chí dừng rõ ràng.

**Architecture / Tech Stack:** Corpus nguồn khóa → inventory fact có quote và điều kiện → backlog theo split/coverage → Gemini qua9router sinh và judge bằng request tách biệt → kiểm token/nguồn/dedup/negative → Codex đối soát → edition bất biến. Python/JSONL, tokenizer v2 pair384, công cụ audit hiện có. Không train/deploy hoặc sửa runtime trong plan này.

**Spec:** Yêu cầu “sinh thêm để có độ rải đầy đủ”; hợp đồng dữ liệu trong AGENTS.md. File này là **plan chủ đạo của nhánh sinh bổ sung**, các plan cũ chỉ là lịch sử. Evidence baseline: `coverage-plan-baseline-20261026.json`, `semantic-audit-v1/REPORT.md`, `semantic-audit-v1/frozen-summary.json`, `eval-capacity.json`.

## 1. Dữ kiện đầu vào và định nghĩa độ phủ

| Đã xác minh | Số thực |
|---|---:|
| Bộ giữ hiện tại |378 câu Silver /1.098 negative|
| Positive chunk đã dùng |280|
| Article families của 378 câu |123|
| Pool train qua bộ lọc cấu trúc cũ, gồm3 short additions |334 chunk /127 families|
| Chunk trong pool cũ chưa làm positive |54|
| Nhóm nguồn train / validation / test đã khóa |124 /21 /21|
| Nhóm bị block bởi Gold inventory cũ |100|
| Corpus tổng |5.612 chunk /20 doc_id|

123/124 families trong báo cáo trước là mẫu số **bộ498 đầu vào**, không phải127 families của pool cấu trúc lớn hơn và không phải toàn bộ luật. Bốn family trong pool cũ chưa có câu giữ: ND165 Điều67, ND166 Điều22, ND238 Điều18, ND241 Điều22. Chưa xác nhận cả bốn đều có nghiệp vụ người dùng cần hỏi hoặc đủ context; không ép sinh để lấp số điều.

20 doc_id không đồng nghĩa20 PDF: bản chia phần và alias phải quy về canonical PDF/source hash. Chưa dùng số file làm % kiến thức đã phủ.

**Đơn vị coverage là fact/intent có nghĩa**, ví dụ `(quy tắc, chủ thể/phương tiện, hành vi/thủ tục, điều kiện/ngưỡng, ngoại lệ, kết quả, phiên bản nguồn)`. Một cách diễn đạt khác hoặc một chunk alias không tạo đơn vị mới. Số nguồn/điều/PDF chỉ là các trục thống kê phụ.

Chỉ tính mẫu số là atom đã được rà, thuộc split train và đủ căn cứ trong passage runtime. Đồng thời công bố số atom/source chưa rà, bị block, không đủ context, bảng placeholder hoặc ngoài phạm vi để không làm đẹp tỷ lệ bằng cách bỏ mẫu số. **Không tuyên bố phủ toàn corpus nếu inventory chưa rà hết corpus.**

## 2. Các quyết định đã khóa

- Chọn **sinh theo coverage gap**. Không sinh ngẫu nhiên500 câu và không chia đều số câu theo số PDF. 378 câu hiện có và mọi raw/manifest cũ giữ nguyên.
- Chạy pilot40 slot fact mới, rồi wave50 slot. **500 câu đạt tổng** là checkpoint dự kiến, không phải quota phải lấp. Có thể thử bổ sung100–200 câu khác nghiệp vụ trong campaign này nếu inventory có đủ nguồn. Không có căn cứ gọi500/1.000/2.000 là tối ưu trước learning curve.
- Nếu inventory chỉ có70 atom mới thì chỉ đặt70 slot; nếu còn hơn200 atom sau campaign thì báo còn thiếu và STOP_NOT_MET cho yêu cầu full coverage, không tuyên bố đã đủ hoặc mở campaign vô hạn.
- Train positive **và negative** không lấy nguồn validation/test/Gold. Không chuyển nhóm cũ để dễ đủ số. Nguồn mới chưa có split phải kiểm quan hệ bản tương đương/sửa đổi/bổ sung và lexical/semantic neighbor với heldout trước khi cấp group.
- Tiếp tục source-relative, “theo nguồn đã rà soát”; không suy đoán luật hiện hành hay thời gian hiệu lực. Bảng/phụ lục có quy phạm được xét theo dữ kiện; biểu mẫu điền trống và nội dung mô tả form không trộn thành quy tắc xử phạt.
- Dùng Gemini làm worker, Codex điều phối và kiểm ca nghi ngờ. Reviewer, prompt/model/source/tokenizer hashes và usage phải lưu thật. Khác request cùng model vẫn có lỗi tương quan, không gọi đó là chuyên gia độc lập.
- Không sửa passage/tokenizer/384-token contract để làm mẫu pass. Cần bổ sung heading/chunking thực cho runtime thì đưa vào blocker riêng, không chèn heading ảo chỉ trong dữ liệu train.

## 3. Review focus — các lỗi phải chặn

1. Fact chỉ ghi tên chủ đề, hoặc bỏ số tiền/đơn vị/ngoại lệ trong khi quote có đủ.
2. Passage thiếu chủ thể/ngưỡng/điều kiện, nhưng worker dùng heading ngoài runtime hoặc kiến thức nhớ sẵn để trả lời.
3. Câu mới chỉ là paraphrase, hoặc cùng câu nhưng lấy bản sửa đổi/bản hợp nhất khác để tính thành coverage mới.
4. Negative chứa câu trả lời trong phần mở đầu; partial bị gán0; khác phương tiện/biểu giá không được suy luận chỉ từ tên văn bản.
5. Rò split, tái dùng verdict sau khi sửa fact/source, retry không giới hạn, timeout client bị nhầm với hết quota mọi account.

## 4. File và interface để worker không phải đoán

Giữ các công cụ cũ để truy vết. Các file dưới đây **sẽ tạo khi triển khai**, hiện chưa có trừ baseline/plan:

- `tools/data/coverage_inventory.py`: phân loại nguồn và lập inventory/gap; không gọi author trong prepare.
- `tools/data/coverage_expansion.py`: `prepare`, `pilot`, `wave`, `status`; slot/hash/checkpoint/resume/budget.
- `tools/data/audit_coverage_expansion.py`: audit độc lập toàn edition và HTML/report/manifest.
- `tests/test_coverage_inventory.py`, `tests/test_coverage_expansion.py`: source/split/atom/dedup/revision/provenance và budget fail-closed.
- `reports/reranker-coverage-20261026/`: mọi output mới: input manifest, source inventory, excluded sources, atom inventory, coverage matrix, slots, raw author/judge, negative judgments, repairs, decisions, usage, review.html, final edition. Không ghi đè thư mục semantic-audit-v1.

**SourceUnit:** `source_id, doc_id, canonical_pdf_id, source_pdf_hash, page_start/end, chunk_id, source_group, split, source_kind, source_revision, runtime_passage, passage_hash, qualification, qualification_reason`.

**Atom:** `atom_id, source_ids, canonical_rule_id, subject/vehicle, action, conditions, threshold/unit, polarity, exceptions, outcome, exact_quote_spans, topic, subtopic, intent, risk, split, status, existing_question_ids, equivalent_atom_ids`. Nội dung không có trong nguồn phải là unknown, không bịa. Một atom có thể có nhiều nguồn tương đương.

**Slot:** `slot_id, atom_ids, source_ids, split, style, priority, generation_reason, replaces_or_repairs, attempts, status`. Không tạo slot mới chỉ vì câu cũ bị duplicate nếu atom đã có câu đạt.

**Sample:** dùng hợp đồng hiện tại: query nguyên bản, từng fact/quote cụ thể, positive(s), partial riêng, negative(s), PDF locator, hashes, fact revision, author/judge/reviewer, source group và split. Có `coverage_gain` và `augmentation_of`; augmentation không tăng novel coverage.

**CoverageCell:** `axis, key, eligible_atoms, covered_atoms, missing_atom_ids, excluded_count, unresolved_count`; báo riêng theo topic/subtopic, phương tiện/chủ thể, điều kiện/ngưỡng/ngoại lệ, intent, canonical PDF, source group, style và risk. Topic không chỉ suy từ tên văn bản.

## 5. Checkpoint và nhánh xử lý

### P0 — Khóa đầu vào, kiểm nguồn và đo khoảng trống

- [ ] Viết test fail trước: marker bảng không có số liệu không thể tạo atom giá; câu nhắc “Mẫu số” trong quy định thủ tục không tự bị loại như form; nguồn đủ quote nhưng thiếu chủ thể không qualified; source mới nối vào heldout không được train.
- [ ] Chạy test RED, implement tối thiểu rồi GREEN. Lệnh dự kiến: `py -X utf8 -m unittest tests.test_coverage_inventory`.
- [ ] `py -X utf8 -m tools.data.coverage_inventory prepare` khóa hash corpus,378 câu/negative, split/Gold/model/tokenizer và canonical PDF registry.
- [ ] Inventory hai tầng: (A)334 nguồn cấu trúc cũ, ưu tiên54 chưa dùng; (B) nguồn ngắn/dài/bảng quy phạm khác bị bộ lọc ký tự cũ bỏ qua, nhưng chỉ cấp train sau qualification và kiểm relation/split. Không tự xem5612 chunk là5612 nguồn train.
- [ ] Phân loại content + trang PDF/span: quy phạm, thủ tục, bảng quy phạm, form trống, mô tả form, boilerplate, placeholder, ngoài đường bộ hoặc thiếu context. Cờ `article_path.appendix/table` hiện không đủ tin: baseline phát hiện toàn bộ đều rỗng. “Mẫu số” chỉ là tín hiệu cần rà, không phải luật loại tuyệt đối.
- [ ] Bảng chỉ nhận khi có dữ kiện thực, hàng/cột/tiêu đề/đơn vị/điều kiện rõ, truy được trang. Marker “bảng đã chuyển semantic” không có giá trị ô không được làm source giá. Sửa OCR/khôi phục bảng nếu cần là blocker riêng, không cho LLM bịa dữ liệu.
- [ ] Gemini trích atom từ nguồn, không sinh question ở bước này. Judge qualification theo text thực tế runtime, đối chiếu atom hiện có và nguồn tương đương; Codex rà ca rủi ro.
- [ ] Ghi coverage matrix **cả covered, missing, excluded, unresolved**. Xác minh phần chưa rà trước khi dùng từ “đầy đủ”.

**Gate P0:** mọi source thuộc phạm vi đã chọn có disposition, inventory có hashes/quote/split,0 nguồn heldout bị nhập train; backlog atom mới có căn cứ. Nếu0 gap → bỏ bước gen, sang audit/freeze. Nếu nguồn không đủ → sửa qualification hoặc ghi blocked, không tăng paraphrase. Nếu inventory toàn corpus chưa xong → công bố scope từng tầng, không tự claim complete.

### P1 — Chốt quota từ gap và chuẩn bị pilot40

- [ ] Test fail cho slot trùng atom, atom đã covered, cap theo family và augmentation bị tính nhầm novel; implement rồi chạy `py -X utf8 -m unittest tests.test_coverage_expansion`.
- [ ] `py -X utf8 -m tools.data.coverage_expansion prepare` xuất slots từ missing atoms đã qualified, tối đa40 pilot; có ít hơn thì dùng số thực.
- [ ] Ưu tiên: nghiệp vụ thiếu có rủi ro nhầm điều kiện/phương tiện/ngưỡng/ngoại lệ → thủ tục người dân thường hỏi → nhóm topic còn thiếu theo mẫu số → nguồn ít đại diện. Tie-break deterministic và lưu lý do từng slot. Không kết luận fees17 hay GPLX15 là thiếu chỉ vì số nhỏ.
- [ ] Một atom một câu chính. Giữ style tổng hợp gần50% tự nhiên,30% trực tiếp,10% đa ý,10% noisy nếu nội dung cho phép; cho lệch±5 điểm phần trăm, báo lệch thật, không sửa quota bằng paraphrase. Mỗi subtopic có atom đủ điều kiện cần có câu đại diện.
- [ ] Giữ cap hiện tại3 câu/chunk,8/family như chống lặp. Nếu có hơn8 nghiệp vụ thật trong một điều, ghi capacity gap và chỉ nâng cap trong manifest mới sau bằng chứng atom khác nhau, không lách bằng đổi ID.
- [ ] Multi-intent chỉ nhận khi các ý đều có evidence trong input đúng contract. Với binary reranker, positive partial không bị gán negative. Case cần nhiều chunk/hội thoại “còn ô tô?” đưa sidecar scenario, chưa giả là standalone train query nếu chưa xác minh runtime rewrite/context.

**Gate P1:** mỗi slot tăng coverage thật, đúng source/split; tổng quota bằng số slot thật;0 slot dùng missing-context/placeholder hoặc atom đã covered.

### P2 — Pilot, sửa có giới hạn, rồi mới sinh hàng loạt

- [ ] `py -X utf8 -m tools.data.coverage_expansion pilot`: author batch3 slot, judge request khác, concurrency2 mặc định. Chỉ dùng source thực/384-token contract; yêu cầu answer và fact cụ thể, quote nguyên văn, đủ điều kiện/ngoại lệ/đơn vị.
- [ ] Cửa cơ học: schema, số liệu, source/hash, quote, actual query–passage token visibility. Cửa semantic: hỏi được, đủ ý, đúng đối tượng, không suy luật hiện hành, không cần nguồn ngoài và distinct_from_existing/Gold.
- [ ] Dedup với toàn378 + các wave mới + Gold: lexical chỉ là candidate screening. Semantic compare cùng atom/source-group và neighbor chéo family; ngưỡng thấp không chứng minh distinct. Nếu là duplicate hợp lệ, map về atom covered, không bắt author diễn đạt lại để lấy thêm một câu.
- [ ] Codex đối soát mọi flag và tối thiểu10 case pilot phân tầng theo rủi ro; đây là kiểm chéo LLM, không chứng nhận chuyên gia. Nếu sampled false-accept xuất hiện → sửa validator/prompt/source và rà lại toàn pilot, không chỉ xóa case bị bắt.
- [ ] Pilot yield mục tiêu>=80% slot thành mẫu đạt sau tối đa2 lượt sửa. Đây là **ngưỡng vận hành đề xuất**, không phải độ chính xác khoa học80%. Mọi mẫu được giữ vẫn phải qua toàn bộ gate. Nếu đạt → P3/P4; nếu không → sửa nguyên nhân, chỉ1 pilot sửa lại trong budget, sau đó STOP_NOT_MET.

### P3 — Negative và nhãn của câu mới/câu sửa

- [ ] Mine từ source train thật, ưu tiên candidate dễ nhầm theo hành vi, phương tiện, ngưỡng, cùng điều/bản tương đương, rồi thêm easy. Nếu chưa khóa được retriever/query live, ghi mining là diagnostic, không gọi production distribution.
- [ ] Judge từng candidate với từng fact; full → candidate positive, partial giữ riêng, uncertain không nhận0. Positive thay thế chỉ nhập sau positive/token/split gate.
- [ ] Ít nhất2 negative khác nội dung/câu; mục tiêu4 nếu có đủ nguồn thật, không bắt đủ6 bằng đoạn không liên quan. Cần ít nhất1 hard đã kiểm chứng khi tồn tại candidate confusable; nếu không có thì ghi lý do/exemption, không giả hard chỉ từ TF-IDF score.
- [ ] Rà3 câu cũ chỉ có easy:0022,0265,0466. Chỉ cập nhật negative ở edition mới nếu kiểm chứng được, giữ bản378 gốc.
- [ ] Sửa fact/query/source phải tăng revision, vô hiệu nhãn cũ và rejudge toàn cặp liên quan. Audit `required_facts`, fact hash, query, label, raw response và packet phải đồng bộ.

**Gate P3:** toàn sample nhận có>=2 verified negative khác nội dung,0 partial/full/uncertain bị nhận0; hard coverage và exemption được báo thật. Không đủ → quarantine, không giả nguồn hoặc lấy heldout bù.

### P4 — Wave50 đến khi hết gap trong scope/budget

- [ ] `py -X utf8 -m tools.data.coverage_expansion wave --max-slots 50`; P2→P3→audit mỗi wave, cập nhật coverage matrix và checkpoint trước wave sau.
- [ ] Chỉ chọn atom còn thiếu; tối đa2 attempt sửa/slot, tối đa2 wave liên tiếp không tăng novel coverage thì dừng nguyên nhân, không tiếp tục sinh kiểu cũ.
- [ ] Codex rà mọi flag và ít nhất10% case được nhận của mỗi wave, ưu tiên lỗi subject/threshold/exceptions/table/multi-intent. False-accept phát hiện trong sample buộc rà lại toàn wave; không khẳng định0 lỗi toàn tập chỉ từ sampling.
- [ ] Checkpoint500 câu tổng nếu đạt bằng nghiệp vụ mới. Chưa đạt500 mà backlog hết → chốt số thật. Đạt500 nhưng vẫn missing atom ưu tiên → tiếp tục trong scope/budget, không coi500 là DONE.
- [ ] Campaign này tối đa200 câu chính mới được nhận. Nếu còn backlog sau mức đó → STOP_NOT_MET_FULL_COVERAGE với danh sách/ước lượng công việc, không tự chuyển sang mục tiêu2.000.

### P5 — Audit toàn edition, khóa và báo cáo

- [ ] `py -X utf8 -m tools.data.audit_coverage_expansion`: kiểm toàn old+new, source/split, fact/quote/token, dedup, negative/provenance/hash, coverage và mỗi slot có disposition. Bản378 không bị mất/đổi âm thầm; thay đổi/câu loại có before/after.
- [ ] Reviewer độc lập kiểm code và artifact, xử lý finding rồi chạy lại audit/test. Đặc biệt raw manual phải có hash trong manifest như raw API;0 fake provider response/usage.
- [ ] Xuất `coverage-matrix.json/csv`, `final-draft.jsonl`, `verified-negatives.jsonl`, `quarantine.json`, `uncovered-atoms.json`, `review.html`, `usage.json`, `manifest.json`, `REPORT.md`. HTML lọc theo PDF/trang, topic/atom, covered/missing/quarantine và mở đúng nguồn.
- [ ] Báo novel questions vs augmentation, số fact covered/missing/blocked, per-topic/source/vehicle/intent/risk/style, hard/easy, pipeline yield, lỗi thực, uncertainty, usage/provider failure. Không thay các số này cho Recall/MRR/nDCG: chưa benchmark model thì không báo cải thiện chất lượng retrieval.
- [ ] Chạy test mới +46 validator tests liên quan cũ, graphify update sau code, cập nhật checkpoint/bài học trong plan/AGENTS nếu cần, commit đúng file sở hữu.

## 6. Budget, provider và resume

- Budget campaign đề xuất: **tối đa400 request mới hoặc6 triệu reported token**, ngưỡng nào tới trước thì dừng gửi request mới. Request timeout có thể không trả usage, phải báo thiếu; không coi6M là billing cap tuyệt đối. Kiểm dự toán trước wave, budget không phải quota provider và không chỉnh quota tài khoản.
- Batch author/judge3 query; dedup tối đa2 family hoặc6 cross-pairs/request; tối đa2 worker API đồng thời. Deadline600s cho audit khó sau bằng chứng upstream>150s; theo dõi latency, không mặc định600s là tốc độ mong muốn.
- Retry tối đa1 cho transport/schema của cùng packet, cache tên có attempt/hash; không replay vô hạn cache lỗi. Ba lỗi provider liên tiếp → dừng queue, ghi raw/log/status và phân biệt quota/account/timeout. Account bị chặn không bị spam; không in secret.
- Nếu còn account hoạt động và lỗi do batch/deadline được xác minh, cho1 recovery cấu hình trong budget, ghi ruling. Có thể Codex duyệt một số ca rõ với provenance thật; nếu fallback cần vượt40 sample/slot thì STOP_PROVIDER và báo phần còn thiếu, không ép pass hàng loạt để che provider.
- Resume phải so input/model/prompt/tokenizer/slot hash và ID set. Không tái dùng verdict nếu bất kỳ packet/fact revision đã đổi. Đếm cả request cache phát sinh/in-flight vào budget và usage; commit checkpoint giữ nguyên nguồn cũ.

## 7. Điều kiện kết thúc và cách tự điều phối

**PASS_COVERAGE_SCOPE_COMPLETE:** mọi atom train đã qualified trong scope inventory có>=1 câu chính đạt,0 missing; unresolved/blocked có danh sách và lý do, toàn sample nhận đạt source/token/split/label/provenance gate, audit/test PASS, artifact/HTML/metric và commit có thật. Chỉ được nói “đủ trong scope đã rà”; còn nguồn chưa rà thì không gọi phủ toàn corpus.

**STOP_NOT_MET:** hết budget/provider, pilot sửa lại vẫn không đạt, không tăng novel coverage2 wave, tới200 câu mới mà còn backlog, hoặc nguồn/rule vẫn thiếu context/row data. Báo chính xác đã đạt gì, thiếu gì, nguyên nhân và bước kế bị khóa; không đổi gate hoặc tự nhận full coverage.

Agent được tự quyết việc thường lệ, đi liên tục qua checkpoint kế tiếp và sửa lỗi test thông thường. Không ngừng vì xong một batch, không hỏi lại quota/style/split đã khóa. Không đi sang training/deploy trong plan này.

## 8. Evaluation và training — giữ riêng, không trộn train

Validation/test vẫn21 nhóm mỗi tập. Capacity cũ chỉ là upper bound trước dedup:104/151, không phải số câu đã sẵn sàng; bỏ yêu cầu cứng200 mỗi tập. Sau inventory có thể thiết kế pilot khoảng60 validation/80 test **nếu đủ fact độc lập**, hoặc ít hơn có phân tầng và báo bất định. Đây là nhánh sau, không dùng train để lấp heldout và không dùng test cuối để điều chỉnh generation/hyperparameter.

Chỉ khi train edition khóa + evaluation độc lập đủ + runtime query contract được xác minh mới baseline trên cùng candidate pool → Colab learning curve → validation/parity/resources → staging. **Nhiều câu hơn chưa phải bằng chứng model tốt hơn.**

## Nhật ký lập plan

- Đã đọc artifact audit và dùng graphify query định vị công cụ; chưa gọi author/Gemini, chưa train/deploy.
- Preflight read-only baseline xác nhận334 nguồn cấu trúc,54 chưa dùng,127 families; các số khác với số family trong bộ498 được tách mẫu số rõ ràng.
- Review độc lập chỉ ra metadata appendix/table rỗng, placeholder bảng không phải dữ kiện giá và quota source-count không đo novelty; đã đưa thành gate P0/P1. Chọn coverage-driven thay vì đếm đủ500 hoặc cân đều PDF.
- Checkpoint2026-10-26P0 đã được thay thế bởi trạng thái2026-10-27 ở đầu file và ledger: P4wave001đangchạy; không chạy lại generator500 cũ. Mọi nguồn703chưarà và8more-atoms vẫn báo pending, không gọi phủ toàncorpus.

### Checkpoint trạng thái 2026-10-28 — kiểm trực tiếp artifact
- Freeze hiện tại: 299 câu Silver draft, 1467 đoạn không hỗ trợ đáp án đã kiểm chứng; chưa train-ready, mục tiêu 550 còn thiếu 251.
- Hai lượt qualification: 375 fact được trích, 91 fact được đánh giá là mới; chưa tính thành câu đã nghiệm thu. Pilot 20 câu có 16 được Codex chấp nhận, 4 bị loại; chưa cộng vào freeze.
- deeper-sources-v5 đã prepare 49 job, revision DEEPER-FACT-EXTRACTION-v1; summary ghi api_requests=0 và chưa có tiến trình Python qualification/deeper đang chạy tại thời điểm kiểm. Không báo đang chạy Gemini.
- Tiếp theo: kiểm runner/activation và chạy extraction sâu 49 nguồn trong budget chung, sau đó generation và gate scope/negative/dedup. Không dùng paraphrase để bù số lượng.

### Deeper49 activation checkpoint
- Command: py -X utf8 -m tools.data.run_deeper_coverage; active session34781. Prepared manifest verified before activation; shared billing parent1600requests/20Mreportedtokens unchanged.
- Independent Codex review verified20slot hashes and4veto refs against generation prepared manifest; no actual drift. Added supplemental admission bindings for billing/clientcode/slots-all/parentbudgetlock, without changing prepared manifest or existing expected hashes.
- Tests:34 passed (deeper+capacity+generation+gates), diffcheck pass. Latest observed12sources extracted; qualification still pending, baseline remains299.
- Read-only final-capacity-v2 tool added; run only after49 extraction+judge complete. Version context restores old worker globals; do not run original writer audit on parent.

### User decision 2026-10-28: freeze bounded299
User accepts locking current299 draft instead of forcing550. Distribution and immutable hashes saved in qualification-v1/dataset-lock-decision.json. Do not claim full corpus coverage or train-ready; independent validation/test and baseline remain next gates.

### Correction after distribution challenge
All7topics present does NOT establish sufficient/balanced content coverage. Before354 infrastructure103(29.10%), after299 infrastructure92(30.77%); new56slots infrastructure31(55.36%). Existing round-robin only orders available atoms and does not control final distribution across inherited baseline. Keep frozen bytes as audited pool, withdraw representativeness/training-selection approval pending usage-oriented topic/intent inventory, feasibility targets and heldout-independent assessment. Do not remove correct infrastructure rows or inflate weak-topic paraphrases to fake balance.
