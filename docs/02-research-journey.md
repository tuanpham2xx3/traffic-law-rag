# 02. Hành trình Nghiên cứu: Từ Fine-tuning Reranker đến Kiến trúc P4 (`v1.0 → v1.1`)

Tài liệu này ghi lại chuỗi giả thuyết – thực nghiệm – phản chứng đã định hình kiến trúc Traffic-RAG (`v1.0 → v1.1`). Thay vì cố ép một checkpoint fine-tune lên production khi dữ liệu huấn luyện có độ lệch cấu trúc hoặc vi phạm cổng nhóm, dự án giữ nghiêm kỷ luật cổng nghiệm thu và ưu tiên giải pháp kiến trúc có kiểm chứng ở tầng truy hồi.

## 1. Pha 1A: Learning Curve có kiểm soát trên TRAIN431 (`RETAIN_BASELINE`)

- **Thiết kế thực nghiệm:** Đánh giá 6 checkpoint từ cùng mô hình gốc (`S150`, `S300`, `S431` × `epoch 1/2`; tập `S431` gồm **431 câu hỏi / 1.349 cặp**). Tập tuyển chọn đóng băng là `validation70` (70 câu hỏi, 50 ứng viên/câu, 70/70 nhãn vai trò). Locked test tuyệt đối không mở.
- **Kết quả (`reports/train431-learning-curve-v1/COLAB_RESULT_2026-11-06.md`):**

| Mô hình | MRR@10 | nDCG@10 | All-fact coverage@10 |
|---|---:|---:|---:|
| Base (frozen) | `0.864286` | `0.891102` | **`70/70` (`1.0000`)** |
| S150 epoch1 | `0.853571` | `0.883264` | `70/70` |
| S150 epoch2 | `0.860000` | `0.887568` | `69/70` |
| S300 epoch1 | `0.838095` | `0.875912` | `69/70` |
| S300 epoch2 | `0.850000` | `0.874053` | `68/70` |
| S431 epoch1 | `0.859524` | `0.889661` | `68/70` |
| S431 epoch2 | `0.869048` | `0.894230` | `68/70` |

- **Quyết định cổng:** **`RETAIN_BASELINE`**. Dù `S431 epoch2` tăng nhẹ `nDCG@10` (`+0.003128`), chỉ số quan trọng nhất cho RAG pháp luật là `All-fact coverage@10` giảm từ `70/70` xuống `68/70` (rớt `2` câu hỏi đa mệnh đề, vượt ngưỡng giới hạn 1 điểm phần trăm), đồng thời `S300 epoch2` và `S431 epoch1` làm xuất hiện `1/70` `document_mismatch`.

## 2. Chẩn đoán Nguyên nhân Gốc (D1 & D2 Audit)

Kiểm toán sâu hai câu hỏi bị rớt coverage trên `S431 epoch2` (`reports/train431-learning-curve-v1/POSTMORTEM_PROGRESS.md`, `postmortem-v1/train-partial-supervision-audit.json`) cho thấy:
1. **D1 (Rank shift):** Cả `v3-val-007` và `v3-val-026` đều là câu hỏi **cần hợp nhất 2 chunk `SUPPORTS_PARTIAL` khác nhau** (không có chunk `SUPPORTS_ALL` đơn lẻ trong pool 50 ứng viên):
   - `v3-val-007`: chunk chính (`ND-158-2024-PART1::dieu_10::khoan_4::0106`, phù hiệu) giữ nguyên hạng `1`, nhưng chunk bổ trợ (`ND-158-2024-PART1::dieu_10::khoan_1::0103`, giấy phép KDVT) tụt từ hạng **`6` → `23`**.
   - `v3-val-026`: chunk chính (`ND-168-2024::dieu_25::khoan_1::0569`, phạt tiền) giữ nguyên hạng `1`, nhưng chunk bổ trợ (`ND-168-2024::dieu_25::khoan_2::0570`, trừ điểm GPLX) tụt từ hạng **`4` → `12`**.
2. **D2 (Supervision mismatch trong TRAIN431):** Trong **1.349 dòng / 431 câu hỏi** của `TRAIN431` (`431` dương, `918` âm), **100% câu hỏi (`431/431`) chỉ có đúng 1 đoạn dương** và **`0` câu hỏi có >1 đoạn dương**. Khi fine-tune bằng BCE nhị phân từng cặp `(query, passage)`, mô hình học cách đẩy điểm một đoạn khớp nhất lên rất cao và **dìm các đoạn bổ trợ còn lại xuống dưới Top-10**.

## 3. Pha 1B: Thực nghiệm Colab `anchoring-v1` (`RETAIN_BASELINE_FINAL`)

Để kiểm chứng giả thuyết D2 mà không thay đổi tập dữ liệu hay mở khóa test, nhóm chạy một thử nghiệm giới hạn (`tools/eval/train431_anchored.py`, bundle `train431-bundle-v5.zip`, SHA-256 `c23eb092b362d53140c8d98481f3dea2723fdb572f88325dba61f77da37f668a`) trên **Tesla T4** (`CUDA 13.0`, `Torch 2.14.1+cu130`, `Transformers 4.57.6`) với hàm mất mát neo giữ logit gốc:
`BCE(student, label) + 0.1 * MSE(student_logit, frozen_base_logit)`.

- **Kết quả (`reports/train431-learning-curve-v1/anchoring-v1/COLAB_RESULT_2026-12-04.md`):**

| Mô hình | MRR@10 | nDCG@10 | All-fact coverage@10 | Fact recall@10 | Doc mismatch@10 |
|---|---:|---:|---:|---:|---:|
| Base (frozen) | `0.864286` | `0.891102` | **`70/70` (`1.0000`)** | `1.0000` | `0` |
| S431-anchor-epoch1 | `0.864762` | `0.897372` | `69/70` (`0.9857`) | `0.9929` | `0` |
| S431-anchor-epoch2 | `0.875000` | `0.902979` | `69/70` (`0.9857`) | `0.9929` | `0` |

- **Diễn biến hạng chẩn đoán:**
  - `v3-val-026` (`khoan_2`, trừ điểm GPLX) **phục hồi hoàn toàn** từ hạng **`12` → `4`** (bằng đúng Base ở cả epoch 1 và epoch 2).
  - `v3-val-007` (`khoan_1`, giấy phép KDVT) cải thiện từ hạng `23` → **`15`** (epoch 1) → **`11`** (epoch 2), nhưng vẫn đứng ngoài Top-10 do bị 3 đoạn `phu_luc_xiii` cùng hỗ trợ fact `[1]` chiếm các hạng 7–9.
- **Quyết định cuối cùng về trọng số:** **`RETAIN_BASELINE_FINAL`** (`locked_test_read=false`, `model_promoted=false`, `runs_sha256=5ed55b2ba34bb763059091bce630c6b3f8536d5534532ac84ca511c7d752ae94`). Theo quy tắc dừng đã tuyên bố trước, dừng hẳn tinh chỉnh trọng số reranker và chuyển sang **P4**.

## 4. Pha 1C & Phase 4: Kiến trúc P4 Claim-Wise Evidence Union + Article-Clause Pull

Thay vì ép một bộ chấm điểm cặp `(whole_query, single_chunk)` giải bài toán đa mệnh đề, P4 (`traffic_rag/runtime/claim_evidence_union.py`) giữ nguyên mô hình cơ sở đóng băng (`optimizer_steps=0`) và thực hiện phân rã mệnh đề mù nhãn + hợp nhất có ngân sách + hạn chế trùng lặp phụ lục + kéo khoản/điểm cùng Điều.

### 4.1. Kết quả trên `validation70` (`reports/p4-claim-evidence-union-v1/comparison.md`)
Thiết bị chạy: `NVIDIA GeForce GTX 1650` (`51.94s`, `320` forward batches). Phát hiện `5/70` câu đa mệnh đề (`v3-val-007`, `v3-val-012`, `v3-val-026`, `v3-val-028`, `v3-val-040`).

- **Toàn bộ `validation70` (`n=70`):**

| Arm | MRR@10 | nDCG@10 | All-fact@10 | All-fact@5 | All-fact@3 | Fact recall@5 | Doc mismatch@10 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Base | `0.864286` | `0.891102` | `1.0000` | `0.9714` | `0.9571` | `0.9786` | `0` |
| P4-A | `0.864286` | `0.891965` | `1.0000` | `0.9857` | `0.9714` | `0.9857` | `0` |
| P4-B | `0.864286` | `0.892225` | `1.0000` | `0.9857` | `0.9714` | `0.9857` | `0` |

- **Lát cắt đa mệnh đề (`n=5`):**
  - `All-fact@5`: **`0.8000` (`80%`) → `1.0000` (`100%`)** (cả P4-A và P4-B).
  - `All-fact@3`: **`0.6000` (`60%`) → `0.8000` (`80%`)**.
  - `Fact recall@5`: **`0.9000` (`90%`) → `1.0000` (`100%`)**.
  - Hạng chẩn đoán: `v3-val-007` `khoan_1` cải thiện **`r6 → r4`**; `v3-val-026` `khoan_2` cải thiện **`r4 → r3`**.

### 4.2. Kết quả trên `Expanded90` (`reports/phase4-final-acceptance/BENCHMARK_REPORT.md`)
Khi tích hợp P4 vào `RuntimeRetriever` với mô hình ONNX INT8 CPU thật trên 87 câu answerable của `Expanded90`:

| Chỉ số | v83-Base (Reranker ON, P4 OFF) | v1.0-P4 (Reranker ON, P4 + Clause Exp ON) | Chênh lệch (P4 - v83) |
|---|---:|---:|---:|
| Unit Recall@5 | `0.8659` | `0.8831` | `+0.0172` |
| Unit Recall@10 | `0.8889` | `0.9061` | `+0.0172` |
| Unit Recall@20 | `0.8908` | `0.9138` | `+0.0230` |
| All-Required-Unit Hit@5 | `0.8046` | `0.8161` | `+0.0115` |
| All-Required-Unit Hit@10 | `0.8391` | `0.8506` | `+0.0115` |
| All-Required-Unit Hit@20 | `0.8391` | `0.8621` | `+0.0230` |
| Unit MRR@10 | `0.8510` | `0.8682` | `+0.0172` |
| Unit nDCG@10 | `0.8354` | `0.8487` | `+0.0133` |
| Exact Chunk Recall@10 | `0.7950` | `0.8065` | `+0.0115` |
| Reranker Applied / Fallbacks | `87 / 0` | `87 / 0` | `0 / 0` |

## 5. Phase 2: Kiểm toán Từ chối, Chuyển tiếp & Hợp nhất UI

Dựa trên kiểm toán 28 ca lỗi ở v83 (`reports/phase2-refusal-audit/AUDIT.md`):
- **Giảm từ chối sai trên câu trả lời được (`11` ca gốc):** Mở khóa nhánh `conversation_fallback` phi xử phạt có đề cập phương tiện, sửa phân tách khoảng tốc độ `"từ 10 km/h đến 20 km/h"` trong `parser_v2/quantities.py`, bổ sung nhận diện `expired_driver_license` và `international_license_reference`, loại bỏ số thứ tự đầu dòng (`1.`, `2)`) trước numeric guard. Kết quả nghiệm thu Phase 4 đạt **`85/87` (`97.70%`)** `answerable_completed`, đồng thời bảo toàn **`3/3`** từ chối ngoài phạm vi.
- **Giảm hỏi lại quá mức (`2` ca gốc):** Sửa `_has_alcohol_value()` (bắt cụm `"vượt quá 80"`), mở rộng mẫu từ chối đo nồng độ cồn, chuẩn hóa câu hỏi làm rõ thành câu tiếng Việt hoàn chỉnh.
- **Sửa 2 ca `forbidden_claim` chuyển tiếp:** Bổ sung `composite-predicate guard` trong `traffic_rag/runtime/source_verification.py`, đưa `transition_forbidden_claim_triggered` từ `2/2` xuống **`0/2`**.
- **Hợp nhất UI & sửa `request_controls_stuck`:** Xóa `frontend-v2/`, giữ duy nhất `frontend/`, đảm bảo mọi kết thúc SSE, fallback polling, lỗi normalize citation, nhấn Stop hoặc xóa hội thoại đều mở khóa composer đúng cách (`frontend/src/App.controls.test.tsx`).

## 6. Pha 2 (`v1.1`): Tối ưu CPU P4, Vòng lặp P5 & Locked Test 1 Lần

Xem số liệu đầy đủ tại [`03-e2e-evaluation-report.md`](03-e2e-evaluation-report.md) và [`FINAL_E2E_REPORT.md`](../reports/v1.1/FINAL_E2E_REPORT.md):
- **Tối ưu CPU ONNX P4 & sửa 4 ca biên:** Batch hóa và khử trùng lặp cặp `(text_a, text_b)` đưa `Retrieval+Rerank P95` trên `Expanded90` từ `5691.18 ms → 2827.30 ms` (`0/87 > 5s`); sửa 4 ca biên đưa `Expanded90` lên `87/87` và `Unseen Slang` lên `16/16`.
- **Vòng lặp P5 Distillation + Locked Test 1 lần (`test_open_count = 1`, `100` câu / `5.000` cặp):** Ứng viên `Case2A` INT8 (`388.14 MB`) vượt Canonical INT8 trên Locked Test (`nDCG@10 = 0.882806` vs `0.816729`, `100/100` vs `98/100`), nhưng không đạt cổng nhóm khi đối chiếu `bundle-v5/base-model` (`0.880283`) tại `ND-166-2024` (`-0.022336`) và `TT-155-2025-BTC` (`-0.034749`, cận dưới `CI95 = -0.017987 < -0.01`). Tuân thủ kỷ luật kiểm định, ứng viên `Case2A` giữ trạng thái **`RESEARCH_ONLY`** và production `v1.1` tiếp tục dùng **Canonical ONNX INT8 (`112.76 MB`)**.
