# Kế hoạch phân chia và dựng câu hỏi từ bộ37 nguồn

## Quyết định hiện tại

**Điều chỉnh phạm vi theo yêu cầu thu gọn 2xx câu của người dùng:** mốc controller hiện hành là **280 câu tổng = 200 TRAIN + 40 validation + 40 test**. Đây là số câu hỏi duy nhất trong dataset hoạt động, không phải số cặp query–passage. 50 câu pilot đã hoàn thiện nằm trong phần TRAIN dự kiến, không cộng thêm 50 lên 280; hiện vẫn chưa nhận TRAIN chính thức. Mốc 550/70/100 = 720 ở các đoạn lịch sử bên dưới đã được thay thế về số lượng, không còn là yêu cầu để kết thúc đợt dựng dataset gọn.

Mục tiêu thu gọn là rà kỹ và hoàn thành bộ đánh giá khả thi; không tuyên bố 280 là số lượng tối ưu hoặc chắc chắn tăng điểm. Phân nhóm nguồn trước rồi mới chọn câu, ưu tiên đơn vị đáp án khác nội dung và phủ taxonomy. Không chia đều máy móc theo PDF/Điều. Báo coverage và khoảng trống thực tế; không tuyên bố phủ hết 37 file. 40 validation cũ chỉ tính vào 40 hiện hành nếu phù hợp protocol cân bằng mới; không được chuyển vào TRAIN. Test/Gold lịch sử tiếp tục được bảo vệ, không mở nội dung để thiết kế TRAIN hay chọn mẫu dễ theo điểm model. Nếu capacity nguồn/split không đủ, xuất thiếu theo topic/group thay vì dùng paraphrase cho đủ số.

Bước sau pilot: kiểm kê và tái xét câu lịch sử bằng ID/hash; phân bổ 200/40/40 theo nhóm nguồn đã khóa; đánh giá learning curve trên TRAIN/validation trước khi mở test cuối. Chỉ đạt done dataset khi đủ số thực sự được nhận, nhãn/nguồn/token/split pass và có baseline cùng protocol; đợt hiện tại chỉ đóng nghiệm thu pilot nâng cấp.

Phạm vi:37 file/33 văn bản tại `data/laws/unified37/v1/`. Đây là kế hoạch tiếp nối source unification; không mở lại nguồn cũ hoặc coi việc copy đủ file là đủ điều kiện TRAIN. Codex thực hiện; provider calls0. Người dùng đã cho phép tự quyết và tiếp tục công việc thông thường; không hỏi xác nhận lại từng checkpoint.

Đã đọc và đối chiếu: `2026-11-01-train-v1-completion.md`, `2026-10-30-question-pool-reconciliation.md`, `2026-10-30-amendment-train-readiness.md`, `2026-11-01-unified37-corpus.md`. Quyết định trong file này áp dụng cho phân bổ câu hỏi mới; không viết lại các split/artifact lịch sử. Chỉ sinh sau khi nguồn và nhóm đánh giá của từng đơn vị đã rõ.

## Ba hàng chờ độc lập

| Hàng chờ | Nhận nguồn nào | Việc được làm |
|---|---|---|
| TRAIN draft | Nội dung đúng domain, nguồn rõ, không thuộc Gold/heldout/validation và đã giải quyết quan hệ nhóm | Soạn câu/facts, gán positive/partial, mine ít nhất2 negative thật, kiểm pair384 |
| Validation mở rộng | Nhóm nguồn chưa lộ với model-v2 TRAIN/validation và không dùng cho TRAIN mới; chọn trước khi xem điểm | Soạn bộ khó hơn với điều kiện, ngoại lệ, số liệu, đa ý; không sửa câu vì model làm sai |
| Pending source/split | Thiếu source/target, chưa rõ nhóm, bảng nháp hoặc chưa đủ ngữ cảnh | Rà nguồn/context và ghi disposition; không sinh câu rồi cố tìm lý do nhận sau |

40 câu validation hiện tại là bộ đơn ý độc lập đã quan sát điểm. Giữ nguyên40 relation components của chúng làm nguồn validation, tuyệt đối không đưa vào TRAIN. Không gọi40 câu này là test cuối hoặc dùng chúng để chứng minh câu khó/hội thoại. Test cũ giữ sealed; không mở nội dung test để thiết kế TRAIN hay chọn quota.

## Quy tắc chia nguồn

### Bộ cũ19 file/18 văn bản

Đơn vị chia là nhóm Điều/answer-unit có context, theo registry `reports/question-pool-train-v1-split-v4/` và component graph nguồn. Giữ protectedGold283 families trong source-relation-closure, các prior validation/test, hiện trạng V72 và lineage model-v2. Thêm40 family/component từ `reports/question-pool-train-v1-independent-validation40-v2/validation.jsonl` vào validation protection mới.

Một văn bản có thể có phần TRAIN và phần validation nếu các relation components độc lập, không chung positive/answer-bearing quote hay điều kiện bắt buộc. Không khóa toàn bộ văn bản chỉ vì một Điều thuộc validation. Ngược lại, không tách các khoản cùng nhóm quan hệ để lách heldout.

### Đợt bổ sung18 file/15 văn bản

Giữ các nhóm sửa đổi đã được registry ghi nhận dưới đây. Đây là ràng buộc nhóm, không phải chứng nhận toàn nhóm đã được nhận TRAIN. Alias PART1/PART2 là cùng văn bản; phần ngoài37 vẫn là dependency, không biến mất vì thiếu file.

| Nhóm nguồn hiện có | Văn bản trong bộ37 | Dependency ngoài bộ đã biết |
|---|---|---|
| Bảo hiểm | NĐ67/2023 | NĐ105/2025, NĐ220/2026 |
| Quản lý TTATGT/cơ sở dữ liệu | NĐ151/2024, NĐ184/2025, NĐ236/2026 | NĐ135/2021, NĐ319/2026 |
| Kinh doanh vận tải | NĐ158/2024, NĐ218/2026 | NĐ144/2025 |
| Sát hạch/cấp GPLX | TT12/2025/BCA | TT108/2026/BCA |
| Lệ phí đăng ký/biển số | TT155/2025/BTC | TT117/2026/BTC |
| Tải trọng/kích thước | TT12/2025/BXD, TT19/2026/BXD | Theo ledger nếu phát hiện thêm |
| Quy trình tuần tra/xử lý | TT13/2025/BCA, TT73/2024/BCA | Theo ledger nếu phát hiện thêm |
| Đào tạo lái xe | TT14/2025/BXD, TT17/2026/BXD | Theo ledger nếu phát hiện thêm |

Nhóm nguồn này lấy từ `source-relative-wave24-train-admission-v2/component-registry.json`. NĐ156/2024 và NĐ176/2024 chưa được gán tập mới bằng bảng trên; phải kiểm actual split/Gold registry trước khi phân bổ. Không tự gọi chúng độc lập chỉ vì không có trong bảng.

Không mặc định chia nguyên nhóm văn bản vào TRAIN nếu registry cấpĐiều đã có Gold/test. Giao các ràng buộc: protectedGold/test ưu tiên; relation component atomic; conflict -> giữ pending, ghi chính xác family và split witness. Các nhóm cũ chứa nhiều split không được tự dồn hết vềTRAIN. Quan hệ chưa xác minh cần conservative grouping/pending, nhưng không dùng cờclosureblocked để loại mọi nội dung nguyên văn.

### Bảng và biểu mẫu

- Lớp hiện có583 đơn vị theo nguồn (557 kếthừa +26TT155), dùng để trích xuất ứng viên nội dung, không tự biến thành583 câu hỏi hoặc583 TRAIN positives.
- Bảng phải kế thừa split của Điều/phụ lục và dependency bắt buộc. Nếu chưa map được tableID->family/component thì pending; không bỏ qua split vì bảng không có sốĐiều.
- Với TT155, khu vực/loại xe/cách áp dụng ở Điều4/5/6 là context dependency. Hai câu đổi khu vực nhưng dùng chung hàng/context không được chia thànhTRAIN vàvalidation.
-25 fact kếthừa blocked và1.978 diễn giải nháp không được dùng làm đáp án. Khi có revision đã kiểm mới xét lại; không xóa để đạtquota.
- Biểu mẫu rỗng chỉ sinh câu về mục đích, trường thôngtin, đơn vị nộp/thủ tục nếu nguồn nêu rõ; không hỏi giá trị giả hoặc coi ôtrống là0.

## Phân bổ nội dung và số lượng

**Khôi phục mốc kế hoạch đã chốt từ2026-10-28:** mục tiêu550 câuTRAIN phủ ít nhất350 proposition/aspect độc lập, tối thiểu70 validation và100 test; tổng mục tiêu720 câu. Căn cứ `docs/superpowers/plans/2026-10-28-balanced-legal-reranker-dataset.md` phầnGoal/Task3 và `docs/superpowers/specs/2026-10-28-balanced-legal-reranker-dataset-design.md` phầnEvaluation. Trả lời trước nói chưa có tổng dự tính là bỏ sót kế hoạch này; checkpoint2026-11-01 khôi phục nó, không sửa artifact cũ đã pin.

720 là tổng mục tiêu dataset, không phải720 câu mới cộng thêm mọi câu lịch sử. Câu cũ chỉ được tính sau đối chiếuID/hash, chốngtrùng, scope và split hiệnhành; không cộng thô66+82+40 để báo tiếnđộ. 50pilot là hai lô đầu của phần cần tạo, không cộng thêm50 lên720. 40validation đơný hiệntại giữ riêng như regressionanchor; chưa mặcđịnhđủ40/70 của validation cân bằng/độkhó mới, chỉ tính nếu protocol mới xácminhphùhợp trướcchọnmodel.

Trước phânactualquota phải xây danh sách answer units đủ nghĩa cho toàn37 nguồn, gồm phạmvi, subject, điều kiện, ngoại lệ, sốliệu/đơnvị và quan hệ sửađổi. Thống kê đủĐiều có nội dung hữuích, rồi bổ sung theo sốproposition độc lập/độphứctạp; không chia đều mỗiĐiều hoặc mỗiPDF. Mục tiêu550 có feasibilitygate: nếu >=350units nhưng thiếu550query hợp lệ thì chốt boundedN và báo thiếu cụthể; dưới350units ->STOP_NOT_MET_FEASIBILITY. Không sinhparaphrase đểlấp550.

Taxonomy dùng cho phân bổ: quy tắc đường bộ; người lái/GPLX; phương tiện/đăngký; xử phạt/điểm; kiểmđịnh/an toàn kỹthuật; phí/lệphí/bảohiểm xe; vận tải; hạ tầng/khai thác đường; tuầntra/thủtục quảnlý. NĐ67 phải loại phần bảohiểm côngtrình ngoài domain. Topic mô tả nội dung, không dùng docID làm topic.

Sau inventory, phânnhóm chưa gán để đápứng550TRAIN/70validation/100test (khoảng76,4%/9,7%/13,9% theo sốcâu), nhưng splitquyếtđịnh theo nhómnguồn trước authoring, không random từngcâu đểcưỡngéptỷlệ. Giữ splitđãkhóa; báo sốthựctế và khoảnglệch do lịch sử. Testmới chỉ được soạn/freeze ở nhóm đủđộc lập trước xem điểm model; giữtách testlịch sử. Bảo đảmvalidation/test phủtaxonomy, có câu điều kiện/ngoạilệ/sốliệu vàrobustness thayvì chỉ câu đơnýdễ.

Pilot tiếp theo tốiđa50 câu mới,2 lô25: ưu tiên nội dungchưađượcphủ, có sốliệu/ngoạilệ/chủthể; sốcâuTRAIN/validation của pilot lấy theo các nhóm nguồn thực sự đủđiềukiện. Nếu thiếu một tập thì không bịa để đủtỷlệ. Không dùng40 câuvalidation cũ để train. Paraphrase không tạo coverageunit mới.

## Checkpoint và rẽ nhánh

1. **SOURCE_SCOPE:** hash37 nguồn và các semantic/relationsđãduyệt khớp -> kiểmkê. Failhash -> dừng scopeảnhhưởng, tiếp tụcscopekhác.
2. **UNIT_INVENTORY:** từng unit có quote/hash/trang/context và topic thật -> so registry. Heading và dẫnchiếu khôngcó nội dung đápán khôngtính coverage.
3. **SPLIT_DRAFT:** xuất `units.jsonl`, `group-decisions.jsonl`, `protected-overlaps.jsonl`, `allocation-summary.json`, manifest trong revisionmới. Giữ oldsplit; gắn actualwitness, không chỉ boolean. Cóconflict ->pending; khôngsinhTRAIN trênunitđó.
4. **AUTHOR25:** tốiđa25câu/lô, mỗi câu có query/intent/topic/style/facts/quotes/positive/sourcefamily/hash/page/provenance. Ràđúng chủthể, phạmvi liệtkê và điều kiện.
5. **LABEL_TOKEN:** ≥2 negativekhácnội dung được kiểm0facts, partial/unlabeled riêng; pair384 với tokenizer/runtime thật. Câu không đạt -> sửa đúng revision/rejudge hoặc loại; khôngmặcđịnhnegative từpoolchưanhãn.
6. **RECEIPT25:** ghi sốdraft/source-supported/split-admitted/pair-ready và coverageunits mới riêng. Hashraw+review+splitpins; xonglô mới sanglôkế. Nếu gặpfalseaccept thì ràtoànlôtrước mởrộng.
7. **SCALE_GATE:**2 lôđạt, khôngfalseaccept cònmở,0protectedoverlap,0missingquote,0lostcontext/token -> mởlôtiếp theo khoảngtrống. Khôngdùngđiểm model để chấpnhận câu.

## Điều kiện ngừng

Đợt hiện tại dừng khi kếhoạchphânbổ đã được ghi nhận và giao diện/nguyên tắcnguồn đã rõ; chưa tuyênbốđãchia actualunits hay đãsinhcâu. Khi thựcthi dựngdataset: chỉ dừng saucheckpoint50câu/2lô đãnghiệmthu hoặc `STOP_NOT_MET_SOURCE_GROUP_OR_UNIT_SCOPE` có bằngchứngnguồn/split khôngthểgiảiquyết từ dữliệuđượcphép. Không coi lỗi code/test hayquota doagenttựđặt làđiểmngừng. Không tựthay production hoặc opentest.

## Checkpoint đọc plan2026-11-01

Đã xácminh bộ37/33,8 nhóm amendmentregistry, protectedGold registry và40validation mới. Chưa tính đủsemantic denominator; chưa phânactualunit quota/tập mới, chưa sinh câu trongcheckpointnày. File này là controller cho giaiđoạn dựngcâu tiếp theo. Kếhoạchtrain cũ đang STOP do validationđơný gầntrần; khônghạngưỡng +0,02 sauxemđiểm. Providercalls0.

**Sửa checkpoint sốlượng:** đã đọc lại plan/spec2026-10-28, khôi phục550TRAIN +70validation +100test =720câu mục tiêu vàfloor350units. Thay đềxuất70/15/15 trướcđó bằng đúngtargetgốc;50pilot làsubset. Chưa tuyênbố đãcó đủnguồn phânbổ720 hoặc đãtạo720. Bước sau là kiểmkê/groupassign để xuất bảngcapacity/thiếu theo topic vàsplit, táisửdụngcâucũ chỉsau revalidation. Providercalls0.

## Pilot50 đang thực hiện

Artifact controller `reports/unified37-question-pilot50-v1/contract.json`; sourcepool hash `715d87d2017dcbc3c0060128626796768ae598627b5609882a854b11fe5b00a8`.113 admitted base passages đã được93 câu cũ dùng; không tạo paraphrase từ chúng để tăngcoverage. Expansion có578 exactTRAINchunk decisions;371bodycandidates còn sau lọc sơbộ,57families.371đều khớp editionhash;210khớp literalwhitespace và161cầncontextbinding. Chỉ dùngpositive/negative được kiểmtext thực; sourcefrontmatterunapproved giữ nguyên và không được đánhđồng với exactchunksplit.

Haiworker soạn draft trên scopekhôngchồng nhau để tiếtkiệm thờigian; nghiệmthu và nhận dữliệu vẫn từnglô25. Không mởscalevượt50 trước khihai lôquađủgate. Batch01 đãsoạn25/75pairs, max252tokens; independentreview25scope/noveltyPASS sơbộ, chờreceipthash. Batch02v1 có25/75pairs nhưng reviewer bắt029–034 thiếucountryregime; đang tạo batch02-v2 với query/phạmvi và exactsourceheading trongpassage runtime. Đây là contextcontractrevision, phải kiểm384/rejudge, không thừa kếverdictv1. NĐ67 haiquote qua tc_pagemarker được kiểm bằng transform chỉ bỏ đúngcommentphântrang, không thaydấu/số/markup hoặcnghĩaluật.

Chưa đưa câu nào của pilotvàoTRAIN chínhthức; provider0, testquestionsunopened.50draft khôngđồngnghĩa50accepted. Easy cross-topic negatives được ghiđúng, không gọi hard-negative mining. Bước nghiệmthu50 cần bảnreviewđộc lập đúngcanonicalrowhash cùng nguồn/split/token đãkiểm.

## Tăng chất lượng pilot50 — negative gần chủ đề

Người dùng cho phép bổ sung để bộ 50 đạt chất lượng tốt hơn. Giữ edition pilot50-v1 bất biến; tạo `reports/unified37-question-pilot50-hardneg-v1/`. Codex-only, provider calls = 0. Mục tiêu mỗi câu có ít nhất 4 negative khác nội dung, gồm 2 negative cũ và ít nhất 2 negative gần chủ đề đã được kiểm chứng. Đây là độ khó được đánh giá từ nội dung; thứ hạng lexical chỉ dùng tìm ứng viên, không được gọi là production retrieval hay chứng minh độ khó.

1. Kiểm lại các hash của pilot, source pool, split/protected registry và tokenizer. Freeze tối đa 6 ứng viên gần chủ đề/câu từ source pool đã khóa; mỗi passage phải khớp nguồn, được exact TRAIN admission và nằm trong pair384.
2. Chia review 3 nhóm câu độc lập. Từng cặp lưu query/fact revision, passage/hash, support indices, full/partial/none/uncertain, lý do, căn cứ độ khó và Codex reviewer. Không gán negative tự động từ rank hoặc thiếu quote.
3. Với câu chưa đủ 2 negative gần chủ đề, mở thêm ứng viên từ cùng pool; giữ positive/partial/unlabeled riêng. Không sửa luật hoặc query để làm negative dễ đạt.
4. Tạo bản questions mới bằng cách giữ nguyên query/facts/positive đã duyệt, thêm các negative đã review. Kiểm lại nguồn/split/token, exact review hashes và tính đa dạng theo passage; regression kiểm sai fact revision, partial bị nhận negative và protected overlap.
5. So sánh trước/sau về số negative/câu, độ đa dạng và độ gần nội dung. Không dùng điểm model để tự chấp nhận nhãn, không tuyên bố training gain khi chưa train/evaluate.
6. PASS khi đủ 50 câu, mỗi câu >=4 negative với >=2 gần chủ đề được chứng minh, không nhãn còn tranh chấp bị nhập, 0 nguồn/split/token lỗi; manifest, UI, báo cáo và commit hoàn tất. Nếu quét hết pool an toàn vẫn thiếu thì `STOP_NOT_MET_VERIFIED_HARD_NEGATIVE_CAPACITY`, nêu chính xác câu thiếu và lý do; không hạ gate để đủ số. Final TRAIN admission và whole top-50 relevance vẫn là gate riêng của dataset tổng.


## Kết quả checkpoint pilot50 gốc — 2026-11-01

Pilot 50 câu gốc đạt `PASS_PILOT50_SOURCE_LABEL_TOKEN_REVIEW`: 50 câu có nguồn và review độc lập, 50 positive + 100 negative, max 252/384 token; 37 test pass. Commit `4cafea6c`. Receipt và manifest tại `reports/unified37-question-pilot50-v1/`. Bộ gốc chưa được nhận TRAIN chính thức. Checkpoint này sửa lại phần ghi chú bị mất dấu do encoding khi ghi qua shell; artifact gốc không đổi.

## Nghiệm thu nâng cấp negative — 2026-11-01

Edition hiện hành của pilot nâng cấp: `reports/unified37-question-pilot50-hardneg-v3/`; gate `PASS_PILOT50_REVIEWED_NEAR_TOPIC_NEGATIVES`. Đủ **50 câu, 50 positive + 200 negative = 250 cặp**; mỗi câu có 4 negative, trong đó 2 negative gần chủ đề đã qua hai reviewer Codex khác nhau. Max **351/384 token**. Negative khác nội dung trên toàn pilot tăng **8 → 81**; không thay query, required facts hoặc positive gốc. Provider calls 0; test contents không mở; chưa train hoặc nhập TRAIN tổng.

Ba worker rà ban đầu 301 cặp ứng viên. Kiểm chéo bắt 2 partial bị chọn negative và 9 negative quá rộng: edition hardneg-v1 giữ kết quả fail. Hardneg-v2 thay 11 cặp, đạt 10/11 lần kiểm mới; cặp kê khai đấu giá so với đổi GPLX còn quá xa nên không nhận. Hardneg-v3 dùng đúng điểm b khoản 1 Điều 21 TT12 về GPLX bị hỏng. Source pool cũ không căn chỉnh được vì parser kế thừa phần mở đầu khoản rồi ghép với điểm không liền nhau; đây là lỗi cấu trúc context, không phải OCR sai nội dung. Overlay mới kiểm hash, offset, thứ tự cùng Điều/khoản và marker trang 15; giữ chunk/source-group/split witness cũ, chỉ tạo binding runtime mới. Hai phần nguồn được xác minh và cặp mới qua review độc lập.

Giữ 3 positive bổ sung, 11 partial và 24 unlabeled trong ledger; không đẩy chúng vào negative để đủ số. Các cặp không đổi được tái dùng review chỉ khi query/facts/passage và provenance cũ khớp chính xác; không giả là lượt model mới. Source/split/protected/token gates pass. Regression: `py -3.12 -m pytest tests/test_question_pilot50_hardneg.py tests/test_question_pilot50_gate.py tests/test_question_pool_train_v1_dataset.py tests/test_unified37_relation_bindings.py -q` → **53 passed**.

Giới hạn còn lại: độ khó là đánh giá gần chủ đề và tình huống dễ nhầm, chưa phải thứ hạng đo bằng production retriever hoặc bằng chứng tăng MRR sau train. Toàn bộ top-50 relevance và global dataset admission vẫn là gate riêng. Đợt nâng cấp này dừng sau manifest/UI/báo cáo/commit; bước khóa tiếp theo là kiểm admission khi gộp dataset tổng, không mở lại sinh câu hoặc thay production trong đợt này.

## Lô 50 câu tiếp theo — nghiệm thu hoàn tất

Theo yêu cầu tiếp tục của người dùng, dựng thêm 50 câu source-relative. Không gọi 9Router/provider. Bản nháp và review ở `tmp/question-batch02/`; edition hợp lệ là `reports/unified37-question-next50-v2/`. Không ghi lại pilot cũ. Gate: đúng 50 câu, quote/source/split/protected/hash pass, mỗi câu ít nhất 2 negative khác nội dung đã review (4 là mục tiêu), mọi cặp runtime không quá 384 token, Unicode đầy đủ, manifest/UI/receipt và commit hoàn tất. Đạt gate này vẫn chưa nhập TRAIN tổng, chưa chứng nhận hiệu lực hiện hành và chưa chứng minh tăng điểm model.

- Soạn/review positive: 51 câu PASS độc lập; chọn 50 theo `tmp/question-batch02/selection-ledger.json`. Giữ a-038 ở trạng thái deferred hợp lệ vì cùng paragraph đã có hai câu khác với ngoại lệ cụ thể; không đổi PASS thành FAIL.
- Root loại a-047 vì trùng proposition pilot b01-003, lưu `root-dispositions.jsonl`; exact chunk overlap đơn thuần không đủ kết luận trùng. b-029 có phần lý thuyết trùng nhưng thêm các ngưỡng thực hành khác; báo constituent overlap, không tính mọi fact đều mới.
- B-v8 có mất dấu thành `?` thật trong query/fact. Giữ bản lỗi; B-v8-r1 khôi phục từ passage đã pin và qua review mới 5/5. Không sửa raw cũ.
- Bộ dựng packet negative v1 bỏ sót `required_fact` dạng đơn nên `required_facts=[]`; dừng review trước khi có output, giữ v1. V2 bind đúng query/fact/hash cho 50 câu, 300 ứng viên từ 412 body an toàn. Không lấy rank TF-IDF làm nhãn.
- Review sơ bộ có false-negative: b-001 nêu một nhóm thông số trong danh sách nhưng bị gắn `none`. Khóa assembly và rà lại toàn bộ 300 cặp. A-v3 tiếp tục được root sửa a-016/a-018 thành partial, chuẩn hóa chỉ số fact về 0-based trong derivative có lịch sử, và dedup passage chỉ khác số mục. A-root-v4 được giữ nguyên làm review lịch sử; derivative chọn negative cuối là A-root-v5, 21 câu/77 negative, min 2/câu, SHA256 `68775951472b522e574c866823b2f0fe1d06760d29efd375b49a2e495e682d05`.
- Worker hardneg_c báo usage limit khi được giao audit bổ sung; đây chỉ là lỗi lượt của worker, không chứng minh provider/luồng chính hết quota. Root tiếp quản audit độc lập; không tạo provenance review thành công cho lượt worker lỗi.
- Rà toàn bộ 174 cặp nhóm B và sửa b-001 thành partial; giữ review v2 bất biến. B rootworker-v3: 29 câu, 116 negative ban đầu, SHA256 `ee0ce814ecab32f20c7c569876e7e0b4a233136787b019b718b3b8328a56e961`.
- Gate đầu tiên phát hiện 10 negative có split witness thiếu/không khớp dù field admission của source pool nói train. Lần assemble v1 đã tạm nới check witness và báo PASS sai; lập tức khôi phục gate nghiêm, giữ v1 nguyên bytes và đánh dấu `INVALIDATED_DO_NOT_USE` tại `reports/unified37-question-next50-v1-disposition.json`. Không kế thừa kết quả PASS của v1.
- Root chỉ chọn lại từ các ứng viên đã được review `none`, sau khi kiểm exact passage/hash và split witness. Bản chọn derivative B có 29 câu/111 negative, SHA256 `2c42b5891845af205c8113f289b9dcd37786ab7c421a7d0850923250f43d445b`; A-v5 có 21/77. Một số câu còn 2–3 negative do witness lỗi và trùng nội dung bị loại; vẫn đạt mức tối thiểu theo plan.
- Bản v2 qua verifier: **50 câu, 50 positive +188 negative, tối thiểu2 negative/câu, 300 ứng viên được review, max376/384 token**; 12 văn bản nguồn có positive. 256 candidate verdict `none`, 41 `partial`, 2 `full`, 1 `uncertain`; chỉ 188 `none` đã chọn và đều có quote/hash/split witness hợp lệ. `train_admitted:false`, `source_relative_only:true`, `current_law_certified:false`; provider calls0, test content không mở. Gate verification: `py -3 tools/data/question_next50.py --verify` → 50/50 và 40/40 artifact hashes.
- Lỗi code đã gặp: legacy author JSONL có UTF-8 BOM; reader riêng giờ đọc `utf-8-sig`. Regression `py -3.12 -m pytest tests/test_question_pilot50_gate.py tests/test_question_pool_train_v1_dataset.py tests/test_unified37_relation_bindings.py -q` → **37 passed**; assembler và verifier cũng chạy gate source/split/token/protected/hash.
- `graphify update .` hoàn tất; graph mới có23.841 node,75.802 edge,794 communities. Tool cảnh báo thiếu `tree_sitter_sql` cho9 file SQL và một file header trong `.venv-cloak-test` có syntax parse issue; không ảnh hưởng batch câu hỏi. Graphify label LLM chưa chạy.

Đợt dựng lô này đã đạt PASS và artifact được kiểm hash. Tiếp theo commit đúng scope gồm edition v2, disposition v1, helper, plan và AGENTS. Không nhập lô này vào TRAIN tổng; bước downstream tiếp theo vẫn là global split/admission review.

## Gộp hai lô100 — kiểm trước khi nhận TRAIN

Người dùng chốt thực hiện gộp `unified37-question-pilot50-hardneg-v3` và `unified37-question-next50-v2`. Codex-only, provider0. Các edition đầu vào bất biến; tạo derivative mới. Không mở câu hỏi Gold/test. Tập đang xét là100 câu dự kiến TRAIN, chưa thay controller V72 hoặc thêm vào model production.

1. **INPUT_BYTES:** kiểm manifest local và Git blob. Nếu Git đổi CRLF/LF, chỉ phục hồi từ working bytes khi hash khớp pin; thêm thuộc tính `-text`, giữ commit cũ làm lịch sử. Không sửa manifest để bỏ lỗi. Checkpoint đầu phát hiện11 provenance blob của next50-v2 bị Git normalize ở commit54df9cb3; working bytes khớp pin, đang khôi phục Git transport.
2. **MERGE_SCOPE:** gộp ID/hash bất biến, rà100 query/facts/positive; tìm trùng nguyên câu, trùng proposition và overlap thành phần riêng. Shared chunk không tự chứng minh trùng. Câu trùng thực thì giữ bản đầy đủ hơn theo source/review, loại bản thừa có disposition; không sinh câu bù trong đợt audit.
3. **GLOBAL_SOURCE_SPLIT:** kiểm tất cả positive/negative với exact witness hiện hành, group/component, registry bảo vệ Gold/test/validation40. Kiểm cùng passage theo đúng query/fact revision; nhãn khác trên query khác không tự là xung đột. Thiếu witness/closure -> blocked cụ thể, không gọi leakage nếu chưa có evidence.
4. **COVERAGE:** báo số câu theo topic, source family/component, văn bản; đếm query và đơn vị proposition/overlap riêng. Không gọi tỷ lệ văn bản là độ phủ nội dung toàn37 file. Xuất khoảng trống theo taxonomy để dùng cho phân bổ sau.
5. **RECEIPT:** derivative chứa dataset ứng viên đã loại duplicate/blocked nếu có, ledger dispositions, nguồn pin/review, report và HTML100 để xem; source/hash/token/label/split gates, regression và Git transport check pass rồi commit.

PASS khi mọi100 hàng có disposition được kiểm và derivative chỉ giữ hàng đạt, mọi pair<=384, >=2 negative khác nội dung/câu, không partial làm negative, không protected overlap còn mở, evidence/hash và kết quả đã ghi/commit. Nếu admission không thể chứng nhận từ registry hiện có thì đóng `STOP_NOT_MET_GLOBAL_ADMISSION_EVIDENCE` cho phần đó nhưng vẫn hoàn tất audit/coverage/receipt; không hạ gate hoặc coi100 câu đủ để train. Không tự đưa vào TRAIN tổng khi chưa có validation/test và baseline cùng giao thức của dataset280.

### Checkpoint hoàn tất audit gộp100 (2026-11-01)

- Derivative hiện hành: `reports/unified37-merged100-v3/`; lệnh tái kiểm `py -3.12 -m tools.data.question_merge100 --verify`. Gồm review HTML, báo cáo, câu hỏi, disposition, kiểm cấu trúc và bundle audit có pin nguồn/review.
- Kết quả:100 câu,100 positive+388 negative; mỗi câu ít nhất2 negative khác nội dung; max376/384 token. Nguồn/split488/488 PASS; không overlap Gold283/validation40; không mâu thuẫn nhãn cùng query/fact revision/passage. Không mở Gold/test và không gọi provider.
- Rà trùng:93 cặp triage thủ công (73 khác biệt,20 overlap một phần), không phát hiện duplicate hoàn toàn trong tập triage; không coi đây là chứng minh unique tuyệt đối. Giữ cả100 câu.
- Sửa derivative:3 câu đổi scope/fact và rejudge đủ15 pair;5 metadata topic/intent/style được khôi phục từ query/fact nguyên vẹn. Câu NĐ158 Điều44 giữ page điều khoản59, ghi runtime heading-context58–59; đây là kiểm tra markdown/hash, chưa mở ảnh PDF.
- Coverage của 100:6/9 topic,13/33 văn bản canonical,8 source groups; thiếu quy tắc đường bộ, xử phạt/điểm, hạ tầng/khai thác. Đây là phân bổ mẫu, không phải coverage toàn corpus/proposition.
- Git transport: sau commit54df9cb3,11 artifact ở mỗi next50 edition có blob CRLF/LF lệch manifest; working bytes vốn khớp pin. Đã thêm `-text`, khôi phục và kiểm Git index: next50-v1 38/38, v2 40/40 khớp. v1 vẫn bị invalidated; đây chỉ sửa transport bytes, không phục hồi nhãn PASS của v1.
- Kiểm thử: `py -3.12 -m pytest tests/test_question_merge100.py -q` →4 passed; exporter build và verify100/100,30 artifact hash. `train_admitted:false`, `current_law_certified:false`; đây chưa phải dataset train-ready.
- Đối chiếu số lượng: V72 hiện có66 ID TRAIN; 100 ID của derivative không trùng các ID đó. Nếu cả166 được revalidate và admitted thì còn34 slot tới mục tiêu200 TRAIN, không phải100. Trạng thái 100 câu hiện tại vẫn là source-relative candidate, chưa admitted.
- Tiếp theo: revalidate/reconcile ID166 theo controller hiện hành trước khi nhận TRAIN; chỉ khi pass mới chốt capacity còn34. Độc lập freeze validation40/test40 theo protected source group và chạy baseline cùng protocol. Không sinh câu bù trong checkpoint audit này.

## Reconciliation checkpoint V72 + merged100 (2026-11-01)

- Read-only controller: `reports/unified37-question-reconciliation-166-v1/`; manual crosswalk derivative: `reports/unified37-question-reconciliation-166-v4/`. V1 remains a preliminary snapshot; V4 is the current manual-crosswalk receipt. Re-run: `py -3.12 -m tools.data.reconcile_question_pool_166 --verify`, `py -3.12 -m tools.data.reconcile_question_pool_166_v2 --verify`, and `py -3.12 -m pytest tests/test_reconcile_question_pool_166.py -q`.
- Membership is 66 V72 current TRAIN decisions + 100 merged source-relative candidate IDs = 166 unique IDs. This is not 166 admitted rows. 100 candidates remain globally unadmitted; no additions to TRAIN.
- Crosswalk: manually reviewed 22 rows against source/ledger hashes. 18 map to 22 bounded unit IDs; 10 have full bounded-unit scope and 8 are scoped subset/summary/shared-consequence mappings (not full-unit coverage). Four remain gap proposals; no bounded Silver ledger mutation. The other 78 merged100 rows still require semantic fact-scope review before treating mappings as coverage.
- Critical parser family issue: `unified37-b02-a-030` and `a-031` point to ND-156 Appendix I `Ghi chú` content on page 17 but inherited `ND-156-2024::dieu_29`; actual Điều 29 is page 13 and Appendix I starts page 14. This is a structural family mismatch, not verified OCR text corruption. The source edition is `unapproved_overlay_draft` and not image-confirmed. Both stay blocked pending source-image check, new appendix family/group revision, exact split witness and label rejudgment. Do not reuse their Article 29 witness.
- V72 still has two fact revisions pending and two bounded-ledger gap facts across three questions. Keep gaps as proposals, not appended Silver rows. Validation40 preflight passes but the locked +0.02 nDCG threshold exceeds 1.0; no model selection. No dedicated independent test40 artifact found by directory name. Gold/test text unopened; provider calls 0.
- Current gate `PENDING_NOT_TRAIN_READY`. Next: propose source-bound revisions for two ordinary merged100 gaps and the V72 fact/gap mappings; resolve the ND-156 appendix identity safely; revalidate affected labels; create independent hard validation40 and test40 using allowed source groups; rerun global admission and 200-TRAIN capacity. Only then continue toward the locked 550 TRAIN/70 validation/100 test target. Do not generate more questions or declare training-ready until the evaluation/split gates are resolved.

### Source-bound unit revision proposals (2026-11-01)

- Created `reports/unified37-question-source-unit-proposals-v1/`; verify with `py -3.12 -m tools.data.build_question_pool_unit_revisions --verify` and regression `py -3.12 -m pytest tests/test_reconcile_question_pool_166.py -q`.
- Six proposals have exact source quotes/hash checks: two narrower fact revisions for existing Silver units previously marked unsupported, two separate bounded-unit proposals for the two facts in `authoring-v3-12`, and one unit-gap proposal each for `unified37-pilot50-038` and `unified37-b02-b-006`.
- These are source-bound proposals only. No ledger rows appended, no question rows changed, no TRAIN admission, no current-law certification, no Gold/test opening, provider calls 0. The two ND-156 Appendix I note rows are intentionally excluded pending source image and family/split repair.
- Next gate: independent scope review of each proposed unit and source family; only then create a new bounded-ledger revision and rejudge affected question mappings. Continue the separate 78-row merged100 crosswalk and validation/test blockers; do not count these proposals as TRAIN or denominator coverage yet.

### Context-complete unit proposal revision (2026-11-01)

- V1 proposal artifact remains immutable. V2 at `reports/unified37-question-source-unit-proposals-v2/` supersedes it for review because its quotes include local context that disambiguates repeated phrases and supplies the grammatical subject. The ND-218 refusal clause now includes the Chinese-vehicle scope; ND-156 fee responsibility includes the complete clause; ND-67 insurance-scope proposal includes the lead-in identifying the insurer as responsible.
- V2 checks exact normalized source spans, retaining page marker removal and whitespace collapse only. This resolves source-text identity/scope for the six proposals, but does not append the Silver ledger or admit TRAIN. Run `py -3.12 -m tools.data.build_question_pool_unit_revisions --verify` and the reconciliation regression.
- Continue with independent unit-scope review and a new bounded-ledger derivative; the original 613-unit ledger remains unchanged. Keep the two Appendix I questions blocked for source image and parser-family repair.


## Checkpoint: merged100 source-unit crosswalk closure — 2026-11-01

- Current crosswalk: `reports/unified37-question-reconciliation-166-v7/`; 100/100 rows reviewed, 96 mapped to source units, 4 gap/family blockers. Of the 78 newly reviewed rows, 65 map to one unit, 8 need a union, 5 are scoped subsets. No question/source edits and no TRAIN admission.
- Six V3 proposals have exact source-quote checks after page-marker removal and whitespace normalization. V5/V6 are invalidated; V7 is current. Original Silver ledger of 613 rows remains unchanged.

## Checkpoint: unit/candidate rejudge and Appendix I lineage — 2026-11-01

- Derivative: `reports/unified37-question-unit-rejudge-v1/`; verify with `py -3.12 -m tools.data.build_question_pool_unit_rejudge_v1 --verify`. Rejudged 7 questions and 27 candidates: 7 full, 20 none, 0 partial, 0 uncertain; no old label changed, no query/fact/positive edit, no ledger append, no admission. Six fact mappings are consolidated into 5 proposals so the two facts in `authoring-v3-12` do not create duplicate bounded units.
- PDF images confirm `unified37-b02-a-030` and `...031` are Notes 1 and 2 in Appendix I; Article 29 ends on physical page 13.
- Lineage audit: `reports/unified37-question-lineage-audit-v1/audit.json`. Eligible138 has 0 exact Appendix-I family/chunks; 23 rows share the document group but are not witnesses for the new family. Source-block ledger and relation closure have no explicit ND-156 entry; protected audit has 283 families but no explicit ND-156 family. Since the new family is absent, this does not prove no heldout relation and does not admit TRAIN. Keep both questions pending a runtime chunk/family revision, exact split witness, and protected-scope binding; do not call this leakage.
- Relation-map now recognizes `phu_luc_<Roman|Arabic numeral>` families, but this only fixes identity parsing; missing component decision still returns `STOP_NOT_MET_FAMILY_MAP`, `train_admitted=0`. Tests: relation-map 5 passed; rejudge + reconciliation 8 passed. Graphify incremental update completed; it warned that 9 SQL files lack `tree_sitter_sql` and one C++ header in `.venv-cloak-test` was partly extracted; unrelated to dataset gates.
- Gold/test question text unopened; provider calls 0; no TRAIN admission or current-law certification.

## Evaluation readiness — 2026-11-01

- Validation40 exists: 40 questions, 40 relation components, 8 documents. Baseline v2: nDCG@10 0.9815464877, MRR 0.975, candidate recall@10 1.0. Locked preflight gain +0.02 implies nDCG 1.0015464877, above the maximum 1.0. Preserve it as a regression anchor; do not lower the threshold retrospectively.
- No independent test40 found. Keep the existing validation as regression, pre-register a prospective validation with feasible headroom, and build a disjoint test40 only after exact split/protected-registry proof. Do not open Gold/test text.

## Next locked steps

1. Build a versioned runtime chunk/family for the Appendix I notes; regenerate relation/component, exact split, and protected-scope witnesses. Keep pending if evidence is insufficient.
2. Create a bounded-unit derivative from the 5 reviewed proposals; preserve the 613-row parent ledger and rejudge affected mappings. A proposal PASS alone never admits TRAIN.
3. Resolve the remaining 4 merged100 blockers and 4 fact/unit issues across 3 V72 questions using current hashes/controller and exact split witnesses.
4. Build independent test40 and prospective validation under a pre-registered protocol.
5. Combine 200/40/40 only after label, quote, pair384, exact split, family/component, and protected-scope gates pass; then run baseline and learning curve.

Status remains `PENDING_NOT_TRAIN_READY`. No corpus/production changes. The corrupted-encoding tail has been replaced by this UTF-8 checkpoint.

## Follow-up checkpoint — ND-156 appendix family parser — 2026-11-01

- Đã sửa `traffic_corpus/chunking/splitter.py`: gặp heading `Phụ lục I–VI`, splitter đóng article đang mở, đặt family riêng, giữ table/page blocks, và gắn “Ghi chú:” vào từng note chunk. Test hồi quy chứng minh Điều 29 không còn chứa nội dung phụ lục.
- Candidate riêng `reports/unified37-nd156-appendix-family-v1/`: 221 chunks (29 điều và 6 appendix families); 9/43/11/12/2/16 chunks lần lượt cho Phụ lục I–VI. Hai quote Ghi chú 1/2 khớp duy nhất với `ND-156-2024::phu_luc_i::0135` và `::0136`, physical PDF page 17 / printed page 4.
- Base corpus được pin ở `C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2/build/base/corpus_v1_chunks.jsonl`: 5,030 chunks/19 docs, chưa có ND-156; không có runtime/base mutation. Candidate này chưa phải runtime index.
- Còn một warning preamble ở trang 1 của văn bản; nội dung đầu văn bản được giữ thành chunk, không bị xóa. Kiểm tra `tests/test_chunking_unit.py` + `tests/test_phase10_traffic_splitter.py`: 26 passed.
- Split/protected-scope chưa được chứng minh cho family mới. Hai câu vẫn pending; không dùng witness Điều 29 cũ, không sửa source question, không admission.
- Bước kế: tạo relation/component và exact split/protected witnesses cho family/chunks mới từ registries đã pin. Nếu witness không tạo được, giữ hai câu pending. Chỉ sau đó mới xem xét đưa candidate corpus vào một edition mới của runtime; không đụng base corpus hiện hành.
- Kiểm tra hồi quy mở rộng: `py -3.12 -m pytest tests/test_chunking_unit.py tests/test_phase10_traffic_splitter.py tests/test_question_pool_train_v1_relation_map.py tests/test_build_question_pool_unit_rejudge_v1.py tests/test_reconcile_question_pool_166.py -q` → 40 passed. Read-only parse toàn bộ `data/laws/unified37/v1/sources/markdown` → 37/37 tài liệu parse, 0 exception, 0 duplicate chunk ID; 10 tài liệu có 3,579 chunk phụ lục. Có 34 warning preamble, được giữ nguyên; lần audit này không sửa/xóa warning hay nội dung.
