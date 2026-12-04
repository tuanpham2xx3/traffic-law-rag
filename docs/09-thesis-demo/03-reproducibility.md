# 03. Quy trình Tái lập & Kiểm chứng (Reproducibility)

Tài liệu này liệt kê toàn bộ lệnh kiểm tra chuẩn để tái lập xác minh dữ liệu, mô hình ONNX INT8, hợp đồng TRAIN431 và bộ kiểm thử hồi quy BE/FE của Traffic-RAG v1.0.

## 1. Yêu cầu môi trường cục bộ

- **Python:** `3.12.x` (gọi qua `py -3.12`), các gói runtime/test bắt buộc: `fastapi`, `onnxruntime`, `pytest`, `tokenizers`, `uvicorn`.
- **Node.js & npm:** Phiên bản hỗ trợ `frontend/` (`vitest`, `oxlint`, `typescript`, `vite`), đã chạy `npm ci` trong `frontend/`.
- **Corpus & Model cục bộ:**
  - Corpus runtime: [`data/laws/runtime/corpus/current/`](../../data/laws/runtime/corpus/current/)
  - Mô hình ONNX INT8: [`models/legal-reranker-int8/`](../../models/legal-reranker-int8/)

## 2. Xác minh toàn vẹn bằng script chuẩn (`-VerifyOnly`)

Chạy từ thư mục gốc repo `C:\PROJECT\GP`:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -VerifyOnly
```

Script [`scripts/verify_and_run_local.ps1`](../../scripts/verify_and_run_local.ps1) thực hiện tuần tự 4 bước:
1. `[1/4]` Kiểm tra `py -3.12 --version` và import `fastapi, onnxruntime, pytest, tokenizers, uvicorn`.
2. `[2/4]` Tìm và kiểm tra `node`, `npm`, `frontend/package.json`, `frontend/node_modules`.
3. `[3/4]` Chạy `py -3.12 -m traffic_rag.corpus_release validate data\laws\runtime\corpus\current`.
4. `[4/4]` Kiểm tra kích thước byte và SHA-256 của cả **6 file** khai báo trong [`models/legal-reranker-int8/MANIFEST.json`](../../models/legal-reranker-int8/MANIFEST.json):

| File | Size (bytes) | SHA-256 |
|---|---:|---|
| `model-int8.onnx` | `118235028` | `6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052` |
| `config.json` | `731` | `ea22e7b0fe0b6d834c877fcb08c0fcaeedf1d172adf677acf6dcb637e5c08d76` |
| `sentencepiece.bpe.model` | `5069051` | `cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865` |
| `special_tokens_map.json` | `964` | `8c785abebea9ae3257b61681b4e6fd8365ceafde980c21970d001e834cf10835` |
| `tokenizer.json` | `17082987` | `344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7` |
| `tokenizer_config.json` | `1369` | `bfddaa60569bab52082555c6a5526825cf2c974a23cb64f66c6028c17b1237d8` |

## 3. Xác minh hợp đồng TRAIN431 & Bundle v5

Để kiểm tra hợp đồng tuyển chọn theo vai trò (`role-aware selection contract`) và đảm bảo không có rò rỉ nhãn locked test:

```powershell
py -3.12 -B -m tools.eval.verify_train431_learning_curve `
  --bundle reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5 `
  --cpu-fixture reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v5.json
```

Cổng kỳ vọng: `PASS_ROLE_AWARE_SELECTION_CONTRACT`, `role_rows=70`, `optimizer_steps=0`, `test_labels_exported=false`.
- Lưu ý dùng cờ `-B` (`PYTHONDONTWRITEBYTECODE=1`) để tránh tạo `__pycache__` làm thay đổi kiểm tra manifest của bundle.
- Định danh bất biến của bản Colab `anchoring-v1`:
  - `train431-bundle-v5.zip` archive SHA-256: `c23eb092b362d53140c8d98481f3dea2723fdb572f88325dba61f77da37f668a`
  - Bundle manifest SHA-256: `2aa09b3e92d0010551c5b0eac52740e54819bba96eb730bc58c4ed7a3033c23a`
  - Selection receipt `runs_sha256`: `5ed55b2ba34bb763059091bce630c6b3f8536d5534532ac84ca511c7d752ae94`

## 4. Cổng hồi quy kiểm thử trước phát hành (Backend & Frontend)

### Backend (`pytest`)
```powershell
py -3.12 -B -m pytest `
  tests/test_claim_evidence_union.py `
  tests/test_p4_runtime_integration.py `
  tests/test_phase2_refusal_and_transition_fixes.py `
  tests/test_phase3_packaging.py `
  tests/test_phase4_benchmark.py `
  tests/test_traffic_rag_runtime_api.py -q
```

### Frontend (`frontend/`)
```powershell
Set-Location frontend
npm test
npm run lint
npm run build
```

## 5. Tái lập báo cáo Benchmark Phase 4 (Offline Extractive)

Báo cáo trong [`reports/phase4-final-acceptance/BENCHMARK_REPORT.md`](../../reports/phase4-final-acceptance/BENCHMARK_REPORT.md) và [`summary.json`](../../reports/phase4-final-acceptance/summary.json) được sinh lúc `2026-12-04T13:13:55+00:00` với:
- Corpus: `data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl`
- Reranker: `models/legal-reranker-int8/model-int8.onnx` (`eval_reranker_max_latency_ms=15000.0`, `load_reranker_max_latency_ms=30000.0`)
- Chế độ sinh câu trả lời: **offline deterministic extractive generator** (`0` paid LLM API calls, `offline_generator_calls=70` ghi nhận trong `summary.json`) kết hợp thật `RuntimeRetriever`, CPU `OnnxCrossEncoderReranker`, P4 `claim_evidence_union` và toàn bộ các gate Phase 2.
