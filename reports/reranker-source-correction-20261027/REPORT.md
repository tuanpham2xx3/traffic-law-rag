# Sửa nguồn và ranh giới điều/chương — 2026-10-27

## Checkpoint tiếp tục sau4bdd09dc — đang rejudge riêng

`four-mapping-review.json`:3mapping đã có đề xuất đích duy nhất; s500_0394 từ Điều17 cũ về Điều47 khoản5g/h, giao familyGold đã khóa→loạiTRAIN. Mỗi đoạn mới chỉ hỗ trợ1/2fact. Đây là xung đột dataset nguồn đã xác minh, không tự kết luận modelproduction đãtrain mẫu này.

`relations-v2`: kiểm70Goldhashes trướcparse,142familiesGold,61exact+230lexicallinks; giữoldgroupunions vàdomainTT13road-only.280đoạn qua gate cấu trúc/phạm vi đểrejudge, khôngadmittrain. Gold/heldout/conflict/unknown bịexclude/quarantine.

Queue mới354=326baseline+28mới,111quarantine cólýdo. `../reranker-rejudge-20261027` cóbudgetmới1000request/12Mreportedtokens,2worker/600s/2attempt/3failSTOP; old400/6M khôngđổi. Đang scope→rawaudit→oldnegative-rejudge/mining thật→semanticneighbors→audit/freezeSilver. Khôngsinhmới/train/deploy. Các trạng tháiSTOP bên dưới là checkpoint trước khi người dùng giao tiếp tục, giữ để truyvết.

Trạng thái: **CANDIDATE_ONLY_SOURCE_SPLIT_HOLD**. Đã sửa lỗi parser được tái hiện và dựng nguồn ứng viên mới; chưa mở train/generation. Production và nguồn cũ giữ nguyên.

## Đã kiểm chứng

- Nhìn PDF NĐ168 trang vật lý93/111: dẫn chiếu Điều42/43/44 nằm trong khoản2 Điều45; khoản3 tiếp dưới cùng điều. `pdf-source-verification.json` lưu source hash và ảnh đã xem.
- Bare-comma “Điều42, Điều43…” không còn được nhận heading. Quét19 Markdown luật thấy9 dòng loại này, không còn match heading sau sửa.
- Dòng “Chương III” đứng riêng không còn bị nhập vào khoản trước; khi chuyển chương thì reset Mục.
- Dẫn chiếu có dấu heading giả “# Chương III của Nghị định này…” và “# phần của hệ thống…” được giữ trong body, không còn xóa như tiêu đề chương. Số chương/phần phải là Roman hoặc chữ số.
- Các lỗi có regression đã thấy FAIL trước khi sửa, sau đó chạy toàn suite liên quan. Một sửa thử quá rộng loại cả tiêu đề “QUY ĐỊNH CHUNG” đã bị test chặn và được thu hẹp; candidate-v4 chứa code đó chỉ là thử nghiệm, không dùng.

## Candidate đang dùng để đối soát

`candidate-v5/source-corpus.candidate.jsonl`:5.616 chunks =5.034 đoạn luật +582 diễn giải bảng giữ nguyên chính xác. Cả20 doc_id vẫn có mặt;9 file form raw không bị đưa vào index luật. Bản gốc5.612 chunks không thay đổi.

Mapping ban đầu:4.062 body/path khớp,1.478 body khớp nhưng metadata khác,43 mơ hồ do body lặp,17 fragment gộp cần kiểm và12 chưa map trực tiếp. Các bộ đếm này không phải lỗi mất chữ hay tự duyệt nhãn. Dựng lại chương/Mục làm thay metadata hàng loạt nên không được chỉ sửa3 positive đã biết.

Điều45 ứng viên có4 chunks, đều thuộc ChươngIII. Khoản2 đã gộp lại phần mở đầu và dẫn chiếu; khoản3 gắn đúng Điều45. Dẫn chiếu ChươngIII của Điều50 được giữ trong body; không còn chapter giả chứa “của Nghị định”. Các số mapping cuối và evidence bảo toàn nội dung nằm trong `candidate-v5/content-mapping-audit.json` khi hoàn tất.

58 test liên quan PASS trong2.15s: boundary/parser, mapping, chunking, bảng, validity metadata/migration. Đây là kiểm thử phần mềm, không phải Recall/MRR hoặc tỷ lệ đúng Silver. Suite validator campaign145 test đã PASS ở checkpoint trước, không cộng thành tỷ lệ chất lượng chatbot.

## Còn khóa

**Gate kết thúc nhánh này: STOP_NOT_MET_REJUDGE_PREFLIGHT.** `candidate-v5/rejudge-preflight.json` đo workload465 câu (378baseline+87 mới),461 có đích mapping duy nhất và quote còn trong pair384;4 câu chưa có đích cần xử lý. Quote còn thấy không chứng minh scope/fact đúng. Với batch3 đã khóa, chỉ378baseline cũng cần tối thiểu126request, trong khi campaign cũ chỉ còn74. Toàn465 cần tối thiểu155request, chưa gồm1.302 negative pairs, dedup/retry. Không tăng budget hoặc gửi một nửa rồi hết lượt.

Proxy796.159tokens đo bằng tokenizer reranker trên payload không phải Gemini billedtokens; khả năng vừa trần token provider chưa xác định. Không quy đổi proxy thành chi phí thật. Nhánh này không gửiAPI mới.

Hành động bị khóa kế tiếp: hoàn tất quan hệ nguồn/split và4 mapping chưa rõ; mở manifest/budget rejudge riêng đủ toàn workload (có preflight negative/dedup/retry), rồi duyệt lại labels theo source revision mới. Không chuyển budget cũ hoặc bỏsourcehold âm thầm. Mục tiêu550 chưa đủ điều kiện mở lại.

Kiểm thử cuối: **203/203 PASS trong24.27s** trên27 module pytest (parser/chunking/bảng/validity mapping và các validator campaign). `verification.json` lưu hashes code. Không dùng203test làm tỷ lệ trả lời đúng.

Đối soát candidate-v5:72/72 ca mapping khó có bằng chứng bảo toàn nội dung,0 ca thiếu bằng chứng; không tự giải quyết43 ID mơ hồ. Báo cáo split bảo thủ đã đối chiếu70 Gold inputs khớp hash và142 family Gold tường minh:1.196 đoạn giữ đề xuất nhóm train cũ,1.834 Gold loại,280 test và205 validation loại,1.277 family chưa có split,220 đoạn có nguồn gốc điều thay đổi cần quarantine. Chưa tính lại near-duplicate/quan hệ nguồn toàn bộ.

Baseline workload sau rebind:341 câu giữ nhóm cũ nhưng phải rejudge scope/token;37 câu quarantine cần rà nguồn/revision, **không phải37 câu sai đáp án**. Ba câu NĐ168 đã biết đều về đúng Điều45 nhưng family45 chưa có split nên không đưa vào train. Báo cáo này chỉ là đề xuất, không sửa splitmanifest cũ.

Không sao chép validity cũ sang đoạn luật mới như thể đã xác minh lại. Manifest lưu current Markdown hashes nhưng manifest build lịch sử không pin từng Markdown; chỉ xác minh snapshot corpus lịch sử trùng byte. Không tuyên bố mọi Markdown hiện tại giống byte build cũ.

Phải đối chiếu split/Gold/heldout bằng canonical family mới; ambiguous/changed mapping chưa tự duyệt nhãn. Sau đó rà lại positives/negatives ảnh hưởng và378 baseline theo scope/token384. Chỉ thay hold bằng quyết định có hash trỏ edition mới đạt gate. Chưa tạo câu mới, chưa train, chưa thay BE/FE hay build index production trong nhánh này.

Theo plan duy nhất `../reranker-ready-20261025/COVERAGE_EXPANSION_PLAN.md`. Raw/nguồn campaign cũ đã commit56f4c278 để không mất dấu vết.
