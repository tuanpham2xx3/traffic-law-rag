# TRAIN431 — controlled learning-curve and release-candidate plan

Ngày lập: 2026-11-05
Điểm bắt đầu: `reports/train432-ready-to-train-v1/15-final-acceptance-v1/STATUS.json` = `READY_TO_TRAIN`, 7/7.
Phạm vi: train và đánh giá reranker trên S150/S300/S431; không thay corpus, câu hỏi, nhãn, split, production route hoặc mô hình sinh câu trả lời.

## 1. Mục tiêu

Xác định liệu fine-tune reranker trên TRAIN431 có cải thiện thứ hạng evidence so với base model hay không, tìm edition nhỏ nhất đạt chất lượng tốt nhất, rồi tạo một release candidate có thể chạy trên VPS 4 CPU / 8 GB RAM / 10 GB SSD.

Plan phải kết thúc bằng đúng một trong ba quyết định:

- `PASS_RELEASE_CANDIDATE`: validation và locked test đạt, ONNX/INT8 parity và tài nguyên đạt;
- `RESEARCH_ONLY`: validation đạt nhưng locked test hoặc tài nguyên không đạt;
- `RETAIN_BASELINE`: không có checkpoint nào vượt validation gate; test không được mở.

Không được gọi trạng thái nào là production deployment. Deploy là plan riêng sau release candidate.

## 2. Các bất biến

1. TRAIN432 gốc và safeTRAIN431 giữ nguyên byte.
2. S150 ⊂ S300 ⊂ S431; không chọn lại mẫu sau khi thấy metric.
3. Chỉ validation 70 câu được dùng để chọn edition, epoch hoặc threshold.
4. Locked test 100 câu chỉ được mở một lần, sau khi `selection.json` đã freeze.
5. Không train tiếp, đổi hyperparameter hoặc chọn model theo lỗi của locked test.
6. Mọi run bắt đầu từ cùng base model revision, tokenizer, seed và cấu hình; không warm-start edition lớn từ edition nhỏ.
7. Candidate pool và nhãn evaluation giữ đúng hash của `13-frozen-context-evaluation-v2`.
8. `SUPPORTS_ALL`, `SUPPORTS_PARTIAL`, `ZERO_FACT` phải được báo riêng. Partial không được tính thành full-answer pass.
9. Không báo candidate Recall@50 như cải thiện của reranker: pool 50 đã được freeze và reranker chỉ sắp xếp lại.
10. Không promote khi ONNX/INT8 parity, latency hoặc RAM chưa qua gate.

## 3. Metric contract

### 3.1 Validation/test metrics

- `MRR@10`: vị trí đầu tiên của passage `SUPPORTS_ALL`.
- `nDCG@10`: graded relevance `ALL=2`, `PARTIAL=1`, `ZERO=0`.
- `all_fact_coverage@10`: hợp các `fully_supported_fact_indices` trong top 10 có đủ toàn bộ required facts hay không.
- `fact_recall@10` và `fact_recall@20`: tỷ lệ required facts được passage trong top K hỗ trợ đầy đủ.
- `document_mismatch@10`: top 10 không có evidence đúng văn bản khi pool có evidence đúng.
- Báo macro toàn tập và theo topic/risk; không chỉ báo micro average.

### 3.2 Resource metrics

- kích thước FP32 và INT8;
- top-20 và top-50 rerank latency: median, P95;
- peak RSS trên CPU;
- ONNX FP32/INT8 top-1 agreement và sai lệch logit.

## 4. Đồ thị thực hiện

```text
P0 freeze experiment contract
 └─PASS→ P1 build runner + metric verifier
           └─PASS→ P2 Colab GPU preflight
                     └─PASS→ P3 train S150/S300/S431 × epoch 1/2
                               ├─no validation winner→ RETAIN_BASELINE (test stays locked)
                               └─winner frozen→ P4 open locked test once
                                                ├─test regression→ RESEARCH_ONLY
                                                └─test pass→ P5 export ONNX/INT8
                                                               ├─parity fail→ RESEARCH_ONLY
                                                               └─parity pass→ P6 target VPS benchmark
                                                                                ├─resource fail→ RESEARCH_ONLY
                                                                                └─resource pass→ PASS_RELEASE_CANDIDATE
```

## 5. P0 — freeze experiment contract

Tạo derivative `reports/train431-learning-curve-v1/00-contract/` gồm:

- hash bundle, base model, tokenizer, S150/S300/S431 và validation;
- seed `20261105`, max length 384, epochs 2, learning rate `2e-5`, effective batch 8;
- metric definitions, tie-breaker, validation gate, locked-test gate;
- exact output allowlist và environment contract.

Gate `PASS_EXPERIMENT_CONTRACT` khi mọi hash khớp final readiness và không có test label trong training bundle.

Nếu không đạt: sửa contract/lineage, không train.

## 6. P1 — build and verify the training harness

Tạo:

- `tools/eval/run_train431_learning_curve.py`;
- `tools/eval/verify_train431_learning_curve.py`;
- `tests/test_train431_learning_curve.py`;
- notebook Colab mới chỉ gọi runner, không chứa logic metric riêng biệt.

Runner phải:

1. xác minh manifest trước khi dùng GPU;
2. đo base model trên validation cùng protocol;
3. train độc lập S150, S300, S431 từ cùng base revision;
4. lưu checkpoint epoch 1 và 2;
5. ghi loss, thời gian, VRAM, environment và hash checkpoint;
6. chấm sáu checkpoint trên validation;
7. không có code đọc locked test trong lệnh train/selection.

Test bắt buộc:

- metric denominator và tie handling;
- graded nDCG, MRR first-ALL và union fact coverage;
- nested subset/hash integrity;
- deterministic selection;
- test-lock không thể mở trước selection freeze;
- rerun không ghi đè output cũ;
- không thể thay candidate pool giữa baseline và candidate.

Gate `PASS_TRAINING_HARNESS` khi focused tests pass và CPU fixture dry-run tạo đúng schema mà không optimizer step.

## 7. P2 — Colab GPU preflight

Khuyến nghị dùng T4 hoặc L4. Mô hình khoảng 470 MB nên H100/A100 không cần thiết cho ba edition nhỏ; chỉ dùng chúng nếu Colab tự cấp mà không làm thay đổi protocol.

Preflight kiểm tra:

- bundle manifest và source hashes;
- phiên bản Python, PyTorch, Transformers, Sentence Transformers, Datasets, Accelerate;
- CUDA, VRAM và một forward/backward batch;
- tokenizer parity với local;
- ghi `colab-environment.json` lên Drive.

Gate `PASS_COLAB_GPU_PREFLIGHT`. Nếu lỗi thư viện/CUDA: sửa environment và chạy lại preflight; chưa train.

## 8. P3 — train learning curve và chọn bằng validation

Chạy đúng sáu candidate:

| Edition | Checkpoint |
|---|---|
| S150 | epoch 1, epoch 2 |
| S300 | epoch 1, epoch 2 |
| S431 | epoch 1, epoch 2 |

Không chạy hyperparameter search trong vòng này.

### Validation selection gate

Một candidate đủ điều kiện khi:

- paired bootstrap 95% CI của `Δ macro nDCG@10` so với baseline có cận dưới ≥ `-0.01`;
- point estimate macro nDCG@10 không thấp hơn baseline;
- `all_fact_coverage@10` không giảm quá 1 điểm phần trăm;
- không topic trọng yếu nào giảm quá 2 điểm phần trăm nDCG@10;
- document mismatch không tăng;
- không có integrity failure.

Trong các candidate đủ gate, chọn candidate có macro nDCG@10 cao nhất. Candidate trong 0,005 so với tốt nhất được xem là tương đương; chọn edition nhỏ hơn, rồi epoch sớm hơn. Freeze quyết định vào `selection.json` cùng hashes và bootstrap samples.

Nếu không candidate nào đạt: `RETAIN_BASELINE`, không mở test và kết thúc plan.

## 9. P4 — mở locked test đúng một lần

Chỉ lệnh riêng `final-test`, yêu cầu `selection.json` đã freeze và output chưa tồn tại. Lệnh ghi receipt `test_open_count=1`.

Test gate:

- cận dưới paired-bootstrap 95% CI của `Δ macro nDCG@10` ≥ `-0.01`;
- all-fact coverage@10 không giảm quá 1 điểm phần trăm;
- không topic trọng yếu giảm quá 2 điểm phần trăm;
- document mismatch không tăng;
- tất cả metric, denominator và per-question results được lưu, kể cả fail.

Fail → `RESEARCH_ONLY`. Không sửa model theo test trong revision v1.

## 10. P5 — export ONNX/INT8 và parity

Chỉ export checkpoint đã chọn. Không dùng `optimum-cli` auto-detect SentenceTransformer; load checkpoint dưới `transformers` text-classification contract để tránh lỗi task/library đã gặp trước đây.

Gate `PASS_EXPORT_PARITY`:

- ONNX FP32 top-1 agreement = 100% trên validation;
- INT8 top-1 agreement ≥ 99%;
- all-fact coverage@10 và nDCG@10 của INT8 giảm không quá 0,5 điểm phần trăm so với PyTorch;
- mọi file có manifest/hash và load được bằng ONNX Runtime CPU.

Fail → `RESEARCH_ONLY`; giữ PyTorch artifact để nghiên cứu, không đưa lên VPS.

## 11. P6 — target VPS benchmark

Chỉ copy runtime artifact tối thiểu sang môi trường tương đương VPS 4 CPU / 8 GB RAM / 10 GB SSD; không copy bundle train 503 MB nếu runtime không cần.

Gate tài nguyên ban đầu:

- runtime artifact ≤ 500 MB;
- peak RSS ≤ 2 GB cho reranker process;
- top-20 rerank P95 ≤ 2 giây trên target CPU;
- không OOM, không fallback sang model khác;
- 100 lần lặp cho latency sau warm-up, lưu CPU/RAM/model hash.

Nếu top-50 chỉ dùng benchmark offline thì báo riêng; production nên rerank top-20 để phù hợp tài nguyên. Nếu gate tài nguyên fail, decision là `RESEARCH_ONLY` và plan tối ưu runtime riêng được mở sau.

## 12. Artifacts cuối

```text
reports/train431-learning-curve-v1/
  00-contract/
  01-harness-preflight/
  02-colab-environment/
  03-training-runs/
    S150-epoch1/
    S150-epoch2/
    S300-epoch1/
    S300-epoch2/
    S431-epoch1/
    S431-epoch2/
  04-validation-selection/
  05-locked-test/          # chỉ tồn tại nếu validation gate PASS
  06-export-parity/        # chỉ tồn tại nếu test gate PASS
  07-vps-benchmark/        # chỉ tồn tại nếu parity PASS
  FINAL_DECISION.json
  BAO_CAO.md
```

Mọi stage là create-only, có manifest đầu vào/đầu ra và lệnh verifier riêng.

## 13. Điều kiện được ngừng

Plan chỉ dừng ở một terminal state có artifact:

- `RETAIN_BASELINE`: validation không có winner; test vẫn khóa;
- `RESEARCH_ONLY`: winner validation nhưng test, parity hoặc tài nguyên fail;
- `PASS_RELEASE_CANDIDATE`: test, parity và tài nguyên đều đạt.

Lỗi code, dependency, Colab disconnect hoặc thiếu file là lỗi vận hành: lưu checkpoint, sửa và tiếp tục đúng stage; không phải terminal state. Không hỏi người dùng cho các quyết định kỹ thuật thông thường. Chỉ cần người dùng thực hiện thao tác không thể tự động hóa là mở notebook Colab đã chuẩn bị và chạy toàn bộ cell; mọi kết quả còn lại phải được runner ghi về Drive để local verifier tiếp tục.

## 14. Bước triển khai ngay

1. Xây P0 contract từ final readiness receipts.
2. Xây P1 runner/verifier/tests và notebook Colab train thật.
3. Chạy CPU fixture dry-run.
4. Đưa bundle revision mới lên Drive.
5. Người dùng chạy notebook một lần trên T4/L4.
6. Local verifier nhận kết quả và tự đi tiếp theo nhánh P3 → P6 cho tới terminal state.
