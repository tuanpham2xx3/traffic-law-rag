# TRAIN v1 Completion Design

## Mục tiêu

Chuyển checkpoint fast-lane hiện tại thành một luồng có thể chạy lại, đi từ
120 body đã review đến dataset reranker hợp lệ, model candidate và benchmark
cuối. Mỗi stage chỉ được dùng output đã pin hash của stage trước và phải có
nhánh xử lý khi gate không đạt.

## Điểm bắt đầu đã khóa

- Commit đầu vào: `bc10532b`.
- Review: 120/120 body có disposition; 114 source-supported, 6 blocked,
  125 answer unit, provider calls = 0.
- Pinned inventory: 120/120 body khớp text và body hash.
- Current base chunks: 120/120 text khớp; 77/120 `content_hash` khác receipt.
- Current split: 116 quarantine; 4 `split=train` nhưng `train_admitted=false`;
  0 body được admit.
- V72: không có exact Gold-family overlap, nhưng cả 16 candidate family vẫn
  thuộc quarantine source/scope; protected closure chưa được chứng nhận.

## Nguyên tắc

1. Không sửa artifact lịch sử; mọi thay đổi là derivative revision mới.
2. Text khớp nhưng hash khác là lineage/rebind issue, không tự gọi là lỗi OCR.
3. `split=train` không đủ; chỉ hàng có `train_admitted=true`, source group và
   component witness hợp lệ mới được dùng cho TRAIN.
4. Quarantine không tự chứng minh Gold leakage. Phải kiểm exact chunk, family,
   component và Gold-blocked registry.
5. Gold/heldout không được dùng làm positive, partial hoặc negative của TRAIN.
6. Một body có thể sinh 0 hoặc nhiều answer unit; blocked body không sinh câu.
7. Một câu hợp lệ phải có query tự nhiên, required facts có quote nguyên văn,
   positive/partial/negative đúng nhãn, source/version/page, split và provenance.
8. Candidate chứa đáp án phải thành positive hoặc partial; không được làm negative.
9. Validation chọn model; test chỉ mở một lần khi model và threshold đã khóa.
10. Không huấn luyện hoặc benchmark model mới khi dataset gate chưa PASS.

## Quy tắc chia part cho question pool

- Chỉ chia part sau khi Task 2 đã freeze danh sách answer unit được admit.
- Mỗi part có tối đa 25 câu hỏi canonical đã deduplicate; câu paraphrase gắn vào câu canonical và không tính thành câu riêng.
- Part cuối có thể ít hơn 25. Tổng số part được tính từ số câu thực tế sau khi sinh và deduplicate, không suy ra từ 125 answer unit checkpoint.
- Mỗi part phải có manifest/count riêng: answer unit đầu vào, câu thô sinh ra, câu canonical sau dedup, PASS, sửa, dropped/blocked và lý do. Không qua part kế tiếp cho đến khi disposition của part hiện tại đã được ghi đủ.
- Không ép mỗi answer unit phải có câu; có thể sinh 0 hoặc nhiều câu nếu khác proposition/intent thực sự và không trùng coverage.

## State machine

```text
FAST_LANE_REVIEWED
  -> SOURCE_REBOUND
  -> SPLIT_ADMITTED
  -> QUESTION_POOL_VERIFIED
  -> DATASET_FROZEN
  -> BASELINE_RECORDED
  -> MODEL_TRAINED
  -> ONNX_PARITY_PASSED
  -> VALIDATION_PASSED
  -> TEST_OPENED
  -> RELEASE_CANDIDATE
```

Mỗi mũi tên có gate riêng. Gate fail quay về đúng stage sở hữu nguyên nhân;
không hạ tiêu chuẩn hoặc sửa manifest downstream để cho pass.

## Điều kiện hoàn thành

Luồng chỉ được gọi là hoàn thành khi có manifest hash-pinned cho dataset và
model, source/split/Gold gates đều PASS, validation và test được báo riêng,
ONNX/INT8 parity đạt, benchmark ghi Recall@10/@20, MRR@10, nDCG@10, all-hit,
latency và RAM, cùng quyết định promote hoặc reject có lý do.

Nếu không đạt, kết quả phải là `STOP_NOT_MET_<GATE>` với artifact, số lượng ảnh
hưởng và next locked action; không được dùng chữ “done” hay “train-ready”.
