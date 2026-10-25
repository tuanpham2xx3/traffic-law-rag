# Nghiệm thu sửa cặp dữ liệu đầu vào reranker

Trạng thái **STOP_NOT_MET cho mục tiêu đủ 500 cặp**. Bước kiểm định/lọc đã chạy hết; không coi 444 cặp còn lại là bộ train hoàn chỉnh.

## Kết quả có bằng chứng

- 500 ID đầu vào được đối soát, không sửa bản gốc.
- Giữ 444 positive candidates; cách ly 56. Chưa tạo label negative, chưa train.
- 57 cặp có cosine TF-IDF ký tự >=0.80 trong cùng source group, gom và loại 54 câu thừa. Đây là lọc bảo thủ, có thể loại một số câu khác nhau về điều kiện; bản gốc vẫn giữ để review.
- 0 cặp >=0.80 khác source group ở phép đo này; không phải chứng minh không còn trùng ngữ nghĩa.
- 3 câu thiếu evidence sau pair-token truncation 384; 1 trong số đó đồng thời thuộc cụm gần trùng. Tổng 56 = 54 + 3 - 1.
- 33/33 test regression PASS, gồm 6 test mới về truncation offsets, quote không có trong runtime passage và cụm lặp liên thông.

## Hợp đồng được kiểm tra

Code local `OnnxCrossEncoderReranker` nhận query và `_candidate_text(chunk)` = heading_text nếu có + text/content/enriched_text_lite. Tokenizer pair dài tối đa 384; kiểm evidence bằng sequence_ids và offsets ký tự, không so token ID vì từ lạ có thể cùng UNK.

Tokenizer v2 trong workspace cũ được sử dụng làm công cụ kiểm định, hash ghi ở report.json. Chưa xác nhận BE live chạy chính tokenizer/config này. Các query ở đầu ra hiện vẫn là standalone user query; chưa giả mạo chúng thành query/claim được tầng trên chuẩn hóa.

## Ba câu bị truncation

| ID | Chunk | Pair tokens trước cắt |
|---|---|---:|
| s500_0244 | ND-241-2026::dieu_22::0171 | 573 |
| s500_0364 | ND-165-2024::dieu_56::khoan_3::diem_a::0575 | 480 |
| s500_0477 | ND-241-2026::dieu_22::0171 | 560 |

Các facts về dự án tương tự/nộp giá trị nhượng quyền nằm sau vùng reranker nhìn thấy. Không thêm cửa sổ evidence tùy ý vào train vì runtime hiện không dựng passage như vậy. Nếu chọn windowing thì phải sửa/test cả runtime và bundle; nếu giữ runtime thì sinh câu khác từ vùng evidence nhìn thấy.

## Artifact và lệnh

- positive_candidates.jsonl: 444 query–passage gốc, facts, token audit, hash, cluster.
- quarantine.json: 56 ID và lý do loại.
- replacement_backlog.json: ô cần bù theo topic/style; không giữ câu lặp để lấy đủ 500.
- review.html: tất cả 500 quyết định và passage runtime.
- report.json: số liệu/hash/provenance và điều kiện dừng.

Lệnh: `py -m tools.data.repair_reranker_dataset`; `py -m unittest tests.test_reranker_dataset_repair tests.test_synthetic_pilot_validation tests.test_synthetic_pilot_v2 tests.test_synthetic_500`.

## Hành động tiếp theo đã xác định

1. Capture query và tokenizer/config thực tại điểm gọi reranker của BE được chọn; không mặc định mọi query đều là claim đã chuẩn hóa. Code local vừa kiểm cho thấy có nhánh gọi reranker trực tiếp bằng query hiện tại, nên câu nói trước đó rằng reranker luôn nhận query chuẩn hóa là chưa đủ chính xác.
2. Sinh bù 56 ô từ nguồn train đã khóa; mỗi mẫu phải qua dedup, token visibility và judge trước khi nhập lại. Cần tiêu chí văn phong thực chất, không chỉ thêm "cho mình hỏi".
3. Mine candidate negatives từ retriever thực, reviewer xác nhận không phải positive/partial support hay khác phiên bản; chưa xác minh thì giữ unlabeled.
4. Tạo validation/test riêng và mới đóng gói thử train. Không hứa chỉ số MRR tăng khi chưa đo learning curve.

Không dùng "500/500 sau lọc" làm chứng cứ đúng 100%. Việc sửa này làm số lượng giảm để thể hiện chất lượng thật; chưa hoàn thành toàn bộ yêu cầu dữ liệu train.
