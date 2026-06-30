# Báo cáo benchmark Gemma 4 API

## Phạm vi

Nâng giới hạn output Gemini runtime lên 8.192 token và benchmark thật
`gemma-4-26b-a4b-it`, `gemma-4-31b-it` trên 5 tác vụ text có kết quả xác định.

## Thay đổi

- `GEMINI_MAX_OUTPUT_TOKENS=8192` trong cấu hình runtime và file env thật.
- `UrlLibGeminiProvider` gửi `maxOutputTokens` lên Gemini API.
- Runtime loại response part có `thought=true`, chỉ parse final answer.
- Thêm `tools/benchmark_gemma4.py` để tái chạy benchmark.
- Kết quả JSON/Markdown lưu trong `data/laws/eval/research/`.

## Kết quả

| Model | Accuracy | Strict JSON | Trung bình | P95 |
|---|---:|---:|---:|---:|
| Gemma 4 26B A4B IT | 100% | 100% | 5,67 giây | 7,18 giây |
| Gemma 4 31B IT | 100% | 100% | 5,88 giây | 8,57 giây |

Quyết định: chưa đổi model production mặc định. Nếu bổ sung Gemma làm worker cho
việc vặt, ưu tiên bản 26B vì hiệu quả ngang 31B và latency tốt hơn trong mẫu này.

## Kiểm thử

```powershell
py -3 -m pytest -q tests/test_gemini_runtime.py tests/test_gemini_api_usage.py
py -3 -m tools.benchmark_gemma4 --max-output-tokens 8192
```

Kết quả unit test: `15 passed`. Benchmark: cả hai model đạt 5/5.

## Rủi ro

Bộ benchmark chỉ có 5 case nhỏ, chưa đại diện cho câu hỏi luật giao thông dài
hoặc RAG production. Cần benchmark riêng trên tập truy vấn thực trước khi dùng
Gemma thay model trả lời pháp luật mặc định.
