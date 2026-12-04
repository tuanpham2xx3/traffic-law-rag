# Traffic-RAG v1.0 — Hồ sơ Demo & Nghiên cứu Đồ án Tốt nghiệp

Thư mục này tổng hợp kiến trúc, hành trình thực nghiệm, quy trình tái lập, hướng dẫn vận hành demo và kịch bản bảo vệ cho hệ thống **Traffic-RAG v1.0** (hệ thống hỏi–đáp pháp luật giao thông đường bộ Việt Nam có kiểm chứng nguồn, trích dẫn pháp lý và đánh giá có kiểm soát).

> [!IMPORTANT]
> Mọi số liệu, SHA-256 và đường dẫn trong bộ tài liệu này được đối chiếu trực tiếp từ các báo cáo nghiệm thu trong repo:
> - [`COLAB_RESULT_2026-12-04.md`](../../reports/train431-learning-curve-v1/anchoring-v1/COLAB_RESULT_2026-12-04.md)
> - [`comparison.md`](../../reports/p4-claim-evidence-union-v1/comparison.md)
> - [`AUDIT.md`](../../reports/phase2-refusal-audit/AUDIT.md)
> - [`BENCHMARK_REPORT.md`](../../reports/phase4-final-acceptance/BENCHMARK_REPORT.md) và [`summary.json`](../../reports/phase4-final-acceptance/summary.json)
> - [`MANIFEST.json`](../../models/legal-reranker-int8/MANIFEST.json)

## Chỉ mục tài liệu

| Tài liệu | Nội dung chính |
|---|---|
| [01-system-overview.md](./01-system-overview.md) | Kiến trúc hệ thống v1.0: corpus 37 nguồn / runtime 12 văn bản, BM25 + ONNX INT8 reranker, P4 Claim-Wise Evidence Union, Phase 2 refusal/transition guards, và `frontend/` hợp nhất |
| [02-research-journey.md](./02-research-journey.md) | Hành trình nghiên cứu: từ learning curve `TRAIN431` (`RETAIN_BASELINE`), kiểm toán D2, thực nghiệm Colab `anchoring-v1` (`RETAIN_BASELINE_FINAL`), đến bước chuyển kiến trúc P4 |
| [03-reproducibility.md](./03-reproducibility.md) | Hướng dẫn tái lập toàn bộ kiểm chứng: bundle `train431-bundle-v5`, manifest ONNX INT8, script `scripts/verify_and_run_local.ps1`, bộ test hồi quy BE/FE |
| [04-deployment-demo.md](./04-deployment-demo.md) | Trạng thái triển khai cục bộ, biến môi trường, kết quả benchmark tải đồng thời 1/5/10 workers, bộ unseen Vietnamese slang (`14/16`) |
| [05-limitations-and-next-work.md](./05-limitations-and-next-work.md) | Giới hạn trung thực của v1.0 (extractive benchmark vs LLM live, độ trễ CPU P4 trên `6/87` câu, `1` false refusal & `1` over-clarification còn lại, metadata trang PDF) |
| [06-defense-demo-script.md](./06-defense-demo-script.md) | Kịch bản demo bảo vệ gồm 6 câu hỏi tuyển chọn, định tuyến kỳ vọng, mã trích dẫn và luồng xem PDF |
| [final-acceptance-method-notes-2026-10-04.md](./final-acceptance-method-notes-2026-10-04.md) | Ghi chú phương pháp luận tách tầng đánh giá (lịch sử `2026-10-04`) |
| [quality-experiment-log-2026-10-04.md](./quality-experiment-log-2026-10-04.md) | Nhật ký thí nghiệm cải thiện chất lượng giai đoạn v83–v89 (lịch sử `2026-10-04`) |

## Tóm tắt kết quả v1.0 (đã khóa số liệu)

- **Nguồn tri thức pháp luật:** Bộ nguồn thống nhất [`data/laws/unified37/v1/`](../../data/laws/unified37/v1/) gồm **37 file nguồn / 33 văn bản**; corpus runtime chuẩn tại [`data/laws/runtime/corpus/current/`](../../data/laws/runtime/corpus/current/) (`corpus-v1-validity-candidate-20260704-v8`, fingerprint `8f54b275119790807577223272239413559965b5fac2040a9785e12d748a2a44`) gồm **14 file tiền xử lý / 12 `doc_id` / 4.825 chunks**.
- **Reranker chuẩn đóng gói:** [`models/legal-reranker-int8/model-int8.onnx`](../../models/legal-reranker-int8/model-int8.onnx) (`sha256=6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`, `118.235.028` bytes, 6 file trong [`MANIFEST.json`](../../models/legal-reranker-int8/MANIFEST.json)), giữ nguyên làm baseline (`RETAIN_BASELINE_FINAL`, locked test vẫn đóng: `locked_test_read=false`).
- **P4 Claim-Wise Evidence Union + Article-Clause Expansion:**
  - Trên `validation70` (5 câu multi-claim): `All-fact@5` tăng từ **`80.00%` → `100.00%`** (`0.8000` → `1.0000`), `All-fact@3` tăng từ **`60.00%` → `80.00%`**, `Fact recall@5` tăng từ **`90.00%` → `100.00%`**.
  - Trên `Expanded90` (`n=87` answerable, offline deterministic extractive): `Unit Recall@10` tăng **`0.8889` → `0.9061`** (`+0.0172`), `All-Required-Unit Hit@10` tăng **`0.8391` → `0.8506`** (`+0.0115`), `Unit MRR@10` tăng **`0.8510` → `0.8682`** (`+0.0172`), `0` fallback reranker.
- **Phase 2 Refusal / Transition / UI Hardening (trên `Expanded90`, `n=90`):**
  - `answerable_completed`: **`85/87` (`97.70%`)** (còn `1` false refusal và `1` over-clarification).
  - `expected_refusal_preserved`: **`3/3`**.
  - `transition_forbidden_claim_triggered`: **`0/2`** (khắc phục hoàn toàn lỗi ghép unigram trên câu chuyển tiếp TT-79 & GPLX A1).
  - Frontend hợp nhất về một thư mục duy nhất [`frontend/`](../../frontend/) (xóa `frontend-v2/`), sửa triệt để lỗi kẹt điều khiển `request_controls_stuck`.
- **Phase 4 Unseen Slang & Tải đồng thời:**
  - Bộ 16 câu unseen slang & multi-claim: **`14/16` (`87.50%`)** đạt, trong đó **`11/12`** answerable hoàn tất và **`4/4`** out-of-scope từ chối đúng.
  - Benchmark tải đồng thời `1 / 5 / 10` workers (10 / 15 / 20 requests): **`0` lỗi**, Peak RSS lần lượt **`733.09 MB` / `1157.32 MB` / `1696.19 MB`**.
