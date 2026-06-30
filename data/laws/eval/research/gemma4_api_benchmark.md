# Benchmark Gemma 4 qua Gemini API

Ngày chạy: 30/06/2026. Cấu hình `maxOutputTokens=8192`, nhiệt độ `0`.

## Kết quả

| Model | Đúng | JSON sạch | Latency trung bình | P95 |
|---|---:|---:|---:|---:|
| `gemma-4-26b-a4b-it` | 5/5 | 5/5 | 5.666 ms | 7.179 ms |
| `gemma-4-31b-it` | 5/5 | 5/5 | 5.883 ms | 8.568 ms |

Bộ test gồm tính toán, phân loại, trích xuất dữ liệu, chuẩn hóa text và danh
sách có cấu trúc. Tất cả request kết thúc bằng `STOP`, không chạm giới hạn output.

Gemma trả reasoning trong các response part có `thought=true` và JSON cuối trong
part thường. Runtime và script benchmark chỉ dùng final part; không trộn thought
vào câu trả lời.

## Kết luận

Hai model đều phù hợp với việc vặt có đầu ra cấu trúc trong bộ test nhỏ này.
`gemma-4-26b-a4b-it` nên là lựa chọn mặc định vì đúng ngang 31B nhưng latency
trung bình và p95 thấp hơn.

Dữ liệu chi tiết: `gemma4_api_benchmark.json`.
