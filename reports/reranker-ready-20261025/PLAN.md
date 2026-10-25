# Hoàn thiện dữ liệu reranker — điều phối nối tiếp

## Plan kế tiếp đã viết — 2026-10-26

`COVERAGE_EXPANSION_PLAN.md` là plan chủ đạo cho sinh bổ sung theo gap; `coverage-plan-baseline-20261026.json` là bằng chứng prepare read-only. Chưa gen câu mới. Bắt đầu inventory fact/source/split, pilot40 rồi wave50;500 tổng chỉ checkpoint, không bù paraphrase. Đọc gate/budget/STOP trong plan trước khi triển khai. Các đoạn “dừng trước gen” bên dưới là trạng thái kết thúc nhánh audit cũ, không cấm nhánh mới khi người dùng duyệt thực hiện.

## Trạng thái mới nhất: audit toàn bộ đã kết thúc

Theo yêu cầu dừng trước sinh thêm, đã khóa `semantic-audit-v1/frozen-draft.jsonl`:378 câu Silver/1.098 negative. 498 câu đầu vào đều có review/disposition;120 quarantine (106 chỉ trùng nghĩa,12 positive/context,2 thiếu negative). Đã rejudge19 fact,18 positive đạt. Integrity PASS,46 tests PASS. Chưa train, chưa sinh validation/test hoặc câu bù. `semantic-audit-v1/REPORT.md` và frozen-summary.json thay thế các số checkpoint cũ. Bước tiếp theo cần một nhánh riêng cho thiết kế/gen dữ liệu mới và evaluation; không tự chạy trong scope hiện tại.

## Checkpoint hiện hành — bước 1–2, 2026-10-25

Tiếp nối sau yêu cầu sửa: `corrected-v1/REPORT.md` là trạng thái hiện hành. Đã sửa 7 fact và rejudge20 cặp; loại2 query trùng, chuyển1 cặp sang uncertain, dedup8 negative nội dung. Edition498 câu/1.439 negative/min2, targeted repair PASS và integrity PASS. Bản500 gốc giữ nguyên; số491 ở checkpoint trước là lịch sử. Vẫn train_ready=false, không sinh validation/test hay train trong scope này.

Người dùng giới hạn scope: audit nhãn và xuất thống kê/HTML; bước 3 sinh validation/test để sau. Kết quả và bằng chứng tại STEP12_REPORT.md và step12-summary.json: kiểm cơ học PASS, 500/500 min2 với 1.452 negative; semantic gate STOP_NOT_MET vì 9 câu quarantine (7 fact chung chung, 2 trùng ý), draft provisional 491. Không coi draft là đã chuyên gia duyệt. Full/partial/missing xuất riêng; chưa train/deploy. Hành động kế: sửa fact và rejudge nhãn liên quan, xử lý trùng nghĩa; không tự sinh bộ mới để bù số. Các ghi nhận account/blocker bên dưới là lịch sử; trạng thái live theo live-reranker-contract.json.

## Ghi nhớ để triển khai sau: learning curve và triển khai model

Mục tiêu dự kiến 2.000 câu train đạt chuẩn + 200 validation + 200 test độc lập; đây là mốc thiết kế, chưa có bằng chứng là số lượng tối ưu. Các tập phải tách theo nhóm nguồn/intent/quan hệ văn bản, không random paraphrase. Chỉ sinh đủ từng mốc khi nguồn có nội dung mới, không nhân biến thể lấy số lượng.

Thứ tự: 500 positive hiện tại → kiểm định positive/negative và tạo validation/test riêng → đo baseline model hiện có trên cùng candidate pool → train trên Colab Pro+ mốc 500 → so validation → nếu có lợi, mở 1.000 rồi 2.000. Dự kiến 4–6 negative đã xác minh/câu, gồm hard và easy; chưa được tự gán mọi chunk không có nhãn là negative. Không dùng test cuối để chọn hyperparameter hoặc quyết định mỗi vòng tăng dữ liệu.

Điểm ngừng tăng số lượng: cải thiện MRR/nDCG không rõ hoặc all-hit giảm. Báo số tuyệt đối, phân nhóm lỗi và biến thiên qua seed/ước lượng bất định trước khi kết luận; không tự đặt kết quả kỳ vọng thành kết quả đã đạt. Khi không cải thiện, sửa nhãn/negative/độ phủ trước, không tiếp tục sinh vô hạn.

VPS chỉ chạy inference/benchmark, không train. Trước hết có thể benchmark model hiện tại trên VPS đúng dự án để lấy baseline nếu xác nhận được môi trường. Model train từ Colab chỉ đưa lên staging VPS sau khi offline validation tốt, export ONNX/INT8 và kiểm parity. Đo MRR/nDCG/Recall/all-hit, P50/P95, CPU/RAM và concurrency; đạt gate mới thay bản demo, có manifest/rollback. Không deploy model mới chỉ vì đủ 500 câu.

Blocker hiện tại: profile Daytona local chỉ nhìn thấy sandbox trống corpus_law_vps và sandbox dự án 2048; chưa xác định BE pháp luật. Không coi sandbox tên corpus_law_vps là đúng môi trường nếu chưa có code/process/config được xác minh.

Cập nhật sau đăng nhập lại 2026-10-25: đã thấy đúng sandbox 75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7. Read-only xác nhận live v83, reranker v2 INT8 bật, candidate_k=50, threads=4, max_length=384; hash tokenizer và onnx_reranker.py khớp local audit. Xem live-reranker-contract.json. Blocker tài khoản đã gỡ; còn kiểm query thực theo request và evaluation set. Không deploy/restart.

Nguồn gốc: 500 Silver, sau dedup/token audit còn 444. Bản gốc bất biến.

1. Xác nhận live bằng Daytona profile hiện có. Nếu không có sandbox pháp luật, lưu blocker và tiếp tục việc local; không can thiệp sandbox dự án khác. Local contract: query hiện tại + `_candidate_text` của chunk, 384 token, tokenizer v2 có hash.
2. Sinh bù 56 ô, quota topic/style giữ theo backlog; loại source bị cắt dở, TT13 ngoài đường bộ, nguồn Gold. Tối đa 3 attempt/ô; gate schema, exact quote, body visibility, dedup >=0.80 với toàn bộ câu giữ, Gold-neighbor judge và style. Nguồn/phương pháp phải giữ cùng split. Không tạo giả query chuẩn hóa.
3. Nếu đủ 500 cặp, mine 3 candidate negative/câu từ corpus train (BM25/TF-IDF local diagnostic, không gọi đó là production retrieval). Chấm label độc lập với LLM: chỉ nhận negative khi hỗ trợ 0 facts, không có giả định/nhầm phiên bản. Chỉ near similarity không đủ nhận negative. Tối thiểu 2 verified negatives/câu; không đủ thì quarantine pair.
4. Nghiệm thu schema, source hash, quote/token, dedup, provenance negative, export HTML/report/bundle draft. Chưa train. Gate cuối: đủ 500 positive +2 negative/câu và live contract verified mới PASS train-ready; nếu không thì STOP_NOT_MET, số thực đạt và blocker rõ ràng.

Budget 3 vòng refill + tối đa 180 request model cho refill/negative stage; provider 3 lỗi liên tiếp thì dừng. Không giảm gate để đủ số, không xóa dữ liệu cũ, không đổi production. Chưa bao gồm tạo bộ validation/test độc lập mới; thiếu bộ đó cũng khóa train.

Nhánh hoàn thiện sau 482: người dùng tiếp tục yêu cầu sinh đủ. 18 ô thiếu được phép đổi nghiệp vụ sang nguồn đường bộ chưa dùng, giữ style, source split/caps và toàn bộ quality gate. Ghi mọi thay đổi quota trong quota-reallocation.json. Tối đa 2 lượt bổ sung, tổng request vẫn trong budget. Không giữ quota hẹp bằng biến thể lặp. Đây là 500 positive candidates, chưa gọi là train-ready.

Checkpoint live 2026-10-25: `daytona list -f json` chỉ trả b9b9c3ed (corpus_law_vps, trống) và 07678e1b (2048pvp); read-only exec xác nhận không có /home/daytona/traffic-rag. Profile local chỉ có initial. https://apipl.tuanpq.com/health trả 404. Tiếp tục local, giữ live_contract_verified=false.
