# Kế hoạch phân chia và dựng câu hỏi từ bộ37 nguồn

## Quyết định hiện tại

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


## K?t qu? checkpoint pilot50 ? 2026-11-01

?? nghi?m thu pilot **50 c?u m?i, 2 l? ? 25** b?ng verifier ch? ??c v? receipt review ??c l?p. K?t qu?: `PASS_PILOT50_SOURCE_LABEL_TOKEN_REVIEW`; ngu?n h? tr? 50/50, review pass 50/50, kh?ng c?n pending; 50 positive + 100 negative = 150 c?p, max **252/384 token**. Pool v? tokenizer kh?p hash ?? pin; m?i quote ???c ki?m tr?n ngu?n ?? kh?a; split witness l? TRAIN ch?nh x?c v? kh?ng ch?ng 40 component validation m?i ho?c protected Gold. Provider calls 0; n?i dung test kh?ng m?.

Batch02 v1 ???c gi? b?t bi?n v?i 6 verdict `revise`; batch02-v2 b? sung heading ngu?n ch?nh x?c v? s?a ph?m vi c?u h?i. Kh?ng ghi ?? revision c?. Focused tests: `py -3.12 -m pytest tests/test_question_pilot50_gate.py tests/test_question_pool_train_v1_dataset.py tests/test_unified37_relation_bindings.py -q` ? **37 passed**. Receipt cu?i: `reports/unified37-question-pilot50-v1/verification-v1.json`; manifest/hash pins: `reports/unified37-question-pilot50-v1/manifest-v1.json`; b?n xem nhanh: `reports/unified37-question-pilot50-v1/review.html` (?? d?ng l?i t? c?ng c?u h?i, chu?n h?a CR hi?n th?; kh?ng ??i nh?n/ngu?n).

**Gi?i h?n:** 50 c?u ??t pilot source/label/token/review gate, nh?ng v?n l? draft ch?a nh?n TRAIN ch?nh th?c; ch?a ch?y train model. Negative hi?n ch? y?u d? v? ?t ?a d?ng; novelty l? Codex review so v?i c?c m?u TRAIN ?? ki?m tra, kh?ng ph?i m?u s? ng? ngh?a to?n corpus. Kh?ng tuy?n b? coverage to?n37 ngu?n, hi?u l?c ph?p l? hi?n h?nh, ho?c full top-50 retrieval relevance. Checkpoint n?y ho?n t?t scope pilot50; h?nh ??ng k? ti?p l? t?o revision ri?ng cho mining negative kh? v? global dataset-admission/top-50 relevance audit tr??c khi g?p v?o TRAIN.
