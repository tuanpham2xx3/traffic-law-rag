# OCR v2 local runbook

## Cài đặt một lần, không Docker

```powershell
py -3 -m venv .venv-ocr
.\.venv-ocr\Scripts\python.exe -m pip install -e ".[dev,ocr-v2]"
```

Paddle Windows hiện chạy CPU. Repo mặc định tắt oneDNN để tránh lỗi runtime của
Paddle 3.3.1. Model tải lần đầu vào cache của PaddleX.

## 9Router

Khởi động từ `C:\PROJECT\9Rounter`:

```powershell
npm start -- --port 20128
```

Lấy API key đang active từ dashboard 9Router rồi chỉ đặt trong terminal hiện tại:

```powershell
$env:OCR_REVIEW_BASE_URL = "http://127.0.0.1:20128/v1"
$env:OCR_REVIEW_API_KEY = "<9router-api-key>"
$env:OCR_REVIEW_MODEL = "ag/gemini-3.1-pro-low"
```

Preflight gọi model thật, không chỉ đọc danh sách model:

```powershell
.\.venv-ocr\Scripts\python.exe -m traffic_corpus.ingestion.ocr_v2 `
  --gemini-review --preflight-only
```

## Pilot một văn bản

```powershell
$env:PADDLE_PDX_MODEL_SOURCE = "BOS"
$env:PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK = "True"
.\.venv-ocr\Scripts\python.exe -m traffic_corpus.ingestion.ocr_v2 `
  --only ND-168-2024 `
  --max-pages 3 `
  --run-id pilot-nd168 `
  --device cpu `
  --dpi 180 `
  --paddle-batch-size 1 `
  --paddle-duel-pages 2 `
  --gemini-review
```

Output chỉ nằm trong
`data/laws/preprocessed/_runs/ocr_v2/<run-id>/`; không sửa corpus production.

## Full candidate

Chỉ chạy sau khi gold gate đạt:

```powershell
.\.venv-ocr\Scripts\python.exe -m traffic_corpus.ingestion.ocr_v2 `
  --run-id full-candidate-001 `
  --device cpu `
  --dpi 250 `
  --paddle-batch-size 1 `
  --paddle-duel-pages 2 `
  --gemini-review
```

Nếu dừng giữa chừng, Gemini page cache theo hash vẫn được tái sử dụng. Không dùng
combo model cho reviewer; model trả về sai identity sẽ làm run fail.

## Chấm gold

Gold JSONL mỗi dòng cần `doc_id`, `page`, `group`, `reference`, `candidate` và
`verified: true`.

```powershell
.\.venv-ocr\Scripts\python.exe -m traffic_corpus.ingestion.ocr_gold_score `
  --gold data/laws/eval/ocr_v2/gold.jsonl `
  --out data/laws/eval/ocr_v2/score.json
```

Không promote nếu `protected_exact_rate` thấp hơn `1.0`.
